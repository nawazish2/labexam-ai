import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { apiGet } from '@/lib/api'

interface ProblemRow {
  id: number
  title: string
  sample_tests: number
  hidden_tests: number
  submissions: number
}

export function ProblemList() {
  const problems = useQuery({
    queryKey: ['teacher-problems'],
    queryFn: () => apiGet<ProblemRow[]>('/teacher/problems'),
  })

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <div className="grid gap-1">
          <CardTitle>Problems</CardTitle>
          <CardDescription>Questions and their sample and hidden tests</CardDescription>
        </div>
        <Button asChild>
          <Link to="/teacher/problems/new">New problem</Link>
        </Button>
      </CardHeader>
      <CardContent>
        {problems.isError && <p className="text-sm text-destructive">{problems.error.message}</p>}
        <ul className="divide-y">
          {problems.data?.map((problem) => (
            <li key={problem.id} className="flex items-center justify-between gap-4 py-3">
              <Link to={`/teacher/problems/${problem.id}`} className="font-medium hover:underline">
                {problem.title}
              </Link>
              <span className="text-sm text-muted-foreground">
                {problem.hidden_tests === 0 ? (
                  <span className="text-amber-700">No hidden tests</span>
                ) : (
                  `${problem.sample_tests} sample · ${problem.hidden_tests} hidden`
                )}
                {' · '}
                {problem.submissions} submissions
              </span>
            </li>
          ))}
        </ul>
        {problems.data?.length === 0 && (
          <p className="text-sm text-muted-foreground">No problems yet.</p>
        )}
      </CardContent>
    </Card>
  )
}
