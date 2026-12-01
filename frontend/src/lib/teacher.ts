// The teacher's side of an exam: the API's shapes (app/api/exams.py, app/api/viva.py,
// app/api/live.py, app/api/submissions.py, app/api/copy_check.py) and the hooks the teacher pages use.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

/** The colour family of a state, kept for the activity feed and the register */
type Tone = 'grey' | 'dark' | 'blue' | 'amber' | 'teal' | 'orange' | 'green' | 'red' | 'ready'
import { apiDelete, apiGet, apiPost, apiPut, socketUrl } from '@/lib/api'
import { setSession } from '@/lib/auth'
import type { ExamStatus, Language, SessionState, SubmissionStatus, Verdict, VivaKind } from '@/lib/student'

/** A student's answer to one question of the exam */
export interface Answer {
  id: number
  /** 0 for Q1 */
  position: number
  variant_id: number
  variant_number: number
  language: Language | null
  saved_at: string | null
  /** Null until handed in, and for a question handed in without code */
  submission_id: number | null
  status: SubmissionStatus | null
  /** Hidden tests only */
  passed: number | null
  total: number | null
  /** This question's test marks so far, out of `out_of` */
  marks: number | null
  out_of: number
  set_by_teacher: boolean
  ai_score: number | null
  ai_flagged: boolean | null
  /** The closest copy-check match among answers to the same question */
  copy_match: number | null
}

export interface Marks {
  tests: number | null
  viva: number | null
  total: number | null
  out_of: number
  final: number | null
}

export interface Seat {
  id: number
  student_id: number
  name: string
  roll_no: string | null
  seat: string
  row: number
  col: number
  state: SessionState
  deadline: string | null
  started_at: string | null
  saved_at: string | null
  submitted_at: string | null
  auto_submitted: boolean
  /** One per question, in order */
  answers: Answer[]
  marks: Marks
  needs_review: number
  focus_lost: number
  pastes: number
  /** The AI-code detector's highest score over the answers, 0 to 1, and whether any reaches its threshold */
  ai_score: number | null
  ai_flagged: boolean | null
  /** The closest copy-check match over the answers, 0 to 1; null until the check has run */
  copy_match: number | null
}

/** One question of an exam */
export interface ExamQuestion {
  id: number
  /** 0 for Q1 */
  position: number
  problem_id: number
  problem_title: string
  marks: number
  /** What it may be answered in */
  languages: Language[]
}

export interface Exam {
  id: number
  title: string
  questions: ExamQuestion[]
  duration_minutes: number
  languages: Language[]
  rows: number
  cols: number
  test_marks: number
  viva_marks: number
  status: ExamStatus
  created_at: string
  started_at: string | null
  ends_at: string | null
  now: string
  sessions: Seat[]
}

export interface ExamSummary {
  id: number
  title: string
  /** The problems of Q1, Q2, ... */
  problem_titles: string[]
  status: ExamStatus
  students: number
  duration_minutes: number
  test_marks: number
  viva_marks: number
  created_at: string
  started_at: string | null
  ends_at: string | null
  states: Partial<Record<SessionState, number>>
  needs_review: number
  variants: number
  average: number | null
}

export interface ExamIn {
  title: string
  /** Q1, Q2, ... in order: one to four, each a different problem */
  questions: { problem_id: number; marks: number }[]
  duration_minutes: number
  languages: Language[]
  rows: number
  cols: number
  viva_marks: number
}

/** The most questions an exam can have, as in app/exams.py */
export const MAX_QUESTIONS = 4

export interface HintEvent {
  kind: string
  chars: number | null
  detail: string | null
  happened_at: string
  received_at: string
}

export interface AnswerDetail extends Answer {
  code: string | null
  snapshots: { saved_at: string; language: string; length: number }[]
}

export interface SessionDetail extends Seat {
  answers: AnswerDetail[]
  events: HintEvent[]
}

export interface ReviewQuestion {
  id: number
  position: number
  /** Which exam question's answer it is about: 0 for Q1 */
  about: number | null
  kind: VivaKind
  question: string
  input: string | null
  expected: string | null
  answer: string | null
  answer_mode: 'typed' | 'voice' | null
  transcript: string | null
  answered_at: string | null
  score: number | null
  scored_by: 'sandbox' | 'model' | 'teacher' | 'none' | null
  reason: string | null
  needs_review: boolean
}

