import { Navigate, NavLink, Outlet, useParams } from 'react-router'

import { Panel } from '@/components/Surface'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api'
import { HOME } from '@/lib/auth'
import { type ExamContext, useExamContext } from '@/lib/examContext'
import { examPhase, useExam, useLiveExam } from '@/lib/teacher'
import { cn } from '@/lib/utils'

/**
 * Every page of one exam (its tabs and the one-student page). The exam comes over the live
 * socket, so every tab follows the lab as it happens.
 */
export function ExamRoute() {
  const examId = Number(useParams().examId)
  const exam = useExam(examId)
  const live = useLiveExam(examId)

  if (exam.isPending) {
    return (
      <TeacherShell>
        <div className="h-20 w-96 animate-pulse rounded-lg bg-line/60" />
        <Panel className="h-96 animate-pulse" />
      </TeacherShell>
    )
  }
  if (exam.isError) {
    const missing = exam.error instanceof ApiError && exam.error.status === 404
    return (
      <TeacherShell>
        <Panel className="flex flex-col items-start gap-3 p-8">
          <h1 className="text-lg font-semibold tracking-tight">
            {missing ? 'There is no such exam' : "Couldn't load the exam"}
          </h1>
          <p className="text-sm text-tx2">{exam.error.message}</p>
          <Button variant="light" asChild>
            <NavLink to={`${HOME.teacher}/exams`}>Back to exams</NavLink>
          </Button>
        </Panel>
      </TeacherShell>
    )
  }
  const context: ExamContext = {
    exam: exam.data,
    phase: examPhase(exam.data),
    offset: live.offset,
    connected: live.connected,
    activity: live.activity,
  }
  return <Outlet context={context} />
}

/** Opening an exam lands on the tab that fits where it is. */
export function ExamIndex() {
  const { exam, phase } = useExamContext()
  const tab = phase === 'draft' ? 'setup' : phase === 'live' ? 'live' : 'results'
  return <Navigate to={`${HOME.teacher}/exams/${exam.id}/${tab}`} replace />
}

const TABS = [
  { path: 'setup', label: 'Setup' },
  { path: 'live', label: 'Live' },
  { path: 'results', label: 'Results' },
  { path: 'copy', label: 'Copy check' },
] as const

/** Setup, Live, Results, Copy check. Before the start only Setup has anything to show. */
export function ExamTabs({ segmented = false }: { segmented?: boolean }) {
  const { exam, phase } = useExamContext()
  return (
    <nav
      aria-label="Exam"
      className={
        segmented
          ? 'flex items-center gap-0.5 rounded-full bg-g1 p-[3px]'
          : 'flex gap-1 overflow-x-auto border-b border-line'
      }
    >
      {TABS.map((tab) => {
        const off = phase === 'draft' && tab.path !== 'setup'
        if (off) {
          return (
            <span
              key={tab.path}
              aria-disabled="true"
              title="Start the exam first"
              className={
                segmented
                  ? 'flex h-[30px] items-center px-3.5 text-13 text-line2'
                  : 'mr-[18px] -mb-px border-b-2 border-transparent px-1 py-2.5 text-sm font-medium text-line2'
              }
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
              segmented
                ? cn(
                    'flex h-[30px] items-center rounded-full px-3.5 text-13 whitespace-nowrap text-tx3 hover:text-ink',
                    isActive &&
                      'bg-white font-medium text-ink shadow-[0_1px_3px_rgb(0_0_0/0.1),0_0_0_0.5px_rgb(0_0_0/0.06)]',
                  )
                : cn(
                    'mr-[18px] -mb-px border-b-2 border-transparent px-1 py-2.5 text-sm font-medium whitespace-nowrap text-tx3 hover:text-ink',
                    isActive && 'border-ink text-ink',
                  )
            }
          >
            {tab.label}
          </NavLink>
        )
      })}
    </nav>
  )
}
