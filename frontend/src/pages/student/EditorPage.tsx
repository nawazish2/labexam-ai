// The code answer sheet (docs/design/screens/Main.dc.html): the question on the left, the ruled
// editor on the right, sample tests under it. A paper of several questions has a tab for each,
// Q1 to Q4, and one hand-in for the whole paper. Every answer saves itself every few seconds,
// to the server and to this laptop, so a dropped Wi-Fi or a closed tab loses nothing.

import type { OnMount } from '@monaco-editor/react'
import { useQueryClient } from '@tanstack/react-query'
import type { editor as MonacoEditor } from 'monaco-editor'
import { lazy, Suspense, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'

import { AnswerSheet, Button, Card, Dialog, DialogClose, ErrorBanner, SelectField, Spinner } from '@/components/paper'
import { ExamFrame } from '@/components/student/Paper'
import { QuestionColumn } from '@/components/student/QuestionColumn'
import { SampleResults } from '@/components/student/SampleResults'
import { ApiError, apiGet, apiPost } from '@/lib/api'
import { useUser } from '@/lib/auth'
import { forgetDrafts, type SaveState, startingAnswer, useAutosave, useHints } from '@/lib/examSession'
import { clockTime, countdown } from '@/lib/format'
import {
  type CodeIn,
  examKey,
  FILE_NAMES,
  LANGUAGE_NAMES,
  type Language,
  type MyAnswer,
  questionLabel,
  type Run,
  type SavedRun,
  type StudentExam,
  useClock,
  useHandIn,
  useSecondsLeft,
} from '@/lib/student'
import { cn } from '@/lib/utils'

const RuledEditor = lazy(() => import('@/components/paper/RuledEditor'))

/** What a new answer starts from, in each language */
const TEMPLATES: Record<Language, string> = {
  c: '#include <stdio.h>\n\nint main(void) {\n    \n    return 0;\n}\n',
  cpp: '#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    \n    return 0;\n}\n',
  java:
    'import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner in = new Scanner(System.in);\n        \n    }\n}\n',
  python: '',
  sql: '',
}

const template = (language: Language) => TEMPLATES[language]

/** What the paper needs from each question's sheet to hand in */
interface Sheet {
  /** Saves the answer now if it changed */
  flush: () => Promise<void>
  /** Waits for any save under way and saves the rest; false if it couldn't reach the server */
  settle: () => Promise<boolean>
  /** The answer on screen */
  current: () => CodeIn
}

/** How far each answer has got, for its tab and the hand-in check */
interface Progress {
  save: SaveState
  /** Anything beyond the empty template */
  written: boolean
  lastRun: Run | null
}

export function EditorPage({ exam, live }: { exam: StudentExam; live: ReturnType<typeof useClock> }) {
  const examId = exam.exam_id
  const user = useUser()
  const several = exam.answers.length > 1
  const [active, setActive] = useState(0)
  const sheets = useRef(new Map<number, Sheet>())
  const [progress, setProgress] = useState<Record<number, Progress>>({})

  const hints = useHints(examId)
  const handIn = useHandIn(examId)
  const [confirming, setConfirming] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [preparing, setPreparing] = useState(false)

  // The socket's deadline (it moves when the teacher gives extra time), or the exam's own
  const deadline = live.clock?.deadline ?? exam.deadline
  const secondsLeft = useSecondsLeft(deadline, live.offset)
  const timeUp = secondsLeft === 0

  const queryClient = useQueryClient()
  useEffect(() => {
    if (!timeUp) return
    // Save what was typed in the last seconds: the server waits 15 s before handing in. Then
    // look for the hand-in, in case the clock socket is down and can't say so.
    for (const sheet of sheets.current.values()) void sheet.flush()
    const timer = setInterval(() => queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true }), 5000)
    return () => clearInterval(timer)
  }, [timeUp, queryClient, examId])

  const register = useCallback((position: number, sheet: Sheet | null) => {
    if (sheet) sheets.current.set(position, sheet)
    else sheets.current.delete(position)
  }, [])
  const report = useCallback((position: number, update: Progress) => {
    setProgress((old) => ({ ...old, [position]: update }))
  }, [])

  async function submit() {
    setSaveError(null)
    setPreparing(true)
    try {
      // Every other answer must be on the server first: hand-in takes what the server has
      const shown = sheets.current.get(active)
      const others = [...sheets.current.entries()].filter(([position]) => position !== active)
      const saved = await Promise.all(others.map(async ([position, sheet]) => [position, await sheet.settle()] as const))
      const unsaved = saved.filter(([, ok]) => !ok).map(([position]) => questionLabel(position))
      if (unsaved.length > 0 || !shown) {
        setSaveError(`Couldn’t save ${unsaved.join(' and ')} yet. Check the Wi-Fi, then hand in again.`)
        return
      }
      handIn.mutate(shown.current(), { onSuccess: () => forgetDrafts(user.id, examId, exam.answers.length) })
    } finally {
      setPreparing(false)
    }
  }

  const offline = !live.connected || Object.values(progress).some((p) => p.save.kind === 'offline')
  const handInLabel = several ? 'Hand in my paper' : 'Hand in my answer'

  return (
    <ExamFrame
      exam={exam}
      timeLeft={secondsLeft === null ? '--:--' : countdown(secondsLeft)}
      action={
        <Button onClick={() => setConfirming(true)} disabled={timeUp || handIn.isPending}>
          {handInLabel}
        </Button>
      }
    >
      {offline && (
        <div className="mt-5">
          <ErrorBanner title="Lost connection to the exam server.">
            Keep writing. Your answers are saved on this computer and sync when the network is back. The timer keeps
            running.
          </ErrorBanner>
        </div>
      )}

      {several && (
        <QuestionTabs answers={exam.answers} active={active} onPick={setActive} progress={progress} />
      )}

      {exam.answers.map((answer) => (
        <QuestionSheet
          key={answer.position}
          examId={examId}
          userId={user.id}
          answer={answer}
          several={several}
          shown={answer.position === active}
          notePaste={hints.notePaste}
          register={register}
          report={report}
        />
      ))}

      <HandInDialog
        open={confirming && !timeUp}
        onOpenChange={setConfirming}
        onConfirm={submit}
        pending={handIn.isPending || preparing}
        error={saveError ?? handIn.error?.message ?? null}
        answers={exam.answers}
        progress={progress}
        label={handInLabel}
      />
      {timeUp && <TimeUp several={several} />}
    </ExamFrame>
  )
}

