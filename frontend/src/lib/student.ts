// The student's side of an exam: the API's shapes (app/api/student.py, app/api/viva.py,
// app/api/live.py) and the hooks the student pages use to read and change them.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import { ApiError, apiGet, apiPost, apiPut, socketUrl } from '@/lib/api'
import { setSession } from '@/lib/auth'

export type ExamStatus = 'draft' | 'live' | 'ended'
export type SessionState = 'not_started' | 'coding' | 'submitted' | 'viva' | 'scored' | 'finalised'
export type SubmissionStatus = 'queued' | 'grading' | 'graded' | 'compile_error' | 'failed'
export type Verdict =
  | 'passed'
  | 'wrong_answer'
  | 'time_limit'
  | 'memory_limit'
  | 'output_limit'
  | 'runtime_error'
export type Language = 'c' | 'cpp' | 'java' | 'python' | 'sql'
export type VivaKind = 'explain' | 'modify' | 'predict' | 'fallback'

export interface Result {
  status: SubmissionStatus
  passed: number | null
  total: number | null
}

export interface MyExam {
  exam_id: number
  title: string
  exam_status: ExamStatus
  seat: string
  state: SessionState
  deadline: string | null
  started_at: string | null
  final_marks: number | null
  out_of: number
}

export interface Sample {
  input: string
  expected_output: string
}

/** How a program's output is compared with the expected one (app/grading.py) */
export type Checker = 'exact' | 'close' | 'at_least'

/** A data file next to the program on every run, such as an ML lab's dataset */
export interface DataFile {
  name: string
  /** In bytes */
  size: number
  lines: number
  /** The first few lines, to show its columns */
  preview: string
}

export interface Question {
  title: string
  statement: string
  time_limit_ms: number
  memory_limit_mb: number
  samples: Sample[]
  checker: Checker
  tolerance: number
  files: DataFile[]
}

/** One sentence on how outputs are compared, for the teacher and the student alike */
export function comparedBy(checker: Checker, tolerance: number): string {
  if (checker === 'close') return `Numbers within ±${tolerance} of the expected ones count as right.`
  if (checker === 'at_least') {
    return tolerance
      ? `A number counts as right if it is at least the expected one, less ${tolerance}.`
      : 'A number counts as right if it is at least the expected one.'
  }
  return 'Words and numbers must match exactly; spaces and line breaks don\'t matter.'
}

/** 1.2 MB, 640 KB or 300 bytes */
export function fileSize(bytes: number): string {
  if (bytes >= 1_000_000) return `${(bytes / 1_000_000).toFixed(1)} MB`
  if (bytes >= 1000) return `${Math.round(bytes / 1000)} KB`
  return `${bytes} ${bytes === 1 ? 'byte' : 'bytes'}`
}

/** One question of the student's paper and their answer to it */
export interface MyAnswer {
  /** 0 for Q1 */
  position: number
  marks: number
  /** What this question may be answered in */
  languages: Language[]
  /** Empty until the exam starts */
  question: Question | null
  language: Language | null
  code: string | null
  saved_at: string | null
  result: Result | null
}

export interface StudentExam extends MyExam {
  duration_minutes: number
  languages: Language[]
  test_marks: number
  viva_marks: number
  now: string
  /** Q1, Q2, ... in order */
  answers: MyAnswer[]
  saved_at: string | null
  submitted_at: string | null
  auto_submitted: boolean
}

/** What the code is for, when it is sent: the question and the answer on screen */
export interface CodeIn {
  question: number
  language: Language
  code: string
}

/** "Q1", "Q2", ... */
export const questionLabel = (position: number) => `Q${position + 1}`

/** How one answer's hidden tests went, in a few words */
export function testsText(result: Result | null): string {
  if (!result) return 'No code handed in'
  if (result.status === 'graded') return `${result.passed ?? 0} of ${result.total ?? 0} passed`
  if (result.status === 'compile_error') return 'Didn’t compile'
  if (result.status === 'failed') return 'Your teacher runs them again'
  return 'Still running'
}

/** Whether any answer's hidden tests are still running */
export function testsRunning(exam: StudentExam): boolean {
  return exam.answers.some((a) => a.result !== null && (a.result.status === 'queued' || a.result.status === 'grading'))
}

export interface Saved {
  saved_at: string
  deadline: string
  now: string
}

export interface RunResult {
  position: number
  input: string
  expected_output: string
  output: string
  stderr: string
  verdict: Verdict
  time_ms: number
}

export interface Run extends Result {
  id: number
  compile_output: string | null
  error: string | null
  results: RunResult[]
}

export interface SavedRun extends Run {
  saved_at: string
}

