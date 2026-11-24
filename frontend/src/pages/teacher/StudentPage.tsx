// One student (docs/design/screens/StudentDetail.dc.html): their code and every hidden test,
// the viva transcript with a score per answer, and the hints, beside the marks card where the
// teacher confirms the final mark. Every changed mark needs a reason, and it goes in the log.

import { useState } from 'react'
import { Link, useParams } from 'react-router'

import {
  AnswerSheet,
  Button,
  Card,
  CardHeader,
  DefinitionRows,
  Dialog,
  DialogClose,
  HighlightedCode,
  StatePanel,
  TestRow,
  TextField,
} from '@/components/paper'
import { RedPen } from '@/components/paper/Marks'
import { ExamHeading, TeacherPage } from '@/components/teacher/Paper'
import { HOME } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { clockTime, marks } from '@/lib/format'
import { FILE_NAMES, LANGUAGE_NAMES, VERDICTS, VIVA_KINDS } from '@/lib/student'
import {
  type Answer,
  type AnswerDetail,
  bySeat,
  COPY_HINT,
  needsWhat,
  percent,
  type Review,
  questionLabel,
  type ReviewQuestion,
  type Seat,
  seatLook,
  type SessionDetail,
  useFollowSeat,
  useReview,
  useReviewActions,
  useSessionDetail,
  useSubmission,
  versions,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'

type Tab = 'work' | 'viva' | 'hints'

export function StudentPage() {
  const { exam } = useExamContext()
  const sessionId = Number(useParams().sessionId)
  const seats = [...exam.sessions].sort(bySeat)
  const index = seats.findIndex((seat) => seat.id === sessionId)
  const seat = seats[index]

  if (!seat) {
    return (
      <TeacherPage>
        <StatePanel
          kind="empty"
          title="That student isn’t seated in this exam."
          action={
            <Button asChild variant="secondary">
              <Link to={`${HOME.teacher}/exams/${exam.id}/results`}>Back to results</Link>
            </Button>
          }
        />
      </TeacherPage>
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
  const [tab, setTab] = useState<Tab>('work')
  // Which question's code and tests the Work tab shows: 0 for Q1
  const [shown, setShown] = useState(0)
  const results = `${HOME.teacher}/exams/${exam.id}/results`
  const look = seatLook(seat)
  const several = seat.answers.length > 1
  const languages = [...new Set(seat.answers.flatMap((a) => (a.language ? [LANGUAGE_NAMES[a.language]] : [])))]
  const answer = seat.answers[shown]

  const tabs: { key: Tab; label: string }[] = [
    { key: 'work', label: 'Work and tests' },
    ...(hasViva ? [{ key: 'viva' as const, label: 'Viva transcript' }] : []),
    { key: 'hints', label: 'Hints' },
  ]

  return (
    <TeacherPage>
      <ExamHeading
        label="One student"
        facts={`${seat.name} · ${seat.roll_no ?? 'no roll no.'} · Seat ${seat.seat} · ${versions(seat)}${languages.length ? ` · ${languages.join(', ')}` : ''}`}
        actions={
          <>
            <StepLink to={previous && `${results}/${previous.id}`} label="Previous" />
            <StepLink to={next && `${results}/${next.id}`} label="Next student" />
          </>
        }
      />

      <div className="flex flex-wrap items-start gap-10 pb-14">
        <div className="flex min-w-0 flex-[1_1_640px] flex-col gap-6">
          <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <h2 className="m-0 text-[30px] leading-tight font-semibold break-words">{seat.name}</h2>
            <span className={cn('text-lg', look === 'needs_you' ? 'font-semibold' : 'text-muted')}>
              {look === 'needs_you' ? needsWhat(seat) : STATE_NAMES[seat.state]}
            </span>
          </div>
          <div role="tablist" aria-label="About this student" className="flex flex-wrap gap-x-6 border-b border-rule">
            {tabs.map((item) => (
              <button
                key={item.key}
                type="button"
                role="tab"
                aria-selected={tab === item.key}
                onClick={() => setTab(item.key)}
                className={cn(
                  'paper-focus -mb-px min-h-11 cursor-pointer border-b-[3px] bg-transparent py-2 font-mono text-sm font-semibold',
                  tab === item.key ? 'border-ink text-ink' : 'border-transparent text-muted hover:text-ink',
                )}
              >
                {item.label}
              </button>
            ))}
          </div>
          {tab === 'work' && (
            <>
              {several && <QuestionPicker answers={seat.answers} shown={shown} onShow={setShown} />}
              <CodeSheet
                detail={detail.data}
                answer={detail.data?.answers.find((a) => a.id === answer?.id)}
                loading={detail.isPending}
              />
              <HiddenTests
                key={answer?.id}
                submissionId={answer?.submission_id ?? undefined}
                title={several ? `Hidden tests · ${questionLabel(shown)}` : 'Hidden tests'}
              />
            </>
          )}
          {tab === 'viva' &&
            (review.data ? <VivaTab review={review.data} /> : <StatePanel kind="loading" title="Loading the viva…" className="py-16" />)}
          {tab === 'hints' && <HintsTab seat={seat} detail={detail.data} review={review.data} />}
        </div>

        <aside aria-label="Marks" className="flex w-full max-w-[400px] min-w-0 flex-[1_1_340px] flex-col gap-4">
          {review.data ? (
            <MarksCard seat={seat} review={review.data} />
          ) : review.isError ? (
            <StatePanel kind="error" title="Couldn’t load the marks." className="py-10" />
          ) : (
            <StatePanel kind="loading" title="Loading the marks…" className="py-10" />
          )}
          <p className="m-0 text-base text-muted">
            Only the hidden tests and the viva make the mark, and you have the final say. Hints and copy checks never change a
            mark. Spoken answers are kept only as text.
          </p>
        </aside>
      </div>
    </TeacherPage>
  )
}

const STATE_NAMES: Record<Seat['state'], string> = {
  not_started: 'Hasn’t started',
  coding: 'Writing',
  submitted: 'Handed in',
  viva: 'In viva',
  scored: 'Ready to confirm',
  finalised: 'Mark confirmed',
}

function StepLink({ to, label }: { to?: string; label: string }) {
  return to ? (
    <Button asChild variant="secondary">
      <Link to={to}>{label}</Link>
    </Button>
  ) : (
    <Button variant="secondary" disabled>
      {label}
    </Button>
  )
}

/** Q1, Q2, ... above the code, with what each question's hidden tests gave */
function QuestionPicker({ answers, shown, onShow }: { answers: Answer[]; shown: number; onShow: (index: number) => void }) {
  const { exam } = useExamContext()
  return (
    <div role="tablist" aria-label="Question" className="flex flex-wrap">
      {answers.map((answer, index) => {
        const title = exam.questions[answer.position]?.problem_title
        return (
          <button
            key={answer.id}
            type="button"
            role="tab"
            aria-selected={shown === index}
            onClick={() => onShow(index)}
            title={title}
            className={cn(
              'paper-focus -ml-[1.5px] flex min-h-11 cursor-pointer flex-col items-start border-[1.5px] border-ink px-4 py-1.5 text-left first:ml-0',
              shown === index ? 'bg-ink text-sheet' : 'bg-sheet text-ink hover:bg-paper',
            )}
          >
            <span className="font-mono text-sm font-semibold">{questionLabel(answer.position)}</span>
            <span className={cn('paper-num text-13', shown === index ? 'text-sheet' : 'text-muted')}>
              {answer.marks === null ? (answer.status ? 'tests running' : 'not handed in') : `${marks(answer.marks)} / ${answer.out_of}`}
            </span>
          </button>
        )
      })}
    </div>
  )
}

function CodeSheet({ detail, answer, loading }: { detail?: SessionDetail; answer?: AnswerDetail; loading: boolean }) {
  const { exam } = useExamContext()
  if (loading) return <StatePanel kind="loading" title="Loading the code…" className="py-16" />
  if (!detail || !answer?.code || !answer.language)
    return <StatePanel kind="empty" title="No code saved yet." className="py-16" />
  const title = exam.questions.length > 1 ? exam.questions[answer.position]?.problem_title : undefined
  return (
    <AnswerSheet
      fileName={FILE_NAMES[answer.language]}
      meta={[title && `${questionLabel(answer.position)} · ${title}`, LANGUAGE_NAMES[answer.language]].filter(Boolean).join(' · ')}
      status={
        detail.submitted_at
          ? `handed in ${clockTime(detail.submitted_at)}${detail.auto_submitted ? ' · time ran out' : ''}`
          : answer.saved_at
            ? `last saved ${clockTime(answer.saved_at)}`
            : undefined
      }
    >
      <HighlightedCode code={answer.code} label={`${detail.name}’s code`} />
    </AnswerSheet>
  )
}

function HiddenTests({ submissionId, title }: { submissionId?: number; title: string }) {
  const submission = useSubmission(submissionId)
  let body: React.ReactNode
  if (submissionId === undefined) body = <p className="m-0 px-5 py-4 text-lg text-muted">Not handed in yet.</p>
  else if (submission.isPending) body = <p className="m-0 px-5 py-4 text-lg text-muted">Loading the tests…</p>
  else if (submission.isError) body = <p className="m-0 px-5 py-4 text-lg text-red-pen">{submission.error.message}</p>
  else {
    const data = submission.data
    if (data.status === 'queued' || data.status === 'grading') {
      body = <p className="m-0 px-5 py-4 text-lg">The hidden tests are running.</p>
    } else if (data.status === 'failed') {
      body = (
        <div className="flex flex-col gap-2 px-5 py-4 text-lg">
          <p className="m-0 font-semibold">Grading failed on our side, not the student’s.</p>
          <p className="m-0 text-muted">{data.error} Set the test marks yourself from the marks card, after reading the code.</p>
        </div>
      )
    } else if (data.status === 'compile_error') {
      body = (
        <div className="flex flex-col gap-3 px-5 py-4">
          <p className="m-0 text-lg">The code didn’t compile, so no hidden test passed.</p>
          <pre className="m-0 max-h-60 overflow-auto font-mono text-13 leading-[1.6] whitespace-pre-wrap">{data.compile_output}</pre>
        </div>
      )
    } else {
      const hidden = data.results.filter((result) => !result.sample)
      body = (
        <ol className="m-0 list-none p-0">
          {hidden.map((result, i) => (
            <li key={result.test_case_id} className="border-b border-rule-soft last:border-b-0">
              <TestRow
                audience="teacher"
                status={result.verdict === 'passed' ? 'pass' : 'fail'}
                name={`Hidden ${i + 1}`}
                note={result.verdict === 'passed' ? `${(result.time_ms / 1000).toFixed(2)} s` : VERDICTS[result.verdict].toLowerCase()}
              />
              {result.verdict !== 'passed' && (
                <div className="grid border-t border-rule-soft sm:grid-cols-3">
                  <Cell label="Input" text={result.input} />
                  <Cell label="Expected" text={result.expected_output} />
                  <Cell label="Got" text={result.output || result.stderr} />
                </div>
              )}
            </li>
          ))}
        </ol>
      )
    }
  }
  const data = submission.data
  return (
    <Card>
      <CardHeader
        title={title}
        aside={data?.status === 'graded' && <span className="paper-num text-base font-semibold">{data.passed} of {data.total} passed</span>}
      />
      {body}
    </Card>
  )
}

function Cell({ label, text }: { label: string; text: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-1 border-rule-soft px-4 py-3 not-first:border-t sm:not-first:border-t-0 sm:not-first:border-l">
      <span className="paper-cap">{label}</span>
      <pre className="m-0 max-h-32 overflow-auto font-mono text-13 leading-[1.6] whitespace-pre-wrap">{text || ' '}</pre>
    </div>
  )
}

const SCORED_BY = {
  sandbox: 'checked by running the code',
  model: 'suggested by the model',
  teacher: 'scored by you',
  none: 'no answer',
}

function VivaTab({ review }: { review: Review }) {
  if (review.questions.length === 0) {
    return (
      <StatePanel kind="empty" title="No viva yet." className="py-16">
        {review.state === 'coding' || review.state === 'not_started'
          ? 'The viva starts after the student hands in.'
          : 'The questions are being written.'}
      </StatePanel>
    )
  }
  return (
    <div className="flex flex-col gap-5">
      {review.state === 'viva' && (
        <p className="m-0 text-lg text-muted">The student is still answering. Scores come once they finish; this page follows along.</p>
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
    <Card aria-label={`Question ${question.position + 1}`} className={cn(question.needs_review && 'border-red-pen')}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-rule px-5 py-3">
        <span className="paper-cap">
          Question {question.position + 1} · {VIVA_KINDS[question.kind]}
          {exam.questions.length > 1 && question.about !== null && ` · on ${questionLabel(question.about)}`}
        </span>
        {question.needs_review ? (
          <span className="red-pen text-[22px] leading-none">needs your score</span>
        ) : (
          question.scored_by && <span className="text-base text-muted">{SCORED_BY[question.scored_by]}</span>
        )}
        <div className="flex-1" />
        <div
          role="radiogroup"
          aria-label="Score out of 2"
          className="flex"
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
                'paper-focus -ml-[1.5px] grid size-11 cursor-pointer place-items-center border-[1.5px] border-ink font-mono text-base font-semibold disabled:cursor-not-allowed',
                picked === value ? 'bg-ink text-sheet' : 'bg-sheet-input text-ink disabled:text-faint',
              )}
            >
              {value}
            </button>
          ))}
        </div>
      </div>
      <div className="flex flex-col gap-3 px-5 py-4">
        <p className="m-0 text-xl font-medium text-pretty">{question.question}</p>
        {question.input && <pre className="m-0 font-mono text-13 whitespace-pre-wrap">{question.input}</pre>}
        <div className="flex flex-col gap-1.5">
          <span className="paper-cap">{question.answer_mode === 'voice' ? 'Spoken answer · written down by Whisper' : 'Typed answer'}</span>
          <p className={cn('m-0 border-l-[3px] border-rule pl-4 text-lg leading-normal whitespace-pre-wrap', !question.answer && 'text-muted')}>
            {question.answer || (question.transcript === 'pending' ? 'Being written down…' : 'No answer.')}
          </p>
        </div>
        {question.expected && (
          <p className="m-0 text-base text-ink-2">
            <b className="font-semibold">{question.kind === 'predict' ? 'Expected: ' : 'A good answer covers: '}</b>
            {question.expected}
          </p>
        )}
        {question.reason && (
          <p className="m-0 text-base text-ink-2">
            <b className="font-semibold">
              {question.needs_review
                ? 'The model couldn’t decide: '
                : question.scored_by === 'teacher'
                  ? 'Your reason: '
                  : question.scored_by === 'sandbox'
                    ? 'Checked by running the code: '
                    : 'The model’s reason: '}
            </b>
            {question.reason.replace(/^Not scored: /, '')}
          </p>
        )}
        {asking && canScore && (
          <div className="flex flex-col gap-3 border-t border-rule pt-3">
            <TextField
              label="Reason for your score"
              hint="It goes in the log with your name."
              value={reason}
              maxLength={1000}
              onChange={(event) => setReason(event.target.value)}
              placeholder="Why this score"
            />
            {actions.score.isError && (
              <p role="alert" className="m-0 text-base text-red-pen">
                {actions.score.error.message}
              </p>
            )}
            <div className="flex justify-end gap-3">
              {changing && !question.needs_review && (
                <Button variant="text" onClick={() => setScore(null)}>
                  Cancel
                </Button>
              )}
              <Button disabled={picked === null || reason.trim().length < 3 || actions.score.isPending} onClick={save}>
                {actions.score.isPending ? 'Saving…' : 'Save score'}
              </Button>
            </div>
          </div>
        )}
      </div>
    </Card>
  )
}

