import { Navigate, NavLink, Outlet, useParams } from 'react-router'

import { Button, StatePanel } from '@/components/paper'
import { TeacherPage } from '@/components/teacher/Paper'
import { ApiError } from '@/lib/api'
import { HOME } from '@/lib/auth'
import { type ExamContext, useExamContext } from '@/lib/examContext'
import { examPhase, useExam, useLiveExam } from '@/lib/teacher'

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
