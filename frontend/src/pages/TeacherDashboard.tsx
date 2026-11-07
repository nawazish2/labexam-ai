import { AppShell } from '@/components/AppShell'
import { HealthCard } from '@/components/HealthCard'
import { ProblemList } from '@/components/ProblemList'

export function TeacherDashboard() {
  return (
    <AppShell role="Teacher">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Teacher dashboard</h1>
        <p className="mt-1 text-muted-foreground">
          Problems, variant review, live exams and results will appear here.
        </p>
      </div>
      <ProblemList />
      <HealthCard />
    </AppShell>
  )
}
