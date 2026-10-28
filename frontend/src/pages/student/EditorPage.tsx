import '@/lib/monaco'

import Editor, { type OnMount } from '@monaco-editor/react'
import { useQueryClient } from '@tanstack/react-query'
import { ArrowRight, CloudCheck, CloudOff, Loader2, Play } from 'lucide-react'
import { Dialog } from 'radix-ui'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'

import { QuestionPanel } from '@/components/student/QuestionPanel'
import { RunPanel } from '@/components/student/RunPanel'
import { ExamHeader, Panel } from '@/components/student/StudentChrome'
import { Button } from '@/components/ui/button'
import { ApiError, apiGet, apiPost } from '@/lib/api'
import { useUser } from '@/lib/auth'
import {
  forgetDraft,
  type SaveState,
  startingAnswer,
  useAutosave,
  useHints,
} from '@/lib/examSession'
import { clockTime, countdown } from '@/lib/format'
import { EDITOR_OPTIONS, monaco, MONACO_LANGUAGE } from '@/lib/monaco'
import {
  examKey,
  FILE_NAMES,
  LANGUAGE_NAMES,
  type Language,
  type Run,
  type SavedRun,
  type StudentExam,
  useClock,
  useHandIn,
  useSecondsLeft,
} from '@/lib/student'
import { cn } from '@/lib/utils'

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

