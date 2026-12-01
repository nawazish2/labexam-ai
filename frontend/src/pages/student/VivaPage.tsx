// After hand-in: "Handed in" (docs/design/screens/HandedIn.dc.html) while the hidden tests run
// and the questions are written, then the spoken viva (Viva.dc.html) on the student's own code.
// Hidden tests show as a count only: their inputs stay hidden, so the next exam stays fair.

import { useEffect, useRef, useState } from 'react'

import { AnswerSheet, Button, Card, CardHeader, ErrorBanner, HighlightedCode, Spinner, Tick } from '@/components/paper'
import { ExamFrame, StudentPage } from '@/components/student/Paper'
import { useHints } from '@/lib/examSession'
import { clockTime, countdown } from '@/lib/format'
import { canRecord, MAX_SECONDS, useRecorder } from '@/lib/recorder'
import {
  FILE_NAMES,
  LANGUAGE_NAMES,
  type MyAnswer,
  questionLabel,
  type StudentExam,
  testsRunning as anyTestsRunning,
  testsText,
  useViva,
  useVivaActions,
  type Viva,
  VIVA_KINDS,
  type VivaQuestion,
} from '@/lib/student'
import { cn } from '@/lib/utils'
import { DonePage } from '@/pages/student/DonePage'

export function VivaPage({ exam }: { exam: StudentExam }) {
  const viva = useViva(exam.exam_id, true, false)
  const answeredAny = viva.data?.questions.some((q) => q.answered_at) ?? false
  const [started, setStarted] = useState(false)
  const left = useVivaSecondsLeft(viva.data, viva.refetch)

  if (viva.data?.state === 'done' || (viva.data?.state === 'none' && exam.state !== 'submitted')) {
    return <DonePage exam={exam} />
  }
  if (viva.data?.state === 'answering' && (started || answeredAny)) {
    return (
      <ExamFrame exam={exam} kind="Spoken viva" timeLeft={left === null ? undefined : countdown(left)}>
        <Questions exam={exam} viva={viva.data} over={left === 0} />
      </ExamFrame>
    )
  }
  return <HandedIn exam={exam} viva={viva.data} error={viva.isError} left={left} onStart={() => setStarted(true)} />
}

/**
 * Seconds left in the viva, by the server's clock: the gap between its `deadline` and its `now`
 * is counted down here, so a wrong laptop clock doesn't matter. At zero it asks the server
 * again every few seconds until the server has closed the viva.
 */
