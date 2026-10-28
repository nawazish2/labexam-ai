import { Plus, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { Pill } from '@/components/Pill'
import { Note, Panel } from '@/components/Surface'
import { FilterChips, PageTitle, SearchBox } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { HOME } from '@/lib/auth'
import { dayOrToday } from '@/lib/format'
import { POOL_TARGET, type ProblemState, problemState } from '@/lib/problems'
import { type ProblemSummary, useProblems } from '@/lib/teacher'
import { cn } from '@/lib/utils'

type Filter = 'all' | ProblemState

export function ProblemsPage() {
  const problems = useProblems()
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')

  const all = problems.data ?? []
  const count = (state: ProblemState) => all.filter((problem) => problemState(problem) === state).length
  const needle = search.trim().toLowerCase()
  const shown = all.filter(
    (problem) =>
      (filter === 'all' || problemState(problem) === filter) && (!needle || problem.title.toLowerCase().includes(needle)),
  )

  return (
    <TeacherShell>
      <PageTitle
        title="Problems"
        sub={
          <span className="block max-w-[640px]">
            Each problem gets {POOL_TARGET - 5} to {POOL_TARGET} versions, so neighbours never share one. Only versions
            you approve, and that pass their own tests, are handed out.
          </span>
        }
        actions={
          <Button asChild>
            <Link to={`${HOME.teacher}/problems/new`}>
              <Plus />
              New problem
            </Link>
          </Button>
        }
      />

      {all.length > 0 && (
        <div className="flex flex-wrap items-center gap-3">
          <FilterChips<Filter>
            label="Show"
            value={filter}
            onChange={setFilter}
            chips={[
              { key: 'all', label: 'All', count: all.length },
              { key: 'ready', label: 'Ready', count: count('ready') },
              { key: 'review', label: 'To review', count: count('review') },
              { key: 'not_ready', label: 'Not ready', count: count('not_ready') },
            ]}
          />
          <SearchBox value={search} onChange={setSearch} placeholder="Search problems" className="w-full sm:ml-auto sm:w-[280px]" />
        </div>
      )}

      <Panel aria-label="Problems">
        {problems.isPending ? (
          <div className="m-[22px] h-48 animate-pulse rounded-lg bg-g1" />
        ) : problems.isError ? (
          <p className="p-[22px] text-sm text-fail">Couldn't load the problems: {problems.error.message}</p>
        ) : all.length === 0 ? (
          <div className="flex flex-col items-start gap-2 px-[22px] py-6">
            <p className="text-sm font-semibold">No problems yet</p>
            <p className="max-w-[560px] text-13 text-tx2">
              Write one with your solution and its tests. Once your solution passes them, the model can write versions
              of it for you to approve.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-left text-xs whitespace-nowrap text-tx3">
                  <th className="py-3 pr-3.5 pl-[22px] font-semibold">Problem</th>
                  <th className="px-3.5 font-semibold">Ready versions</th>
                  <th className="px-3.5 font-semibold">Waiting for review</th>
                  <th className="px-3.5 font-semibold">Your solution</th>
                  <th className="px-3.5 font-semibold">Updated</th>
                  <th className="pr-[22px]" />
                </tr>
              </thead>
              <tbody>
                {shown.map((problem) => (
                  <Row key={problem.id} problem={problem} />
                ))}
              </tbody>
            </table>
            {shown.length === 0 && <p className="px-[22px] py-5 text-13 text-tx3">No problem matches.</p>}
          </div>
        )}
      </Panel>

      <Note icon={<Sparkles className="size-4" />}>
        Versions are written by the local AI model on the lab server, then checked by running their own solution against
        their own tests. Nothing leaves the college.
      </Note>
    </TeacherShell>
  )
}

function Row({ problem }: { problem: ProblemSummary }) {
  const state = problemState(problem)
  const to = `${HOME.teacher}/problems/${problem.id}`
  const fill = Math.min(1, problem.pool / POOL_TARGET)
  return (
    <tr className="border-b border-g1 last:border-0">
      <td className="py-3 pr-3.5 pl-[22px]">
        <span className="flex items-center gap-3.5">
          <span
            aria-hidden="true"
            className={cn(
              'mono grid size-10 shrink-0 place-items-center rounded-md text-13 font-semibold',
              state === 'not_ready' ? 'bg-flag-tint text-[#c2410c]' : 'bg-g1 text-ink-2',
            )}
          >
            {monogram(problem.title)}
          </span>
          <span className="flex min-w-0 flex-col leading-5">
            <Link to={to} className="font-semibold whitespace-nowrap hover:underline">
              {problem.title}
            </Link>
            <span className="text-13 whitespace-nowrap text-tx3">
              {problem.language === 'sql' && 'SQL · '}
              {problem.data_files > 0 && `${problem.data_files} data ${problem.data_files === 1 ? 'file' : 'files'} · `}
              {problem.hidden_tests} hidden {problem.hidden_tests === 1 ? 'test' : 'tests'}
              {problem.exams > 0 && ` · used by ${problem.exams === 1 ? 'an exam' : `${problem.exams} exams`}`}
            </span>
          </span>
        </span>
      </td>
      <td className="px-3.5">
        <span className="flex items-center gap-2.5">
          <span className="h-1.5 w-[90px] overflow-hidden rounded-full bg-g1">
            <span
              className={cn('block h-full rounded-full', problem.pool >= POOL_TARGET - 5 ? 'bg-pass' : 'bg-running')}
              style={{ width: `${fill * 100}%` }}
            />
          </span>
          <span className="whitespace-nowrap tabular-nums">
            <b className="font-semibold">{problem.pool}</b> <span className="text-tx3">/ {POOL_TARGET}</span>
          </span>
        </span>
      </td>
      <td className="px-3.5 whitespace-nowrap">
        {problem.waiting > 0 ? <Pill tone="amber">{problem.waiting} to review</Pill> : <span className="text-tx3">None</span>}
      </td>
      <td className="px-3.5 whitespace-nowrap">
        {problem.check === null ? (
          <Pill tone="grey">Not checked</Pill>
        ) : problem.check.status === 'checking' ? (
          <Pill tone="grey">Checking…</Pill>
        ) : problem.check.status === 'passed' ? (
          <Pill tone="green">Passes all tests</Pill>
        ) : (
          <Pill tone="red">Fails its tests</Pill>
        )}
      </td>
      <td className="px-3.5 whitespace-nowrap text-tx2">{dayOrToday(problem.updated_at)}</td>
      <td className="py-2.5 pr-[22px] text-right">
        {state === 'not_ready' ? (
          <Button size="sm" asChild>
            <Link to={to}>Fix</Link>
          </Button>
        ) : (
          <Button size="sm" variant={state === 'review' ? 'default' : 'light'} asChild>
            <Link to={`${to}/versions`}>{state === 'review' ? 'Review' : 'Versions'}</Link>
          </Button>
        )}
      </td>
    </tr>
  )
}

/** Two letters for the problem's tile: the first letters of its first two words. */
function monogram(title: string): string {
  const words = title.split(/\s+/).filter((word) => /^\w/.test(word))
  return ((words[0]?.[0] ?? '') + (words[1]?.[0] ?? words[0]?.[1] ?? '')).toUpperCase() || '·'
}