export interface Clock {
  exam_status: ExamStatus
  state: SessionState
  started_at: string | null
  deadline: string | null
  now: string
  submitted_at: string | null
  auto_submitted: boolean
  /** How each answer's hidden tests went, in question order; null for one with no code */
  results: (Result | null)[]
}

export interface VivaQuestion {
  id: number
  /** Which exam question's answer it is about: 0 for Q1 */
  about: number | null
  kind: VivaKind
  question: string
  input: string | null
  answer: string | null
  answer_mode: 'typed' | 'voice' | null
  /** Spoken answers: being written down, written down, or failed (type it instead) */
  transcript: 'pending' | 'done' | 'failed' | null
  answered_at: string | null
}

export interface Viva {
  state: 'none' | 'waiting' | 'answering' | 'done'
  questions: VivaQuestion[]
  finished_at: string | null
  final_marks: number | null
  out_of: number
  /** While waiting: how many students' questions are written before this one's */
  ahead: number | null
  /** While answering: when the viva closes by itself. The clock starts when the questions are ready. */
  deadline: string | null
  /** The server's time, so the countdown doesn't trust this laptop's clock */
  now: string
}

export interface MyMarks {
  exam_id: number
  title: string
  seat: string
  started_at: string | null
  finalised_at: string
  signed_off_by: string | null
  remark: string | null
  total: number
  out_of: number
  tests: {
    marks: number
    out_of: number
    questions: QuestionMarks[]
  }
  viva: {
    marks: number
    out_of: number
    questions: {
      position: number
      about: number | null
      kind: VivaKind
      question: string
      answer: string | null
      score: number
      out_of: number
      feedback: string | null
    }[]
  } | null
}

/** One question's hidden-test marks on the student's "Your marks" page */
export interface QuestionMarks {
  position: number
  title: string
  language: Language | null
  marks: number
  out_of: number
  passed: number | null
  total: number | null
  verdicts: Verdict[]
  set_by_teacher: boolean
}

export const LANGUAGE_NAMES: Record<Language, string> = {
  c: 'C',
  cpp: 'C++ 17',
  java: 'Java 21',
  python: 'Python 3',
  sql: 'SQL',
}

export const FILE_NAMES: Record<Language, string> = {
  c: 'main.c',
  cpp: 'main.cpp',
  java: 'Main.java',
  python: 'main.py',
  sql: 'main.sql',
}

/** What happened on a test, in words */
export const VERDICTS: Record<Verdict, string> = {
  passed: 'Passed',
  wrong_answer: 'Wrong answer',
  time_limit: 'Ran out of time',
  memory_limit: 'Used too much memory',
  output_limit: 'Printed too much',
  runtime_error: 'Crashed',
}

export const VIVA_KINDS: Record<VivaKind, string> = {
  explain: 'explain your code',
  modify: 'change your code',
  predict: 'predict the output',
  fallback: 'about your code',
}

/** Still sitting it, or still in the viva: the exam to put first on the student's home page. */
/** The receipt number: "LX-MMDD-roll", from the day the exam was sat and the roll number */
export function receiptNumber(day: string, roll: string): string {
  const when = new Date(day)
  const mmdd = `${String(when.getMonth() + 1).padStart(2, '0')}${String(when.getDate()).padStart(2, '0')}`
  return `LX-${mmdd}-${roll}`
}

export function inProgress(exam: MyExam): boolean {
  if (exam.state === 'not_started') return exam.exam_status !== 'ended'
  return exam.state === 'coding' || exam.state === 'submitted' || exam.state === 'viva'
}

const examsKey = ['student', 'exams']
export const examKey = (examId: number) => ['student', 'exams', examId]
const vivaKey = (examId: number) => ['student', 'exams', examId, 'viva']

export function useMyExams() {
  return useQuery({ queryKey: examsKey, queryFn: () => apiGet<MyExam[]>('/student/exams') })
}

export function useMyExam(examId: number) {
  return useQuery({
    queryKey: examKey(examId),
    queryFn: () => apiGet<StudentExam>(`/student/exams/${examId}`),
    // The clock socket tells the page when anything changes, so don't refetch on focus: in
    // the exam, switching back to the window would reload the code under the student
    refetchOnWindowFocus: false,
  })
}

export function useStartExam(examId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiPost<StudentExam>(`/student/exams/${examId}/start`),
    onSuccess: (exam) => queryClient.setQueryData(examKey(examId), exam),
  })
}

export function useHandIn(examId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (answer: CodeIn) => apiPost<StudentExam>(`/student/exams/${examId}/submit`, answer),
    onSuccess: (exam) => {
      queryClient.setQueryData(examKey(examId), exam)
      queryClient.invalidateQueries({ queryKey: examsKey, exact: true })
    },
  })
}

