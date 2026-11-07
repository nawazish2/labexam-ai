import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { AppShell } from '@/components/AppShell'
import { HealthCard } from '@/components/HealthCard'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { apiGet, apiPost } from '@/lib/api'

interface ProblemItem {
  id: number
  title: string
}

interface ProblemDetail extends ProblemItem {
  statement: string
  samples: { stdin: string; expected_stdout: string }[]
}

interface TestResult {
  position: number
  is_sample: boolean
  passed: boolean
  status: string
  stdin: string | null
  expected_stdout: string | null
  stdout: string | null
}

interface Submission {
  id: number
  status: 'pending' | 'running' | 'done' | 'failed'
  marks: number | null
  tests_passed: number | null
  tests_total: number | null
  compile_error: string | null
  tests: TestResult[]
}

const LANGUAGES = [
  { value: 'python', label: 'Python' },
  { value: 'cpp', label: 'C++' },
  { value: 'java', label: 'Java' },
  { value: 'c', label: 'C' },
]

const field =
  'w-full rounded-md border bg-background px-3 py-2 text-sm shadow-xs outline-none focus-visible:ring-2 focus-visible:ring-ring'

function Result({ submission }: { submission: Submission }) {
  if (submission.status === 'failed') {
    return <p className="text-destructive">Needs teacher review. Your code was saved.</p>
  }
  if (submission.status !== 'done') {
    return <p className="text-muted-foreground">Grading…</p>
  }
  return (
    <div className="grid gap-3">
      <p className="text-xl font-semibold">
        Marks {submission.marks}%{' '}
        <span className="text-sm font-normal text-muted-foreground">
          · {submission.tests_passed} of {submission.tests_total} tests
        </span>
      </p>
      {submission.compile_error && (
        <pre className="overflow-x-auto rounded-md bg-muted p-3 text-xs">
          {submission.compile_error}
        </pre>
      )}
      <div className="flex flex-wrap gap-2">
        {submission.tests.map((test) => (
          <span
            key={test.position}
            title={test.is_sample ? 'Sample test' : 'Hidden test'}
            className={`flex size-8 items-center justify-center rounded-md text-sm text-white ${
              test.passed ? 'bg-green-700' : 'bg-red-700'
            }`}
          >
            {test.position}
          </span>
        ))}
      </div>
      {submission.tests
        .filter((test) => test.is_sample && !test.passed)
        .map((test) => (
          <pre key={test.position} className="overflow-x-auto rounded-md bg-muted p-3 text-xs">
            {`Sample ${test.position} (${test.status})\ninput:    ${test.stdin}expected: ${test.expected_stdout}got:      ${test.stdout}`}
          </pre>
        ))}
      <p className="text-sm text-muted-foreground">Input and output of hidden tests stay hidden.</p>
    </div>
  )
}

export function StudentDashboard() {
  const [problemId, setProblemId] = useState<number | null>(null)
  const [language, setLanguage] = useState('python')
  const [source, setSource] = useState('')
  const [submissionId, setSubmissionId] = useState<number | null>(null)

  const problems = useQuery({
    queryKey: ['problems'],
    queryFn: () => apiGet<ProblemItem[]>('/problems'),
  })
  const selected = problemId ?? problems.data?.[0]?.id ?? null
  const problem = useQuery({
    queryKey: ['problem', selected],
    queryFn: () => apiGet<ProblemDetail>(`/problems/${selected}`),
    enabled: selected !== null,
  })
  const submit = useMutation({
    mutationFn: () =>
      apiPost<Submission>('/submissions', { problem_id: selected, language, source }),
    onSuccess: (created) => setSubmissionId(created.id),
  })
  // Poll until the grader finishes
  const submission = useQuery({
    queryKey: ['submission', submissionId],
    queryFn: () => apiGet<Submission>(`/submissions/${submissionId}`),
    enabled: submissionId !== null,
    refetchInterval: (query) =>
      query.state.data?.status === 'done' || query.state.data?.status === 'failed' ? false : 1000,
  })

  return (
    <AppShell role="Student">
      <Card>
        <CardHeader>
          <CardTitle>{problem.data?.title ?? 'Problem'}</CardTitle>
          <CardDescription>{problem.data?.statement}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          {(problems.data?.length ?? 0) > 1 && (
            <select
              aria-label="Problem"
              className={field}
              value={selected ?? ''}
              onChange={(event) => setProblemId(Number(event.target.value))}
            >
              {problems.data?.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.title}
                </option>
              ))}
            </select>
          )}
          {problem.data?.samples.map((sample, index) => (
            <pre key={index} className="overflow-x-auto rounded-md bg-muted p-3 text-xs">
              {`Sample ${index + 1}\ninput:  ${sample.stdin}output: ${sample.expected_stdout}`}
            </pre>
          ))}
          <div className="grid gap-2">
            <Label htmlFor="language">Language</Label>
            <select
              id="language"
              className={field}
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
            >
              {LANGUAGES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="source">Your code</Label>
            <textarea
              id="source"
              rows={12}
              spellCheck={false}
              className={`${field} font-mono`}
              value={source}
              onChange={(event) => setSource(event.target.value)}
            />
          </div>
          <div>
            <Button
              onClick={() => submit.mutate()}
              disabled={submit.isPending || selected === null || source.trim() === ''}
            >
              Submit
            </Button>
          </div>
          {submit.isError && <p className="text-sm text-destructive">{submit.error.message}</p>}
          {submission.data && <Result submission={submission.data} />}
        </CardContent>
      </Card>
      <HealthCard />
    </AppShell>
  )
}
