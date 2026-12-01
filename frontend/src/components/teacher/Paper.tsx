// The frame around every teacher page in the exam-paper look: the header with the teacher nav,
// and for one exam, its title block and tabs (Setup, Live, Results, Copy check).

import type { ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router'

import { Button, HeaderUser, Nav, Page, PageHeader, TEACHER_NAV } from '@/components/paper'
import { HOME, useSignOut, useUser } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { routeName, usePageTitle } from '@/lib/title'
import { cn } from '@/lib/utils'

/** A teacher page: header with Home, Exams, Problems, Students, then the page. */
export function TeacherPage({ children }: { children: ReactNode }) {
  const user = useUser()
  const signOut = useSignOut()
  return (
    <Page>
      <PageHeader role="Teacher" home={HOME.teacher} nav={<Nav items={TEACHER_NAV} />}>
        {/* A phone has room for the wordmark and Sign out on one line, not the name too */}
        <span className="contents max-sm:hidden">
          <HeaderUser name={user.name} />
        </span>
        <Button variant="secondary" onClick={() => signOut.mutate()} disabled={signOut.isPending} title={`Signed in as ${user.name}`} className="max-sm:min-h-10 max-sm:px-3.5 max-sm:text-sm">
          Sign out
        </Button>
        {signOut.isError && (
          <span role="alert" className="basis-full text-base text-red-pen">
            Couldn’t sign out: {signOut.error.message}. Try again.
          </span>
        )}
      </PageHeader>
      {children}
    </Page>
  )
}

const TABS = [
  { path: 'setup', label: 'Setup' },
  { path: 'live', label: 'Live' },
  { path: 'results', label: 'Results' },
  { path: 'copy', label: 'Copy check' },
] as const

/**
 * One exam's title block: what this page is, the exam's name, a line of facts, the tabs, and
 * anything the page puts on the right (the clock and End exam on the desk).
 */
export function ExamHeading({ label, facts, actions }: { label: string; facts?: ReactNode; actions?: ReactNode }) {
  const { exam, phase } = useExamContext()
  const { pathname } = useLocation()
  usePageTitle(`${routeName(pathname)} · ${exam.title}`)
  return (
    <div className="flex flex-col gap-5 pt-7 pb-6">
      <div className="flex flex-wrap items-end gap-x-7 gap-y-4">
        <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-2">
          <span className="paper-cap">{label}</span>
          <h1 className="m-0 text-[40px] leading-[1.1] font-medium tracking-[-0.025em] text-balance break-words">
            {exam.title}
          </h1>
          {facts && <p className="m-0 text-lg text-muted">{facts}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
      </div>
      <nav aria-label="Exam" className="flex flex-wrap gap-x-6 border-b border-rule">
        {TABS.map((tab) => {
          // Before the start only Setup has anything to show
          if (phase === 'draft' && tab.path !== 'setup') {
            return (
              <span
                key={tab.path}
                aria-disabled="true"
                title="Start the exam first"
                className="-mb-px border-b-[3px] border-transparent py-2.5 font-mono text-sm font-semibold text-faint"
              >
                {tab.label}
              </span>
            )
          }
          return (
            <NavLink
              key={tab.path}
              to={`${HOME.teacher}/exams/${exam.id}/${tab.path}`}
              end={tab.path !== 'results'}
              className={({ isActive }) =>
                cn(
                  'paper-focus -mb-px flex min-h-11 items-center border-b-[3px] py-2 font-mono text-sm font-semibold no-underline',
                  isActive ? 'border-ink text-ink' : 'border-transparent text-muted hover:text-ink',
                )
              }
            >
              {tab.label}
            </NavLink>
          )
        })}
      </nav>
    </div>
  )
}
