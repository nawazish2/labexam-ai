import { useEffect } from 'react'
import { Link, useParams } from 'react-router'

import { Panel } from '@/components/student/StudentChrome'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api'
import { HOME } from '@/lib/auth'
import { useClock, useMyExam, useStartExam } from '@/lib/student'
import { DonePage } from '@/pages/student/DonePage'
import { EditorPage } from '@/pages/student/EditorPage'
import { VivaPage } from '@/pages/student/VivaPage'
import { WaitingRoom } from '@/pages/student/WaitingRoom'

/**
 * One exam, from the waiting room to the end. Which screen shows follows the session's state
 * on the server, so a refresh (or another laptop) lands on the same screen, and the clock
 * socket moves the student on when the teacher starts the exam or time runs out.
 */
export function ExamPage() {
  const examId = Number(useParams().examId)
  const exam = useMyExam(examId)
  const live = useClock(examId, exam.data?.now)
  const start = useStartExam(examId)

  const data = exam.data
  const canStart =
    data?.state === 'not_started' && data.started_at !== null && data.exam_status === 'live'
  const { mutate: startExam, isIdle } = start
  useEffect(() => {
    // The exam is running and the student is here: open their question straight away
    if (canStart && isIdle) startExam()
  }, [canStart, isIdle, startExam])

  if (exam.isPending) return <Centered>Opening your exam…</Centered>
  if (exam.isError) {
    const notSeated = exam.error instanceof ApiError && exam.error.status === 404
    return (
      <Centered>
        <p>{notSeated ? "You aren't seated in this exam." : `Couldn't open the exam: ${exam.error.message}`}</p>
        <div className="flex gap-2">
          {!notSeated && <Button onClick={() => exam.refetch()}>Try again</Button>}
          <Button variant="light" asChild>
            <Link to={HOME.student}>Back to my exams</Link>
          </Button>
        </div>
      </Centered>
    )
  }

  const current = exam.data
  switch (current.state) {
    case 'not_started':
      if (current.started_at === null) return <WaitingRoom exam={current} connected={live.connected} />
      if (current.exam_status === 'ended') {
        return (
          <Centered>
            <p>This exam is over, and you didn't start it.</p>
            <Button variant="light" asChild>
              <Link to={HOME.student}>Back to my exams</Link>
            </Button>
          </Centered>
        )
      }
      if (start.isError) {
        return (
          <Centered>
            <p>{start.error.message}</p>
            <Button onClick={() => start.reset()}>Try again</Button>
          </Centered>
        )
      }
      return <Centered>Opening your question…</Centered>
    case 'coding':
      return <EditorPage exam={current} live={live} />
    case 'submitted':
    case 'viva':
      return <VivaPage exam={current} />
    case 'scored':
    case 'finalised':
      return <DonePage exam={current} />
  }
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <main className="grid min-h-svh place-items-center p-6">
      <Panel className="flex max-w-md flex-col items-center gap-4 p-8 text-center text-sm text-tx2">
        {children}
      </Panel>
    </main>
  )
}
