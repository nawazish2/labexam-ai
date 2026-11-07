import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'

import { AppShell } from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { apiDelete, apiGet, apiPatch, apiPost } from '@/lib/api'

interface Case {
  id: number
  position: number
  stdin: string
  expected_stdout: string
  is_sample: boolean
}

interface ProblemAdmin {
  id: number
  title: string
  statement: string
  time_limit_ms: number
  memory_limit_mb: number
  locked: boolean
  tests: Case[]
}

const field =
  'w-full rounded-md border bg-background px-3 py-2 text-sm shadow-xs outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60'

// Keeps the cached problem and the dashboard list in step with what the API returned
function useStore() {
  const queryClient = useQueryClient()
  return (problem: ProblemAdmin) => {
    queryClient.setQueryData(['teacher-problem', String(problem.id)], problem)
    queryClient.invalidateQueries({ queryKey: ['teacher-problems'] })
  }
}

function TestCard({ problem, test }: { problem: ProblemAdmin; test: Case }) {
  const store = useStore()
  const [stdin, setStdin] = useState(test.stdin)
  const [expected, setExpected] = useState(test.expected_stdout)
  const [isSample, setIsSample] = useState(test.is_sample)
  const base = `/teacher/problems/${problem.id}/tests/${test.id}`
  const save = useMutation({
    mutationFn: () =>
      apiPatch<ProblemAdmin>(base, { stdin, expected_stdout: expected, is_sample: isSample }),
    onSuccess: store,
  })
  const remove = useMutation({ mutationFn: () => apiDelete<ProblemAdmin>(base), onSuccess: store })

  return (
    <div className="grid gap-3 rounded-lg border p-4">
      <div className="flex items-center justify-between">
        <span className="font-medium">
          Test {test.position}{' '}
          <span
            className={`ml-2 rounded px-1.5 py-0.5 text-xs text-white ${
              test.is_sample ? 'bg-green-700' : 'bg-neutral-700'
            }`}
          >
            {test.is_sample ? 'Sample' : 'Hidden'}
          </span>
        </span>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={isSample}
            disabled={problem.locked}
            onChange={(event) => setIsSample(event.target.checked)}
          />
          Sample
        </label>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="grid gap-1">
          <Label htmlFor={`stdin-${test.id}`}>Input</Label>
          <textarea
            id={`stdin-${test.id}`}
            rows={3}
            spellCheck={false}
            className={`${field} font-mono`}
            value={stdin}
            disabled={problem.locked}
            onChange={(event) => setStdin(event.target.value)}
          />
        </div>
        <div className="grid gap-1">
          <Label htmlFor={`expected-${test.id}`}>Expected output</Label>
          <textarea
            id={`expected-${test.id}`}
            rows={3}
            spellCheck={false}
            className={`${field} font-mono`}
            value={expected}
            disabled={problem.locked}
            onChange={(event) => setExpected(event.target.value)}
          />
        </div>
      </div>
      <div className="flex gap-2">
        <Button size="sm" onClick={() => save.mutate()} disabled={problem.locked || save.isPending}>
          Save test
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={() => remove.mutate()}
          disabled={problem.locked || remove.isPending}
        >
          Delete test
        </Button>
      </div>
      {(save.isError || remove.isError) && (
        <p className="text-sm text-destructive">{(save.error ?? remove.error)?.message}</p>
      )}
    </div>
  )
}

