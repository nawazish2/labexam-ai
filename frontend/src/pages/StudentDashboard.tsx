import { CalendarClock, type LucideIcon, Mic, Monitor, ShieldCheck } from 'lucide-react'

import { AppShell, PageIntro } from '@/components/AppShell'
import { useUser } from '@/lib/auth'

const BEFORE_THE_EXAM: { icon: LucideIcon; text: string }[] = [
  { icon: Monitor, text: 'Use Chrome or Edge, and keep the exam in full screen.' },
  { icon: Mic, text: 'Allow the microphone when asked. You can type your viva answers instead.' },
  {
    icon: ShieldCheck,
    text: 'Stay on the exam tab. Your teacher sees tab switches as a hint, never as lost marks.',
  },
]

export function StudentDashboard() {
  const user = useUser()
  const firstName = user.name.split(/\s+/)[0]

  return (
    <AppShell>
      <PageIntro title={`Hi, ${firstName}`} text="Your lab exams appear here." />
      <div className="grid items-start gap-6 lg:grid-cols-3">
        <section className="lg:col-span-2">
          <h2 className="sr-only">Your exams</h2>
          <div className="flex flex-col items-center rounded-2xl border border-dashed bg-card/50 px-6 py-14 text-center">
            <span className="flex size-12 items-center justify-center rounded-2xl bg-muted text-muted-foreground">
              <CalendarClock className="size-6" />
            </span>
            <p className="mt-4 font-medium">No exam is open right now</p>
            <p className="mt-1 max-w-sm text-sm text-pretty text-muted-foreground">
              Your exam shows up here 15 minutes before it starts. Your question is your own, so
              there is nothing to compare with your neighbours.
            </p>
          </div>
        </section>
        <section className="rounded-2xl border bg-card p-6 shadow-xs">
          <h2 className="font-semibold">Before your exam</h2>
          <ul className="mt-4 grid gap-4">
            {BEFORE_THE_EXAM.map(({ icon: Icon, text }) => (
              <li key={text} className="flex gap-3 text-sm">
                <Icon className="mt-0.5 size-4 shrink-0 text-brand" />
                <span className="text-pretty">{text}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </AppShell>
  )
}
