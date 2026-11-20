// One exam, from the waiting room to the end. Which screen shows follows the session's state on
// the server, so a refresh (or another laptop) lands on the same screen, and the clock socket
// moves the student on when the teacher starts the exam or time runs out.

import { useEffect, useSyncExternalStore } from 'react'
import { Link, useParams } from 'react-router'

import { Button, StatePanel } from '@/components/paper'
import { StudentPage } from '@/components/student/Paper'
import { ApiError } from '@/lib/api'
import { HOME } from '@/lib/auth'
import { type StudentExam, useClock, useMyExam, useStartExam } from '@/lib/student'
import { DonePage } from '@/pages/student/DonePage'
import { EditorPage } from '@/pages/student/EditorPage'
import { VivaPage } from '@/pages/student/VivaPage'
import { WaitingRoom } from '@/pages/student/WaitingRoom'

export function ExamPage() {
  const examId = Number(useParams().examId)
  const exam = useMyExam(examId)
  const live = useClock(examId, exam.data?.now)
  const start = useStartExam(examId)
  const phone = usePhone()

  const data = exam.data
  const canStart = !phone && data?.state === 'not_started' && data.started_at !== null && data.exam_status === 'live'
  const { mutate: startExam, isIdle } = start
  useEffect(() => {
    // The exam is running and the student is here: open their question straight away
    if (canStart && isIdle) startExam()
  }, [canStart, isIdle, startExam])

  if (exam.isPending) return <Message kind="loading" title="Opening your paper…" />
  if (exam.isError) {
    const notSeated = exam.error instanceof ApiError && exam.error.status === 404
    return notSeated ? (
      <Message kind="empty" title="You aren’t seated in this exam." back>
        If you think you should be, tell the invigilator.
      </Message>
    ) : (
      <Message kind="error" title="Couldn’t open your paper." back retry={() => exam.refetch()}>
        Check the Wi-Fi and try again. Nothing you wrote has been lost.
      </Message>
    )
  }

  const current = exam.data
  // Phones can't start an exam. Only before the start: once a paper is open, a window that
  // narrows (or zooms in) mid-exam must not unmount the editor or the viva and lose typed work.
  if (phone && current.state === 'not_started') return <UseLaptop exam={current} />

  switch (current.state) {
    case 'not_started':
      if (current.started_at === null) return <WaitingRoom exam={current} connected={live.connected} />
      if (current.exam_status === 'ended') {
        return (
          <Message kind="empty" title="This exam is over." back>
            It ended before you opened your paper. Ask your teacher if you think this is wrong.
          </Message>
        )
      }
      if (start.isError) {
        return (
          <Message kind="error" title="Couldn’t open your paper." retry={() => start.reset()}>
            {start.error.message}
          </Message>
        )
      }
      return <Message kind="loading" title="Opening your paper…" />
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

function Message({
  kind,
  title,
  children,
  back = false,
  retry,
}: {
  kind: 'loading' | 'empty' | 'error'
  title: string
  children?: React.ReactNode
  back?: boolean
  retry?: () => void
}) {
  return (
    <StudentPage>
      <StatePanel
        kind={kind}
        title={title}
        action={
          (retry || back) && (
            <div className="flex flex-wrap justify-center gap-3">
              {retry && <Button onClick={retry}>Try again</Button>}
              {back && (
                <Button asChild variant="secondary">
                  <Link to={HOME.student}>Back to my exams</Link>
                </Button>
              )}
            </div>
          )
        }
      >
        {children}
      </StatePanel>
    </StudentPage>
  )
}

const PHONE = '(max-width: 767px)'

/** True on a screen too narrow to write code on */
function usePhone(): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const query = window.matchMedia(PHONE)
      query.addEventListener('change', onChange)
      return () => query.removeEventListener('change', onChange)
    },
    () => window.matchMedia(PHONE).matches,
  )
}

/** docs/design/screens/PhoneLaptop.dc.html */
function UseLaptop({ exam }: { exam: StudentExam }) {
  return (
    <StudentPage>
      <main className="flex flex-col gap-6 pt-10 pb-14">
        <svg viewBox="0 0 64 48" className="h-12 w-16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="10" y="6" width="44" height="28" />
          <path d="M3 40h58l-4 4H7z" strokeLinejoin="round" />
        </svg>
        <h1 className="m-0 text-[36px] leading-[1.12] font-medium tracking-[-0.02em] text-balance">
          Please use a laptop for the exam.
        </h1>
        <p className="m-0 text-xl leading-normal text-ink-2">
          The exam needs a full keyboard, a bigger screen for code, and a microphone for the viva. Go to your seat in the
          lab and sign in there.
        </p>
        <div className="flex flex-col gap-1 border-y-[1.5px] border-ink py-4">
          <span className="paper-cap">Your seat</span>
          <span className="text-[26px] font-medium">Seat {exam.seat}</span>
          <span className="text-lg text-muted">{exam.title}</span>
        </div>
        <Button asChild variant="secondary" className="self-start">
          <Link to={HOME.student}>Back to my exams</Link>
        </Button>
      </main>
    </StudentPage>
  )
}
