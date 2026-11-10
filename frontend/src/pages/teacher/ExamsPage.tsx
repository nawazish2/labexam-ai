import { ArrowRight, Check, Plus, ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { Note, Panel } from '@/components/Surface'
import { FilterChips, Lifecycle, PageTitle, PhasePill, SearchBox } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { HOME } from '@/lib/auth'
import { clockTime, countdown, dayMonth, marks } from '@/lib/format'
import { type ExamSummary, type Phase, PHASE_NAMES, summaryPhase, useExams } from '@/lib/teacher'

type Filter = 'all' | Phase

export function ExamsPage() {
  const exams = useExams()
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const all = (exams.data ?? []).map((exam) => ({ exam, phase: summaryPhase(exam) }))
  const count = (phase: Phase) => all.filter((item) => item.phase === phase).length
  const needle = search.trim().toLowerCase()
  const shown = all.filter(
    (item) =>
      (filter === 'all' || item.phase === filter) &&
      (!needle ||
        item.exam.title.toLowerCase().includes(needle) ||
        item.exam.problem_title.toLowerCase().includes(needle)),
  )

  return (
    <TeacherShell>
      <PageTitle
        title="Exams"
        sub="Each exam moves from draft to live to marking, and ends when you sign off every mark."
        actions={
          <Button asChild>
            <Link to={`${HOME.teacher}/exams/new`}>
              <Plus />
              New exam
            </Link>
          </Button>
        }
      />
      <div className="flex flex-wrap items-center gap-3">
        <FilterChips<Filter>
          label="Show exams"
          value={filter}
          onChange={setFilter}
          chips={[
            { key: 'all', label: 'All', count: all.length },
            ...(['draft', 'live', 'marking', 'signed_off'] as const).map((phase) => ({
              key: phase,
              label: PHASE_NAMES[phase],
              count: count(phase),
            })),
          ]}
        />
        <SearchBox value={search} onChange={setSearch} placeholder="Find an exam" className="ml-auto w-full sm:w-[260px]" />
      </div>

      {exams.isPending && <Panel className="h-72 animate-pulse" />}
      {exams.isError && (
        <Panel className="flex items-center gap-3 p-6 text-sm text-fail">
          Couldn't load the exams: {exams.error.message}
          <Button variant="light" size="sm" onClick={() => exams.refetch()}>
            Try again
          </Button>
        </Panel>
      )}
      {exams.data?.length === 0 && (
        <Panel className="flex flex-col items-start gap-3 p-8">
          <h2 className="text-lg font-semibold tracking-tight">No exams yet</h2>
          <p className="max-w-[520px] text-sm text-tx2">
            An exam takes a problem with approved versions, a room size and the students' seats. Each
            seat gets a version its neighbours don't have.
          </p>
          <Button asChild>
            <Link to={`${HOME.teacher}/exams/new`}>
              <Plus />
              New exam
            </Link>
          </Button>
        </Panel>
      )}
      {exams.data && exams.data.length > 0 && (
        <Panel aria-label="Exams">
          {shown.length === 0 ? (
            <p className="p-8 text-sm text-tx3">No exam matches.</p>
          ) : (
            <ul>
              {shown.map(({ exam, phase }) => (
                <ExamRow key={exam.id} exam={exam} phase={phase} />
              ))}
            </ul>
          )}
        </Panel>
      )}
      <Note icon={<ShieldCheck />}>
        Marks reach students only after you sign them off. Hints such as pastes or copy checks never
        change a mark.
      </Note>
    </TeacherShell>
  )
}

function ExamRow({ exam, phase }: { exam: ExamSummary; phase: Phase }) {
  const base = `${HOME.teacher}/exams/${exam.id}`
  const when = exam.started_at
    ? `${dayMonth(exam.started_at)} ${clockTime(exam.started_at)}`
    : `Made ${dayMonth(exam.created_at)}`
  const action = {
    draft: { label: 'Open setup', to: `${base}/setup`, dark: false },
    live: { label: 'Open live view', to: `${base}/live`, dark: true },
    marking: { label: 'Mark and sign off', to: `${base}/results`, dark: true },
    signed_off: { label: 'View results', to: `${base}/results`, dark: false },
  }[phase]

  return (
    <li className="grid grid-cols-1 items-center gap-x-6 gap-y-3 border-t border-line px-6 py-5 first:border-t-0 xl:grid-cols-[minmax(0,1.3fr)_300px_minmax(0,1fr)_170px]">
      <div className="flex min-w-0 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2.5">
          <Link to={action.to} className="truncate text-base font-semibold tracking-snug hover:underline">
            {exam.title}
          </Link>
          {phase === 'live' ? <LivePill endsAt={exam.ends_at} /> : <PhasePill phase={phase} />}
        </div>
        <span className="truncate text-13 text-tx3">
          {when} · {exam.students} students · {exam.problem_title}
        </span>
      </div>
      <Lifecycle phase={phase} />
      <Facts exam={exam} phase={phase} />
      <Button variant={action.dark ? 'default' : 'light'} asChild className="justify-self-start xl:justify-self-end">
        <Link to={action.to}>
          {action.label}
          {action.dark && <ArrowRight />}
        </Link>
      </Button>
    </li>
  )
}

function LivePill({ endsAt }: { endsAt: string | null }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const left = endsAt ? Math.max(0, Math.floor((new Date(endsAt).getTime() - now) / 1000)) : null
  return <PhasePill phase="live">{left !== null ? `Live · ${countdown(left)} left` : 'Live'}</PhasePill>
}

function Facts({ exam, phase }: { exam: ExamSummary; phase: Phase }) {
  const n = (state: keyof ExamSummary['states']) => exam.states[state] ?? 0
  const fact = (value: number | string, text: string, flag = false) => (
    <span key={text} className={flag ? 'text-[#c2410c]' : undefined}>
      <b className={flag ? 'font-semibold' : 'font-semibold text-ink'}>{value}</b> {text}
    </span>
  )
  const tick = (text: string, ok: boolean) => (
    <span key={text} className="flex items-center gap-1.5">
      {ok ? <Check className="size-3.5 text-pass" strokeWidth={2.5} /> : <span className="size-1.5 rounded-full bg-line2" />}
      {text}
    </span>
  )
  const facts = {
    draft: [
      tick(exam.students ? `${exam.variants} versions handed out` : 'No seats planned yet', exam.students > 0),
      tick(`${exam.students} seats planned`, exam.students > 0),
      tick(exam.viva_marks ? 'Viva on' : 'No viva', exam.viva_marks > 0),
    ],
    live: [
      fact(n('coding'), 'coding'),
      fact(n('submitted'), 'tests running'),
      fact(n('viva'), 'in viva'),
      exam.needs_review > 0 && fact(exam.needs_review, 'need you', true),
    ],
    marking: [
      exam.needs_review > 0 && fact(exam.needs_review, 'need your score', true),
      fact(n('scored') - exam.needs_review, 'ready to sign off'),
      fact(n('finalised'), 'signed off'),
      n('viva') + n('submitted') > 0 && fact(n('viva') + n('submitted'), 'still in the viva'),
    ],
    signed_off: [
      exam.average !== null && (
        <span key="average">
          Average <b className="font-semibold text-ink">{marks(exam.average)} / {exam.test_marks + exam.viva_marks}</b>
        </span>
      ),
      <span key="seen">Students can see their marks</span>,
    ],
  }[phase]
  return <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-13 text-tx2">{facts}</div>
}
