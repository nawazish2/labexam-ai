import '@/lib/monaco'

import Editor from '@monaco-editor/react'
import { ArrowRight, Check, Keyboard, Lock, Mic, RotateCcw, Send } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { Pill } from '@/components/Pill'
import { ExamHeader, Panel } from '@/components/student/StudentChrome'
import { Button } from '@/components/ui/button'
import { useHints } from '@/lib/examSession'
import { clockTime, countdown } from '@/lib/format'
import { EDITOR_OPTIONS, MONACO_LANGUAGE } from '@/lib/monaco'
import { canRecord, MAX_SECONDS, useRecorder } from '@/lib/recorder'
import {
  FILE_NAMES,
  LANGUAGE_NAMES,
  type StudentExam,
  useViva,
  useVivaActions,
  VIVA_KINDS,
  type Viva,
  type VivaQuestion,
} from '@/lib/student'
import { cn } from '@/lib/utils'
import { DonePage } from '@/pages/student/DonePage'

/** After handing in: the hidden tests and the questions being written, then the viva. */
export function VivaPage({ exam }: { exam: StudentExam }) {
  const viva = useViva(exam.exam_id, true, false)
  const answeredAny = viva.data?.questions.some((q) => q.answered_at) ?? false
  const [started, setStarted] = useState(false)
  const left = useSecondsLeft(viva.data, viva.refetch)

  if (viva.data?.state === 'done' || (viva.data?.state === 'none' && exam.state !== 'submitted')) {
    return <DonePage exam={exam} />
  }
  const answering = viva.data?.state === 'answering'
  return (
    <div className="flex h-svh min-h-[640px] flex-col">
      <ExamHeader title={exam.title} seat={exam.seat} step={3}>
        {answering && (started || answeredAny) && (
          <Pill tone="teal" live>
            Viva in progress
          </Pill>
        )}
        {answering && left !== null && (
          <span
            className={cn('mono text-lg font-semibold', left <= 60 && 'text-fail')}
            aria-label={`Viva time left: ${countdown(left)}`}
          >
            {countdown(left)}
          </span>
        )}
      </ExamHeader>
      {answering && viva.data && (started || answeredAny) ? (
        <Questions exam={exam} viva={viva.data} over={left === 0} />
      ) : (
        <HandedIn exam={exam} viva={viva.data} left={left} onStart={() => setStarted(true)} />
      )}
    </div>
  )
}

/**
 * Seconds left in the viva, by the server's clock: the gap between its `deadline` and its `now`
 * is counted down here, so a wrong laptop clock doesn't matter. At zero it asks the server
 * again every few seconds until the server has closed the viva.
 */
function useSecondsLeft(viva: Viva | undefined, refetch: () => unknown): number | null {
  const deadline = viva?.state === 'answering' ? viva.deadline : null
  const serverNow = viva?.now
  const [left, setLeft] = useState<number | null>(null)
  const asked = useRef(0)

  useEffect(() => {
    if (!deadline || !serverNow) return
    const end = Date.now() + new Date(deadline).getTime() - new Date(serverNow).getTime()
    const tick = () => {
      const seconds = Math.max(0, Math.ceil((end - Date.now()) / 1000))
      setLeft(seconds)
      if (seconds === 0 && Date.now() - asked.current > 5000) {
        asked.current = Date.now()
        refetch()
      }
    }
    tick()
    const timer = setInterval(tick, 1000)
    return () => clearInterval(timer)
  }, [deadline, serverNow, refetch])

  return deadline ? left : null
}

/** What the wait for the questions looks like from this student's place in the queue. */
function waitingFor(viva: Viva | undefined): string {
  const count = viva?.questions.length || 'Three'
  if (viva?.state === 'answering') return `${count} questions about your own code.`
  if (!viva?.ahead) return `${count} questions about your own code. Yours are being written now.`
  return `${count} questions about your own code. ${viva.ahead} ${viva.ahead === 1 ? 'student is' : 'students are'} ahead of you; each takes under a minute.`
}