export function EditorPage({
  exam,
  live,
}: {
  exam: StudentExam
  live: ReturnType<typeof useClock>
}) {
  const examId = exam.exam_id
  const user = useUser()
  const [start] = useState(() => startingAnswer(exam, user.id, template))
  const [language, setLanguage] = useState<Language>(start.language)
  const code = useRef(start.code)
  const editor = useRef<monaco.editor.IStandaloneCodeEditor | null>(null)
  const [cursor, setCursor] = useState({ line: 1, column: 1 })

  const autosave = useAutosave(examId, user.id, start, exam.saved_at)
  const hints = useHints(examId)
  const handIn = useHandIn(examId)
  const [confirming, setConfirming] = useState(false)

  // The socket's deadline (it moves when the teacher gives extra time), or the exam's own
  const deadline = live.clock?.deadline ?? exam.deadline
  const secondsLeft = useSecondsLeft(deadline, live.offset)
  const timeUp = secondsLeft === 0

  const sample = useSampleRuns(examId, autosave.save)

  const { flush } = autosave
  const queryClient = useQueryClient()
  useEffect(() => {
    if (!timeUp) return
    // Save what was typed in the last seconds: the server waits 15 s before handing in. Then
    // look for the hand-in, in case the clock socket is down and can't say so.
    flush()
    const timer = setInterval(
      () => queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true }),
      5000,
    )
    return () => clearInterval(timer)
  }, [timeUp, flush, queryClient, examId])

  function changeLanguage(next: Language) {
    // An untouched template follows the language; anything typed stays as it is
    if (code.current.trim() === TEMPLATES[language].trim()) {
      code.current = TEMPLATES[next]
      editor.current?.setValue(code.current)
    }
    setLanguage(next)
    autosave.change(next, code.current)
  }

  const onMount: OnMount = (instance) => {
    editor.current = instance
    instance.focus()
    instance.onDidPaste((event) => {
      const pasted = instance.getModel()?.getValueInRange(event.range) ?? ''
      if (pasted.length > 0) hints.notePaste(pasted.length)
    })
    instance.onDidChangeCursorPosition((event) =>
      setCursor({ line: event.position.lineNumber, column: event.position.column }),
    )
    instance.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () =>
      runRef.current(),
    )
  }

  // Ctrl + Enter in the editor runs whatever the latest code and language are
  const runRef = useRef(() => {})
  useLayoutEffect(() => {
    runRef.current = () => sample.run()
  })

  function submit() {
    handIn.mutate(
      { language, code: code.current },
      { onSuccess: () => forgetDraft(user.id, examId) },
    )
  }

  const progress =
    secondsLeft === null ? 1 : Math.min(1, secondsLeft / (exam.duration_minutes * 60))
  const low = secondsLeft !== null && secondsLeft <= 5 * 60

  return (
    <div className="flex h-svh min-h-[640px] flex-col">
      <ExamHeader title={exam.title} seat={exam.seat} step={1}>
        <SaveStatus state={autosave.state} />
        <div className="flex h-[42px] items-center gap-2.5 rounded-lg bg-white pr-3.5 pl-2 shadow-[inset_0_0_0_1px_rgb(0_0_0/0.08)]">
          <svg width="28" height="28" viewBox="0 0 36 36" aria-hidden="true" className="-rotate-90">
            <circle cx="18" cy="18" r="14" fill="none" stroke="rgb(0 0 0 / 0.07)" strokeWidth="4" />
            <circle
              cx="18"
              cy="18"
              r="14"
              fill="none"
              stroke={low ? '#ea580c' : '#1d1d1f'}
              strokeWidth="4"
              strokeLinecap="round"
              strokeDasharray={87.96}
              strokeDashoffset={87.96 * (1 - progress)}
            />
          </svg>
          <div className="flex flex-col leading-[15px]">
            <span
              className={cn('mono text-base font-semibold', low ? 'text-flag' : 'text-ink')}
              role="timer"
              aria-label="Time left"
            >
              {secondsLeft === null ? '--:--' : countdown(secondsLeft)}
            </span>
            {deadline && <span className="text-cap text-tx3">ends {clockTime(deadline)}</span>}
          </div>
        </div>
        <Button onClick={() => setConfirming(true)} disabled={timeUp || handIn.isPending}>
          Hand in
          <ArrowRight />
        </Button>
      </ExamHeader>

      <div className="flex min-h-0 grow flex-col gap-3 overflow-y-auto p-3 lg:flex-row lg:overflow-hidden">
        {exam.question && (
          <QuestionPanel question={exam.question} lastRun={sample.last} sql={exam.languages.includes('sql')} />
        )}

        <Panel className="flex min-h-[480px] min-w-0 grow flex-col overflow-hidden">
          <div className="flex h-[46px] shrink-0 items-end gap-0.5 border-b border-line bg-g2 px-2.5">
            <span className="relative top-px flex h-9 items-center gap-2 rounded-t-md border-b border-white bg-white px-3.5 text-13 font-medium shadow-line">
              <span className="size-2 rounded-[2px] bg-coding" />
              {FILE_NAMES[language]}
            </span>
            <span className="ml-auto flex items-center gap-2 self-center">
              <label htmlFor="language" className="sr-only">
                Language
              </label>
              <select
                id="language"
                value={language}
                onChange={(event) => changeLanguage(event.target.value as Language)}
                className="h-8 cursor-pointer rounded-md bg-white px-2.5 text-13 font-medium shadow-[0_0_0_1px_#d2d2d7]"
              >
                {exam.languages.map((l) => (
                  <option key={l} value={l}>
                    {LANGUAGE_NAMES[l]}
                  </option>
                ))}
              </select>
              <Button
                size="sm"
                onClick={() => runRef.current()}
                disabled={sample.running}
                title="Run on the samples (Ctrl + Enter)"
              >
                {sample.running ? <Loader2 className="animate-spin" /> : <Play className="size-2.5 fill-current" />}
                Run samples
                <span className="mono text-cap opacity-60">⌃↵</span>
              </Button>
            </span>
          </div>
          <div className="min-h-0 grow">
            <Editor
              theme="labexam"
              language={MONACO_LANGUAGE[language]}
              defaultValue={start.code}
              options={EDITOR_OPTIONS}
              onMount={onMount}
              onChange={(value) => {
                code.current = value ?? ''
                autosave.change(language, code.current)
              }}
              loading={<span className="text-13 text-tx3">Loading the editor…</span>}
            />
          </div>
          <RunPanel
            run={sample.last}
            runNumber={sample.count}
            ranAt={sample.ranAt}
            error={sample.error}
          />
        </Panel>
      </div>

      <footer className="flex h-[30px] shrink-0 items-center gap-[18px] px-5 text-xs text-tx3">
        <span className="flex items-center gap-1.5">
          <span className={cn('size-[7px] rounded-full', live.connected ? 'bg-pass' : 'bg-fail')} />
          {live.connected ? 'Connected to the lab server' : 'Reconnecting… keep typing, it saves locally'}
        </span>
        <span className="mono hidden sm:inline">
          Ln {cursor.line}, Col {cursor.column}
        </span>
        <span className="ml-auto hidden text-right md:inline">
          Pastes and leaving this window are noted for your teacher. They never change your marks.
        </span>
      </footer>

      <HandInDialog
        open={confirming && !timeUp}
        onOpenChange={setConfirming}
        onConfirm={submit}
        pending={handIn.isPending}
        error={handIn.error?.message ?? null}
        lastRun={sample.last}
      />
      {timeUp && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-white/70 backdrop-blur-sm">
          <Panel className="flex max-w-sm flex-col items-center gap-3 p-8 text-center" role="alert">
            <Loader2 className="size-6 animate-spin text-tx3" />
            <h2 className="text-xl font-semibold tracking-tight">Time is up</h2>
            <p className="text-sm text-tx2">
              Your last saved code is being handed in for you. Your viva starts next.
            </p>
          </Panel>
        </div>
      )}
    </div>
  )
}