export interface Review {
  session_id: number
  state: SessionState
  ready_at: string | null
  finished_at: string | null
  questions: ReviewQuestion[]
  marks: Marks
  changes: {
    what: string
    question_id: number | null
    /** For "tests": which exam question, 0 for Q1 */
    position: number | null
    old: number | null
    new: number | null
    reason: string
    changed_by: string | null
    changed_at: string
  }[]
}

export interface Submission {
  id: number
  language: string
  source: string
  status: SubmissionStatus
  passed: number | null
  total: number | null
  compile_output: string | null
  error: string | null
  graded_at: string | null
  results: {
    test_case_id: number
    position: number
    sample: boolean
    input: string
    expected_output: string
    verdict: Verdict
    time_ms: number
    memory_kb: number
    output: string
    stderr: string
  }[]
}

export interface Check {
  status: 'checking' | 'passed' | 'failed'
  submission_id: number
}

export interface ProblemSummary {
  id: number
  title: string
  /** Generated and own versions, the original left out */
  variants: number
  /** Versions students can get: approved, with a passing solution check */
  pool: number
  /** Generated versions not approved yet */
  waiting: number
  /** The original's solution against its own tests */
  check: Check | null
  hidden_tests: number
  exams: number
  /** The original's solution language; an SQL problem makes an SQL-only exam */
  language: Language
  data_files: number
  updated_at: string
}

export interface StudentSummary {
  id: number
  name: string
  roll_no: string
  email: string
  created_at: string
  /** Exams they have been seated in, started or not */
  exams: number
}

/**
 * Where an exam is: the server only knows draft, live and ended; an ended exam is still being
 * marked until every student who sat it is signed off.
 */
export type Phase = 'draft' | 'live' | 'marking' | 'signed_off'

const UNMARKED: SessionState[] = ['coding', 'submitted', 'viva', 'scored']

export function phaseOf(status: ExamStatus, states: SessionState[]): Phase {
  if (status !== 'ended') return status
  return states.some((state) => UNMARKED.includes(state)) ? 'marking' : 'signed_off'
}

export function summaryPhase(exam: ExamSummary): Phase {
  const states = (Object.keys(exam.states) as SessionState[]).filter((s) => exam.states[s])
  return phaseOf(exam.status, states)
}

export function examPhase(exam: Exam): Phase {
  return phaseOf(
    exam.status,
    exam.sessions.map((seat) => seat.state),
  )
}

export const PHASE_NAMES: Record<Phase, string> = {
  draft: 'Draft',
  live: 'Live',
  marking: 'Marking',
  signed_off: 'Confirmed',
}

/**
 * What a seat shows the teacher. The states are the server's; "Needs you" is a flag on top
 * (an answer the model couldn't score, or grading that failed on our side).
 */
export type SeatLook =
  | 'not_started'
  | 'coding'
  | 'tests'
  | 'viva'
  | 'ready'
  | 'needs_you'
  | 'signed_off'

export function seatLook(seat: Seat): SeatLook {
  switch (seat.state) {
    case 'not_started':
      return 'not_started'
    case 'coding':
      return 'coding'
    case 'submitted':
      if (answersAre(seat, 'failed')) return 'needs_you'
      return seat.answers.some((a) => a.status !== null) && !answersAre(seat, 'running') ? 'viva' : 'tests'
    case 'viva':
      return 'viva'
    case 'scored':
      return seat.needs_review > 0 || seat.marks.total === null ? 'needs_you' : 'ready'
    case 'finalised':
      return 'signed_off'
  }
}

export const LOOKS: Record<SeatLook, { name: string; tone: Tone }> = {
  not_started: { name: 'Not started', tone: 'grey' },
  coding: { name: 'Coding', tone: 'blue' },
  tests: { name: 'Tests running', tone: 'amber' },
  viva: { name: 'In viva', tone: 'teal' },
  ready: { name: 'Ready to confirm', tone: 'ready' },
  needs_you: { name: 'Needs you', tone: 'orange' },
  signed_off: { name: 'Confirmed', tone: 'green' },
}

