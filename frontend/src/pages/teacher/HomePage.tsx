// The teacher's home (docs/design/screens/TeacherHome.dc.html). On the first visit it is the four
// steps to a first practical; after that, the exam running now, what needs the teacher, the
// drafts coming up, and whether every part of the server is running.

import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { Button, Card, CardHeader, Cross, StatePanel, Table, Td, Th, Tick } from '@/components/paper'
import { TeacherPage } from '@/components/teacher/Paper'
import { apiGet, type Health } from '@/lib/api'
import { HOME, useUser } from '@/lib/auth'
import { clockTime, countdown, firstName, greeting, longDate } from '@/lib/format'
import { type ExamSummary, questionCount, summaryPhase, useExams, useProblems, useStudents } from '@/lib/teacher'
import { cn } from '@/lib/utils'

export function HomePage() {
  const user = useUser()
  const exams = useExams()
  const problems = useProblems()
  const students = useStudents()
  const [today] = useState(() => new Date())

  const loading = exams.isPending || problems.isPending || students.isPending
  const error = exams.error ?? problems.error ?? students.error
  const all = exams.data ?? []
  const live = all.filter((exam) => exam.status === 'live')
  const drafts = all.filter((exam) => summaryPhase(exam) === 'draft')

  return (
    <TeacherPage>
      <div className="flex flex-wrap items-end gap-x-7 gap-y-4 pt-7 pb-6">
        <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-2">
          <span className="paper-cap">{longDate(today)}</span>
          <h1 className="m-0 text-[46px] leading-[1.08] font-medium tracking-[-0.025em] text-balance">
            {greeting(today)}, {firstName(user.name)}.
          </h1>
        </div>
        {all.length > 0 && (
          <div className="flex flex-wrap gap-2.5">
            <Button asChild variant="secondary">
              <Link to={`${HOME.teacher}/problems/new`}>Write a problem</Link>
            </Button>
            <Button asChild>
              <Link to={`${HOME.teacher}/exams/new`}>Set up an exam</Link>
            </Button>
          </div>
        )}
      </div>

      {loading ? (
        <StatePanel kind="loading" title="Loading your day…" />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Couldn’t load this page."
          action={
            <Button
              onClick={() => {
                void exams.refetch()
                void problems.refetch()
                void students.refetch()
              }}
            >
              Try again
            </Button>
          }
        >
          {error.message}
        </StatePanel>
      ) : (
        <div className="flex flex-col gap-12 pb-14">
          {all.length === 0 && <FirstRun students={students.data?.length ?? 0} problems={problems.data ?? []} />}
          {live.map((exam) => (
            <LiveCard key={exam.id} exam={exam} />
          ))}
          <div className="flex flex-wrap items-start gap-10">
            <div className="flex min-w-0 flex-[1_1_640px] flex-col gap-12">
              {all.length > 0 && <NeedsYou exams={all} />}
              {all.length > 0 && <ComingUp drafts={drafts} />}
            </div>
            <div className="w-full max-w-[380px] min-w-0 flex-[1_1_300px]">
              <SystemCard />
            </div>
          </div>
        </div>
      )}
    </TeacherPage>
  )
}

