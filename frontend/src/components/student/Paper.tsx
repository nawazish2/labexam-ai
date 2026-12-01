// The frames around every student page in the exam-paper look: the student's own pages (My
// exams, My marks) get the header with the nav; pages inside an exam get the masthead and the
// candidate strip instead, because a student in an exam has nowhere else to go.

import type { ReactNode } from 'react'

import { Button, CandidateStrip, ExamMasthead, HeaderUser, Nav, Page, PageHeader, STUDENT_NAV } from '@/components/paper'
import { HOME, useSignOut, useUser } from '@/lib/auth'
import type { StudentExam } from '@/lib/student'
import { usePageTitle } from '@/lib/title'

/** Sign out, with the error under the header if it fails. */
function SignOut() {
  const signOut = useSignOut()
  return (
    <>
      <Button variant="secondary" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
        Sign out
      </Button>
      {signOut.isError && (
        <span role="alert" className="basis-full text-base font-semibold">
          Couldn’t sign out: {signOut.error.message}. Try again.
        </span>
      )}
    </>
  )
}

/** My exams and My marks: header with the student nav, then the page. */
export function StudentPage({ children }: { children: ReactNode }) {
  const user = useUser()
  return (
    <Page>
      <PageHeader role="Student" home={HOME.student} nav={<Nav items={STUDENT_NAV} />}>
        <HeaderUser name={user.name} roll={user.roll_no} />
        <SignOut />
      </PageHeader>
      {children}
    </Page>
  )
}

/** "Code", "SQL" or "Code and SQL": what the masthead calls this paper */
function paperKind(exam: StudentExam): string {
  const sql = exam.answers.map((answer) => answer.languages.includes('sql'))
  if (sql.length > 0 && sql.every(Boolean)) return 'SQL'
  return sql.some(Boolean) ? 'Code and SQL' : 'Code'
}

/** A screen inside an exam: masthead (time and hand-in when given), then the candidate strip. */
export function ExamFrame({
  exam,
  kind,
  timeLeft,
  action,
  children,
}: {
  exam: StudentExam
  /** What the masthead calls this screen, when it isn't the paper itself: "Spoken viva" */
  kind?: string
  timeLeft?: string
  action?: ReactNode
  children: ReactNode
}) {
  const user = useUser()
  usePageTitle(`${kind === 'Spoken viva' ? 'Viva' : 'Exam'} · ${exam.title}`)
  return (
    <Page>
      <ExamMasthead kind={kind ?? paperKind(exam)} timeLeft={timeLeft} action={action} />
      <CandidateStrip paper={exam.title} candidate={user.name} roll={user.roll_no ?? '—'} seat={exam.seat} />
      {children}
    </Page>
  )
}