/** Whether any of the seat's answers is still being graded, or failed to be */
export function answersAre(seat: Seat, what: 'running' | 'failed'): boolean {
  return seat.answers.some((a) =>
    what === 'failed' ? a.status === 'failed' : a.status === 'queued' || a.status === 'grading',
  )
}

/** Hidden tests passed over every answer, or null when nothing has been graded yet */
export function testsPassed(seat: Seat): { passed: number; total: number } | null {
  const graded = seat.answers.filter((a) => a.status === 'graded' || a.status === 'compile_error')
  if (graded.length === 0) return null
  return {
    passed: graded.reduce((sum, a) => sum + (a.passed ?? 0), 0),
    total: graded.reduce((sum, a) => sum + (a.total ?? 0), 0),
  }
}

/** "V03" on a one-question exam; "V03 · V01 · V07" for Q1, Q2 and Q3 */
export function versions(seat: Seat): string {
  return seat.answers.map((a) => version(a.variant_number)).join(' · ')
}

/** For a narrow table cell: the one problem's name, or just "3 questions" (names on hover) */
export function questionCount(titles: string[]): string {
  if (titles.length === 0) return 'No questions yet'
  if (titles.length === 1) return withoutSubject(titles)[0]
  return `${titles.length} questions`
}

/** What the exam asks: its one problem, or "3 questions: Stacks, Queues, Graphs" */
export function paperText(titles: string[]): string {
  if (titles.length === 1) return titles[0]
  return `${titles.length} questions: ${withoutSubject(titles).join(', ')}`
}

/** "DSA: Sorting", "DSA: Graphs" read as "Sorting", "Graphs" when every title has the same subject */
function withoutSubject(titles: string[]): string[] {
  const subject = titles[0].match(/^[^:]{1,12}: /)?.[0]
  return subject && titles.every((title) => title.startsWith(subject)) ? titles.map((t) => t.slice(subject.length)) : titles
}

/** "Q1", "Q2", ... */
export const questionLabel = (position: number) => `Q${position + 1}`

/** Why a seat needs the teacher, in a few words. */
export function needsWhat(seat: Seat): string {
  if (answersAre(seat, 'failed')) return 'Grading failed'
  if (seat.needs_review === 1) return '1 viva answer to score'
  if (seat.needs_review > 1) return `${seat.needs_review} viva answers to score`
  return 'Test marks to set'
}

export const examsKey = ['teacher', 'exams']
export const examKey = (examId: number) => ['teacher', 'exams', examId]
const reviewKey = (examId: number, sessionId: number) => ['teacher', 'exams', examId, 'review', sessionId]
const sessionKey = (examId: number, sessionId: number) => ['teacher', 'exams', examId, 'session', sessionId]

export function useExams() {
  return useQuery({
    queryKey: examsKey,
    queryFn: () => apiGet<ExamSummary[]>('/exams'),
    // The sidebar's live card counts down from this list
    refetchInterval: 30_000,
  })
}

export const problemsKey = ['teacher', 'problems']
export const studentsKey = ['teacher', 'students']

export function useProblems() {
  return useQuery({
    queryKey: problemsKey,
    queryFn: () => apiGet<ProblemSummary[]>('/problems'),
  })
}

export function useStudents() {
  return useQuery({
    queryKey: studentsKey,
    queryFn: () => apiGet<StudentSummary[]>('/students'),
  })
}

export function useExam(examId: number) {
  return useQuery({
    queryKey: examKey(examId),
    queryFn: () => apiGet<Exam>(`/exams/${examId}`),
  })
}

/** A change to the exam that answers with the whole exam, which replaces the cached one. */
export function useExamAction<T = void>(examId: number, call: (body: T) => Promise<Exam>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: call,
    onSuccess: (exam) => {
      queryClient.setQueryData(examKey(examId), exam)
      queryClient.invalidateQueries({ queryKey: examsKey, exact: true })
    },
  })
}

export function useCreateExam() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: ExamIn) => apiPost<Exam>('/exams', body),
    onSuccess: (exam) => {
      queryClient.setQueryData(examKey(exam.id), exam)
      queryClient.invalidateQueries({ queryKey: examsKey, exact: true })
    },
  })
}