/** Q1 to Q4, each with how far its answer has got: like the question numbers on a paper. */
function QuestionTabs({
  answers,
  active,
  onPick,
  progress,
}: {
  answers: MyAnswer[]
  active: number
  onPick: (position: number) => void
  progress: Record<number, Progress>
}) {
  return (
    <div
      role="tablist"
      aria-label="Questions"
      className="mt-7 flex flex-wrap items-stretch border-[1.5px] border-ink bg-sheet"
    >
      {answers.map((answer) => {
        const on = answer.position === active
        const state = progress[answer.position]
        const run = state?.lastRun
        const passed = run?.status === 'graded' && run.total !== null && run.passed === run.total
        const note = !state?.written ? 'Not started' : passed ? 'Samples pass' : 'Written'
        return (
          <button
            key={answer.position}
            type="button"
            role="tab"
            id={`question-tab-${answer.position}`}
            aria-selected={on}
            aria-controls={`question-${answer.position}`}
            onClick={() => onPick(answer.position)}
            className={cn(
              'paper-focus flex min-h-[60px] min-w-0 flex-[1_1_180px] cursor-pointer flex-col items-start justify-center gap-0.5 border-r-[1.5px] border-ink px-4 py-2 text-left last:border-r-0',
              on ? 'bg-ink text-sheet' : 'bg-transparent text-ink hover:bg-paper',
            )}
          >
            <span className="flex w-full items-baseline gap-2">
              <span className="font-mono text-[15px] font-semibold">{questionLabel(answer.position)}</span>
              <span className="min-w-0 flex-1 truncate text-[17px] font-medium" title={answer.question?.title}>
                {answer.question?.title ?? 'Question'}
              </span>
            </span>
            <span className={cn('font-mono text-xs tracking-[0.06em] uppercase', on ? 'text-sheet/80' : 'text-muted')}>
              {answer.marks} {answer.marks === 1 ? 'mark' : 'marks'} · {note}
            </span>
          </button>
        )
      })}
    </div>
  )
}

