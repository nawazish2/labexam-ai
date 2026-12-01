// My marks (docs/design/screens/Marks.dc.html): the exams with confirmed marks on the left, one
// exam's marks on the right. The teacher's final mark is in red pen: this is the one student page
// where the red pen appears, because the marks are the teacher's.

import { Link, Navigate, useParams } from 'react-router'

import { Button, Card, PageTitle, StatePanel, Table, Td, Th } from '@/components/paper'
import { RedPen } from '@/components/paper/Marks'
import { StudentPage } from '@/components/student/Paper'
import { ApiError } from '@/lib/api'
import { HOME, useUser } from '@/lib/auth'
import { dayMonth, marks } from '@/lib/format'
import {
  type MyMarks,
  type QuestionMarks,
  questionLabel,
  receiptNumber,
  useMyExams,
  useMyMarks,
  VERDICTS,
  VIVA_KINDS,
} from '@/lib/student'
import { cn } from '@/lib/utils'

/** The marks used to live under the exam's own URL; old links land here */
export function OldMarksLink() {
  return <Navigate to={`/student/marks/${useParams().examId}`} replace />
}

export function MarksPage() {
  const exams = useMyExams()
  const picked = Number(useParams().examId) || null
  const published = (exams.data ?? []).filter((exam) => exam.state === 'finalised' && exam.final_marks !== null)
  const current = picked ?? published[0]?.exam_id ?? null

  return (
    <StudentPage>
      <PageTitle label="Confirmed marks only" title="My marks" />

      {exams.isPending && <StatePanel kind="loading" title="Loading your marks…" />}
      {exams.isError && (
        <StatePanel kind="error" title="Couldn’t load your marks." action={<Button onClick={() => exams.refetch()}>Try again</Button>}>
          Try again in a moment.
        </StatePanel>
      )}
      {exams.data && published.length === 0 && picked === null && (
        <StatePanel
          kind="empty"
          title="No marks out yet."
          action={
            <Button asChild variant="secondary">
              <Link to={HOME.student}>Back to my exams</Link>
            </Button>
          }
        >
          Marks appear here once your teacher has reviewed your work and confirmed them.
        </StatePanel>
      )}

      {exams.data && current !== null && (
        <div className="flex flex-wrap items-start gap-10 pb-14">
          {published.length > 0 && (
            <nav aria-label="Exams with marks" className="flex w-full min-w-0 flex-[1_1_260px] flex-col lg:max-w-[320px]">
              <ul className="m-0 list-none border-t-[1.5px] border-ink p-0">
                {published.map((exam) => (
                  <li key={exam.exam_id}>
                    <Link
                      to={`/student/marks/${exam.exam_id}`}
                      aria-current={exam.exam_id === current ? 'page' : undefined}
                      className={cn(
                        'paper-focus flex flex-col gap-1 border-b border-rule px-3 py-3.5 no-underline',
                        exam.exam_id === current ? 'bg-sheet shadow-[inset_3px_0_0_var(--color-ink)]' : 'hover:bg-sheet',
                      )}
                    >
                      <span className="text-lg font-medium text-pretty">{exam.title}</span>
                      <span className="font-mono text-13 text-muted">
                        {exam.started_at ? `${dayMonth(exam.started_at)} · ` : ''}
                        {marks(exam.final_marks!)} / {exam.out_of}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          )}
          <ExamMarks key={current} examId={current} />
        </div>
      )}
    </StudentPage>
  )
}

function ExamMarks({ examId }: { examId: number }) {
  const result = useMyMarks(examId)
  return (
    <section aria-label="Marks" className="flex min-w-0 flex-[1_1_560px] flex-col gap-6">
      {result.isPending && <StatePanel kind="loading" title="Loading the marks…" />}
      {result.isError &&
        (result.error instanceof ApiError && result.error.status === 409 ? (
          <StatePanel kind="empty" title="Not marked yet.">
            This exam is still being reviewed. The marks show here once your teacher confirms them.
          </StatePanel>
        ) : result.error instanceof ApiError && result.error.status === 404 ? (
          <StatePanel kind="empty" title="No marks for this exam.">
            You weren’t seated in it, or it was removed.
          </StatePanel>
        ) : (
          <StatePanel kind="error" title="Couldn’t load the marks." action={<Button onClick={() => result.refetch()}>Try again</Button>}>
            Try again in a moment.
          </StatePanel>
        ))}
      {result.data && <Breakdown data={result.data} />}
    </section>
  )
}

/** How one question's hidden tests went: passed of total, the odd miss, a teacher's change */
function testsDetail(q: QuestionMarks): string {
  if (q.total === null) return 'No code was handed in'
  const missed = q.verdicts.map((verdict, i) => ({ verdict, n: i + 1 })).filter(({ verdict }) => verdict !== 'passed')
  return [
    `${q.passed ?? 0} of ${q.total} passed`,
    ...(missed.length > 0 && missed.length <= 2
      ? missed.map(({ n, verdict }) => `test ${n}: ${VERDICTS[verdict].toLowerCase()}`)
      : []),
    ...(q.set_by_teacher ? ['set by your teacher after reading your code'] : []),
  ].join(' · ')
}

function Breakdown({ data }: { data: MyMarks }) {
  const user = useUser()
  const { tests, viva } = data
  const suggested = tests.marks + (viva?.marks ?? 0)
  const day = data.started_at ?? data.finalised_at
  const answered = viva?.questions.filter((q) => q.answer).length ?? 0
  const several = tests.questions.length > 1

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
        <div className="flex min-w-0 flex-col gap-2">
          <span className="paper-cap">
            {dayMonth(day)} · Seat {data.seat} · receipt {receiptNumber(day, user.roll_no ?? String(user.id))}
          </span>
          <h2 className="m-0 text-[32px] leading-[1.12] font-semibold text-balance">{data.title}</h2>
          <span className="text-lg text-ink-2">
            {tests.questions.map((q) => (several ? `${questionLabel(q.position)} ${q.title}` : q.title)).join(' · ')}
          </span>
        </div>
        <div className="flex flex-col items-end gap-1">
          <span className="paper-cap">Final mark</span>
          <span className="text-[54px] leading-none font-medium tabular-nums">
            {marks(data.total)} <span className="text-[28px] text-muted">/ {data.out_of}</span>
          </span>
        </div>
      </div>

      <Table label="How your mark was made">
        <thead>
          <tr>
            <Th>Part</Th>
            <Th>How it went</Th>
            <Th className="text-right">Marks</Th>
          </tr>
        </thead>
        <tbody>
          {tests.questions.map((q) => (
            <tr key={q.position}>
              <Td className="whitespace-normal">
                {several ? `${questionLabel(q.position)} hidden tests` : 'Hidden tests'}
              </Td>
              <Td className="py-2 whitespace-normal">{testsDetail(q)}</Td>
              <Td mono className="text-right whitespace-nowrap">
                {marks(q.marks)} / {q.out_of}
              </Td>
            </tr>
          ))}
          {viva && (
            <tr>
              <Td className="whitespace-normal">Spoken viva</Td>
              <Td className="py-2 whitespace-normal">
                {answered} of {viva.questions.length} answered
              </Td>
              <Td mono className="text-right whitespace-nowrap">
                {marks(viva.marks)} / {viva.out_of}
              </Td>
            </tr>
          )}
          {/* Only worth a line when the teacher's mark differs from what the parts add up to */}
          {marks(suggested) !== marks(data.total) && (
            <tr>
              <Td className="whitespace-normal">Suggested total</Td>
              <Td className="py-2 whitespace-normal">Before your teacher’s review</Td>
              <Td mono className="text-right whitespace-nowrap">
                {marks(suggested)} / {data.out_of}
              </Td>
            </tr>
          )}
          <tr>
            <Td className="font-semibold whitespace-normal">Teacher’s final mark</Td>
            <Td className="py-2 whitespace-normal">
              {data.remark && <span className="red-pen block text-[26px] leading-tight">{data.remark}</span>}
              {data.signed_off_by ? `Confirmed by ${data.signed_off_by}` : 'Confirmed by your teacher'}
            </Td>
            <Td className="text-right">
              <RedPen size={30}>
                {marks(data.total)} / {data.out_of}
              </RedPen>
            </Td>
          </tr>
        </tbody>
      </Table>
      <p className="m-0 text-base text-muted">
        The test and viva marks are suggestions. Your teacher’s final mark is the one that counts. Questions about it?
        Quote your receipt number to your teacher.
      </p>

      {viva && viva.questions.length > 0 && (
        <Card>
          <div className="border-b-[1.5px] border-ink px-5 py-3.5">
            <h3 className="m-0 text-[21px] font-semibold">Your viva</h3>
          </div>
          <ol className="m-0 list-none p-0">
            {viva.questions.map((q) => (
              <li key={q.position} className="flex flex-col gap-1.5 border-b border-rule-soft px-5 py-4 last:border-b-0">
                <div className="flex items-baseline justify-between gap-4">
                  <span className="paper-cap">
                    Question {q.position + 1} · {VIVA_KINDS[q.kind]}
                    {several && q.about !== null ? ` · on ${questionLabel(q.about)}` : ''}
                  </span>
                  <span className="paper-num flex-none text-base font-semibold">
                    {marks(q.score)} / {q.out_of}
                  </span>
                </div>
                <p className="m-0 text-lg font-medium text-pretty">{q.question}</p>
                {q.answer && (
                  <p className="m-0 text-base text-ink-2">
                    You said: “{q.answer.length > 240 ? `${q.answer.slice(0, 240)}…` : q.answer}”
                  </p>
                )}
                {q.feedback && <p className="m-0 text-base text-muted">{q.feedback}</p>}
              </li>
            ))}
          </ol>
        </Card>
      )}
    </>
  )
}