export function useDeleteExam(examId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiDelete(`/exams/${examId}`),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: examKey(examId) })
      queryClient.invalidateQueries({ queryKey: examsKey, exact: true })
    },
  })
}

export const examActions = (examId: number) => ({
  save: (body: ExamIn) => apiPut<Exam>(`/exams/${examId}`, body),
  seat: (students: { roll_no: string; seat?: string | null }[]) =>
    apiPut<Exam>(`/exams/${examId}/seats`, { students }),
  start: () => apiPost<Exam>(`/exams/${examId}/start`),
  end: () => apiPost<Exam>(`/exams/${examId}/end`),
  extend: (minutes: number) => apiPost<Exam>(`/exams/${examId}/extend`, { minutes }),
  extendOne: ({ sessionId, minutes }: { sessionId: number; minutes: number }) =>
    apiPost<Exam>(`/exams/${examId}/sessions/${sessionId}/extend`, { minutes }),
})

export function useSessionDetail(examId: number, sessionId: number) {
  return useQuery({
    queryKey: sessionKey(examId, sessionId),
    queryFn: () => apiGet<SessionDetail>(`/exams/${examId}/sessions/${sessionId}`),
  })
}

export function useSubmission(submissionId: number | undefined) {
  return useQuery({
    queryKey: ['teacher', 'submissions', submissionId],
    queryFn: () => apiGet<Submission>(`/submissions/${submissionId}`),
    enabled: submissionId !== undefined,
    // Still in the queue: ask again until it is graded
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === 'queued' || status === 'grading' ? 2000 : false
    },
  })
}

export function useReview(examId: number, sessionId: number, live: boolean) {
  return useQuery({
    queryKey: reviewKey(examId, sessionId),
    queryFn: () => apiGet<Review>(`/exams/${examId}/sessions/${sessionId}/viva`),
    // While the student is still answering, follow along
    refetchInterval: live ? 4000 : false,
  })
}

/**
 * Keeps one student's code, activity and review in step with their seat. The live socket only
 * refreshes the exam, so when the seat changes (a save, a hand-in, a graded answer, a finished
 * viva, a new hint) this reloads the rest of what the one-student page shows.
 */
export function useFollowSeat(examId: number, seat: Seat) {
  const queryClient = useQueryClient()
  const shape = JSON.stringify([
    seat.state,
    seat.saved_at,
    seat.submitted_at,
    seat.answers.map((a) => [a.status, a.saved_at, a.marks]),
    seat.needs_review,
    seat.marks,
    seat.pastes,
    seat.focus_lost,
  ])
  const last = useRef(shape)
  useEffect(() => {
    if (last.current === shape) return
    last.current = shape
    queryClient.invalidateQueries({ queryKey: sessionKey(examId, seat.id) })
    queryClient.invalidateQueries({ queryKey: reviewKey(examId, seat.id) })
  }, [examId, seat.id, shape, queryClient])
}

/** Scoring, test marks, ending a viva, sign-off and reopening; each answers with the review. */
export function useReviewActions(examId: number, sessionId: number) {
  const queryClient = useQueryClient()
  const path = `/exams/${examId}/sessions/${sessionId}`
  const onSuccess = (review: Review) => {
    queryClient.setQueryData(reviewKey(examId, sessionId), review)
    // The seat's state and marks changed too
    queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true })
    queryClient.invalidateQueries({ queryKey: sessionKey(examId, sessionId) })
    queryClient.invalidateQueries({ queryKey: examsKey, exact: true })
  }
  return {
    score: useMutation({
      mutationFn: ({ id, score, reason }: { id: number; score: number; reason: string }) =>
        apiPut<Review>(`${path}/viva/${id}`, { score, reason }),
      onSuccess,
    }),
    tests: useMutation({
      mutationFn: (body: { answer_id: number; marks: number | null; reason: string }) =>
        apiPut<Review>(`${path}/tests`, body),
      onSuccess,
    }),
    endViva: useMutation({ mutationFn: () => apiPost<Review>(`${path}/viva/end`), onSuccess }),
    signOff: useMutation({
      mutationFn: (reason?: string) =>
        apiPost<Review>(`${path}/finalise`, reason ? { reason } : undefined),
      onSuccess,
    }),
    reopen: useMutation({
      mutationFn: (reason: string) => apiPost<Review>(`${path}/reopen`, { reason }),
      onSuccess,
    }),
  }
}