/** One question's half of the paper: the question, its editor and its sample runs. */
function QuestionSheet({
  examId,
  userId,
  answer,
  several,
  shown,
  notePaste,
  register,
  report,
}: {
  examId: number
  userId: number
  answer: MyAnswer
  several: boolean
  shown: boolean
  notePaste: (chars: number) => void
  register: (position: number, sheet: Sheet | null) => void
  report: (position: number, progress: Progress) => void
}) {
  const position = answer.position
  const [start] = useState(() => startingAnswer(examId, answer, userId, template))
  const [language, setLanguage] = useState<Language>(start.language)
  const code = useRef(start.code)
  const [lines, setLines] = useState(() => countLines(start.code))
  const editor = useRef<MonacoEditor.IStandaloneCodeEditor | null>(null)

  const autosave = useAutosave(examId, position, userId, start, answer.saved_at)
  const sample = useSampleRuns(examId, autosave.save)
  // Whether anything beyond the template is written, for the tab and the hand-in check
  const isWritten = (text: string, lang: Language) => text.trim() !== '' && text.trim() !== TEMPLATES[lang].trim()
  const [written, setWritten] = useState(() => isWritten(start.code, start.language))

  const { flush, settle } = autosave
  const languageRef = useRef(language)
  useEffect(() => {
    languageRef.current = language
  }, [language])
  useEffect(() => {
    register(position, { flush, settle, current: () => ({ question: position, language: languageRef.current, code: code.current }) })
    return () => register(position, null)
  }, [position, flush, settle, register])

  useEffect(() => {
    report(position, { save: autosave.state, written, lastRun: sample.last })
  }, [position, report, autosave.state, written, sample.last])

  // A sheet comes back into view: put the cursor back in its editor
  useEffect(() => {
    if (!shown) return
    editor.current?.layout()
    editor.current?.focus()
  }, [shown])

  function edit(value: string) {
    code.current = value
    setLines(countLines(value))
    setWritten(isWritten(value, language))
    autosave.change(language, value)
  }

  function changeLanguage(next: Language) {
    // An untouched template follows the language; anything typed stays as it is
    if (code.current.trim() === TEMPLATES[language].trim()) {
      code.current = TEMPLATES[next]
      editor.current?.setValue(code.current)
    }
    setLanguage(next)
    setWritten(isWritten(code.current, next))
    autosave.change(next, code.current)
  }

  // Ctrl + Enter in the editor runs whatever the latest code and language are
  const runRef = useRef(() => {})
  useLayoutEffect(() => {
    runRef.current = () => sample.run()
  })

  const onMount: OnMount = (instance, monaco) => {
    editor.current = instance
    if (shown) instance.focus()
    instance.onDidPaste((event) => {
      const pasted = instance.getModel()?.getValueInRange(event.range) ?? ''
      if (pasted.length > 0) notePaste(pasted.length)
    })
    instance.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => runRef.current())
  }

  const sql = answer.languages.includes('sql')
  const label = several ? `${questionLabel(position)}, ` : ''

  return (
    <main
      id={`question-${position}`}
      role={several ? 'tabpanel' : undefined}
      aria-labelledby={several ? `question-tab-${position}` : undefined}
      hidden={!shown}
      className="flex flex-1 flex-wrap items-start gap-x-12 gap-y-10 pt-9 pb-14"
    >
      {answer.question ? (
        <QuestionColumn
          question={answer.question}
          sql={sql}
          number={position + 1}
          marks={several ? answer.marks : undefined}
        />
      ) : (
        <section aria-label="Question" className="flex-[1_1_360px] lg:max-w-[470px]">
          <p className="m-0 text-lg text-muted">The question couldn’t be loaded. Ask the invigilator.</p>
        </section>
      )}

      <div className="flex min-w-0 flex-[1_1_560px] flex-col gap-9">
        <AnswerSheet
          fileName={FILE_NAMES[language]}
          meta={language === 'sql' ? 'SQLite · sample data in memory' : `${LANGUAGE_NAMES[language]} · sandboxed`}
          status={
            <>
              {lines} {lines === 1 ? 'line' : 'lines'} · <SaveStatus state={autosave.state} />
            </>
          }
          actions={
            <>
              <Button onClick={() => runRef.current()} disabled={sample.running}>
                {sample.running ? 'Running…' : language === 'sql' ? 'Run on sample data' : 'Run sample tests'}
              </Button>
              <span className="self-center font-mono text-13 text-muted">Ctrl + Enter</span>
              <div className="flex-1" />
              {answer.languages.length > 1 && (
                <SelectField
                  label={<span className="sr-only">Language{several ? ` for ${questionLabel(position)}` : ''}</span>}
                  value={language}
                  onChange={(event) => changeLanguage(event.target.value as Language)}
                  wrapperClassName="gap-0"
                  className="min-h-11 py-0 text-base"
                >
                  {answer.languages.map((l) => (
                    <option key={l} value={l}>
                      {LANGUAGE_NAMES[l]}
                    </option>
                  ))}
                </SelectField>
              )}
            </>
          }
        >
          <Suspense fallback={<EditorLoading />}>
            <RuledEditor
              language={language}
              defaultValue={start.code}
              onChange={edit}
              onMount={onMount}
              label={`Your answer, ${label}${FILE_NAMES[language]}`}
            />
          </Suspense>
        </AnswerSheet>

        <SampleResults
          run={sample.last}
          ranAt={sample.ranAt}
          error={sample.error}
          samples={answer.question?.samples.length ?? 0}
          sql={language === 'sql'}
        />

        <p className="m-0 text-base text-muted">
          Pastes and leaving this window are noted for your teacher as hints. They never change your marks.
        </p>
      </div>
    </main>
  )
}

function countLines(text: string): number {
  return text === '' ? 0 : text.replace(/\n$/, '').split('\n').length
}