function MarksCard({ seat, review }: { seat: Seat; review: Review }) {
  const { exam } = useExamContext()
  const actions = useReviewActions(exam.id, seat.id)
  const [dialog, setDialog] = useState<'sign' | 'reopen' | 'end' | 'tests' | null>(null)
  // The answer whose test marks the teacher is changing
  const [changing, setChanging] = useState<Answer | null>(null)
  const m = review.marks
  const points = review.questions.reduce((sum, q) => sum + (q.score ?? 0), 0)
  const unscored = review.questions.filter((q) => q.needs_review || q.score === null)
  const num = (value: number | null) => (value === null ? '–' : marks(value))
  const signedOff = review.state === 'finalised'
  const canSign = review.state === 'scored' && m.total !== null
  const close = () => setDialog(null)
  const canChange = !signedOff && review.state !== 'coding' && review.state !== 'not_started'
  const several = seat.answers.length > 1
  const testRow = (answer: Answer) => ({
    label: `${several ? `${questionLabel(answer.position)} hidden tests` : 'Hidden tests'}${answer.set_by_teacher ? ' · set by you' : ''}`,
    value: (
      <span className="flex items-baseline justify-end gap-3">
        {canChange && (
          <Button
            variant="text"
            size="sm"
            className="min-h-0"
            aria-label={several ? `Change ${questionLabel(answer.position)} test marks` : 'Change test marks'}
            onClick={() => {
              setChanging(answer)
              setDialog('tests')
            }}
          >
            Change
          </Button>
        )}
        <span className="paper-num">
          {num(answer.marks)} / {answer.out_of}
        </span>
      </span>
    ),
  })

  return (
    <Card lift="hero">
      <CardHeader title="Mark" rule="double" aside={<span className="paper-cap">{signedOff ? 'confirmed' : 'suggested'}</span>} />
      <DefinitionRows
        rows={[
          ...seat.answers.map(testRow),
          ...(several
            ? [
                {
                  label: 'All hidden tests',
                  value: (
                    <span className="paper-num">
                      {num(m.tests)} / {exam.test_marks}
                    </span>
                  ),
                },
              ]
            : []),
          ...(exam.viva_marks > 0
            ? [
                {
                  label: `Viva · ${points} of ${review.questions.length * 2} points`,
                  value: (
                    <span className="paper-num">
                      {num(m.viva)} / {exam.viva_marks}
                    </span>
                  ),
                },
              ]
            : []),
        ]}
      />
      <div className="flex items-center justify-between gap-4 border-t-[1.5px] border-ink px-5 py-4">
        <span className="text-xl font-semibold">{signedOff ? 'Final mark' : 'Total'}</span>
        {/* The teacher's confirmed mark is written in red pen */}
        {signedOff ? (
          <RedPen size={40}>
            {num(m.final ?? m.total)} / {m.out_of}
          </RedPen>
        ) : (
          <span className="paper-num text-[28px]">
            {num(m.total)} <span className="text-lg text-muted">/ {m.out_of}</span>
          </span>
        )}
      </div>
      <div className="flex flex-col gap-2.5 border-t border-rule px-5 py-4">
        {signedOff ? (
          <Button variant="secondary" onClick={() => setDialog('reopen')}>
            Reopen to change marks
          </Button>
        ) : review.state === 'viva' && review.finished_at === null ? (
          <Button variant="secondary" onClick={() => setDialog('end')}>
            End viva now
          </Button>
        ) : (
          <Button size="lg" disabled={!canSign} onClick={() => setDialog('sign')}>
            Confirm {num(m.total)} / {m.out_of}
          </Button>
        )}
        <p className="m-0 text-base text-muted">
          {signedOff
            ? 'The student can see this mark and the viva feedback.'
            : unscored.length && review.state === 'scored'
              ? `Score question ${unscored.map((q) => q.position + 1).join(' and ')} first. Every change needs a reason.`
              : review.state === 'scored' && m.tests === null
                ? 'Waiting for the hidden tests, or set the test marks yourself.'
                : canSign
                  ? 'Change any part first if you disagree; each change needs a reason.'
                  : 'Confirming opens once the student finishes the viva.'}
        </p>
      </div>

      <ReasonDialog
        open={dialog === 'sign'}
        onClose={close}
        title={`Confirm ${seat.name}’s mark?`}
        description="The mark becomes final, and the student sees it with the viva feedback and your remark."
        confirm={`Confirm ${num(m.total)} / ${m.out_of}`}
        optional
        pending={actions.signOff.isPending}
        error={actions.signOff.error?.message}
        onConfirm={(reason) => actions.signOff.mutate(reason || undefined, { onSuccess: close })}
      />
      <ReasonDialog
        open={dialog === 'reopen'}
        onClose={close}
        title="Reopen this mark?"
        description="The student stops seeing marks until you confirm again. The reason is logged."
        confirm="Reopen"
        placeholder="Rechecked the viva after the student asked"
        pending={actions.reopen.isPending}
        error={actions.reopen.error?.message}
        onConfirm={(reason) => actions.reopen.mutate(reason, { onSuccess: close })}
      />
      <ReasonDialog
        open={dialog === 'end'}
        onClose={close}
        title="End this viva now?"
        description="What the student has answered so far is scored; unanswered questions get 0."
        confirm="End viva"
        noReason
        pending={actions.endViva.isPending}
        error={actions.endViva.error?.message}
        onConfirm={() => actions.endViva.mutate(undefined, { onSuccess: close })}
      />
      {changing && <TestMarksDialog key={changing.id} open={dialog === 'tests'} onClose={close} seat={seat} answer={changing} />}
    </Card>
  )
}

