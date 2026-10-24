import { BookOpen, Grid3x3, type LucideIcon, Shuffle } from 'lucide-react'
import { useState } from 'react'

import { AppShell, PageIntro } from '@/components/AppShell'
import { HealthCard } from '@/components/HealthCard'
import { useUser } from '@/lib/auth'

const SETUP: { icon: LucideIcon; title: string; text: string }[] = [
  {
    icon: BookOpen,
    title: 'Add a problem',
    text: 'Write the base problem, its solution and a few tests.',
  },
  {
    icon: Shuffle,
    title: 'Review the variants',
    text: 'Approve 10 to 15 versions, each one checked against its own tests.',
  },
  {
    icon: Grid3x3,
    title: 'Set up the exam',
    text: 'Pick the time, the batch and the seat plan.',
  },
]

function greeting(hour: number): string {
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

export function TeacherDashboard() {
  const user = useUser()
  // Read once when the page opens, so a re-render never changes the greeting under the user
  const [now] = useState(() => new Date())
  const today = now.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })

  return (
    <AppShell>
      <PageIntro title={`${greeting(now.getHours())}, ${user.name}`} text={today} />
      <div className="grid items-start gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border bg-card p-6 shadow-xs lg:col-span-2">
          <h2 className="font-semibold">Get your first exam ready</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Three steps, done once for each practical.
          </p>
          <ol className="mt-5 divide-y">
            {SETUP.map(({ icon: Icon, title, text }, index) => (
              <li key={title} className="flex items-center gap-4 py-4">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand-soft-foreground">
                  <Icon className="size-5" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="font-medium">
                    <span className="mr-2 font-mono text-xs text-muted-foreground">
                      {index + 1}
                    </span>
                    {title}
                  </div>
                  <p className="text-sm text-muted-foreground">{text}</p>
                </div>
                <span className="hidden rounded-full border px-2.5 py-0.5 text-xs text-muted-foreground sm:inline">
                  Not started
                </span>
              </li>
            ))}
          </ol>
        </section>
        <HealthCard />
      </div>
    </AppShell>
  )
}
