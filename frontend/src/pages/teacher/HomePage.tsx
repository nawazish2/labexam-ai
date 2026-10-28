import { ArrowRight, Check, Flag, Plus, Sparkles } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { Link } from 'react-router'

import { HealthCard } from '@/components/HealthCard'
import { Panel } from '@/components/Surface'
import { PageTitle, PhasePill } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { HOME, useUser } from '@/lib/auth'
import { clockTime, dayMonth, greeting, longDate } from '@/lib/format'
import { type ExamSummary, summaryPhase, useExams, useProblems } from '@/lib/teacher'
import { cn } from '@/lib/utils'

export function HomePage() {
  const user = useUser()
  const exams = useExams()
  const [today] = useState(() => new Date())
  const live = exams.data?.find((exam) => exam.status === 'live')

  return (
    <TeacherShell>
      <PageTitle
        eyebrow={longDate(today)}
        title={`${greeting(today)}, ${user.name}`}
        actions={
          <>
            <Button variant="light" asChild>
              <Link to={`${HOME.teacher}/problems`}>
                <Plus />
                New problem
              </Link>
            </Button>
            <Button asChild>
              <Link to={`${HOME.teacher}/exams/new`}>
                <Plus />
                New exam
              </Link>
            </Button>
          </>
        }
      />
      {live && <LiveHero exam={live} />}
      {exams.data?.length === 0 && <FirstRun />}
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
        <RecentExams exams={exams.data} loading={exams.isPending} />
        <div className="flex flex-col gap-5">
          <NeedsYou exams={exams.data ?? []} />
          <HealthCard />
        </div>
      </div>
    </TeacherShell>
  )
}

function LiveHero({ exam }: { exam: ExamSummary }) {
  const n = (state: keyof ExamSummary['states']) => exam.states[state] ?? 0
  const ready = Math.max(0, n('scored') - exam.needs_review)
  const parts = [
    { label: 'Coding', value: n('coding'), dot: 'bg-coding' },
    { label: 'Tests running', value: n('submitted'), dot: 'bg-running' },
    { label: 'In viva', value: n('viva'), dot: 'bg-viva' },
    { label: 'Ready to sign off', value: ready, dot: 'bg-ink' },
    { label: 'Needs you', value: exam.needs_review, dot: 'bg-flag' },
  ]
  const total = parts.reduce((sum, part) => sum + part.value, 0) || 1
  return (
    <section aria-label="Live now" className="flex flex-col gap-5 rounded-xl bg-white px-[26px] py-6 shadow-hero">
      <div className="flex flex-wrap items-start gap-4">
        <div className="flex flex-col gap-1">
          <span className="flex items-center gap-2 text-13 font-medium text-[#15803d]">
            <span className="size-[7px] animate-breathe rounded-full bg-pass" />
            Live now{exam.started_at && ` · started ${clockTime(exam.started_at)}`}
          </span>
          <h2 className="text-3xl font-semibold tracking-tight">{exam.title}</h2>
        </div>
        <Button className="ml-auto" asChild>
          <Link to={`${HOME.teacher}/exams/${exam.id}/live`}>
            Open live view
            <ArrowRight />
          </Link>
        </Button>
      </div>
      <dl className="flex flex-wrap gap-x-0 gap-y-3">
        {parts.map((part, i) => (
          <div key={part.label} className={cn('flex flex-col gap-0.5 pr-7', i > 0 && 'border-l border-line pl-5')}>
            <dd className="text-3xl font-semibold tracking-tight">{part.value}</dd>
            <dt className="flex items-center gap-1.5 text-13 text-tx2">
              <span className={cn('size-1.5 rounded-full', part.dot)} />
              {part.label}
            </dt>
          </div>
        ))}
      </dl>
      <div aria-hidden="true" className="flex h-1.5 gap-[3px]">
        {parts.map(
          (part) =>
            part.value > 0 && (
              <span key={part.label} className={cn('rounded-full', part.dot)} style={{ flexGrow: part.value / total }} />
            ),
        )}
      </div>
    </section>
  )
}

function FirstRun() {
  const steps = [
    { title: 'Add the students', text: 'Import the class from a CSV file; each gets a login.', to: 'students' },
    { title: 'Write a problem', text: 'A statement, your solution and the tests. Versions are made from it.', to: 'problems' },
    { title: 'Set up the exam', text: 'Pick the problem, the room and the seats, then start it.', to: 'exams/new' },
  ]
  return (
    <Panel className="grid gap-4 p-6 md:grid-cols-3">
      {steps.map((step, i) => (
        <Link key={step.to} to={`${HOME.teacher}/${step.to}`} className="flex flex-col gap-1.5 rounded-lg p-3 hover:bg-g2">
          <span className="grid size-7 place-items-center rounded-full bg-ink text-xs font-semibold text-white">{i + 1}</span>
          <span className="text-base font-semibold tracking-snug">{step.title}</span>
          <span className="text-13 text-tx2">{step.text}</span>
        </Link>
      ))}
    </Panel>
  )
}

