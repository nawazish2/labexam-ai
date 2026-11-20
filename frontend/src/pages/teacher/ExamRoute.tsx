import { Navigate, NavLink, Outlet, useParams } from 'react-router'

import { Button, StatePanel } from '@/components/paper'
import { TeacherPage } from '@/components/teacher/Paper'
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
      <TeacherPage>
        <StatePanel kind="loading" title="Loading the exam…" />
      </TeacherPage>
    )
  }
  if (exam.isError) {
    const missing = exam.error instanceof ApiError && exam.error.status === 404
    return (
      <TeacherPage>
        <StatePanel
          kind={missing ? 'empty' : 'error'}
          title={missing ? 'There is no such exam.' : 'Couldn’t load the exam.'}
          action={
            <div className="flex flex-wrap justify-center gap-3">
              {!missing && <Button onClick={() => exam.refetch()}>Try again</Button>}
              <Button asChild variant="secondary">
                <NavLink to={`${HOME.teacher}/exams`}>Back to exams</NavLink>
              </Button>
            </div>
          }
        >
          {missing ? 'It may have been deleted.' : exam.error.message}
        </StatePanel>
      </TeacherPage>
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
