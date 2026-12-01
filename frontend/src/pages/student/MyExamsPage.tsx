// My exams (docs/design/screens/MyExams.dc.html): today's exam on top, then exams not started
// yet, then finished ones with their final mark once the teacher has signed it off.

import { useState } from 'react'
import { Link } from 'react-router'

import { Button, Card, PageTitle, StatePanel } from '@/components/paper'
import { StudentPage } from '@/components/student/Paper'
import { useUser } from '@/lib/auth'
import { dayMonth, firstName, greeting, longDate, marks } from '@/lib/format'
import { inProgress, type Language, LANGUAGE_NAMES, type MyExam, useMyExam, useMyExams } from '@/lib/student'

const ARROW = (
  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="square">
    <path d="M4 12h15M13 6l6 6-6 6" />
  </svg>
)

export function MyExamsPage() {
  const user = useUser()
  const exams = useMyExams()
  const [today] = useState(() => new Date())

  const list = exams.data ?? []
  // Today's exam: one the student is already in, then one that has started, then the next one
  const current =
    list.find((exam) => inProgress(exam) && exam.state !== 'not_started') ??
    list.find((exam) => inProgress(exam) && exam.exam_status === 'live') ??
    list.find(inProgress)
  // Still open, besides today's: another exam in progress, or one the teacher hasn't started
  const upcoming = list.filter((exam) => exam !== current && inProgress(exam))
  const finished = list.filter((exam) => exam !== current && !inProgress(exam))

  return (
    <StudentPage>
      <PageTitle label={longDate(today)} title={`${greeting(today)}, ${firstName(user.name)}.`} />

      {exams.isPending && <StatePanel kind="loading" title="Loading your exams…" />}
      {exams.isError && (
        <StatePanel
          kind="error"
          title="Couldn’t load your exams."
          action={<Button onClick={() => exams.refetch()}>Try again</Button>}
        >
          Check the Wi-Fi and try again. Nothing has been lost.
        </StatePanel>
      )}
      {exams.data?.length === 0 && (
        <StatePanel kind="empty" title="No exams yet.">
          When your teacher seats you in an exam, it shows up here.
        </StatePanel>
      )}

      {list.length > 0 && (
        <div className="flex flex-col gap-10">
          {current && <Today exam={current} />}
          {upcoming.length > 0 && (
            <ExamList title={upcoming.every((exam) => exam.state === 'not_started') ? 'Coming up' : 'Still open'}>
              {upcoming.map((exam) => (
                <Row
                  key={exam.exam_id}
                  exam={exam}
                  status={openStatus(exam)}
                  action={
                    // Before the teacher starts it there is only the waiting room (and its mic check)
                    <Button asChild variant="text" size="sm">
                      <Link to={`/student/exams/${exam.exam_id}`}>
                        {exam.exam_status === 'draft' && exam.state === 'not_started' ? 'Waiting room' : 'Open'}
                      </Link>
                    </Button>
                  }
                />
              ))}
            </ExamList>
          )}
          {finished.length > 0 && (
            <ExamList title="Finished">
              {finished.map((exam) => (
                <Finished key={exam.exam_id} exam={exam} />
              ))}
            </ExamList>
          )}
        </div>
      )}
    </StudentPage>
  )
}

