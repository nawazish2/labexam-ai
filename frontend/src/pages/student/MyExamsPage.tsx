import { ArrowRight, ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { Pill } from '@/components/Pill'
import { Panel, StudentTopNav } from '@/components/student/StudentChrome'
import { Button } from '@/components/ui/button'
import { useUser } from '@/lib/auth'
import { clockTime, dayMonth, firstName, greeting, longDate, marks } from '@/lib/format'
import {
  inProgress,
  LANGUAGE_NAMES,
  type MyExam,
  useMyExam,
  useMyExams,
} from '@/lib/student'

export function MyExamsPage() {
  const user = useUser()
  const exams = useMyExams()
  const [today] = useState(() => new Date())
  const current = exams.data?.find(inProgress)
  const earlier = exams.data?.filter((exam) => exam !== current) ?? []

  return (
    <div className="min-h-svh">
      <StudentTopNav />
      <main className="mx-auto flex max-w-[1040px] flex-col gap-7 px-4 pt-8 pb-12 sm:px-6 sm:pt-11">
        <div>
          <p className="text-base text-tx3">{longDate(today)}</p>
          <h1 className="mt-1 text-4xl font-semibold tracking-tight sm:text-5xl">
            {greeting(today)}, {firstName(user.name)}.
          </h1>
        </div>

        {exams.isPending && <Panel className="h-64 animate-pulse" />}
        {exams.isError && (
          <Panel className="p-6 text-sm text-fail">
            Couldn't load your exams: {exams.error.message}{' '}
            <Button variant="light" size="sm" onClick={() => exams.refetch()}>
              Try again
            </Button>
          </Panel>
        )}
        {exams.data?.length === 0 && (
          <Panel className="p-8">
            <h2 className="text-lg font-semibold tracking-tight">No exams yet</h2>
            <p className="mt-1 text-sm text-tx2">
              When your teacher seats you in an exam, it shows up here.
            </p>
          </Panel>
        )}

        {current && <CurrentExam exam={current} />}

        {earlier.length > 0 && (
          <Panel aria-label="Earlier exams">
            <h2 className="px-5 pt-[18px] pb-3.5 text-lg font-semibold tracking-tight sm:px-[22px]">
              {current ? 'Earlier exams' : 'Your exams'}
            </h2>
            <ul>
              {earlier.map((exam) => (
                <EarlierExam key={exam.exam_id} exam={exam} />
              ))}
            </ul>
          </Panel>
        )}
      </main>
    </div>
  )
}

function CurrentExam({ exam }: { exam: MyExam }) {
  // The list has no languages or marks split, so the hero asks for the exam itself
  const detail = useMyExam(exam.exam_id)
  const waiting = exam.exam_status === 'draft'
  const action =
    exam.state === 'not_started'
      ? waiting
        ? 'Go to the waiting room'
        : 'Start the exam'
      : exam.state === 'coding'
        ? 'Back to your code'
        : 'Go to your viva'

  return (
    <section
      aria-label="Today's exam"
      className="relative overflow-hidden rounded-2xl bg-white px-6 py-7 shadow-hero sm:px-[34px] sm:py-8"
    >
      <div className="grid items-center gap-8 md:grid-cols-[minmax(0,1fr)_260px] md:gap-10">
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap gap-2">
            {exam.started_at && <Pill tone="dark">Started {clockTime(exam.started_at)}</Pill>}
            {waiting ? (
              <Pill tone="amber" live>
                Waiting for your teacher
              </Pill>
            ) : exam.state === 'coding' || exam.state === 'not_started' ? (
              <Pill tone="blue" live>
                Exam running
              </Pill>
            ) : (
              <Pill tone="teal" live>
                Viva next
              </Pill>
            )}
          </div>
          <h2 className="text-3xl font-semibold tracking-tight">{exam.title}</h2>
          <p className="max-w-[500px] text-base text-tx2">
            {waiting
              ? 'Your question appears when the exam starts. Everyone around you has a different version of it.'
              : exam.state === 'coding' || exam.state === 'not_started'
                ? 'The exam has started. Your code is saved as you type.'
                : 'Your code is handed in. Three short questions about it are waiting for you.'}
          </p>
          {detail.data && (
            <dl className="flex flex-wrap gap-x-8 gap-y-3 py-1">
              <KeyValue label="Time" value={`${detail.data.duration_minutes} minutes`} />
              <KeyValue
                label="Languages"
                value={detail.data.languages.map((l) => LANGUAGE_NAMES[l].split(' ')[0]).join(', ')}
              />
              <KeyValue
                label="Marks"
                value={
                  detail.data.viva_marks
                    ? `Tests ${detail.data.test_marks} + viva ${detail.data.viva_marks}`
                    : `Tests ${detail.data.test_marks}`
                }
              />
            </dl>
          )}
          <div className="mt-1.5 flex flex-wrap items-center gap-3">
            <Button size="lg" asChild>
              <Link to={`/student/exams/${exam.exam_id}`}>
                {action}
                <ArrowRight />
              </Link>
            </Button>
            {(exam.state === 'not_started' || exam.state === 'coding') && (
              <span className="text-13 text-tx3">The timer follows the server’s clock.</span>
            )}
          </div>
        </div>
        <SeatCard seat={exam.seat} />
      </div>
    </section>
  )
}

function KeyValue({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-tx3">{label}</dt>
      <dd className="text-base font-semibold tracking-snug">{value}</dd>
    </div>
  )
}

const ORDINALS = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth']

function SeatCard({ seat }: { seat: string }) {
  const row = seat[0]
  const place = Number(seat.slice(1))
  return (
    <div className="rounded-xl bg-white p-[18px] shadow-line">
      <div className="flex items-baseline justify-between">
        <span className="cap">Your seat</span>
        <span className="text-2xl font-semibold tracking-tight">{seat}</span>
      </div>
      <p className="mt-3 text-13 text-tx2">
        Row {row},{' '}
        {place <= ORDINALS.length ? `${ORDINALS[place - 1]} from the left` : `seat ${place}`}.
      </p>
    </div>
  )
}

function EarlierExam({ exam }: { exam: MyExam }) {
  const ready = exam.state === 'finalised' && exam.final_marks !== null
  const unfinished = inProgress(exam)
  const content = (
    <>
      <div className="flex min-w-0 flex-col">
        <span className="truncate font-semibold">{exam.title}</span>
        <span className="text-13 text-tx3">
          {exam.started_at ? `${dayMonth(exam.started_at)} · ` : ''}Seat {exam.seat}
        </span>
      </div>
      <span className="justify-self-start">
        {ready ? (
          <Pill tone="green">Marks ready</Pill>
        ) : unfinished ? (
          <Pill tone="blue">
            {exam.state === 'not_started' ? 'Waiting to start' : exam.state === 'coding' ? 'In progress' : 'Viva pending'}
          </Pill>
        ) : exam.state === 'not_started' ? (
          <Pill tone="grey">Missed</Pill>
        ) : (
          <Pill tone="grey">Being marked</Pill>
        )}
      </span>
      <span className="text-base font-semibold">
        {ready ? (
          <>
            {marks(exam.final_marks!)} <span className="font-medium text-tx3">/ {exam.out_of}</span>
          </>
        ) : (
          <span className="text-sm font-normal text-tx3">– / {exam.out_of}</span>
        )}
      </span>
      <span className="justify-self-end text-tx3">{(ready || unfinished) && <ChevronRight className="size-4" />}</span>
    </>
  )
  const row =
    'grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 border-t border-g1 px-5 py-4 sm:grid-cols-[minmax(0,1fr)_160px_140px_24px] sm:px-[22px]'
  return (
    <li>
      {ready || unfinished ? (
        <Link to={`/student/exams/${exam.exam_id}${ready ? '/marks' : ''}`} className={`${row} hover:bg-g2`}>
          {content}
        </Link>
      ) : (
        <div className={row}>{content}</div>
      )}
    </li>
  )
}
