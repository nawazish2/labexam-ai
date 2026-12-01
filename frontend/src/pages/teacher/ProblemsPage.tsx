// The problem bank (docs/design/screens/Problems.dc.html). Each problem is a base question with
// the teacher's solution and tests; its variants are what students get. A problem is ready once
// enough variants are approved and pass their own tests.

import { Fragment, useState } from 'react'
import { Link } from 'react-router'

import { Button, Chip, ChipGroup, StatePanel, Table, Td, TextField, Th } from '@/components/paper'
import { TeacherPage } from '@/components/teacher/Paper'
import { HOME } from '@/lib/auth'
import { POOL_MIN, type ProblemState, problemState } from '@/lib/problems'
import { type ProblemSummary, useProblems } from '@/lib/teacher'

type Filter = 'all' | ProblemState

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'review', label: 'To review' },
  { key: 'ready', label: 'Ready' },
  { key: 'not_ready', label: 'Not ready' },
]

export function ProblemsPage() {
  const problems = useProblems()
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')

  const all = problems.data ?? []
  const count = (key: Filter) => (key === 'all' ? all.length : all.filter((problem) => problemState(problem) === key).length)
  const needle = search.trim().toLowerCase()
  const shown = all.filter(
    (problem) => (filter === 'all' || problemState(problem) === filter) && (!needle || problem.title.toLowerCase().includes(needle)),
  )
  const write = (
    <Button asChild>
      <Link to={`${HOME.teacher}/problems/new`}>Write a problem</Link>
    </Button>
  )

  return (
    <TeacherPage>
      <div className="flex flex-wrap items-end gap-x-7 gap-y-4 pt-7 pb-6">
        <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-2">
          <span className="paper-cap">Problem bank</span>
          <h1 className="m-0 text-[46px] leading-[1.08] font-medium tracking-[-0.025em]">Problems</h1>
          <p className="m-0 max-w-[680px] text-[19px] leading-normal text-muted">
            {POOL_MIN} variants are enough to keep every student’s eight neighbours on different ones; more make it
            harder to copy from further away. Only variants you approve, and that pass their own tests, are handed out.
          </p>
        </div>
        {all.length > 0 && write}
      </div>

      {problems.isPending ? (
        <StatePanel kind="loading" title="Loading problems…" />
      ) : problems.isError ? (
        <StatePanel kind="error" title="Couldn’t load the problems." action={<Button onClick={() => problems.refetch()}>Try again</Button>}>
          {problems.error.message}
        </StatePanel>
      ) : all.length === 0 ? (
        <StatePanel kind="empty" title="No problems yet." action={write}>
          Write a base problem with your solution and its tests. Once your solution passes them, the AI drafts variants
          for you to approve.
        </StatePanel>
      ) : (
        <div className="flex flex-col gap-3 pb-14">
          <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
            <div className="flex flex-col gap-2">
              <span className="paper-cap">Show</span>
              <ChipGroup label="Show">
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
              placeholder="Problem title"
              onChange={(event) => setSearch(event.target.value)}
              wrapperClassName="w-full sm:w-[280px]"
            />
          </div>
          <Table label="Problems">
            <thead>
              <tr>
                <Th>Problem</Th>
                <Th>Type</Th>
                <Th className="text-right">Hidden tests</Th>
                <Th className="text-right">Variants ready</Th>
                <Th>Your solution</Th>
                <Th>
                  <span className="sr-only">Actions</span>
                </Th>
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 ? (
                <tr>
                  <Td colSpan={6}>
                    <span className="flex flex-wrap items-center gap-4">
                      <span className="text-muted italic">No problems match.</span>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          setFilter('all')
                          setSearch('')
                        }}
                      >
                        Clear filters
                      </Button>
                    </span>
                  </Td>
                </tr>
              ) : (
                bySubject(shown).map(([subject, group]) => (
                  <Fragment key={subject ?? ''}>
                    {subject !== null && (
                      <tr>
                        <th colSpan={6} scope="colgroup" className="border-b border-ink px-3 pt-6 pb-2 text-left text-[21px] font-semibold">
                          {subject}
                        </th>
                      </tr>
                    )}
                    {group.map(({ problem, name }) => (
                      <Row key={problem.id} problem={problem} name={name} />
                    ))}
                  </Fragment>
                ))
              )}
            </tbody>
          </Table>
          <p className="m-0 text-base text-muted">
            The AI drafts variants; each one is checked by running its own solution against its own tests before you
            approve it.
          </p>
        </div>
      )}
    </TeacherPage>
  )
}

/** "DBMS: SQL: joins" → subject "DBMS", name "SQL: joins". Titles without a subject stay whole. */
function splitTitle(title: string): { subject: string | null; name: string } {
  const match = /^([A-Za-z][\w &+.-]{0,15}):\s+(.+)$/.exec(title)
  return match ? { subject: match[1], name: match[2] } : { subject: null, name: title }
}

/** Problems grouped under their subject, in first-seen order. One subject or none: a single unnamed group. */
function bySubject(problems: ProblemSummary[]): [string | null, { problem: ProblemSummary; name: string }[]][] {
  const split = problems.map((problem) => ({ problem, ...splitTitle(problem.title) }))
  const subjects = new Set(split.map((row) => row.subject))
  if (subjects.size < 2 || subjects.has(null)) {
    return [[null, split.map(({ problem }) => ({ problem, name: problem.title }))]]
  }
  const groups = new Map<string, { problem: ProblemSummary; name: string }[]>()
  for (const { problem, subject, name } of split) {
    groups.set(subject!, [...(groups.get(subject!) ?? []), { problem, name }])
  }
  return [...groups]
}

function Row({ problem, name }: { problem: ProblemSummary; name: string }) {
  const state = problemState(problem)
  const to = `${HOME.teacher}/problems/${problem.id}`
  return (
    <tr>
      <Td>
        <span className="flex flex-col">
          <Link to={to} className="block max-w-[340px] font-medium text-pretty" title={problem.title}>
            {name}
          </Link>
          {problem.exams > 0 && (
            <span className="text-base text-muted">used by {problem.exams === 1 ? 'one exam' : `${problem.exams} exams`}</span>
          )}
        </span>
      </Td>
      <Td className="text-ink-2">
        {problem.language === 'sql' ? 'SQL' : 'Code'}
        {problem.data_files > 0 && ` · ${problem.data_files} ${problem.data_files === 1 ? 'file' : 'files'}`}
      </Td>
      <Td mono className="text-right">
        {problem.hidden_tests}
      </Td>
      <Td mono className="text-right">
        {problem.pool}
        {problem.pool < POOL_MIN && <span className="block font-serif text-base text-ink-2">needs {POOL_MIN}</span>}
        {problem.waiting > 0 && <span className="block font-serif text-base text-ink-2">{problem.waiting} to review</span>}
      </Td>
      <Td className="text-ink-2">
        {problem.check === null
          ? 'Not checked'
          : problem.check.status === 'checking'
            ? 'Checking…'
            : problem.check.status === 'passed'
              ? 'Passes its tests'
              : <span className="font-semibold text-ink">Fails its tests</span>}
      </Td>
      <Td className="text-right">
        <span className="inline-flex gap-1">
          <Button asChild variant="text" size="sm">
            <Link to={to}>{state === 'not_ready' && problem.check?.status !== 'passed' ? 'Fix' : 'Edit'}</Link>
          </Button>
          <Button asChild variant="text" size="sm">
            <Link to={`${to}/versions`}>{state === 'review' ? 'Review variants' : 'Variants'}</Link>
          </Button>
        </span>
      </Td>
    </tr>
  )
}