/** Signs off every student who is ready, one after another; says how many went through. */
export function useSignOffAll(examId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (sessionIds: number[]) => {
      let done = 0
      for (const id of sessionIds) {
        await apiPost<Review>(`/exams/${examId}/sessions/${id}/finalise`, { reason: 'Signed off' })
        done += 1
      }
      return done
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: examKey(examId) })
      queryClient.invalidateQueries({ queryKey: examsKey, exact: true })
    },
  })
}

export interface Activity {
  id: number
  at: Date
  seat: string
  name: string
  text: string
  tone: Tone
}

/** What changed for one student between two looks at the exam, in words. */
function happened(before: Seat, after: Seat): Omit<Activity, 'id' | 'at'> | null {
  const who = { seat: after.seat, name: after.name }
  if (before.state !== after.state) {
    switch (after.state) {
      case 'coding':
        return { ...who, text: 'started coding', tone: 'blue' }
      case 'submitted':
        return {
          ...who,
          text: after.auto_submitted ? 'ran out of time; the last save was handed in' : 'handed in, hidden tests running',
          tone: 'amber',
        }
      case 'viva':
        return { ...who, text: 'started the viva', tone: 'teal' }
      case 'scored':
        return after.needs_review > 0
          ? { ...who, text: 'finished the viva; an answer needs your score', tone: 'orange' }
          : { ...who, text: 'finished the viva, ready to confirm', tone: 'dark' }
      case 'finalised':
        return { ...who, text: 'mark confirmed', tone: 'green' }
      default:
        return null
    }
  }
  const several = after.answers.length > 1
  const graded = after.answers.find(
    (a, i) => a.status === 'graded' && before.answers[i]?.status !== 'graded',
  )
  if (graded) {
    const on = several ? ` on ${questionLabel(graded.position)}` : ''
    return { ...who, text: `passed ${graded.passed} of ${graded.total} hidden tests${on}`, tone: 'green' }
  }
  if (after.pastes > before.pastes) return { ...who, text: 'pasted text (a hint, not a mark)', tone: 'grey' }
  if (after.focus_lost > before.focus_lost) return { ...who, text: 'left the exam window (a hint)', tone: 'grey' }
  return null
}

/**
 * The exam over the teacher's WebSocket: every change on any seat arrives within a couple of
 * seconds and replaces the cached exam. Also keeps the server's clock offset and a feed of
 * what happened since the page opened. Reconnects by itself.
 */
export function useLiveExam(examId: number) {
  const queryClient = useQueryClient()
  const [connected, setConnected] = useState(true)
  const [activity, setActivity] = useState<Activity[]>([])
  const offset = useRef(0)
  const last = useRef<Map<number, Seat> | null>(null)
  const counter = useRef(0)

  useEffect(() => {
    let socket: WebSocket | null = null
    let retry: ReturnType<typeof setTimeout> | undefined
    let delay = 1000
    let stopped = false

    function connect() {
      const current = new WebSocket(socketUrl(`/exams/${examId}/live`))
      socket = current
      current.onopen = () => {
        setConnected(true)
        delay = 1000
      }
      current.onmessage = (event) => {
        const message = JSON.parse(event.data as string) as { type: string; data: Exam }
        if (message.type !== 'exam') return
        const exam = message.data
        offset.current = new Date(exam.now).getTime() - Date.now()
        queryClient.setQueryData(examKey(examId), exam)
        const seats = new Map(exam.sessions.map((seat) => [seat.id, seat]))
        const before = last.current
        if (before) {
          const fresh: Activity[] = []
          for (const seat of exam.sessions) {
            const old = before.get(seat.id)
            const change = old && happened(old, seat)
            if (change) fresh.push({ ...change, id: ++counter.current, at: new Date() })
          }
          if (fresh.length) setActivity((old) => [...fresh.reverse(), ...old].slice(0, 50))
        }
        last.current = seats
      }
      current.onclose = (event) => {
        if (stopped || socket !== current) return
        if (event.code === 4401) {
          void setSession(queryClient, null)
          return
        }
        setConnected(false)
        if (event.code === 4403 || event.code === 4404) return
        retry = setTimeout(connect, delay)
        delay = Math.min(delay * 2, 10_000)
      }
    }

    const offline = () => setConnected(false)
    const online = () => {
      if (socket?.readyState === WebSocket.OPEN) {
        setConnected(true)
        return
      }
      clearTimeout(retry)
      delay = 1000
      const old = socket
      connect()
      old?.close()
    }
    window.addEventListener('offline', offline)
    window.addEventListener('online', online)
    connect()
    return () => {
      stopped = true
      clearTimeout(retry)
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', online)
      socket?.close()
    }
  }, [examId, queryClient])

  return { connected, offset, activity }
}

