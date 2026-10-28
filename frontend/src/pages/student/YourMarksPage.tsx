import { ChevronLeft, Info } from 'lucide-react'
import { Link, useParams } from 'react-router'

import { Pill } from '@/components/Pill'
import { Note, Panel, StudentTopNav } from '@/components/student/StudentChrome'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api'
import { HOME } from '@/lib/auth'
import { dayMonth, marks } from '@/lib/format'
import { LANGUAGE_NAMES, type MyMarks, useMyMarks, VERDICTS, VIVA_KINDS } from '@/lib/student'
import { cn } from '@/lib/utils'

/** The signed-off marks: hidden tests out of their share, then each viva question. */
export function YourMarksPage() {
  const examId = Number(useParams().examId)
  const result = useMyMarks(examId)

  return (
    <div className="min-h-svh">
      <StudentTopNav />
      <main className="mx-auto flex max-w-[1040px] flex-col gap-6 px-4 pt-8 pb-12 sm:px-6">
        <Link
          to={HOME.student}
          className="inline-flex items-center gap-1.5 self-start text-13 text-tx3 hover:text-ink"
        >
          <ChevronLeft className="size-4" />
          My exams
        </Link>
        {result.isPending && <Panel className="h-72 animate-pulse" />}
        {result.isError && (
          <Panel className="flex flex-col items-start gap-3 p-8">
            <h1 className="text-lg font-semibold tracking-tight">
              {result.error instanceof ApiError && result.error.status === 409
                ? 'Your marks aren’t ready yet'
                : 'Couldn’t load your marks'}
            </h1>
            <p className="text-sm text-tx2">
              {result.error instanceof ApiError && result.error.status === 409
                ? 'They show here once your teacher signs them off.'
                : result.error.message}
            </p>
            <Button variant="light" size="sm" onClick={() => result.refetch()}>
              Try again
            </Button>
          </Panel>
        )}
        {result.data && <Marks data={result.data} />}
      </main>
    </div>
  )
}

function Marks({ data }: { data: MyMarks }) {
  const { tests, viva } = data
  const facts = [
    data.started_at && dayMonth(data.started_at),
    `Seat ${data.seat}`,
    data.question_title,
    data.language && LANGUAGE_NAMES[data.language],
    data.signed_off_by && `signed off by ${data.signed_off_by}`,
  ].filter(Boolean)
  const failed = tests.verdicts
    .map((verdict, i) => ({ verdict, test: i + 1 }))
    .filter(({ verdict }) => verdict !== 'passed')
  const earned = viva?.questions.reduce((sum, q) => sum + q.score, 0) ?? 0
  const possible = viva?.questions.reduce((sum, q) => sum + q.out_of, 0) ?? 0

  return (
    <>
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:gap-6">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-3xl font-semibold tracking-tight">{data.title}</h1>
            <Pill tone="green">Marks ready</Pill>
          </div>
          <p className="mt-1.5 text-base text-tx2">{facts.join(' · ')}</p>
        </div>
        <div className="sm:ml-auto sm:text-right">
          <span className="cap">Your total</span>
          <div className="text-5xl font-semibold tracking-tight">
            {marks(data.total)}
            <span className="text-2xl font-medium text-tx3"> / {data.out_of}</span>
          </div>
        </div>
      </div>

      <div className="grid items-start gap-5 md:grid-cols-[360px_minmax(0,1fr)]">
        <Panel className="flex flex-col gap-3.5 px-6 py-[22px]">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-semibold tracking-tight">Hidden tests</h2>
            <b className="text-lg font-semibold">
              {marks(tests.marks)} / {tests.out_of}
            </b>
          </div>
          {tests.verdicts.length > 0 && (
            <div
              className="grid gap-1"
              style={{ gridTemplateColumns: `repeat(${Math.min(tests.verdicts.length, 20)}, 1fr)` }}
              aria-label={`${tests.passed} of ${tests.total} tests passed`}
            >
              {tests.verdicts.slice(0, 20).map((verdict, i) => (
                <i key={i} className={cn('h-2 rounded-[2px]', verdict === 'passed' ? 'bg-pass' : 'bg-line')} />
              ))}
            </div>
          )}
          <p className="text-13 text-tx2">
            {tests.total === null
              ? 'No code was handed in.'
              : `${tests.passed ?? 0} of ${tests.total} passed.`}
            {failed.length > 0 && failed.length <= 3 &&
              ` ${failed.map(({ test, verdict }) => `Test ${test}: ${VERDICTS[verdict].toLowerCase()}`).join('. ')}.`}{' '}
            The tests stay hidden, so the next exam stays fair.
            {tests.set_by_teacher && ' Your teacher set these marks after reading your code.'}
          </p>
          <Note icon={<Info />}>Hints such as pastes never changed your marks.</Note>
        </Panel>

        {viva && (
          <Panel className="px-6 pt-[22px] pb-2">
            <div className="flex items-baseline justify-between pb-3">
              <h2 className="text-lg font-semibold tracking-tight">Viva on your code</h2>
              <b className="text-lg font-semibold">
                {marks(viva.marks)} / {viva.out_of}
              </b>
            </div>
            {viva.questions.map((question) => (
              <div
                key={question.position}
                className="grid grid-cols-[minmax(0,1fr)_64px] gap-4 border-t border-g1 py-4"
              >
                <div>
                  <span className="cap">
                    Question {question.position + 1} · {VIVA_KINDS[question.kind]}
                  </span>
                  <h3 className="mt-1.5 text-sm font-semibold">{question.question}</h3>
                  {question.answer && (
                    <p className="mt-1 text-13 text-tx2">
                      You said: “{question.answer.length > 240 ? `${question.answer.slice(0, 240)}…` : question.answer}”
                    </p>
                  )}
                  {question.feedback && <p className="mt-1 text-13 text-ink-2">{question.feedback}</p>}
                </div>
                <span className="justify-self-end text-sm font-semibold">
                  {marks(question.score)} / {question.out_of}
                </span>
              </div>
            ))}
            <p className="pt-1 pb-3.5 text-13 text-tx3">
              {marks(earned)} of {possible} points, scaled to {viva.out_of}.
            </p>
          </Panel>
        )}
      </div>
      <p className="text-13 text-tx3">
        Think a mark is wrong? Ask {data.signed_off_by ?? 'your teacher'}. Every change is recorded
        with a reason.
      </p>
    </>
  )
}