function EditorLoading() {
  return (
    <div className="flex h-[528px] items-center justify-center gap-3 text-lg text-muted">
      <Spinner />
      Opening your paper…
    </div>
  )
}

function SaveStatus({ state }: { state: SaveState }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 5000)
    return () => clearInterval(timer)
  }, [])
  switch (state.kind) {
    case 'saved': {
      const seconds = Math.max(0, Math.round((now - state.at.getTime()) / 1000))
      return <>{seconds < 60 ? 'saved' : `saved ${clockTime(state.at)}`}</>
    }
    case 'saving':
      return <>saving…</>
    case 'unsaved':
      return <>saving soon</>
    case 'offline':
      return <>kept on this laptop</>
  }
}

/** Runs on the samples: start one, then ask about it until it is done. */
function useSampleRuns(examId: number, save: ReturnType<typeof useAutosave>['save']) {
  const [last, setLast] = useState<Run | null>(null)
  const [ranAt, setRanAt] = useState<Date | null>(null)
  const [error, setError] = useState<string | null>(null)
  const running = last !== null && (last.status === 'queued' || last.status === 'grading')
  const pending = useRef(false)

  useEffect(() => {
    if (!running || !last) return
    const timer = setTimeout(async () => {
      try {
        setLast(await apiGet<Run>(`/student/exams/${examId}/runs/${last.id}`))
      } catch {
        // A missed check; the next one picks it up
        setLast({ ...last })
      }
    }, 800)
    return () => clearTimeout(timer)
  }, [examId, last, running])

  async function run() {
    if (pending.current || running) return
    pending.current = true
    setError(null)
    try {
      const started = await save((answer) => apiPost<SavedRun>(`/student/exams/${examId}/runs`, answer))
      setLast(started)
      setRanAt(new Date())
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Can’t reach the server to run your code.')
    } finally {
      pending.current = false
    }
  }

  return { last, ranAt, error, running, run }
}

function HandInDialog({
  open,
  onOpenChange,
  onConfirm,
  pending,
  error,
  answers,
  progress,
  label,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onConfirm: () => void
  pending: boolean
  error: string | null
  answers: MyAnswer[]
  progress: Record<number, Progress>
  label: string
}) {
  const several = answers.length > 1
  const notes = answers.map((answer) => {
    const state = progress[answer.position]
    const run = state?.lastRun ?? null
    const allPassed = run?.status === 'graded' && run.passed === run.total
    if (!state?.written) return { answer, text: 'Nothing written yet: it would earn no marks.', warn: true }
    if (allPassed) return { answer, text: 'Every sample test passes.', warn: false }
    return {
      answer,
      text: run ? 'It hasn’t passed every sample yet.' : 'You haven’t run the sample tests yet.',
      warn: true,
    }
  })
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={several ? 'Hand in your paper?' : 'Hand in your answer?'}
      description={
        several
          ? `All ${answers.length} answers are handed in together, and there is no second try. Your code then runs on the hidden tests, and your viva starts.`
          : 'There is no second try: once it is handed in, you can’t change it. Your code then runs on the hidden tests, and your viva starts.'
      }
      actions={
        <>
          <DialogClose asChild>
            <Button variant="secondary">Keep writing</Button>
          </DialogClose>
          <Button onClick={onConfirm} disabled={pending}>
            {pending ? 'Handing in…' : label}
          </Button>
        </>
      }
    >
      {several ? (
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {notes.map(({ answer, text, warn }) => (
            <li
              key={answer.position}
              className={cn('flex gap-3 px-4 py-2.5 text-[17px]', warn ? 'border-l-[3px] border-ink bg-paper' : 'pl-[19px]')}
            >
              <span className="font-mono font-semibold">{questionLabel(answer.position)}</span>
              <span>{text}</span>
            </li>
          ))}
        </ul>
      ) : (
        notes[0].warn && (
          <p className="m-0 border-l-[3px] border-ink bg-paper px-4 py-3 text-[17px]">
            {notes[0].text} You can still hand it in.
          </p>
        )
      )}
      {error && (
        <p role="alert" className="m-0 text-[17px] font-semibold">
          Couldn’t hand in: {error}
        </p>
      )}
    </Dialog>
  )
}

function TimeUp({ several }: { several: boolean }) {
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-paper/80 p-4">
      <Card lift="hero" role="alert" className="flex max-w-md flex-col items-center gap-3.5 p-8 text-center">
        <Spinner />
        <h2 className="m-0 text-[28px] font-semibold">Time is up.</h2>
        <p className="m-0 text-lg text-ink-2">
          {several
            ? 'Your last saved answers are being handed in for you. Your viva starts next.'
            : 'Your last saved answer is being handed in for you. Your viva starts next.'}
        </p>
      </Card>
    </div>
  )
}
