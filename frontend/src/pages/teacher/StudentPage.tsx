import { ChevronLeft, ChevronRight, Loader2, ShieldCheck, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { ConfirmDialog } from '@/components/ConfirmDialog'
import { PenCircle, Signature } from '@/components/Pen'
import { Pill } from '@/components/Pill'
import { Note, Panel } from '@/components/Surface'
import { PageTitle } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { HOME } from '@/lib/auth'
import { clockTime, initials, marks } from '@/lib/format'
import { LANGUAGE_NAMES, VERDICTS, VIVA_KINDS } from '@/lib/student'
import {
  bySeat,
  COPY_HINT,
  LOOKS,
  needsWhat,
  percent,
  type Review,
  type ReviewQuestion,
  type Seat,
  seatLook,
  type SessionDetail,
  useFollowSeat,
  useReview,
  useReviewActions,
  useSessionDetail,
  useSubmission,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'
import { useExamContext } from '@/lib/examContext'

type Tab = 'code' | 'tests' | 'viva' | 'activity'

export function StudentPage() {
  const { exam } = useExamContext()
  const sessionId = Number(useParams().sessionId)
  const seats = [...exam.sessions].sort(bySeat)
  const index = seats.findIndex((seat) => seat.id === sessionId)
  const seat = seats[index]

  if (!seat) {
    return (
      <TeacherShell>
        <Panel className="flex flex-col items-start gap-3 p-8">
          <h1 className="text-lg font-semibold tracking-tight">That student isn't seated in this exam</h1>
          <Button variant="light" asChild>
            <Link to={`${HOME.teacher}/exams/${exam.id}/results`}>Back to results</Link>
          </Button>
        </Panel>
      </TeacherShell>
    )
  }
  // A fresh page per student, so nothing typed for one carries over to the next
  return <OneStudent key={seat.id} seat={seat} previous={seats[index - 1]} next={seats[index + 1]} />
}

function OneStudent({ seat, previous, next }: { seat: Seat; previous?: Seat; next?: Seat }) {
  const { exam } = useExamContext()
  const detail = useSessionDetail(exam.id, seat.id)
  const following = seat.state === 'viva' || seat.state === 'submitted'
  const review = useReview(exam.id, seat.id, following)
  useFollowSeat(exam.id, seat)
  const hasViva = exam.viva_marks > 0
  const [tab, setTab] = useState<Tab>(hasViva && seat.state !== 'coding' ? 'viva' : 'code')
  const look = seatLook(seat)
  const results = `${HOME.teacher}/exams/${exam.id}/results`
  const answer = seat.answer
  const language = detail.data?.language

  const tabs: { key: Tab; label: string }[] = [
    { key: 'code', label: 'Code' },
    {
      key: 'tests',
      label: answer?.status === 'graded' ? `Hidden tests · ${answer.passed}/${answer.total}` : 'Hidden tests',
    },
    ...(hasViva
      ? [{ key: 'viva' as const, label: `Viva · ${review.data?.questions.length ?? 0} questions` }]
      : []),
    { key: 'activity', label: 'Activity' },
  ]

  return (
    <TeacherShell>
      <PageTitle
        crumbs={[
          { to: `${HOME.teacher}/exams`, label: 'Exams' },
          { to: `${HOME.teacher}/exams/${exam.id}`, label: exam.title },
          { to: results, label: 'Results' },
          { label: seat.name },
        ]}
        title={
          <span className="flex items-center gap-4">
            <span className="grid size-14 shrink-0 place-items-center rounded-full bg-line text-xl font-semibold">
              {initials(seat.name)}
            </span>
            {seat.name}
          </span>
        }
        pill={<Pill tone={LOOKS[look].tone}>{look === 'needs_you' ? needsWhat(seat) : LOOKS[look].name}</Pill>}
        sub={[
          seat.roll_no,
          `Seat ${seat.seat}`,
          `Version ${String(seat.variant_number).padStart(2, '0')}`,
          language && LANGUAGE_NAMES[language],
        ]
          .filter(Boolean)
          .join(' · ')}
        actions={
          <>
            <StepLink to={previous && `${results}/${previous.id}`} label="Previous" back />
            <StepLink to={next && `${results}/${next.id}`} label="Next student" />
          </>
        }
      />

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="flex min-w-0 flex-col gap-3.5">
          <div role="tablist" aria-label="About this student" className="flex gap-1 overflow-x-auto border-b border-line">
            {tabs.map((item) => (
              <button
                key={item.key}
                type="button"
                role="tab"
                aria-selected={tab === item.key}
                onClick={() => setTab(item.key)}
                className={cn(
                  'mr-[18px] -mb-px border-b-2 border-transparent px-1 py-2.5 text-sm font-medium whitespace-nowrap text-tx3 hover:text-ink',
                  tab === item.key && 'border-ink text-ink',
                )}
              >
                {item.label}
              </button>
            ))}
          </div>
          {tab === 'code' && <CodeTab detail={detail.data} loading={detail.isPending} />}
          {tab === 'tests' && <TestsTab submissionId={answer?.submission_id} />}
          {tab === 'viva' &&
            (review.data ? (
              <VivaTab review={review.data} />
            ) : (
              <Panel className="h-48 animate-pulse" />
            ))}
          {tab === 'activity' && <ActivityTab detail={detail.data} review={review.data} />}
        </div>

        <div className="flex flex-col gap-3.5">
          {review.data && <MarksCard seat={seat} review={review.data} />}
          <HintsCard seat={seat} detail={detail.data} />
          <Note icon={<ShieldCheck />}>
            Spoken answers are kept only as text. Hints and copy checks never change a mark; only the hidden
            tests and the viva do, and you have the final say.
          </Note>
        </div>
      </div>
    </TeacherShell>
  )
}

function StepLink({ to, label, back = false }: { to?: string; label: string; back?: boolean }) {
  const content = (
    <>
      {back && <ChevronLeft />}
      {label}
      {!back && <ChevronRight />}
    </>
  )
  return to ? (
    <Button variant="light" asChild>
      <Link to={to}>{content}</Link>
    </Button>
  ) : (
    <Button variant="light" disabled>
      {content}
    </Button>
  )
}

function CodeTab({ detail, loading }: { detail?: SessionDetail; loading: boolean }) {
  if (loading) return <Panel className="h-72 animate-pulse" />
  if (!detail?.code) {
    return <Panel className="p-8 text-sm text-tx3">No code saved yet.</Panel>
  }
  const lines = detail.code.replace(/\n$/, '').split('\n')
  return (
    <Panel className="overflow-hidden">
      <div className="flex items-center gap-3 border-b border-line px-5 py-3 text-13 text-tx2">
        <span className="mono font-medium text-ink">{detail.language && LANGUAGE_NAMES[detail.language]}</span>
        {detail.submitted_at ? (
          <span>
            Handed in {clockTime(detail.submitted_at)}
            {detail.auto_submitted && ' by the server when time ran out'}
          </span>
        ) : (
          detail.saved_at && <span>Last saved {clockTime(detail.saved_at)}</span>
        )}
        <span className="ml-auto text-tx3">{lines.length} lines</span>
      </div>
      <pre className="mono overflow-x-auto py-3 text-13 leading-6 text-[#24292f]">
        {lines.map((line, i) => (
          <span key={i} className="block pr-5">
            <span className="inline-block w-11 pr-5 text-right text-[#a1a1a6] select-none">{i + 1}</span>
            {line || ' '}
          </span>
        ))}
      </pre>
    </Panel>
  )
}

function TestsTab({ submissionId }: { submissionId?: number }) {
  const submission = useSubmission(submissionId)
  if (submissionId === undefined) return <Panel className="p-8 text-sm text-tx3">Not handed in yet.</Panel>
  if (submission.isPending) return <Panel className="h-48 animate-pulse" />
  if (submission.isError) return <Panel className="p-8 text-sm text-fail">{submission.error.message}</Panel>
  const data = submission.data
  if (data.status === 'queued' || data.status === 'grading') {
    return (
      <Panel className="flex items-center gap-3 p-8 text-sm text-tx2">
        <Loader2 className="size-4 animate-spin" />
        The hidden tests are running.
      </Panel>
    )
  }
  if (data.status === 'failed') {
    return (
      <Panel className="flex flex-col gap-2 p-8 text-sm">
        <p className="font-semibold text-fail">Grading failed on our side, not the student's.</p>
        <p className="text-tx2">{data.error}</p>
        <p className="text-tx2">Set the test marks yourself from the marks card, after reading the code.</p>
      </Panel>
    )
  }
  if (data.status === 'compile_error') {
    return (
      <Panel className="flex flex-col gap-3 p-6">
        <p className="text-sm font-semibold">The code didn't compile, so no hidden test passed.</p>
        <pre className="mono overflow-x-auto rounded-lg bg-g1 p-4 text-xs leading-5 whitespace-pre-wrap text-ink-2">
          {data.compile_output}
        </pre>
      </Panel>
    )
  }
  const hidden = data.results.filter((result) => !result.sample)
  return (
    <Panel className="overflow-hidden">
      <div className="flex items-center gap-3 border-b border-line px-5 py-3 text-13 text-tx2">
        <b className="font-semibold text-ink">
          {data.passed} of {data.total}
        </b>{' '}
        hidden tests passed
        {data.graded_at && <span className="ml-auto text-tx3">graded {clockTime(data.graded_at)}</span>}
      </div>
      <ul>
        {hidden.map((result, i) => (
          <li key={result.test_case_id} className="border-b border-line last:border-0">
            <details className="group">
              <summary className="flex cursor-pointer list-none items-center gap-3 px-5 py-3 text-sm hover:bg-g2">
                <span className="mono w-14 text-13 text-tx3">Test {i + 1}</span>
                <Pill tone={result.verdict === 'passed' ? 'green' : 'red'}>{VERDICTS[result.verdict]}</Pill>
                <span className="mono ml-auto text-xs text-tx3">{result.time_ms} ms</span>
                <ChevronRight className="size-4 text-tx3 transition-transform group-open:rotate-90" />
              </summary>
              <div className="grid gap-3 px-5 pb-4 md:grid-cols-3">
                {(
                  [
                    ['Input', result.input],
                    ['Expected', result.expected_output],
                    ['Printed', result.output || result.stderr],
                  ] as const
                ).map(([label, text]) => (
                  <div key={label} className="flex min-w-0 flex-col gap-1">
                    <span className="cap">{label}</span>
                    <pre className="mono max-h-40 overflow-auto rounded-md bg-g1 p-2.5 text-xs leading-5">{text || ' '}</pre>
                  </div>
                ))}
              </div>
            </details>
          </li>
        ))}
      </ul>
    </Panel>
  )
}

const SCORED_BY = {
  sandbox: 'Scored by the sandbox',
  model: 'Scored by the model',
  teacher: 'Scored by you',
  none: 'No answer',
}

function VivaTab({ review }: { review: Review }) {
  if (review.questions.length === 0) {
    return (
      <Panel className="p-8 text-sm text-tx3">
        {review.state === 'coding' || review.state === 'not_started'
          ? 'The viva starts after the student hands in.'
          : 'The questions are being written.'}
      </Panel>
    )
  }
  return (
    <div className="flex flex-col gap-3.5">
      {review.state === 'viva' && (
        <Note>The student is still answering. Scores come once they finish; this page follows along.</Note>
      )}
      {review.questions.map((question) => (
        <QuestionCard key={question.id} question={question} review={review} />
      ))}
    </div>
  )
}

function QuestionCard({ question, review }: { question: ReviewQuestion; review: Review }) {
  const { exam } = useExamContext()
  const actions = useReviewActions(exam.id, review.session_id)
  const [score, setScore] = useState<number | null>(null)
  const [reason, setReason] = useState('')
  const canScore = review.state === 'scored'
  const picked = score ?? question.score
  const changing = score !== null && score !== question.score
  const asking = question.needs_review || changing

  const save = () =>
    actions.score.mutate(
      { id: question.id, score: picked!, reason: reason.trim() },
      {
        onSuccess: () => {
          setScore(null)
          setReason('')
        },
      },
    )

  return (
    <Panel
      aria-label={`Question ${question.position + 1}`}
      className={cn('flex flex-col gap-3 p-[22px]', question.needs_review && 'shadow-[0_0_0_1.5px_#fdba74,0_10px_30px_-18px_rgb(234_88_12/0.5)]')}
    >
      <div className="flex flex-wrap items-center gap-2.5">
        <span className="cap">
          Question {question.position + 1} · {VIVA_KINDS[question.kind]}
        </span>
        {question.needs_review ? (
          <Pill tone="orange">Needs your score</Pill>
        ) : (
          question.scored_by && <Pill tone="grey">{SCORED_BY[question.scored_by]}</Pill>
        )}
        <div
          role="radiogroup"
          aria-label="Score"
          className="ml-auto flex gap-0.5 rounded-full bg-g1 p-[3px]"
          title={canScore ? undefined : review.state === 'finalised' ? 'Reopen the marks to change them' : 'Score once the viva is over'}
        >
          {[0, 1, 2].map((value) => (
            <button
              key={value}
              type="button"
              role="radio"
              aria-checked={picked === value}
              disabled={!canScore}
              onClick={() => setScore(value)}
              className={cn(
                'grid h-[30px] w-9 place-items-center rounded-full text-13 font-medium text-tx2 disabled:cursor-not-allowed',
                picked === value && 'bg-ink text-white',
              )}
            >
              {value}
            </button>
          ))}
        </div>
      </div>
      <h3 className="text-base font-semibold tracking-snug">{question.question}</h3>
      {question.input && (
        <pre className="mono -mt-1 text-13 whitespace-pre-wrap text-ink-2">{question.input}</pre>
      )}
      <div className="flex flex-col gap-1.5">
        <span className="text-xs font-semibold text-tx2">
          {question.answer_mode === 'voice' ? 'Answer, spoken · written down by Whisper' : 'Answer, typed'}
        </span>
        <p className={cn('rounded-lg bg-g1 px-3.5 py-3 text-sm whitespace-pre-wrap', !question.answer && 'text-tx3')}>
          {question.answer ||
            (question.transcript === 'pending' ? 'Being written down…' : 'No answer.')}
        </p>
      </div>
      {question.expected && (
        <p className="flex gap-2 text-13 text-tx2">
          <Sparkles className="mt-0.5 size-3.5 shrink-0 text-tx3" />
          <span>
            <b className="font-semibold text-ink">{question.kind === 'predict' ? 'Expected: ' : 'A good answer covers: '}</b>
            {question.expected}
          </span>
        </p>
      )}
      {question.reason && (
        <p className="flex gap-2 text-13 text-tx2">
          <Sparkles className={cn('mt-0.5 size-3.5 shrink-0', question.needs_review ? 'text-flag' : 'text-tx3')} />
          <span>
            <b className="font-semibold text-ink">
              {question.needs_review
                ? question.reason.startsWith('Not scored: ')
                  ? "The model couldn't score this: "
                  : "Model couldn't decide: "
                : question.scored_by === 'teacher'
                  ? 'Your reason: '
                  : question.scored_by === 'sandbox'
                    ? 'Checked by running the code: '
                    : "Model's reason: "}
            </b>
            {question.reason.replace(/^Not scored: /, '')}
          </span>
        </p>
      )}
      {asking && canScore && (
        <div className="flex flex-col gap-2.5 pt-1">
          <label className="flex flex-col gap-[7px]">
            <span className="text-13 font-semibold">Reason for your score</span>
            <Input value={reason} maxLength={1000} onChange={(event) => setReason(event.target.value)} placeholder="Why this score; it goes in the log" />
          </label>
          {actions.score.isError && <p className="text-13 text-fail">{actions.score.error.message}</p>}
          <div className="flex justify-end gap-2">
            {changing && !question.needs_review && (
              <Button variant="ghost" onClick={() => setScore(null)}>
                Cancel
              </Button>
            )}
            <Button disabled={picked === null || reason.trim().length < 3 || actions.score.isPending} onClick={save}>
              {actions.score.isPending && <Loader2 className="animate-spin" />}
              Save score
            </Button>
          </div>
        </div>
      )}
    </Panel>
  )
}

function MarksCard({ seat, review }: { seat: Seat; review: Review }) {
  const { exam } = useExamContext()
  const actions = useReviewActions(exam.id, seat.id)
  const [dialog, setDialog] = useState<'sign' | 'reopen' | 'end' | 'tests' | null>(null)
  const [testMarks, setTestMarks] = useState('')
  const m = review.marks
  const points = review.questions.reduce((sum, q) => sum + (q.score ?? 0), 0)
  const unscored = review.questions.filter((q) => q.needs_review || q.score === null)
  const num = (value: number | null) => (value === null ? '–' : marks(value))
  const signedOff = review.state === 'finalised'
  const canSign = review.state === 'scored' && m.total !== null
  const close = () => setDialog(null)

  return (
    <Panel aria-label="Marks" className="flex flex-col p-[22px]">
      <h2 className="pb-3 text-lg font-semibold tracking-tight">Marks</h2>
      <div className="flex items-baseline justify-between border-t border-line py-3 text-sm">
        <span className="text-tx2">
          Hidden tests
          {review.test_override !== null && <span className="text-xs text-tx3"> · set by you</span>}
        </span>
        <span className="flex items-baseline gap-2">
          {!signedOff && review.state !== 'coding' && review.state !== 'not_started' && (
            <button type="button" className="text-xs text-link hover:underline" onClick={() => setDialog('tests')}>
              Change
            </button>
          )}
          <b className="mono font-medium">
            {num(m.tests)} / {exam.test_marks}
          </b>
        </span>
      </div>
      {exam.viva_marks > 0 && (
        <div className="flex items-baseline justify-between border-t border-line py-3 text-sm">
          <span className="text-tx2">
            Viva · {points} of {review.questions.length * 2} points{unscored.length ? ' so far' : ''}
          </span>
          <b className="mono font-medium">
            {num(m.viva)} / {exam.viva_marks}
          </b>
        </div>
      )}
      <div className="flex items-center justify-between border-t border-ink pt-3 pb-4">
        <span className="text-lg font-semibold">Total</span>
        {signedOff ? (
          <PenCircle className="text-[30px]">
            {num(m.final ?? m.total)} / {m.out_of}
          </PenCircle>
        ) : (
          <span className="mono text-lg font-semibold">
            {num(m.final ?? m.total)} <span className="text-tx3">/ {m.out_of}</span>
          </span>
        )}
      </div>
      {signedOff ? (
        <div className="flex flex-col gap-2">
          <Signature label="Marks are final" name="Signed off" />
          <Button variant="ghost" size="sm" className="mt-1" onClick={() => setDialog('reopen')}>
            Reopen to change marks
          </Button>
        </div>
      ) : review.state === 'viva' && review.finished_at === null ? (
        <Button size="lg" variant="light" onClick={() => setDialog('end')}>
          End viva now
        </Button>
      ) : (
        <Button size="lg" disabled={!canSign} onClick={() => setDialog('sign')}>
          Sign off marks
        </Button>
      )}
      <p className="pt-2.5 text-center text-xs text-tx3">
        {signedOff
          ? 'The student can see these marks and the feedback.'
          : unscored.length && review.state === 'scored'
            ? `Score question ${unscored.map((q) => q.position + 1).join(' and ')} first. Every change needs a reason.`
            : review.state === 'scored' && m.tests === null
              ? 'Waiting for the hidden tests, or set the test marks yourself.'
              : canSign
                ? 'You can change any mark first; each change needs a reason.'
                : 'Sign-off opens once the student finishes the viva.'}
      </p>

      <ConfirmDialog
        open={dialog === 'sign'}
        onOpenChange={(open) => !open && close()}
        title={`Sign off ${seat.name}'s marks?`}
        confirm={`Sign off ${num(m.total)} / ${m.out_of}`}
        pending={actions.signOff.isPending}
        error={actions.signOff.error?.message}
        onConfirm={() => actions.signOff.mutate(undefined, { onSuccess: close })}
      >
        <p>The marks become final, and the student sees them with the viva feedback.</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={dialog === 'reopen'}
        onOpenChange={(open) => !open && close()}
        title="Reopen these marks?"
        confirm="Reopen"
        reasonLabel="Why"
        reasonPlaceholder="Rechecked the viva after the student asked"
        pending={actions.reopen.isPending}
        error={actions.reopen.error?.message}
        onConfirm={(reason) => actions.reopen.mutate(reason, { onSuccess: close })}
      >
        <p>The student stops seeing marks until you sign off again. The reason is logged.</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={dialog === 'end'}
        onOpenChange={(open) => !open && close()}
        title="End this viva now?"
        confirm="End viva"
        pending={actions.endViva.isPending}
        error={actions.endViva.error?.message}
        onConfirm={() => actions.endViva.mutate(undefined, { onSuccess: close })}
      >
        <p>What the student has answered so far is scored; unanswered questions get 0.</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={dialog === 'tests'}
        onOpenChange={(open) => {
          if (!open) close()
          setTestMarks('')
        }}
        title="Set the hidden-test marks"
        confirm={testMarks === '' ? "Use the sandbox's marks" : `Set ${testMarks} / ${exam.test_marks}`}
        reasonLabel="Why"
        reasonPlaceholder="Read the code: the logic is right, one edge case is off"
        pending={actions.tests.isPending}
        error={actions.tests.error?.message}
        onConfirm={(reason) =>
          actions.tests.mutate(
            { marks: testMarks === '' ? null : Number(testMarks), reason },
            { onSuccess: close },
          )
        }
      >
        <p>
          Replaces what the sandbox gave{seat.answer?.passed != null ? ` (${num(seat.answer.passed)} of ${num(seat.answer.total)} tests)` : ''}.
          Leave it empty to go back to the sandbox's marks.
        </p>
        <Input
          type="number"
          min={0}
          max={exam.test_marks}
          step={0.5}
          value={testMarks}
          aria-label={`Marks out of ${exam.test_marks}`}
          placeholder={`0 to ${exam.test_marks}`}
          onChange={(event) => setTestMarks(event.target.value)}
        />
      </ConfirmDialog>
    </Panel>
  )
}

function HintsCard({ seat, detail }: { seat: Seat; detail?: SessionDetail }) {
  const { exam } = useExamContext()
  const pastes = detail?.events.filter((event) => event.kind === 'paste') ?? []
  const chars = pastes.reduce((sum, event) => sum + (event.chars ?? 0), 0)
  const rows: [string, string][] = [
    [
      'Pasted text',
      seat.pastes
        ? `${seat.pastes} ${seat.pastes === 1 ? 'time' : 'times'}${chars ? ` · ${chars} characters` : ''}`
        : 'never',
    ],
    ['Left the window', seat.focus_lost ? `${seat.focus_lost} ${seat.focus_lost === 1 ? 'time' : 'times'}` : 'never'],
    [
      'AI-code detector',
      seat.ai_score === null
        ? seat.answer
          ? 'no score'
          : 'no answer'
        : `${percent(seat.ai_score)}${seat.ai_flagged ? ' · above its line' : ''}`,
    ],
    [
      'Copy check',
      seat.copy_match === null
        ? exam.status === 'ended' && seat.answer
          ? 'not compared'
          : 'after the exam'
        : seat.copy_match >= COPY_HINT
          ? `closest match ${percent(seat.copy_match)}`
          : 'no close match',
    ],
  ]
  return (
    <Panel aria-label="Hints" className="flex flex-col gap-2.5 p-[22px]">
      <h2 className="flex items-baseline gap-2.5 text-lg font-semibold tracking-tight">
        Hints <span className="text-xs font-normal tracking-normal text-tx3">never change marks</span>
      </h2>
      {rows.map(([label, value]) => (
        <div key={label} className="flex items-center justify-between text-13 text-tx2">
          {label}
          <span className="rounded-full bg-g1 px-2 py-0.5 text-xs">{value}</span>
        </div>
      ))}
      {seat.copy_match !== null && seat.copy_match >= COPY_HINT && (
        <Link to={`${HOME.teacher}/exams/${exam.id}/copy`} className="text-13 font-medium text-link hover:underline">
          Read the close pair side by side
        </Link>
      )}
    </Panel>
  )
}

const EVENTS: Record<string, string> = {
  focus_lost: 'Left the exam window',
  focus_back: 'Came back to the exam',
  paste: 'Pasted text',
  fullscreen_exit: 'Left full screen',
  fullscreen_enter: 'Went full screen',
  offline: 'Lost the connection',
  online: 'Back online',
}

function ActivityTab({ detail, review }: { detail?: SessionDetail; review?: Review }) {
  if (!detail) return <Panel className="h-48 animate-pulse" />
  type Item = { at: string; text: string; strong?: boolean }
  const questionNumber = (id: number | null) =>
    (review?.questions.findIndex((question) => question.id === id) ?? -1) + 1 || '?'
  const items: Item[] = [
    ...(detail.started_at ? [{ at: detail.started_at, text: 'Started the exam', strong: true }] : []),
    ...detail.events.map((event) => ({
      at: event.happened_at,
      text: `${EVENTS[event.kind] ?? event.kind}${event.chars ? ` (${event.chars} characters)` : ''}`,
    })),
    ...(detail.submitted_at
      ? [
          {
            at: detail.submitted_at,
            text: detail.auto_submitted ? 'Time ran out; the last save was handed in' : 'Handed in',
            strong: true,
          },
        ]
      : []),
    ...(review?.finished_at ? [{ at: review.finished_at, text: 'Finished the viva', strong: true }] : []),
    ...(review?.changes ?? []).map((change) => ({
      at: change.changed_at,
      text: `${change.changed_by ?? 'A teacher'}: ${
        change.what === 'final'
          ? `signed off ${marks(change.new ?? 0)}`
          : change.what === 'reopened'
            ? 'reopened the marks'
            : `${change.what === 'tests' ? 'test marks' : `viva question ${questionNumber(change.question_id)}`} ${change.old === null ? '–' : marks(change.old)} → ${change.new === null ? "the sandbox's" : marks(change.new)}`
      } (“${change.reason}”)`,
      strong: true,
    })),
  ].sort((a, b) => a.at.localeCompare(b.at))

  return (
    <Panel className="flex flex-col gap-3 p-[22px]">
      <p className="text-13 text-tx3">
        {detail.snapshots.length} {detail.snapshots.length === 1 ? 'autosave' : 'autosaves'}
        {detail.snapshots.length > 0 &&
          `, from ${clockTime(detail.snapshots[0].saved_at)} to ${clockTime(detail.snapshots[detail.snapshots.length - 1].saved_at)}`}
        . Leaving the window and pasting are hints, never marks.
      </p>
      {items.length === 0 ? (
        <p className="text-sm text-tx3">Nothing yet.</p>
      ) : (
        <ol className="flex flex-col gap-2.5">
          {items.map((item, i) => (
            <li key={i} className="grid grid-cols-[48px_minmax(0,1fr)] gap-3 text-13">
              <span className="mono text-xs text-tx3">{clockTime(item.at)}</span>
              <span className={item.strong ? 'font-medium text-ink' : 'text-tx2'}>{item.text}</span>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  )
}
