import { AppShell } from '@/components/AppShell'
import { HealthCard } from '@/components/HealthCard'

export function StudentDashboard() {
  return (
    <AppShell role="Student">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Student dashboard</h1>
        <p className="mt-1 text-muted-foreground">
          Your exam, the code editor and the viva will appear here.
        </p>
      </div>
      <HealthCard />
    </AppShell>
  )
}