/** A confirmation with a reason for the log: required, optional, or none at all. */
function ReasonDialog({
  open,
  onClose,
  title,
  description,
  confirm,
  placeholder,
  optional = false,
  noReason = false,
  pending,
  error,
  onConfirm,
  children,
}: {
  open: boolean
  onClose: () => void
  title: string
  description: string
  confirm: string
  placeholder?: string
  optional?: boolean
  noReason?: boolean
  pending: boolean
  error?: string
  onConfirm: (reason: string) => void
  children?: React.ReactNode
}) {
  const [reason, setReason] = useState('')
  const ok = noReason || optional || reason.trim().length >= 3
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          onClose()
          setReason('')
        }
      }}
      title={title}
      description={description}
      actions={
        <>
          <DialogClose asChild>
            <Button variant="secondary">Cancel</Button>
          </DialogClose>
          <Button disabled={!ok || pending} onClick={() => onConfirm(reason.trim())}>
            {pending ? 'Saving…' : confirm}
          </Button>
        </>
      }
    >
      {children}
      {!noReason && (
        <TextField
          label={optional ? 'Remark (optional)' : 'Reason'}
          value={reason}
          maxLength={1000}
          placeholder={placeholder}
          onChange={(event) => setReason(event.target.value)}
        />
      )}
      {error && (
        <p role="alert" className="m-0 text-base text-red-pen">
          {error}
        </p>
      )}
    </Dialog>
  )
}

