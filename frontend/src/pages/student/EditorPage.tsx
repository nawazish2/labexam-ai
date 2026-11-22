// The code answer sheet (docs/design/screens/Main.dc.html): the question on the left, the ruled
// editor on the right, sample tests under it. The answer saves itself every few seconds, to the
// server and to this laptop, so a dropped Wi-Fi or a closed tab loses nothing.

import type { OnMount } from '@monaco-editor/react'
import { useQueryClient } from '@tanstack/react-query'
import type { editor as MonacoEditor } from 'monaco-editor'
import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'

import { AnswerSheet, Button, Card, Dialog, DialogClose, ErrorBanner, SelectField, Spinner } from '@/components/paper'
import { ExamFrame } from '@/components/student/Paper'
import { QuestionColumn } from '@/components/student/QuestionColumn'
import { SampleResults } from '@/components/student/SampleResults'
import { ApiError, apiGet, apiPost } from '@/lib/api'
import { useUser } from '@/lib/auth'
import { forgetDraft, type SaveState, startingAnswer, useAutosave, useHints } from '@/lib/examSession'
import { clockTime, countdown } from '@/lib/format'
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

export function EditorPage({ exam, live }: { exam: StudentExam; live: ReturnType<typeof useClock> }) {
  const examId = exam.exam_id
  const user = useUser()
  const [start] = useState(() => startingAnswer(exam, user.id, template))
  const [language, setLanguage] = useState<Language>(start.language)
  const code = useRef(start.code)
  const [lines, setLines] = useState(() => countLines(start.code))
  const editor = useRef<MonacoEditor.IStandaloneCodeEditor | null>(null)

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
    const timer = setInterval(() => queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true }), 5000)
    return () => clearInterval(timer)
  }, [timeUp, flush, queryClient, examId])

  function edit(value: string) {
    code.current = value
    setLines(countLines(value))
    autosave.change(language, value)
  }

  function changeLanguage(next: Language) {
    // An untouched template follows the language; anything typed stays as it is
    if (code.current.trim() === TEMPLATES[language].trim()) {
      code.current = TEMPLATES[next]
      editor.current?.setValue(code.current)
    }
    setLanguage(next)
    autosave.change(next, code.current)
  }

  // Ctrl + Enter in the editor runs whatever the latest code and language are
  const runRef = useRef(() => {})
  useLayoutEffect(() => {
    runRef.current = () => sample.run()
  })

  const onMount: OnMount = (instance, monaco) => {
    editor.current = instance
    instance.focus()
    instance.onDidPaste((event) => {
      const pasted = instance.getModel()?.getValueInRange(event.range) ?? ''
      if (pasted.length > 0) hints.notePaste(pasted.length)
    })
    instance.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => runRef.current())
  }

  function submit() {
    handIn.mutate({ language, code: code.current }, { onSuccess: () => forgetDraft(user.id, examId) })
  }

  const offline = !live.connected || autosave.state.kind === 'offline'
  const sql = exam.languages.includes('sql')

  return (
    <ExamFrame
      exam={exam}
      timeLeft={secondsLeft === null ? '--:--' : countdown(secondsLeft)}
      action={
        <Button onClick={() => setConfirming(true)} disabled={timeUp || handIn.isPending}>
          Hand in my answer
        </Button>
      }
    >
      {offline && (
        <div className="mt-5">
          <ErrorBanner title="Lost connection to the exam server.">
            Keep writing. Your answer is saved on this computer and syncs when the network is back. The timer keeps
            running.
          </ErrorBanner>
        </div>
      )}

      <main className="flex flex-1 flex-wrap items-start gap-x-12 gap-y-10 pt-9 pb-14">
        {exam.question ? (
          <QuestionColumn question={exam.question} sql={sql} />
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
                {exam.languages.length > 1 && (
                  <SelectField
                    label={<span className="sr-only">Language</span>}
                    value={language}
                    onChange={(event) => changeLanguage(event.target.value as Language)}
                    wrapperClassName="gap-0"
                    className="min-h-11 py-0 text-base"
                  >
                    {exam.languages.map((l) => (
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
                label={`Your answer, ${FILE_NAMES[language]}`}
              />
            </Suspense>
          </AnswerSheet>

          <SampleResults
            run={sample.last}
            ranAt={sample.ranAt}
            error={sample.error}
            samples={exam.question?.samples.length ?? 0}
            sql={language === 'sql'}
          />

          <p className="m-0 text-base text-muted">
            Pastes and leaving this window are noted for your teacher as hints. They never change your marks.
          </p>
        </div>
      </main>

      <HandInDialog
        open={confirming && !timeUp}
        onOpenChange={setConfirming}
        onConfirm={submit}
        pending={handIn.isPending}
        error={handIn.error?.message ?? null}
        lastRun={sample.last}
      />
      {timeUp && <TimeUp />}
    </ExamFrame>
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
  lastRun,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onConfirm: () => void
  pending: boolean
  error: string | null
  lastRun: Run | null
}) {
  const allPassed = lastRun?.status === 'graded' && lastRun.passed === lastRun.total
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Hand in your answer?"
      description="There is no second try: once it is handed in, you can’t change it. Your code then runs on the hidden tests, and your viva starts."
      actions={
        <>
          <DialogClose asChild>
            <Button variant="secondary">Keep writing</Button>
          </DialogClose>
          <Button onClick={onConfirm} disabled={pending}>
            {pending ? 'Handing in…' : 'Hand in my answer'}
          </Button>
        </>
      }
    >
      {!allPassed && (
        <p className="m-0 border-l-[3px] border-ink bg-paper px-4 py-3 text-[17px]">
          {lastRun ? 'Your code hasn’t passed every sample yet.' : 'You haven’t run the sample tests yet.'} You can
          still hand it in.
        </p>
      )}
      {error && (
        <p role="alert" className="m-0 text-[17px] font-semibold">
          Couldn’t hand in: {error}
        </p>
      )}
    </Dialog>
  )
}

function TimeUp() {
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-paper/80 p-4">
      <Card lift="hero" role="alert" className="flex max-w-md flex-col items-center gap-3.5 p-8 text-center">
        <Spinner />
        <h2 className="m-0 text-[28px] font-semibold">Time is up.</h2>
        <p className="m-0 text-lg text-ink-2">Your last saved answer is being handed in for you. Your viva starts next.</p>
      </Card>
    </div>
  )
}