/** The four steps to a first practical, each ticked off from what already exists. */
function FirstRun({ students, problems }: { students: number; problems: { pool: number }[] }) {
  const ready = problems.some((problem) => problem.pool >= 10)
  const steps = [
    {
      title: 'Add the class',
      text: 'Import the class list from a CSV file. Each student gets a password to print on a slip.',
      done: students > 0,
      cta: 'Import a class list',
      to: 'students',
    },
    {
      title: 'Write a problem',
      text: 'The statement, your solution and its tests. Saving checks your solution in the sandbox.',
      done: problems.length > 0,
      cta: 'Write a problem',
      to: 'problems/new',
    },
    {
      title: 'Approve the variants',
      text: 'The AI drafts variants with their own tests. Approve 10 to 15, so neighbours never share one.',
      done: ready,
      cta: 'Review variants',
      to: 'problems',
    },
    {
      title: 'Set up the exam',
      text: 'Pick the problem, the room and the seats. Nobody sees anything until you press Start.',
      done: false,
      cta: 'Set up an exam',
      to: 'exams/new',
    },
  ]
  const next = steps.findIndex((step) => !step.done)
  return (
    <Card lift="hero">
      <CardHeader title="Set up your first practical in four steps." />
      <ol className="m-0 grid list-none gap-0 p-0 md:grid-cols-2 xl:grid-cols-4">
        {steps.map((step, i) => (
          <li key={step.title} className="flex flex-col gap-2 border-b border-rule px-5 py-5 md:border-r xl:border-b-0">
            <span className="flex items-center gap-3">
              <span className="font-serif text-[34px] leading-none italic">{i + 1}</span>
              {step.done && <Tick label="Done" />}
            </span>
            <span className="text-[19px] font-semibold">{step.title}</span>
            <span className="flex-1 text-base leading-normal text-ink-2">{step.text}</span>
            <Button asChild variant={i === next ? 'primary' : 'secondary'} size="sm" className="mt-2 self-start">
              <Link to={`${HOME.teacher}/${step.to}`}>{step.cta}</Link>
            </Button>
          </li>
        ))}
      </ol>
    </Card>
  )
}

/** The exam running now, with the same counts the desk shows */
function LiveCard({ exam }: { exam: ExamSummary }) {
  const n = (state: keyof ExamSummary['states']) => exam.states[state] ?? 0
  const handedIn = exam.students - n('coding') - n('not_started')
  const present = exam.students - n('not_started')
  return (
    <Card lift="hero" aria-label="Live now">
      <div className="flex flex-wrap items-center gap-x-10 gap-y-4 px-6 py-5">
        <div className="flex min-w-0 flex-[1_1_320px] flex-col gap-1">
          <span className="paper-cap flex items-center gap-2">
            <span className="size-2 rounded-full bg-ink" aria-hidden="true" />
            Live now{exam.started_at && ` · started ${clockTime(exam.started_at)}`}
            {exam.ends_at && <Left endsAt={exam.ends_at} />}
          </span>
          <h2 className="m-0 truncate text-[30px] leading-tight font-medium" title={exam.title}>
            {exam.title}
          </h2>
        </div>
        <dl className="m-0 flex flex-wrap gap-x-8 gap-y-2">
          <Count label="Present" value={`${present} / ${exam.students}`} />
          <Count label="Handed in" value={String(handedIn)} />
          <Count label="Vivas done" value={String(n('scored') + n('finalised'))} />
        </dl>
        <Button asChild>
          <Link to={`${HOME.teacher}/exams/${exam.id}/live`}>Open the invigilator’s desk</Link>
        </Button>
      </div>
    </Card>
  )
}

function Left({ endsAt }: { endsAt: string }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const left = Math.max(0, Math.floor((new Date(endsAt).getTime() - now) / 1000))
  return <> · {countdown(left)} left</>
}

function Count({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col">
      <dt className="paper-cap">{label}</dt>
      <dd className="paper-num m-0 text-[32px] leading-tight">{value}</dd>
    </div>
  )
}