function HandedIn({
  exam,
  viva,
  left,
  onStart,
}: {
  exam: StudentExam
  viva: Viva | undefined
  left: number | null
  onStart: () => void
}) {
  const ready = viva?.state === 'answering'
  const lines = exam.code ? exam.code.trimEnd().split('\n').length : 0
  return (
    <div className="flex grow items-center justify-center overflow-y-auto p-6">
      <Panel className="flex w-[640px] max-w-full flex-col gap-[22px] px-6 pt-9 pb-[30px] sm:px-10">
        <div className="flex items-center gap-[18px]">
          <span className="grid size-[60px] shrink-0 place-items-center rounded-full bg-ink text-white shadow-[0_12px_24px_-10px_rgb(0_0_0/0.4)]">
            <Check className="size-6" strokeWidth={2.6} />
          </span>
          <div className="flex flex-col gap-1">
            <h1 className="text-3xl font-semibold tracking-tight">
              {exam.auto_submitted ? 'Your code was handed in for you' : 'Your code is handed in'}
            </h1>
            <p className="text-sm text-tx2">
              You can’t change it any more. Stay here: your viva starts in a moment.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2.5">
          {exam.submitted_at && <Pill>Handed in at {clockTime(exam.submitted_at)}</Pill>}
          {exam.language && (
            <Pill>
              {LANGUAGE_NAMES[exam.language]} · {lines} {lines === 1 ? 'line' : 'lines'}
            </Pill>
          )}
        </div>
        <div>
          <TestsStep exam={exam} />
          <Step
            mark={
              ready ? (
                <span className="grid size-9 place-items-center rounded-full bg-pass-tint text-[#15803d]">
                  <Check className="size-4" strokeWidth={3} />
                </span>
              ) : (
                <span className="grid size-9 place-items-center rounded-full bg-g1">
                  <span className="size-4 animate-spin rounded-full border-2 border-line border-t-ink" />
                </span>
              )
            }
            title={ready ? 'Your viva questions are ready' : 'Writing your viva questions'}
            detail={waitingFor(viva)}
          />
          <Step
            mark={
              <span className="grid size-9 place-items-center rounded-full text-13 font-semibold text-tx3 shadow-[inset_0_0_0_1.5px_#d2d2d7]">
                3
              </span>
            }
            title="Viva"
            detail={
              ready && left !== null
                ? `${canRecord ? 'Answer out loud or by typing.' : 'Type your answers.'} The clock is already running: ${countdown(left)} left.`
                : canRecord
                  ? 'Answer out loud or by typing. Two minutes a question.'
                  : 'Type your answers. Two minutes a question.'
            }
          />
        </div>
        <div className="flex flex-wrap items-center gap-3 border-t border-line pt-[14px]">
          <span className="text-13 text-tx3">
            {canRecord ? 'Check your microphone works before you start.' : 'You can’t go back to a question once you move on.'}
          </span>
          <Button size="lg" className="ml-auto" disabled={!ready} onClick={onStart}>
            <Mic />
            Start the viva
          </Button>
        </div>
      </Panel>
    </div>
  )
}

function TestsStep({ exam }: { exam: StudentExam }) {
  const result = exam.result
  if (!result) {
    return (
      <Step
        mark={<span className="grid size-9 place-items-center rounded-full bg-g1 text-13 text-tx3">–</span>}
        title="Hidden tests"
        detail="No code was handed in, so there was nothing to run."
      />
    )
  }
  if (result.status === 'queued' || result.status === 'grading') {
    return (
      <Step
        mark={
          <span className="grid size-9 place-items-center rounded-full bg-running-tint">
            <span className="size-4 animate-spin rounded-full border-2 border-running/30 border-t-running" />
          </span>
        }
        title="Running the hidden tests"
        detail="Your code runs on tests you haven't seen. This takes a few seconds."
      />
    )
  }
  if (result.status === 'failed') {
    return (
      <Step
        mark={<span className="grid size-9 place-items-center rounded-full bg-g1 text-13 text-tx3">!</span>}
        title="Hidden tests"
        detail="The test runner had a problem, not your code. Your teacher runs it again."
      />
    )
  }
  const passed = result.passed ?? 0
  const total = result.total ?? 0
  return (
    <Step
      mark={
        // Green only when every test passed; red is kept for errors, so a miss stays grey
        passed === total && total > 0 ? (
          <span className="grid size-9 place-items-center rounded-full bg-pass-tint text-[#15803d]">
            <Check className="size-4" strokeWidth={3} />
          </span>
        ) : (
          <span className="grid size-9 place-items-center rounded-full bg-g1 text-13 font-semibold text-ink-2">
            {passed}
          </span>
        )
      }
      title="Hidden tests"
      detail={
        result.status === 'compile_error'
          ? "Your code didn't compile, so no hidden test passed. The viva still counts."
          : `${passed} of ${total} passed. The tests stay hidden; your teacher sees the details.`
      }
      end={
        total > 0 && (
          <span
            className="grid gap-[3px]"
            style={{ gridTemplateColumns: `repeat(${Math.min(total, 20)}, 8px)` }}
            aria-hidden="true"
          >
            {Array.from({ length: Math.min(total, 20) }, (_, i) => (
              <i
                key={i}
                className={cn(
                  'h-[18px] rounded-[3px]',
                  i < Math.round((passed / total) * Math.min(total, 20)) ? 'bg-pass' : 'bg-line',
                )}
              />
            ))}
          </span>
        )
      }
    />
  )
}