function RecentExams({ exams, loading }: { exams?: ExamSummary[]; loading: boolean }) {
  return (
    <Panel aria-label="Exams">
      <div className="flex items-center px-[22px] pt-[18px] pb-3.5">
        <h2 className="text-lg font-semibold tracking-tight">Exams</h2>
        <Link to={`${HOME.teacher}/exams`} className="ml-auto text-13 font-medium text-link">
          All exams
        </Link>
      </div>
      {loading ? (
        <div className="m-[22px] mt-0 h-40 animate-pulse rounded-lg bg-g1" />
      ) : !exams?.length ? (
        <p className="px-[22px] pb-6 text-sm text-tx3">No exams yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-y border-line text-left text-xs text-tx3">
                <th className="py-2.5 pr-3.5 pl-[22px] font-semibold">Exam</th>
                <th className="px-3.5 font-semibold">Status</th>
                <th className="px-3.5 font-semibold">Date</th>
                <th className="pr-[22px]" />
              </tr>
            </thead>
            <tbody>
              {exams.slice(0, 6).map((exam) => {
                const phase = summaryPhase(exam)
                const to = `${HOME.teacher}/exams/${exam.id}`
                return (
                  <tr key={exam.id} className="border-b border-g1 last:border-0">
                    <td className="py-3 pr-3.5 pl-[22px]">
                      <Link to={to} className="font-semibold hover:underline">
                        {exam.title}
                      </Link>
                      <span className="block text-13 text-tx3">
                        {exam.problem_title} · {exam.students} students
                      </span>
                    </td>
                    <td className="px-3.5">
                      <PhasePill phase={phase}>
                        {phase === 'marking' && exam.needs_review > 0 ? `Marking · ${exam.needs_review} to score` : undefined}
                      </PhasePill>
                    </td>
                    <td className="px-3.5 whitespace-nowrap text-tx2">
                      {dayMonth(exam.started_at ?? exam.created_at)}
                    </td>
                    <td className="py-2.5 pr-[22px] text-right">
                      <Button variant="light" size="sm" asChild>
                        <Link to={to}>{phase === 'draft' ? 'Set up' : phase === 'live' ? 'Open' : 'Results'}</Link>
                      </Button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  )
}

/** Work waiting on the teacher: versions to review, marks to sign off, solutions to fix. */
function NeedsYou({ exams }: { exams: ExamSummary[] }) {
  const problems = useProblems()
  const items: { key: string; icon: ReactNode; tint: string; title: string; text: string; to: string; action: string }[] = []
  for (const exam of exams) {
    if (summaryPhase(exam) !== 'marking') continue
    const ready = Math.max(0, (exam.states.scored ?? 0) - exam.needs_review)
    if (exam.needs_review) {
      items.push({
        key: `score-${exam.id}`,
        icon: <Flag />,
        tint: 'bg-flag-tint text-flag',
        title: `${exam.needs_review} viva ${exam.needs_review === 1 ? 'answer' : 'answers'} to score`,
        text: exam.title,
        to: `${HOME.teacher}/exams/${exam.id}/results`,
        action: 'Score',
      })
    }
    if (ready) {
      items.push({
        key: `sign-${exam.id}`,
        icon: <Check />,
        tint: 'bg-running-tint text-running',
        title: `${ready} ${ready === 1 ? 'mark' : 'marks'} to sign off`,
        text: exam.title,
        to: `${HOME.teacher}/exams/${exam.id}/results`,
        action: 'Sign off',
      })
    }
  }
  for (const problem of problems.data ?? []) {
    if (problem.waiting) {
      items.push({
        key: `review-${problem.id}`,
        icon: <Sparkles />,
        tint: 'bg-viva-tint text-viva',
        title: `${problem.waiting} ${problem.waiting === 1 ? 'version' : 'versions'} to review`,
        text: `${problem.title} · ${problem.pool} ready`,
        to: `${HOME.teacher}/problems`,
        action: 'Review',
      })
    }
  }
  return (
    <Panel aria-label="Needs you">
      <div className="flex items-center px-[22px] pt-[18px] pb-3">
        <h2 className="text-lg font-semibold tracking-tight">Needs you</h2>
        {items.length > 0 && (
          <span className="ml-auto grid h-6 min-w-6 place-items-center rounded-full bg-ink px-2 text-xs font-semibold text-white">
            {items.length}
          </span>
        )}
      </div>
      {items.length === 0 ? (
        <p className="border-t border-g1 px-[22px] py-4 text-sm text-tx3">Nothing is waiting on you.</p>
      ) : (
        <ul>
          {items.map((item) => (
            <li key={item.key} className="flex items-center gap-3 border-t border-g1 px-[22px] py-3">
              <span className={cn('grid size-9 shrink-0 place-items-center rounded-md [&_svg]:size-4', item.tint)}>
                {item.icon}
              </span>
              <span className="flex min-w-0 flex-col leading-[18px]">
                <span className="text-sm font-semibold">{item.title}</span>
                <span className="truncate text-13 text-tx3">{item.text}</span>
              </span>
              <Button variant="light" size="sm" className="ml-auto" asChild>
                <Link to={item.to}>{item.action}</Link>
              </Button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  )
}