/** Work waiting on the teacher: viva answers to score, marks to confirm, variants to review. */
function NeedsYou({ exams }: { exams: ExamSummary[] }) {
  const problems = useProblems()
  const items: { key: string; kind: string; text: string; to: string; action: string }[] = []
  for (const exam of exams) {
    if (summaryPhase(exam) !== 'marking') continue
    const ready = Math.max(0, (exam.states.scored ?? 0) - exam.needs_review)
    if (exam.needs_review) {
      items.push({
        key: `score-${exam.id}`,
        kind: 'Score',
        text: `${exam.needs_review} viva ${exam.needs_review === 1 ? 'answer' : 'answers'} to score in ${exam.title}`,
        to: `${HOME.teacher}/exams/${exam.id}/results`,
        action: 'Score',
      })
    }
    if (ready) {
      items.push({
        key: `confirm-${exam.id}`,
        kind: 'Confirm',
        text: `${ready} ${ready === 1 ? 'mark' : 'marks'} ready to confirm in ${exam.title}`,
        to: `${HOME.teacher}/exams/${exam.id}/results`,
        action: 'Confirm marks',
      })
    }
  }
  for (const problem of problems.data ?? []) {
    if (problem.waiting) {
      items.push({
        key: `review-${problem.id}`,
        kind: 'Variants',
        text: `${problem.waiting} ${problem.waiting === 1 ? 'variant' : 'variants'} of ${problem.title} to review`,
        to: `${HOME.teacher}/problems/${problem.id}/versions`,
        action: 'Review',
      })
    }
    if (problem.check?.status === 'failed') {
      items.push({
        key: `fix-${problem.id}`,
        kind: 'Problem',
        text: `Your solution to ${problem.title} fails its tests`,
        to: `${HOME.teacher}/problems/${problem.id}`,
        action: 'Fix',
      })
    }
  }
  return (
    <section aria-labelledby="needs-you" className="flex flex-col">
      <h2 id="needs-you" className="m-0 border-b-[1.5px] border-ink pb-2.5 text-[26px] font-semibold">
        Needs you
      </h2>
      {items.length === 0 ? (
        <p className="m-0 border-b border-rule py-4 text-lg text-muted italic">Nothing is waiting on you.</p>
      ) : (
        <ul className="m-0 list-none p-0">
          {items.map((item) => (
            <li key={item.key} className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-rule py-3">
              <span className="paper-cap w-24 flex-none">{item.kind}</span>
              <span className="min-w-0 flex-[1_1_260px] text-lg">{item.text}</span>
              <Button asChild variant="secondary" size="sm">
                <Link to={item.to}>{item.action}</Link>
              </Button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/** Drafts waiting to be started */
function ComingUp({ drafts }: { drafts: ExamSummary[] }) {
  return (
    <section aria-labelledby="coming-up" className="flex flex-col gap-3">
      <div className="flex items-baseline gap-4">
        <h2 id="coming-up" className="m-0 text-[26px] font-semibold">
          Coming up
        </h2>
        <div className="flex-1" />
        <Link to={`${HOME.teacher}/exams`} className="inline-flex min-h-11 items-center font-mono text-sm font-semibold">
          All exams
        </Link>
      </div>
      <Table label="Drafts">
        <thead>
          <tr>
            <Th>Exam</Th>
            <Th>Questions</Th>
            <Th className="text-right">Seated</Th>
            <Th>
              <span className="sr-only">Next step</span>
            </Th>
          </tr>
        </thead>
        <tbody>
          {drafts.length === 0 ? (
            <tr>
              <Td colSpan={4} className="text-muted italic">
                No drafts waiting to start.
              </Td>
            </tr>
          ) : (
            drafts.map((exam) => (
              <tr key={exam.id}>
                <Td className="font-medium whitespace-normal">
                  <Link to={`${HOME.teacher}/exams/${exam.id}/setup`} className="block min-w-[200px]">
                    {exam.title}
                  </Link>
                </Td>
                <Td className="text-ink-2" title={exam.problem_titles.join(', ')}>
                  {questionCount(exam.problem_titles)}
                </Td>
                <Td mono className="text-right">
                  {exam.students}
                </Td>
                <Td className="text-right">
                  <Button asChild variant="text" size="sm">
                    <Link to={`${HOME.teacher}/exams/${exam.id}/setup`}>Set up</Link>
                  </Button>
                </Td>
              </tr>
            ))
          )}
        </tbody>
      </Table>
    </section>
  )
}

type Status = 'ok' | 'down' | 'no_model' | 'off' | 'unknown'

const STATUS: Record<Status, string> = {
  ok: 'Running',
  down: 'Down',
  no_model: 'Model missing',
  off: 'Not installed',
  unknown: 'Unreachable',
}

/** The parts of LabExam AI and whether each is running, checked every 10 seconds. */
function SystemCard() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/health'),
    refetchInterval: 10_000,
    retry: false,
  })
  const data = health.data
  // `effect` says what a part being down means for the exam, in the teacher's words
  const rows: { name: string; detail: string; status: Status; effect: string }[] = [
    { name: 'API', detail: 'FastAPI', status: health.isError ? 'unknown' : 'ok', effect: 'Nobody can sign in or save work.' },
    { name: 'Database', detail: 'PostgreSQL', status: data?.database ?? 'unknown', effect: 'Nothing can be saved.' },
    {
      name: 'Code sandbox',
      detail: data?.sandbox_version ? `go-judge ${data.sandbox_version}` : 'go-judge',
      status: data?.sandbox ?? 'unknown',
      effect: 'Answers can’t be run; hand-ins wait and are graded once it’s back.',
    },
    {
      name: 'AI model',
      detail: data?.ollama_model ?? 'Ollama',
      status: data?.ollama ?? 'unknown',
      effect: 'No new variants; the viva uses your backup questions.',
    },
    { name: 'Speech', detail: 'Whisper', status: data?.speech ?? 'unknown', effect: 'Students type their viva answers instead.' },
    {
      name: 'AI-code detector',
      detail: 'hints only',
      status: data?.detector ?? 'unknown',
      effect: 'No AI-code hints. Marks are not affected.',
    },
  ]
  const problems = health.isPending ? [] : rows.filter((row) => row.status !== 'ok')
  const row = (part: (typeof rows)[number], explain: boolean) => (
    <li key={part.name} className="flex flex-col gap-1 border-b border-rule px-5 py-2.5 last:border-0">
      <div className="flex items-center gap-3">
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-[17px] font-medium">{part.name}</span>
          <span className="truncate font-mono text-13 text-muted">{part.detail}</span>
        </span>
        {!health.isPending && (part.status === 'ok' ? <Tick label={null} className="size-4" /> : <Cross label={null} className="size-4" />)}
        <span className={cn('font-mono text-13', part.status === 'ok' || health.isPending ? 'text-ink-2' : 'font-semibold text-ink')}>
          {health.isPending ? '…' : STATUS[part.status]}
        </span>
      </div>
      {explain && <span className="text-base leading-snug text-ink-2">{part.effect}</span>}
    </li>
  )
  return (
    <Card aria-label="System">
      <CardHeader
        title="System"
        aside={<span className="paper-cap">{health.dataUpdatedAt ? `checked ${clockTime(new Date(health.dataUpdatedAt))}` : 'checking…'}</span>}
      />
      {/* Only what is down is shown open, with what it means; the rest folds into one line */}
      {problems.length > 0 && <ul className="m-0 list-none border-b border-rule p-0">{problems.map((part) => row(part, true))}</ul>}
      <details className="group">
        <summary className="paper-focus flex min-h-11 cursor-pointer list-none items-center gap-3 px-5 py-2.5 [&::-webkit-details-marker]:hidden">
          {problems.length === 0 && !health.isPending && <Tick label={null} className="size-4" />}
          <span className="flex-1 text-[17px]">
            {health.isPending
              ? 'Checking…'
              : problems.length === 0
                ? `All ${rows.length} parts running`
                : `${rows.length - problems.length} of ${rows.length} parts running`}
          </span>
          <span className="font-mono text-13 font-semibold underline underline-offset-4">
            <span className="group-open:hidden">Show all</span>
            <span className="hidden group-open:inline">Hide</span>
          </span>
        </summary>
        <ul className="m-0 list-none border-t border-rule p-0">{rows.map((part) => row(part, false))}</ul>
      </details>
      {health.isError && (
        <p className="m-0 border-t border-rule px-5 py-3 text-base text-ink-2">
          Start the server with <code className="font-mono text-sm">docker compose up -d</code>.
        </p>
      )}
    </Card>
  )
}