function Step({
  mark,
  title,
  detail,
  end,
}: {
  mark: React.ReactNode
  title: string
  detail: string
  end?: React.ReactNode
}) {
  return (
    <div className="grid grid-cols-[36px_minmax(0,1fr)_auto] items-center gap-3.5 border-t border-line py-4">
      {mark}
      <div className="flex flex-col gap-0.5">
        <b className="text-sm font-semibold">{title}</b>
        <span className="text-13 text-tx2">{detail}</span>
      </div>
      {end ?? <span />}
    </div>
  )
}

function Questions({ exam, viva, over }: { exam: StudentExam; viva: Viva; over: boolean }) {
  // Pastes and leaving the window during the viva are hints for the teacher, as in the exam
  const hints = useHints(exam.exam_id)
  const total = viva.questions.length
  // Pick up at the first question not answered yet, after a refresh too
  const [index, setIndex] = useState(() => {
    const first = viva.questions.findIndex((q) => !q.answered_at)
    return first === -1 ? total - 1 : first
  })
  const question = viva.questions[index]
  const language = exam.language ?? 'python'
  // A student who chose to type stays on typing for the next question
  const [typing, setTyping] = useState(false)

  return (
    <div className="grid min-h-0 grow gap-3 overflow-y-auto p-3 lg:grid-cols-[500px_minmax(0,1fr)] lg:overflow-hidden">
      <Panel className="flex min-h-[320px] flex-col overflow-hidden">
        <div className="flex h-[46px] shrink-0 items-center gap-2.5 border-b border-line px-4">
          <span className="text-13 font-semibold">Your code · {FILE_NAMES[language]}</span>
          <Pill className="ml-auto h-[22px]">
            <Lock className="size-3" />
            Read only
          </Pill>
        </div>
        <div className="min-h-0 grow">
          <Editor
            theme="labexam"
            language={MONACO_LANGUAGE[language]}
            value={exam.code ?? ''}
            options={{ ...EDITOR_OPTIONS, readOnly: true, domReadOnly: true, fontSize: 13, lineHeight: 22 }}
            loading={<span className="text-13 text-tx3">Loading your code…</span>}
          />
        </div>
      </Panel>
      {question && (
        <QuestionCard
          key={question.id}
          examId={exam.exam_id}
          question={question}
          index={index}
          total={total}
          previous={index > 0 ? viva.questions[index - 1] : null}
          over={over}
          typing={typing}
          onTyping={setTyping}
          onPaste={hints.notePaste}
          onNext={() => setIndex((i) => Math.min(i + 1, total - 1))}
        />
      )}
    </div>
  )
}