function useVivaSecondsLeft(viva: Viva | undefined, refetch: () => unknown): number | null {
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

function HandedIn({
  exam,
  viva,
  error,
  left,
  onStart,
}: {
  exam: StudentExam
  viva: Viva | undefined
  error: boolean
  left: number | null
  onStart: () => void
}) {
  const several = exam.answers.length > 1
  const handedCode = exam.answers.some((a) => a.result !== null)
  const testsRunning = anyTestsRunning(exam)
  const ready = viva?.state === 'answering'
  const count = viva?.questions.length || 3

  let waiting: string
  if (ready) waiting = left === null ? 'Your questions are ready.' : `Your questions are ready. The viva clock is running: ${countdown(left)} left.`
  else if (viva?.ahead) waiting = `Your questions are being written. ${viva.ahead} ${viva.ahead === 1 ? 'student is' : 'students are'} ahead of you, each takes under a minute.`
  else waiting = 'Your questions are being written from your code now.'

  return (
    <StudentPage>
      <main className="flex flex-wrap items-start gap-12 pt-10 pb-14">
        <section aria-labelledby="handed-h" className="flex min-w-0 flex-[1_1_480px] flex-col gap-6">
          <span className="paper-cap">
            {exam.title} · Seat {exam.seat}
          </span>
          <h1 id="handed-h" className="m-0 text-[40px] leading-[1.1] font-medium tracking-[-0.025em] text-balance sm:text-[46px]">
            {exam.auto_submitted
              ? `Time ran out, so your ${several ? 'answers were' : 'answer was'} handed in for you`
              : 'Handed in'}
            {exam.submitted_at ? ` at ${clockTime(exam.submitted_at)}.` : '.'}
          </h1>
          <p className="m-0 text-xl leading-normal text-ink-2">
            {several ? 'Your answers are locked and can’t be changed.' : 'Your answer is locked and can’t be changed.'}{' '}
            {testsRunning
              ? `The hidden tests are running on ${several ? 'them' : 'it'} now.`
              : handedCode
                ? `The hidden tests have run on ${several ? 'them' : 'it'}.`
                : ''}
          </p>

          {error && (
            <ErrorBanner title="Can’t reach the exam server.">
              Your answer is handed in and safe. This page tries again by itself.
            </ErrorBanner>
          )}

          <Card>
            <CardHeader title="Next: your spoken viva" />
            <div className="flex flex-col gap-4 px-5 py-5">
              <p className="m-0 text-lg leading-normal">
                {count} short questions about the code you wrote{several ? ', spread over your answers' : ''}. {canRecord ? 'Answer out loud, or type.' : 'Type your answers.'}{' '}
                You can’t go back to a question once you move on.
              </p>
              <p className="m-0 flex items-center gap-3 text-[17px] text-ink-2" aria-live="polite">
                {ready ? <Tick label={null} /> : <Spinner />}
                {waiting}
              </p>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                <Button size="lg" disabled={!ready} onClick={onStart}>
                  Start my viva
                </Button>
                {!ready && <span className="text-base text-muted">Ready once your questions are written.</span>}
              </div>
            </div>
          </Card>
        </section>

        <aside aria-label="Hidden tests" className="flex max-w-[480px] min-w-0 flex-[1_1_360px] flex-col gap-6">
          {several ? (
            <HiddenTestsByQuestion answers={exam.answers} />
          ) : (
            <HiddenTests answer={exam.answers[0]} />
          )}
          {exam.answers.some((answer) => answer.code && answer.language) && (
            <div className="flex flex-col gap-2">
              <span className="paper-cap text-ink">What you handed in</span>
              <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
                {exam.answers.map(
                  (answer) =>
                    answer.code &&
                    answer.language && (
                      <li key={answer.position} className="font-mono text-13 text-muted">
                        {several ? `${questionLabel(answer.position)} · ` : ''}
                        {FILE_NAMES[answer.language]} · {LANGUAGE_NAMES[answer.language]} · {lineCount(answer.code)} lines
                      </li>
                    ),
                )}
              </ul>
            </div>
          )}
        </aside>
      </main>
    </StudentPage>
  )
}

function lineCount(code: string): number {
  return code.trimEnd().split('\n').length
}

/** Each question's hidden tests as a count, never the inputs. */
function HiddenTestsByQuestion({ answers }: { answers: MyAnswer[] }) {
  const running = answers.some((a) => a.result !== null && (a.result.status === 'queued' || a.result.status === 'grading'))
  return (
    <Card>
      <CardHeader title="Hidden tests" />
      <div className="flex flex-col gap-3 px-5 py-5" aria-live="polite">
        <dl className="m-0 flex flex-col">
          {answers.map((answer) => (
            <div
              key={answer.position}
              className="flex items-baseline gap-3 border-b border-rule-soft py-2.5 first:pt-0 last:border-b-0"
            >
              <dt className="font-mono text-[15px] font-semibold">{questionLabel(answer.position)}</dt>
              <dd className="m-0 min-w-0 flex-1 truncate text-[17px] text-ink-2" title={answer.question?.title}>
                {answer.question?.title}
              </dd>
              <dd className="m-0 text-[17px] font-medium tabular-nums">{testsText(answer.result)}</dd>
            </div>
          ))}
        </dl>
        {running && (
          <p className="m-0 flex items-center gap-3 text-base">
            <Spinner />
            Running in the sandbox…
          </p>
        )}
        <p className="m-0 text-base text-muted">Inputs stay hidden. Your teacher sees the full results when marking.</p>
      </div>
    </Card>
  )
}

/** Hidden tests as a count: passed of total, never the inputs. */
function HiddenTests({ answer }: { answer: MyAnswer }) {
  const result = answer.result
  let body: React.ReactNode
  if (!result) {
    body = <p className="m-0 text-lg">No code was handed in, so there was nothing to run.</p>
  } else if (result.status === 'queued' || result.status === 'grading') {
    body = (
      <p className="m-0 flex items-center gap-3 text-lg">
        <Spinner />
        Running in the sandbox…
      </p>
    )
  } else if (result.status === 'failed') {
    body = (
      <p className="m-0 text-lg leading-normal">
        The hidden tests couldn’t run. Your answer is handed in and safe, and your teacher will run the tests again. You
        won’t lose marks for this, and you can still do your viva.
      </p>
    )
  } else if (result.status === 'compile_error') {
    body = (
      <p className="m-0 text-lg leading-normal">
        Your code didn’t compile, so no hidden test passed. Your viva still counts.
      </p>
    )
  } else {
    body = (
      <p className="m-0 flex items-baseline gap-3">
        <span className="text-[54px] leading-none font-medium tabular-nums">{result.passed ?? 0}</span>
        <span className="text-xl text-ink-2">of {result.total ?? 0} passed</span>
      </p>
    )
  }
  return (
    <Card>
      <CardHeader title="Hidden tests" />
      <div className="flex flex-col gap-3 px-5 py-5" aria-live="polite">
        {body}
        <p className="m-0 text-base text-muted">Inputs stay hidden. Your teacher sees the full results when marking.</p>
      </div>
    </Card>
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
  // The answer this question is about; with one question, the only one
  const about = exam.answers.find((a) => a.position === question?.about) ?? exam.answers[0]
  const language = about.language ?? 'python'
  const several = exam.answers.length > 1
  // A student who chose to type stays on typing for the next question
  const [typing, setTyping] = useState(false)

  return (
    <main className="flex flex-1 flex-wrap items-start gap-x-12 gap-y-10 pt-9 pb-14">
      <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-3">
        {several && (
          <p className="m-0 paper-cap text-ink">
            This question is about your answer to {questionLabel(about.position)}
            {about.question ? ` · ${about.question.title}` : ''}
          </p>
        )}
        <AnswerSheet
          fileName={FILE_NAMES[language]}
          meta="as handed in · read-only"
          status={exam.submitted_at ? `handed in ${clockTime(exam.submitted_at)}` : undefined}
        >
          <HighlightedCode
            key={about.position}
            wrap
            code={about.code ?? ''}
            label={`Your code as handed in${several ? ` for ${questionLabel(about.position)}` : ''}`}
          />
        </AnswerSheet>
      </div>
      {question && (
        <QuestionCard
          key={question.id}
          examId={exam.exam_id}
          questions={viva.questions}
          index={index}
          over={over}
          typing={typing}
          onTyping={setTyping}
          onPaste={hints.notePaste}
          onNext={() => setIndex((i) => Math.min(i + 1, total - 1))}
        />
      )}
    </main>
  )
}

const canSpeak = typeof window !== 'undefined' && 'speechSynthesis' in window

function QuestionCard({
  examId,
  questions,
  index,
  over,
  typing,
  onTyping,
  onPaste,
  onNext,
}: {
  examId: number
  questions: VivaQuestion[]
  index: number
  /** The viva's time has run out */
  over: boolean
  /** The student chose to type on an earlier question */
  typing: boolean
  onTyping: (typing: boolean) => void
  onPaste: (chars: number) => void
  onNext: () => void
}) {
  const question = questions[index]
  const total = questions.length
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
    recorder.error ?? actions.record.error?.message ?? actions.answer.error?.message ?? actions.finish.error?.message ?? null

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

  function hear() {
    window.speechSynthesis.cancel()
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(question.question))
  }

  const status = recorder.recording
    ? 'Recording. Press the button again when you’re done.'
    : transcribing || actions.record.isPending
      ? 'Writing down what you said…'
      : question.transcript === 'failed'
        ? 'We couldn’t make out the recording. Record again, or type your answer.'
        : heard !== null
          ? 'Recorded. Check the words below, or record again.'
          : 'Press the microphone and explain in your own words.'

  return (
    <section aria-labelledby="question-h" className="flex min-w-0 flex-[1_1_440px] flex-col gap-6">
      <ol className="m-0 flex list-none gap-2 p-0" aria-label="Questions">
        {questions.map((q, i) => (
          <li
            key={q.id}
            aria-current={i === index ? 'step' : undefined}
            className={cn(
              'flex size-11 items-center justify-center border-[1.5px] border-ink font-mono text-base font-semibold',
              // A progress row, not buttons: questions can't be reopened, so later ones look faint
              i === index ? 'bg-ink text-sheet' : i < index ? 'bg-sheet' : 'border-dashed border-faint text-muted',
            )}
          >
            {i < index ? <Tick label={`Question ${i + 1} done`} /> : i + 1}
          </li>
        ))}
      </ol>

      <div className="flex flex-col gap-3">
        <span className="paper-cap">
          Question {index + 1} of {total} · {VIVA_KINDS[question.kind]}
        </span>
        <h1 id="question-h" className="m-0 text-[30px] leading-[1.25] font-medium tracking-[-0.01em] text-pretty italic">
          “{question.question}”
        </h1>
        {canSpeak && (
          <Button variant="text" size="sm" className="self-start" onClick={hear}>
            Hear the question
          </Button>
        )}
      </div>

      {question.input !== null && (
        <div className="flex flex-col gap-1.5 border border-rule bg-sheet px-4 py-3">
          <span className="paper-cap">Input</span>
          <pre className="m-0 overflow-x-auto font-mono text-[15px] leading-[1.7]">{question.input}</pre>
        </div>
      )}

      {mode === 'speak' && (
        <Card lift="none" className="flex items-center gap-5 px-5 py-4">
          <button
            type="button"
            onClick={recorder.recording ? recorder.stop : startRecording}
            disabled={transcribing || busy || over}
            aria-label={recorder.recording ? 'Stop recording' : 'Start recording'}
            // The main action on this screen: solid ink, like every other primary button
            className="paper-focus grid size-16 flex-none cursor-pointer place-items-center rounded-full border-[1.5px] border-ink bg-ink text-sheet hover:bg-ink-2 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {recorder.recording ? <span className="size-5 bg-sheet" /> : <MicIcon />}
          </button>
          <div className="flex min-w-0 flex-1 flex-col gap-2">
            <Wave levels={recorder.levels} />
            <span className="text-base text-ink-2" aria-live="polite">
              {status}
            </span>
          </div>
          <span className="paper-num flex-none text-xl">
            {clock(recorder.seconds)} <span className="text-muted">/ {clock(MAX_SECONDS)}</span>
          </span>
        </Card>
      )}

      {(mode === 'type' || heard !== null) && (
        <div className="flex flex-col gap-1.5">
          <label htmlFor={`answer-${question.id}`} className="font-mono text-13 font-semibold tracking-[0.04em]">
            {mode === 'type' ? 'Your answer' : 'Transcript · you can fix any words before moving on'}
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
            className="paper-focus w-full resize-y rounded-xs border-[1.5px] border-ink bg-sheet-input px-3.5 py-3 font-serif text-lg leading-normal"
          />
        </div>
      )}

      {over ? (
        <p role="status" className="m-0 text-lg">
          Time is up. Your answers are being sent to your teacher.
        </p>
      ) : (
        error && (
          <p role="alert" className="m-0 text-lg font-semibold">
            {error}
          </p>
        )
      )}

      <div className="flex flex-wrap items-center gap-3 border-t-[1.5px] border-ink pt-4">
        {/* With nothing answered yet, moving on is a plain link: the microphone is the main action */}
        <Button
          onClick={next}
          variant={text.trim() || question.answered_at || mode === 'type' ? 'primary' : 'secondary'}
          disabled={busy || over || recorder.recording || transcribing}
        >
          {text.trim() || question.answered_at ? (last ? 'Finish my viva' : 'Next question') : last ? 'Finish without answering' : 'Skip this question'}
        </Button>
        {canRecord && mode === 'speak' && heard !== null && (
          <Button variant="secondary" onClick={startRecording} disabled={recorder.recording || transcribing || busy}>
            Record again
          </Button>
        )}
        {canRecord && (
          <Button
            variant="text"
            onClick={() => {
              recorder.stop()
              setMode(mode === 'speak' ? 'type' : 'speak')
              onTyping(mode === 'speak')
            }}
            disabled={recorder.recording}
          >
            {mode === 'speak' ? 'Type instead' : 'Answer out loud'}
          </Button>
        )}
      </div>
      <p className="m-0 text-base text-muted">
        Marked on whether you understand the logic and can explain your own code.
        {canRecord && ' The recording is deleted once it is written down.'}
      </p>
    </section>
  )
}

function clock(seconds: number): string {
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}

function Wave({ levels }: { levels: number[] }) {
  return (
    <div className="flex h-11 items-center gap-[3px]" aria-hidden="true">
      {Array.from({ length: 40 }, (_, i) => {
        const level = levels[i]
        return (
          <i
            key={i}
            className={cn('flex-1 rounded-[1px]', level === undefined ? 'bg-rule' : 'bg-ink')}
            style={{ height: `${Math.max(10, (level ?? 0.1) * 100)}%` }}
          />
        )
      })}
    </div>
  )
}

function MicIcon() {
  return (
    <svg viewBox="0 0 24 24" className="size-7" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8">
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8" strokeLinecap="square" />
    </svg>
  )
}