function SaveStatus({ state }: { state: SaveState }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 5000)
    return () => clearInterval(timer)
  }, [])
  let text: string
  let icon = <CloudCheck className="size-3.5 text-pass" />
  switch (state.kind) {
    case 'saved': {
      const seconds = Math.max(0, Math.round((now - state.at.getTime()) / 1000))
      text = seconds < 5 ? 'Saved just now' : seconds < 60 ? `Saved ${seconds} s ago` : `Saved at ${clockTime(state.at)}`
      break
    }
    case 'saving':
      text = 'Saving…'
      break
    case 'unsaved':
      text = 'Saving soon'
      icon = <CloudCheck className="size-3.5 text-tx3" />
      break
    case 'offline':
      text = 'Not saved to the server · kept on this laptop'
      icon = <CloudOff className="size-3.5 text-flag" />
  }
  return (
    <span className="hidden items-center gap-[7px] text-13 whitespace-nowrap text-tx3 md:flex" aria-live="polite">
      {icon}
      {text}
    </span>
  )
}

/** Runs on the samples: start one, then ask about it until it is done. */
function useSampleRuns(examId: number, save: ReturnType<typeof useAutosave>['save']) {
  const [last, setLast] = useState<Run | null>(null)
  const [count, setCount] = useState(0)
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
      const started = await save((answer) =>
        apiPost<SavedRun>(`/student/exams/${examId}/runs`, answer),
      )
      setLast(started)
      setCount((n) => n + 1)
      setRanAt(new Date())
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Can't reach the server to run your code.")
    } finally {
      pending.current = false
    }
  }

  return { last, count, ranAt, error, running, run }
}

function HandInDialog({
  open,
  onOpenChange,
  onConfirm,
  pending,
  error,
  lastRun,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onConfirm: () => void
  pending: boolean
  error: string | null
  lastRun: Run | null
}) {
  const unchecked = !lastRun || lastRun.status !== 'graded' || lastRun.passed !== lastRun.total
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/25 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex w-[min(440px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-xl bg-white p-6 shadow-hero">
          <Dialog.Title className="text-xl font-semibold tracking-tight">Hand in your code?</Dialog.Title>
          <Dialog.Description className="text-sm text-tx2">
            There is no second try: once handed in, you can't change it. Your code then runs on the
            hidden tests, and the viva on it starts.
          </Dialog.Description>
          {unchecked && (
            <p className="rounded-lg bg-flag-tint px-3.5 py-3 text-13 text-[#c2410c]">
              Your code hasn't passed every sample yet. You can still hand it in.
            </p>
          )}
          {error && <p className="text-13 text-fail">{error}</p>}
          <div className="flex justify-end gap-2.5">
            <Dialog.Close asChild>
              <Button variant="light">Keep coding</Button>
            </Dialog.Close>
            <Button onClick={onConfirm} disabled={pending}>
              {pending && <Loader2 className="animate-spin" />}
              Hand in
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