/** A copy-check match this close is mentioned next to the student, as on the Copy check tab */
export const COPY_HINT = 0.5

/** 87 % */
export function percent(value: number) {
  return `${Math.round(value * 100)} %`
}

/** The hints worth a chip next to a student: pastes, leaving the window, a flagged detector
 * score and a close copy-check match. Hints only; they never change marks. */
export function hintChips(seat: Seat): string[] {
  const chips: string[] = []
  if (seat.pastes > 0) chips.push(seat.pastes === 1 ? '1 paste' : `${seat.pastes} pastes`)
  if (seat.focus_lost > 0) chips.push(`left ${seat.focus_lost}×`)
  if (seat.ai_flagged && seat.ai_score !== null) chips.push(`AI-like ${percent(seat.ai_score)}`)
  if (seat.copy_match !== null && seat.copy_match >= COPY_HINT) chips.push(`copy ${percent(seat.copy_match)}`)
  return chips
}

/** Seats in reading order: row by row, left to right. */
export function bySeat(a: Seat, b: Seat) {
  return a.row - b.row || a.col - b.col
}

/** The column after which the lab's aisle runs: the middle, rounded up. */
export function aisleAfter(cols: number) {
  return cols >= 4 ? Math.ceil(cols / 2) : cols
}

export function rowLetter(row: number) {
  return String.fromCharCode(65 + row)
}

/** How a variant is named everywhere: "Base" for the teacher's own problem, then "V01", "V02"… */
export function version(number: number) {
  return number === 0 ? 'Base' : `V${String(number).padStart(2, '0')}`
}

/** One answer of a pair the copy check found alike */
export interface CopySide {
  answer_id: number
  session_id: number
  name: string
  roll_no: string | null
  seat: string
  variant_number: number
  language: Language
  code: string
  marks: Marks
}

export interface CopyPair {
  id: number
  /** The question both answers are to: 0 for Q1 */
  position: number
  question_title: string
  /** JPlag's average similarity, 0 to 1 */
  similarity: number
  max_similarity: number
  first: CopySide
  second: CopySide
  /** Matching sections as 1-based inclusive line ranges: first start, first end, second start, second end */
  matches: [number, number, number, number][]
  same_variant: boolean
  /** Seated next to each other, diagonals included */
  neighbours: boolean
}

export interface CopyCheck {
  /** `waiting` until the exam ends and everyone has handed in */
  status: 'waiting' | 'pending' | 'running' | 'done' | 'failed'
  answers: number
  skipped: { answer_id: number; session_id: number; position: number; name: string; seat: string; reason: string }[]
  error: string | null
  queued_at: string | null
  finished_at: string | null
  /** Pairs at or above 30 % alike, closest first */
  pairs: CopyPair[]
}

const copyCheckKey = (examId: number) => ['teacher', 'exams', examId, 'copy-check']

/** The exam's copy check, followed while it waits or runs (the worker starts it by itself). */
export function useCopyCheck(examId: number) {
  return useQuery({
    queryKey: copyCheckKey(examId),
    queryFn: () => apiGet<CopyCheck>(`/exams/${examId}/copy-check`),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === 'done' || status === 'failed' ? false : 3000
    },
  })
}

export function useRunCopyCheck(examId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiPost<CopyCheck>(`/exams/${examId}/copy-check`),
    onSuccess: (check) => queryClient.setQueryData(copyCheckKey(examId), check),
  })
}
