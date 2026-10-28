import { CodeXml, FileText, LayoutGrid, LogOut, type LucideIcon, Users } from 'lucide-react'
import { type ReactNode, useEffect, useState } from 'react'
import { Link, NavLink } from 'react-router'

import { Logo } from '@/components/Logo'
import { HOME, useSignOut, useUser } from '@/lib/auth'
import { countdown, initials } from '@/lib/format'
import { useExams, useProblems, useStudents } from '@/lib/teacher'
import { cn } from '@/lib/utils'

const NAV: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
  { to: HOME.teacher, label: 'Home', icon: LayoutGrid, end: true },
  { to: `${HOME.teacher}/exams`, label: 'Exams', icon: FileText },
  { to: `${HOME.teacher}/problems`, label: 'Problems', icon: CodeXml },
  { to: `${HOME.teacher}/students`, label: 'Students', icon: Users },
]

/**
 * Every teacher page: the sidebar (Home, Exams, Problems, Students, the exam running now, who
 * is signed in) and the page beside it. `compact` folds the sidebar to icons, for the live
 * view, which needs the whole width for the lab.
 */
export function TeacherShell({ compact = false, children }: { compact?: boolean; children: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col lg:flex-row">
      {compact ? <IconRail /> : <Sidebar />}
      <MobileNav />
      <main
        className={cn(
          'flex min-w-0 grow flex-col',
          compact ? 'gap-3.5 px-4 pt-[18px] pb-6 lg:pr-4 lg:pl-0' : 'gap-[22px] px-4 pt-7 pb-10 lg:pr-9 lg:pl-2',
        )}
      >
        {children}
      </main>
    </div>
  )
}

function Sidebar() {
  const exams = useExams()
  const problems = useProblems()
  const students = useStudents()
  const counts = [undefined, exams.data?.length, problems.data?.length, students.data?.length]

  return (
    <aside className="sticky top-0 hidden h-svh w-[236px] shrink-0 flex-col gap-0.5 px-3.5 pt-5 pb-4 lg:flex">
      <Link to={HOME.teacher} className="flex items-center gap-2.5 px-2 pb-[22px] text-base font-semibold tracking-tight">
        <Logo />
        LabExam AI
      </Link>
      <nav aria-label="Teacher" className="flex flex-col gap-0.5">
        {NAV.map((item, index) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                'group flex h-[38px] items-center gap-[11px] rounded-md px-2.5 text-sm font-medium text-tx2 hover:text-ink',
                isActive && 'bg-white text-ink shadow-[0_1px_3px_rgb(0_0_0/0.07),0_0_0_0.5px_rgb(0_0_0/0.06)]',
              )
            }
          >
            <item.icon className="size-4 text-tx3 group-aria-[current=page]:text-ink" />
            {item.label}
            {counts[index] !== undefined && (
              <span className="ml-auto text-xs font-semibold text-tx3">{counts[index]}</span>
            )}
          </NavLink>
        ))}
      </nav>
      <LiveCard />
      <UserCard />
    </aside>
  )
}

function IconRail() {
  const user = useUser()
  return (
    <aside className="sticky top-0 hidden h-svh w-[68px] shrink-0 flex-col items-center gap-2 pt-[18px] pb-4 lg:flex">
      <Link to={HOME.teacher} aria-label="LabExam AI home" className="mb-4">
        <Logo className="size-8" />
      </Link>
      {NAV.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          aria-label={item.label}
          title={item.label}
          className={({ isActive }) =>
            cn(
              'grid size-10 place-items-center rounded-lg text-tx3 hover:text-ink',
              isActive && 'bg-white text-ink shadow-[0_1px_3px_rgb(0_0_0/0.08),0_0_0_0.5px_rgb(0_0_0/0.06)]',
            )
          }
        >
          <item.icon className="size-[18px]" />
        </NavLink>
      ))}
      <span
        title={user.name}
        className="mt-auto grid size-9 place-items-center rounded-full bg-line text-xs font-semibold"
      >
        {initials(user.name)}
      </span>
    </aside>
  )
}

/** The exam running now, with its time left; a click opens its live view. */
function LiveCard() {
  const exams = useExams()
  const live = exams.data?.find((exam) => exam.status === 'live')
  const left = useSecondsTo(live?.ends_at ?? null)
  if (!live) return null
  return (
    <Link
      to={`${HOME.teacher}/exams/${live.id}/live`}
      className="mt-3.5 flex flex-col gap-1 rounded-lg bg-white px-3.5 py-3 shadow-card hover:shadow-[0_0_0_1px_#d2d2d7]"
    >
      <span className="flex items-center gap-1.5 text-cap font-semibold text-[#15803d]">
        <span className="size-1.5 animate-breathe rounded-full bg-pass" />
        Live now
      </span>
      <span className="truncate text-13 font-semibold">{live.title}</span>
      <span className="flex items-center justify-between text-xs text-tx3">
        {live.students} students
        {left !== null && <span className="mono font-medium text-ink">{countdown(left)}</span>}
      </span>
    </Link>
  )
}

/** Seconds until `iso` by this computer's clock, ticking. A hint for the sidebar only: the
 * live view itself counts down from the server's clock. */
function useSecondsTo(iso: string | null) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!iso) return
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [iso])
  if (!iso) return null
  return Math.max(0, Math.floor((new Date(iso).getTime() - now) / 1000))
}

function UserCard() {
  const user = useUser()
  const signOut = useSignOut()
  return (
    <div className="mt-auto flex flex-col gap-1">
      {signOut.isError && (
        <p role="alert" className="px-2 text-xs text-fail">
          Couldn't sign out: {signOut.error.message}
        </p>
      )}
      <div className="flex items-center gap-2.5 rounded-lg bg-white p-2.5 shadow-card">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-line text-xs font-semibold">
          {initials(user.name)}
        </span>
        <span className="flex min-w-0 flex-col leading-4">
          <span className="truncate text-sm font-semibold">{user.name}</span>
          <span className="truncate text-xs text-tx3">Teacher</span>
        </span>
        <button
          type="button"
          aria-label="Sign out"
          title="Sign out"
          onClick={() => signOut.mutate()}
          disabled={signOut.isPending}
          className="ml-auto grid size-8 place-items-center rounded-full text-tx3 hover:bg-g1 hover:text-ink"
        >
          <LogOut className="size-4" />
        </button>
      </div>
    </div>
  )
}

/** Small screens get the four places as a bar on top, since the sidebar needs the width. */
function MobileNav() {
  return (
    <nav aria-label="Teacher" className="flex gap-1 overflow-x-auto border-b border-line bg-white px-3 py-2 lg:hidden">
      {NAV.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) =>
            cn('flex h-8 items-center gap-2 rounded-full px-3 text-13 font-medium text-tx2', isActive && 'bg-ink text-white')
          }
        >
          <item.icon className="size-3.5" />
          {item.label}
        </NavLink>
      ))}
    </nav>
  )
}
