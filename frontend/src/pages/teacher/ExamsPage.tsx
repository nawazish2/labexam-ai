// Every exam (docs/design/screens/Exams.dc.html): a draft being set up, one running now, one
// being marked, and those whose marks are confirmed. Each row opens the tab that fits.

import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { Button, Chip, ChipGroup, StatePanel, Table, Td, TextField, Th } from '@/components/paper'
import { TeacherPage } from '@/components/teacher/Paper'
import { HOME } from '@/lib/auth'
import { clockTime, count as counted, countdown, dayMonth, marks } from '@/lib/format'
import { type ExamSummary, type Phase, questionCount, summaryPhase, useExams } from '@/lib/teacher'

type Filter = 'all' | Phase

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'draft', label: 'Drafts' },
  { key: 'live', label: 'Live' },
  { key: 'marking', label: 'Marking' },
  { key: 'signed_off', label: 'Confirmed' },
]

const STATUS: Record<Phase, string> = {
  draft: 'Draft',
  live: 'Live',
  marking: 'Marking',
  signed_off: 'Confirmed',
}

export function ExamsPage() {
  const exams = useExams()
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const all = (exams.data ?? []).map((exam) => ({ exam, phase: summaryPhase(exam) }))
  const count = (key: Filter) => (key === 'all' ? all.length : all.filter((item) => item.phase === key).length)
  const needle = search.trim().toLowerCase()
  const shown = all.filter(
    (item) =>
      (filter === 'all' || item.phase === filter) &&
      (!needle || item.exam.title.toLowerCase().includes(needle) || item.exam.problem_titles.some((t) => t.toLowerCase().includes(needle))),
  )
  const schedule = (
    <Button asChild>
      <Link to={`${HOME.teacher}/exams/new`}>Set up an exam</Link>
    </Button>
  )

  return (
    <TeacherPage>
      <div className="flex flex-wrap items-end gap-x-7 gap-y-4 pt-7 pb-6">
        <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-2">
          <span className="paper-cap">All exams</span>
          <h1 className="m-0 text-[46px] leading-[1.08] font-medium tracking-[-0.025em]">Exams</h1>
          <p className="m-0 max-w-[680px] text-[19px] leading-normal text-muted">
            Each exam goes from draft to live to marking, and ends when you confirm every mark.
          </p>
        </div>
        {all.length > 0 && schedule}
      </div>

      {exams.isPending ? (
        <StatePanel kind="loading" title="Loading exams…" />
      ) : exams.isError ? (
        <StatePanel kind="error" title="Couldn’t load the exams." action={<Button onClick={() => exams.refetch()}>Try again</Button>}>
          {exams.error.message}
        </StatePanel>
      ) : all.length === 0 ? (
        <StatePanel kind="empty" title="No exams yet." action={schedule}>
          Set up your first practical. You’ll need a class list and a problem with approved variants.
        </StatePanel>
      ) : (
        <div className="flex flex-col gap-3 pb-14">
          <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
            <div className="flex flex-col gap-2">
              <span className="paper-cap">Show</span>
              <ChipGroup label="Show exams">
                {FILTERS.map(({ key, label }) => (
                  <Chip key={key} label={label} count={count(key)} selected={filter === key} onClick={() => setFilter(key)} />
                ))}
              </ChipGroup>
            </div>
            <div className="flex-1" />
            <TextField
              label="Find"
              type="search"
              value={search}
              placeholder="Exam or problem"
              onChange={(event) => setSearch(event.target.value)}
              wrapperClassName="w-full sm:w-[280px]"
            />
          </div>
          <Table label="Exams">
            <thead>
              <tr>
                <Th>Date</Th>
                <Th>Exam</Th>
                <Th>Questions</Th>
                <Th className="text-right">Students</Th>
                <Th>Status</Th>
                <Th>Where it is</Th>
                <Th>
                  <span className="sr-only">Open</span>
                </Th>
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 ? (
                <tr>
                  <Td colSpan={7} className="text-muted italic">
                    {needle ? `No exam matches “${search.trim()}”.` : `No ${STATUS[filter as Phase]?.toLowerCase() ?? ''} exams.`}
                  </Td>
                </tr>
              ) : (
                shown.map(({ exam, phase }) => <ExamRow key={exam.id} exam={exam} phase={phase} />)
              )}
            </tbody>
          </Table>
          <p className="m-0 text-base text-muted">
            Marks reach students only after you confirm them. Hints such as pastes or the copy check never change a mark.
          </p>
        </div>
      )}
    </TeacherPage>
  )
}

function ExamRow({ exam, phase }: { exam: ExamSummary; phase: Phase }) {
  const base = `${HOME.teacher}/exams/${exam.id}`
  const action = {
    draft: { label: 'Set up', to: `${base}/setup` },
    live: { label: 'Open the desk', to: `${base}/live` },
    marking: { label: 'Confirm marks', to: `${base}/results` },
    signed_off: { label: 'Results', to: `${base}/results` },
  }[phase]
  return (
    <tr>
      <Td mono>
        {exam.started_at ? (
          <>
            {dayMonth(exam.started_at)} <span className="text-muted">{clockTime(exam.started_at)}</span>
          </>
        ) : (
          <span className="text-muted">Not started</span>
        )}
      </Td>
      {/* Titles wrap rather than being cut short; the question names are on hover */}
      <Td className="font-medium whitespace-normal">
        <Link to={action.to} className="block min-w-[180px]">
          {exam.title}
        </Link>
      </Td>
      <Td className="text-ink-2" title={exam.problem_titles.join(', ')}>
        {questionCount(exam.problem_titles)}
      </Td>
      <Td mono className="text-right">
        {exam.students}
      </Td>
      <Td>
        <span className="font-mono text-13 font-semibold tracking-[0.08em] uppercase">
          {phase === 'live' ? <LiveStatus endsAt={exam.ends_at} /> : STATUS[phase]}
        </span>
      </Td>
      <Td className="min-w-[220px] text-base whitespace-normal text-ink-2">
        <Facts exam={exam} phase={phase} />
      </Td>
      <Td className="text-right">
        <Button asChild variant={phase === 'live' || phase === 'marking' ? 'primary' : 'secondary'} size="sm">
          <Link to={action.to}>{action.label}</Link>
        </Button>
      </Td>
    </tr>
  )
}

function LiveStatus({ endsAt }: { endsAt: string | null }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const left = endsAt ? Math.max(0, Math.floor((new Date(endsAt).getTime() - now) / 1000)) : null
  return left !== null ? `Live · ${countdown(left)}` : 'Live'
}

/** One short line on where the exam is: what the teacher would look at first */
function Facts({ exam, phase }: { exam: ExamSummary; phase: Phase }) {
  const n = (state: keyof ExamSummary['states']) => exam.states[state] ?? 0
  if (phase === 'draft') {
    return exam.students ? `${counted(exam.students, 'seat')} planned · ${counted(exam.variants, 'variant')}` : 'No seats planned yet'
  }
  if (phase === 'live') {
    return `${n('coding')} writing · ${n('submitted') + n('viva')} in viva · ${n('scored') + n('finalised')} done`
  }
  if (phase === 'marking') {
    const ready = n('scored') - exam.needs_review
    const parts = [
      exam.needs_review > 0 && `${exam.needs_review} need your score`,
      `${ready} ready to confirm`,
      `${n('finalised')} confirmed`,
    ].filter(Boolean)
    return parts.join(' · ')
  }
  return exam.average !== null ? `Average ${marks(exam.average)} / ${exam.test_marks + exam.viva_marks}` : 'Marks confirmed'
}