/** The exam the student is sitting, or about to sit, with the one button that matters. */
function Today({ exam }: { exam: MyExam }) {
  // The list has no languages or marks split, so the card asks for the exam itself
  const detail = useMyExam(exam.exam_id).data
  const waiting = exam.exam_status === 'draft'
  const action =
    exam.state === 'not_started'
      ? waiting
        ? 'Go to the waiting room'
        : 'Start the exam'
      : exam.state === 'coding'
        ? 'Back to my paper'
        : 'Go to my viva'
  const status = waiting
    ? 'Waiting room is open'
    : exam.state === 'not_started'
      ? 'The exam has started'
      : exam.state === 'coding'
        ? 'Your paper is open'
        : 'Your viva is next'
  const paper = detail && paperSummary(detail.answers)

  return (
    <Card aria-labelledby="today-h" className="flex flex-wrap items-center gap-x-10 gap-y-6 p-6 sm:p-8">
      <div className="flex min-w-0 flex-[1_1_520px] flex-col gap-2.5">
        <span className="paper-cap text-ink">
          {waiting ? 'Next up' : `Today${exam.started_at ? ` · started ${dayMonth(exam.started_at)}` : ''}`}
        </span>
        <h2 id="today-h" className="m-0 text-[30px] leading-[1.12] font-medium tracking-[-0.02em] text-balance sm:text-[36px]">
          {exam.title}
        </h2>
        <div className="flex flex-wrap gap-x-7 gap-y-1.5 text-lg text-ink-2">
          <span>Seat {exam.seat}</span>
          {detail && <span>{detail.duration_minutes} minutes</span>}
          {paper && <span>{paper}</span>}
          {detail && detail.viva_marks > 0 && <span>Spoken viva after hand-in</span>}
        </div>
      </div>
      <div className="flex flex-col items-start gap-2.5">
        <span className="text-[17px] text-muted">{status}</span>
        <Button asChild>
          <Link to={`/student/exams/${exam.exam_id}`}>
            {action} {ARROW}
          </Link>
        </Button>
      </div>
    </Card>
  )
}

/** "Code question · C++ or Python", or for a longer paper "3 questions · SQL, then C++ or Python" */
function paperSummary(answers: { languages: Language[] }[]): string {
  const names = (languages: Language[]) => languages.map((l) => LANGUAGE_NAMES[l].split(' ')[0]).join(' or ')
  if (answers.length === 1) {
    const [only] = answers
    return only.languages.includes('sql') ? 'SQL question' : `Code question · ${names(only.languages)}`
  }
  const sql = answers.filter((a) => a.languages.includes('sql')).length
  const code = answers.find((a) => !a.languages.includes('sql'))
  const kinds = [sql > 0 && 'SQL', code && names(code.languages)].filter(Boolean).join(' and ')
  return `${answers.length} questions · ${kinds}`
}

function openStatus(exam: MyExam): string {
  if (exam.state === 'coding') return 'Your paper is open'
  if (exam.state !== 'not_started') return 'Your viva is next'
  return exam.exam_status === 'live' ? 'The exam has started' : 'Not started yet'
}

function ExamList({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col">
      <h2 className="m-0 mb-3 text-[26px] font-semibold">{title}</h2>
      <ul className="m-0 list-none border-t-[1.5px] border-ink p-0">{children}</ul>
    </section>
  )
}

function Row({ exam, status, action }: { exam: MyExam; status: string; action?: React.ReactNode }) {
  return (
    <li className="flex flex-wrap items-center gap-x-7 gap-y-1.5 border-b border-rule py-4">
      <span className="w-[110px] flex-none font-mono text-[15px] font-semibold">
        {/* The seat matters once the exam is on; before that every row would repeat it */}
        {exam.started_at ? dayMonth(exam.started_at) : exam.exam_status === 'live' ? `Seat ${exam.seat}` : '—'}
      </span>
      <span className="min-w-0 flex-[1_1_320px] text-[22px] font-medium text-pretty">{exam.title}</span>
      <span className="w-[220px] text-[17px] text-muted">{status}</span>
      <span className="min-w-[90px] text-right">{action}</span>
    </li>
  )
}

function Finished({ exam }: { exam: MyExam }) {
  const ready = exam.state === 'finalised' && exam.final_marks !== null
  if (ready) {
    return (
      <Row
        exam={exam}
        status={`Final mark ${marks(exam.final_marks!)} / ${exam.out_of}`}
        action={
          <Button asChild variant="text" size="sm">
            <Link to={`/student/marks/${exam.exam_id}`}>See marks</Link>
          </Button>
        }
      />
    )
  }
  return <Row exam={exam} status={exam.state === 'not_started' ? 'Missed' : 'Being marked'} />
}