function ProblemForm({ problem }: { problem?: ProblemAdmin }) {
  const navigate = useNavigate()
  const store = useStore()
  const [title, setTitle] = useState(problem?.title ?? '')
  const [statement, setStatement] = useState(problem?.statement ?? '')
  const [timeLimit, setTimeLimit] = useState(problem?.time_limit_ms ?? 2000)
  const [memoryLimit, setMemoryLimit] = useState(problem?.memory_limit_mb ?? 256)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const locked = problem?.locked ?? false

  const save = useMutation({
    mutationFn: () =>
      problem
        ? apiPatch<ProblemAdmin>(`/teacher/problems/${problem.id}`, {
            title,
            statement,
            ...(locked ? {} : { time_limit_ms: timeLimit, memory_limit_mb: memoryLimit }),
          })
        : apiPost<ProblemAdmin>('/teacher/problems', {
            title,
            statement,
            time_limit_ms: timeLimit,
            memory_limit_mb: memoryLimit,
          }),
    onSuccess: (saved) => {
      store(saved)
      if (!problem) navigate(`/teacher/problems/${saved.id}`, { replace: true })
    },
  })
  const remove = useMutation({
    mutationFn: () => apiDelete<void>(`/teacher/problems/${problem?.id}`),
    onSuccess: () => navigate('/teacher'),
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>{problem ? 'Problem' : 'New problem'}</CardTitle>
        <CardDescription>The statement is what the student reads.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid gap-2">
          <Label htmlFor="title">Title</Label>
          <Input id="title" value={title} onChange={(event) => setTitle(event.target.value)} />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="statement">Statement</Label>
          <textarea
            id="statement"
            rows={5}
            className={field}
            value={statement}
            onChange={(event) => setStatement(event.target.value)}
          />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="grid gap-2">
            <Label htmlFor="time">Time limit (ms, 100 to 10000)</Label>
            <Input
              id="time"
              type="number"
              value={timeLimit}
              disabled={locked}
              onChange={(event) => setTimeLimit(Number(event.target.value))}
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="memory">Memory limit (MB, 16 to 1024)</Label>
            <Input
              id="memory"
              type="number"
              value={memoryLimit}
              disabled={locked}
              onChange={(event) => setMemoryLimit(Number(event.target.value))}
            />
          </div>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => save.mutate()} disabled={save.isPending}>
            {problem ? 'Save problem' : 'Create problem'}
          </Button>
          {problem && !locked && !confirmDelete && (
            <Button variant="outline" onClick={() => setConfirmDelete(true)}>
              Delete problem
            </Button>
          )}
          {confirmDelete && (
            <Button variant="destructive" onClick={() => remove.mutate()}>
              Confirm delete
            </Button>
          )}
        </div>
        {save.isSuccess && problem && <p className="text-sm text-muted-foreground">Saved.</p>}
        {(save.isError || remove.isError) && (
          <p className="text-sm text-destructive">{(save.error ?? remove.error)?.message}</p>
        )}
      </CardContent>
    </Card>
  )
}

function Tests({ problem }: { problem: ProblemAdmin }) {
  const store = useStore()
  const add = useMutation({
    mutationFn: () =>
      apiPost<ProblemAdmin>(`/teacher/problems/${problem.id}/tests`, {
        stdin: '',
        expected_stdout: '',
        is_sample: false,
      }),
    onSuccess: store,
  })
  const hidden = problem.tests.filter((test) => !test.is_sample).length

  return (
    <Card>
      <CardHeader>
        <CardTitle>Tests</CardTitle>
        <CardDescription>
          Students see sample tests in full. Hidden tests show only pass or fail.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {problem.locked && (
          <p className="rounded-md border border-amber-600 p-3 text-sm text-amber-800">
            Locked: this problem has submissions. You can still edit the title and the statement.
          </p>
        )}
        {hidden === 0 && (
          <p className="text-sm text-amber-700">
            No hidden tests. Every student gets 0 marks until you add one.
          </p>
        )}
        {problem.tests.map((test) => (
          <TestCard key={test.id} problem={problem} test={test} />
        ))}
        <div>
          <Button onClick={() => add.mutate()} disabled={problem.locked || add.isPending}>
            Add test
          </Button>
        </div>
        {add.isError && <p className="text-sm text-destructive">{add.error.message}</p>}
      </CardContent>
    </Card>
  )
}

export function ProblemEditor() {
  const { id } = useParams()
  const isNew = id === 'new'
  const problem = useQuery({
    queryKey: ['teacher-problem', id],
    queryFn: () => apiGet<ProblemAdmin>(`/teacher/problems/${id}`),
    enabled: !isNew,
  })

  return (
    <AppShell role="Teacher">
      <Button variant="ghost" size="sm" className="justify-self-start" asChild>
        <Link to="/teacher">Back to problems</Link>
      </Button>
      {isNew && <ProblemForm />}
      {problem.isError && <p className="text-destructive">{problem.error.message}</p>}
      {problem.data && (
        <>
          <ProblemForm key={problem.data.id} problem={problem.data} />
          <Tests problem={problem.data} />
        </>
      )}
    </AppShell>
  )
}