function QuestionCard({
  examId,
  question,
  index,
  total,
  previous,
  over,
  typing,
  onTyping,
  onPaste,
  onNext,
}: {
  examId: number
  question: VivaQuestion
  index: number
  total: number
  previous: VivaQuestion | null
  /** The viva's time has run out */
  over: boolean
  /** The student chose to type on an earlier question */
  typing: boolean
  onTyping: (typing: boolean) => void
  onPaste: (chars: number) => void
  onNext: () => void
}) {
  const actions = useVivaActions(examId)
  const last = index === total - 1
  const [mode, setMode] = useState<'speak' | 'type'>(
    canRecord && !typing && question.answer_mode !== 'typed' ? 'speak' : 'type',
  )
  const [text, setText] = useState(question.answer ?? '')
  const [edited, setEdited] = useState(false)
  const recorder = useRecorder((audio) => actions.record.mutate({ id: question.id, audio }))
  const transcribing = question.transcript === 'pending'

  // A spoken answer comes back written down: show it, so the student can fix any words
  const heard = question.answer_mode === 'voice' && question.transcript === 'done' ? question.answer : null
  const [shown, setShown] = useState(heard)
  if (heard !== shown) {
    setShown(heard)
    if (heard !== null && !edited) setText(heard)
  }

  function startRecording() {
    setEdited(false)
    void recorder.start()
  }

  const error =
    recorder.error ??
    actions.record.error?.message ??
    actions.answer.error?.message ??
    actions.finish.error?.message ??
    null

  async function next() {
    const answer = text.trim()
    // Typed, or a written-down answer the student corrected: save it as typed
    if (answer && answer !== (question.answer ?? '').trim()) {
      await actions.answer.mutateAsync({ id: question.id, answer })
    }
    if (last) await actions.finish.mutateAsync()
    else onNext()
  }

  const busy = actions.answer.isPending || actions.finish.isPending || actions.record.isPending

  // Time is up: what is typed here is saved and the viva ends. The server allows a few
  // seconds for this, and ends the viva itself if this laptop doesn't.
  const closed = useRef(false)
  useEffect(() => {
    if (!over || closed.current) return
    closed.current = true
    recorder.stop()
    const answer = text.trim()
    const save =
      answer && answer !== (question.answer ?? '').trim()
        ? actions.answer.mutateAsync({ id: question.id, answer })
        : Promise.resolve()
    save.then(() => actions.finish.mutateAsync()).catch(() => {})
  })

  return (
    <Panel className="flex min-h-0 flex-col gap-[18px] overflow-y-auto px-6 pt-[26px] pb-[22px] sm:px-[30px]">
      <div className="flex items-center gap-3.5">
        <span className="cap">
          Question {index + 1} of {total} · {VIVA_KINDS[question.kind]}
        </span>
        <div
          className="ml-auto grid w-[150px] gap-1.5"
          style={{ gridTemplateColumns: `repeat(${total}, 1fr)` }}
          aria-hidden="true"
        >
          {Array.from({ length: total }, (_, i) => (
            <i
              key={i}
              className={cn('h-[5px] rounded-[3px] bg-line', i < index && 'bg-ink', i === index && 'bg-tx3')}
            />
          ))}
        </div>
      </div>
      <h1 className="text-2xl leading-[34px] font-semibold tracking-tight">{question.question}</h1>
      {question.input !== null && (
        <div className="flex flex-col gap-1.5">
          <span className="cap">Input</span>
          <pre className="mono overflow-x-auto rounded-lg bg-g1 px-4 py-3 text-13 leading-[18px]">
            {question.input}
          </pre>
        </div>
      )}

      {mode === 'speak' && (
        <div className="flex items-center gap-[18px] rounded-xl bg-g2 px-[18px] py-4 shadow-[inset_0_0_0_1px_#e8e8ed]">
          <button
            type="button"
            onClick={recorder.recording ? recorder.stop : startRecording}
            disabled={transcribing || busy}
            aria-label={recorder.recording ? 'Stop recording' : 'Start recording'}
            className="grid size-16 shrink-0 cursor-pointer place-items-center rounded-full bg-white shadow-[0_0_0_1px_#d2d2d7,0_8px_20px_-8px_rgb(0_0_0/0.25)] disabled:opacity-50"
          >
            {recorder.recording ? (
              <i className="size-[22px] rounded-sm bg-[#dc2626]" />
            ) : (
              <Mic className="size-6 text-[#dc2626]" />
            )}
          </button>
          <div className="flex min-w-0 grow flex-col gap-1.5">
            <div className="flex h-11 items-center gap-[3px]" aria-hidden="true">
              {Array.from({ length: 40 }, (_, i) => {
                const level = recorder.levels[i]
                return (
                  <i
                    key={i}
                    className={cn('flex-1 rounded-[2px]', level === undefined ? 'bg-line' : 'bg-viva')}
                    style={{ height: `${Math.max(8, (level ?? 0.1) * 100)}%` }}
                  />
                )
              })}
            </div>
            <span className="text-13 text-tx3" aria-live="polite">
              {recorder.recording
                ? `Recording · press the button when you’re done · up to ${MAX_SECONDS / 60} minute`
                : transcribing || actions.record.isPending
                  ? 'Writing down what you said…'
                  : question.transcript === 'failed'
                    ? 'We couldn’t make out the recording. Record again, or type your answer.'
                    : heard !== null
                      ? 'Recorded. Record again to replace it.'
                      : 'Press the button and answer out loud.'}
            </span>
          </div>
          <span className="mono text-2xl font-semibold">
            {Math.floor(recorder.seconds / 60)}:{String(recorder.seconds % 60).padStart(2, '0')}
          </span>
        </div>
      )}

      {(mode === 'type' || heard !== null) && (
        <div className="flex flex-col gap-2">
          <label htmlFor={`answer-${question.id}`} className="text-13 font-semibold">
            {mode === 'type' ? (
              'Your answer'
            ) : (
              <>
                What we heard{' '}
                <span className="font-normal text-tx3">· you can fix any words before moving on</span>
              </>
            )}
          </label>
          <textarea
            id={`answer-${question.id}`}
            value={text}
            onChange={(event) => {
              setEdited(true)
              setText(event.target.value)
            }}
            rows={5}
            maxLength={4000}
            onPaste={(event) => onPaste(event.clipboardData.getData('text').length)}
            disabled={over}
            autoFocus={mode === 'type'}
            className="w-full resize-none rounded-lg bg-white px-4 py-3.5 text-sm leading-[23px] text-ink-2 shadow-[inset_0_0_0_1px_#d2d2d7] outline-none focus-visible:shadow-[inset_0_0_0_1.5px_#1d1d1f]"
          />
        </div>
      )}

      {previous && (
        <div className="flex items-center gap-3 rounded-lg bg-g1 px-3.5 py-3">
          <span className="grid size-[22px] shrink-0 place-items-center rounded-full bg-pass-tint text-[#15803d]">
            <Check className="size-3" strokeWidth={3} />
          </span>
          <span className="text-13 text-tx2">
            <b className="font-semibold text-ink">
              Question {index} · {VIVA_KINDS[previous.kind]}
            </b>{' '}
            · {previous.answered_at ? `answered ${previous.answer_mode === 'voice' ? 'out loud' : 'by typing'}` : 'skipped'}
          </span>
          <span className="ml-auto hidden text-xs text-tx3 sm:inline">You can’t go back to it</span>
        </div>
      )}

      {over ? (
        <p role="status" className="text-13 text-tx2">
          Time is up. Your answers are being sent to be scored.
        </p>
      ) : (
        error && (
          <p role="alert" className="text-13 text-fail">
            {error}
          </p>
        )
      )}

      <div className="mt-auto flex flex-wrap items-center gap-2.5">
        {canRecord && mode === 'speak' && heard !== null && (
          <Button variant="light" onClick={startRecording} disabled={recorder.recording || transcribing || busy}>
            <RotateCcw />
            Record again
          </Button>
        )}
        {canRecord && (
          <Button
            variant="light"
            onClick={() => {
              recorder.stop()
              setMode(mode === 'speak' ? 'type' : 'speak')
              onTyping(mode === 'speak')
            }}
            disabled={recorder.recording}
          >
            {mode === 'speak' ? <Keyboard /> : <Mic />}
            {mode === 'speak' ? 'Type instead' : 'Answer out loud'}
          </Button>
        )}
        <span className="ml-auto hidden max-w-[230px] text-right text-xs text-tx3 xl:inline">
          {canRecord
            ? 'The recording is deleted once it is written down.'
            : 'Answers are saved when you move on.'}
        </span>
        <Button
          onClick={next}
          disabled={busy || over || recorder.recording || transcribing}
          className={cn(!canRecord && 'ml-auto xl:ml-0')}
        >
          {last ? 'Finish the viva' : text.trim() || question.answered_at ? 'Next question' : 'Skip this question'}
          {last ? <Send /> : <ArrowRight />}
        </Button>
      </div>
    </Panel>
  )
}