function TestMarksDialog({ open, onClose, seat, answer }: { open: boolean; onClose: () => void; seat: Seat; answer: Answer }) {
  const { exam } = useExamContext()
  const actions = useReviewActions(exam.id, seat.id)
  const [value, setValue] = useState('')
  return (
    <ReasonDialog
      open={open}
      onClose={() => {
        onClose()
        setValue('')
      }}
      title={seat.answers.length > 1 ? `Set the ${questionLabel(answer.position)} hidden-test marks` : 'Set the hidden-test marks'}
      description={`Replaces what the sandbox gave${answer.passed != null ? ` (${answer.passed} of ${answer.total} tests)` : ''}. Leave the number empty to go back to the sandbox’s marks.`}
      confirm={value === '' ? 'Use the sandbox’s marks' : `Set ${value} / ${answer.out_of}`}
      placeholder="Read the code: the logic is right, one edge case is off"
      pending={actions.tests.isPending}
      error={actions.tests.error?.message}
      onConfirm={(reason) =>
        actions.tests.mutate(
          { answer_id: answer.id, marks: value === '' ? null : Number(value), reason },
          { onSuccess: onClose },
        )
      }
    >
      <TextField
        label={`Marks out of ${answer.out_of}`}
        type="number"
        min={0}
        max={answer.out_of}
        step={0.5}
        value={value}
        placeholder={`0 to ${answer.out_of}`}
        onChange={(event) => setValue(event.target.value)}
      />
    </ReasonDialog>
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

function HintsTab({ seat, detail, review }: { seat: Seat; detail?: SessionDetail; review?: Review }) {
  const { exam } = useExamContext()
  if (!detail) return <StatePanel kind="loading" title="Loading the hints…" className="py-16" />
  const pastes = detail.events.filter((event) => event.kind === 'paste')
  const chars = pastes.reduce((sum, event) => sum + (event.chars ?? 0), 0)
  const copy = seat.copy_match !== null && seat.copy_match >= COPY_HINT
  const autosaves = detail.answers.reduce((sum, a) => sum + a.snapshots.length, 0)
  const several = detail.answers.length > 1

  type Item = { at: string; text: string; strong?: boolean }
  const questionNumber = (id: number | null) => (review?.questions.findIndex((q) => q.id === id) ?? -1) + 1 || '?'
  const items: Item[] = [
    ...(detail.started_at ? [{ at: detail.started_at, text: 'Started the exam', strong: true }] : []),
    ...detail.events.map((event) => ({
      at: event.happened_at,
      text: `${EVENTS[event.kind] ?? event.kind}${event.chars ? ` (${event.chars} characters)` : ''}`,
    })),
    ...(detail.submitted_at
      ? [{ at: detail.submitted_at, text: detail.auto_submitted ? 'Time ran out; the last save was handed in' : 'Handed in', strong: true }]
      : []),
    ...(review?.finished_at ? [{ at: review.finished_at, text: 'Finished the viva', strong: true }] : []),
    ...(review?.changes ?? []).map((change) => ({
      at: change.changed_at,
      text: `${change.changed_by ?? 'A teacher'}: ${
        change.what === 'final'
          ? `confirmed ${marks(change.new ?? 0)}`
          : change.what === 'reopened'
            ? 'reopened the marks'
            : `${change.what === 'tests' ? `${several && change.position !== null ? `${questionLabel(change.position)} ` : ''}test marks` : `viva question ${questionNumber(change.question_id)}`} ${change.old === null ? '–' : marks(change.old)} → ${change.new === null ? 'the sandbox’s' : marks(change.new)}`
      } (“${change.reason}”)`,
      strong: true,
    })),
  ].sort((a, b) => a.at.localeCompare(b.at))

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader title="Hints" aside={<span className="paper-cap">never change marks</span>} />
        <DefinitionRows
          rows={[
            {
              label: 'Copy check',
              value:
                seat.copy_match === null ? (
                  exam.status === 'ended' && seat.answers.some((a) => a.status) ? 'not compared' : 'after the exam'
                ) : copy ? (
                  <Link to={`${HOME.teacher}/exams/${exam.id}/copy`} className="red-pen text-[22px]">
                    closest match {percent(seat.copy_match)}
                  </Link>
                ) : (
                  'no close match'
                ),
            },
            {
              label: 'AI-code detector',
              value:
                seat.ai_score === null ? (
                  seat.answers.some((a) => a.status) ? 'no score' : 'no answer'
                ) : seat.ai_flagged ? (
                  <span className="red-pen text-[22px]">{percent(seat.ai_score)} · above its line</span>
                ) : (
                  percent(seat.ai_score)
                ),
            },
            {
              label: 'Pasted text',
              value: seat.pastes ? `${seat.pastes} ${seat.pastes === 1 ? 'time' : 'times'}${chars ? ` · ${chars} characters` : ''}` : 'never',
            },
            { label: 'Left the window', value: seat.focus_lost ? `${seat.focus_lost} ${seat.focus_lost === 1 ? 'time' : 'times'}` : 'never' },
          ]}
        />
      </Card>
      <Card>
        <CardHeader
          title="Activity log"
          aside={
            <span className="paper-cap">
              {autosaves} {autosaves === 1 ? 'autosave' : 'autosaves'}
            </span>
          }
        />
        {items.length === 0 ? (
          <p className="m-0 px-5 py-4 text-lg text-muted">Nothing yet.</p>
        ) : (
          <ol className="m-0 list-none p-0">
            {items.map((item, i) => (
              <li key={i} className="flex gap-4 border-b border-rule-soft px-5 py-2.5 text-[17px] last:border-b-0">
                <span className="paper-num w-12 flex-none pt-0.5 text-13 text-muted">{clockTime(item.at)}</span>
                <span className={item.strong ? 'font-medium' : 'text-ink-2'}>{item.text}</span>
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  )
}