export function saveCode(examId: number, answer: CodeIn) {
  return apiPut<Saved>(`/student/exams/${examId}/code`, answer)
}

export function useViva(examId: number, enabled: boolean, waiting: boolean) {
  return useQuery({
    queryKey: vivaKey(examId),
    queryFn: () => apiGet<Viva>(`/student/exams/${examId}/viva`),
    enabled,
    // While the questions are written, and while a spoken answer is written down, ask every
    // few seconds; the server also switches to the fallback questions on one of these asks
    refetchInterval: (query) => {
      const viva = query.state.data
      if (!viva || viva.state === 'waiting' || waiting) return 3000
      return viva.questions.some((q) => q.transcript === 'pending') ? 2000 : false
    },
    refetchOnWindowFocus: false,
  })
}

export function useVivaActions(examId: number) {
  const queryClient = useQueryClient()
  const update = (viva: Viva) => queryClient.setQueryData(vivaKey(examId), viva)
  // A refusal usually means the viva's time ran out meanwhile: ask where things stand
  const onError = () => void queryClient.invalidateQueries({ queryKey: vivaKey(examId), exact: true })
  const path = `/student/exams/${examId}/viva`
  return {
    answer: useMutation({
      mutationFn: ({ id, answer }: { id: number; answer: string }) =>
        apiPut<Viva>(`${path}/${id}`, { answer }),
      onSuccess: update,
      onError,
    }),
    record: useMutation({
      mutationFn: ({ id, audio }: { id: number; audio: Blob }) => {
        const form = new FormData()
        const extension = audio.type.includes('ogg') ? 'ogg' : audio.type.includes('mp4') ? 'mp4' : 'webm'
        form.append('audio', audio, `answer.${extension}`)
        return apiPost<Viva>(`${path}/${id}/audio`, form)
      },
      onSuccess: update,
      onError,
    }),
    finish: useMutation({
      mutationFn: () => apiPost<Viva>(`${path}/finish`),
      onSuccess: (viva) => {
        update(viva)
        queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true })
        queryClient.invalidateQueries({ queryKey: examsKey, exact: true })
      },
      onError,
    }),
  }
}

export function useMyMarks(examId: number) {
  return useQuery({
    queryKey: ['student', 'exams', examId, 'marks'],
    queryFn: () => apiGet<MyMarks>(`/student/exams/${examId}/marks`),
    retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 2,
  })
}

/**
 * The exam clock over a WebSocket. It keeps `offset` (server time minus this laptop's time)
 * so the countdown follows the server, refreshes the exam whenever its state changes, and
 * reconnects by itself after the Wi-Fi drops. `connected` is false while it is away.
 */
export function useClock(examId: number, serverNow?: string) {
  const queryClient = useQueryClient()
  const [clock, setClock] = useState<Clock | null>(null)
  const [connected, setConnected] = useState(true)
  const offset = useRef(0)
  const last = useRef<string | null>(null)
  const heard = useRef(false)

  useEffect(() => {
    // Until the socket first answers, the exam's own `now` sets the offset
    if (serverNow && !heard.current) offset.current = new Date(serverNow).getTime() - Date.now()
  }, [serverNow])

  useEffect(() => {
    let socket: WebSocket | null = null
    let retry: ReturnType<typeof setTimeout> | undefined
    let delay = 1000
    let stopped = false

    function connect() {
      const current = new WebSocket(socketUrl(`/student/exams/${examId}/live`))
      socket = current
      current.onopen = () => {
        setConnected(true)
        delay = 1000
      }
      current.onmessage = (event) => {
        const message = JSON.parse(event.data as string) as { type: string; data: Clock }
        if (message.type !== 'clock') return
        const data = message.data
        offset.current = new Date(data.now).getTime() - Date.now()
        heard.current = true
        setClock(data)
        // The exam started, the server handed in, an answer was graded: reload the exam. The
        // first message after connecting reloads it too, in case something changed between
        // loading the page and the socket opening (the teacher pressed Start in that gap).
        const shape = JSON.stringify([data.state, data.started_at, data.results, data.exam_status])
        if (last.current !== shape) {
          queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true })
        }
        last.current = shape
      }
      current.onclose = (event) => {
        // A socket replaced by a newer one (back online) closes quietly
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

    // The browser knows about a dropped Wi-Fi before the socket does: say so at once, and
    // reconnect straight away when it is back instead of waiting out the retry delay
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

  return { clock, connected, offset }
}

/** Seconds left until `deadline` by the server's clock, ticking every second. */
export function useSecondsLeft(deadline: string | null, offset: { current: number }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  if (!deadline) return null
  return Math.max(0, Math.floor((new Date(deadline).getTime() - (now + offset.current)) / 1000))
}
