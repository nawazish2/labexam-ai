// Done (docs/design/screens/VivaDone.dc.html): what happens next, and a receipt the student can
// quote if they ask about their marks.

import { Link } from 'react-router'

import { Button, Card, CardHeader, DefinitionRows, NumberedList } from '@/components/paper'
import { StudentPage } from '@/components/student/Paper'
import { HOME, useSignOut, useUser } from '@/lib/auth'
import { clockTime, firstName, marks } from '@/lib/format'
import { receiptNumber, type StudentExam, useViva } from '@/lib/student'

export function DonePage({ exam }: { exam: StudentExam }) {
  const user = useUser()
  const signOut = useSignOut()
  const hasViva = exam.viva_marks > 0
  const viva = useViva(exam.exam_id, hasViva, false).data
  const signedOff = exam.state === 'finalised' && exam.final_marks !== null
  const result = exam.result
  const roll = user.roll_no ?? String(user.id)

  const answered = viva?.questions.filter((q) => q.answered_at).length ?? 0
  const finished = viva?.finished_at ?? exam.submitted_at

  let tests = 'No code handed in'
  if (result?.status === 'graded') tests = `${result.passed ?? 0} of ${result.total ?? 0} passed`
  else if (result?.status === 'compile_error') tests = 'Didn’t compile'
  else if (result?.status === 'failed') tests = 'Your teacher runs them again'
  else if (result) tests = 'Still running'

  const rows = [
    { label: 'Paper', value: exam.title },
    { label: 'Student', value: user.name },
    { label: 'Roll no.', value: <span className="paper-num">{roll}</span> },
    { label: 'Seat', value: exam.seat },
    ...(exam.submitted_at ? [{ label: 'Handed in', value: <span className="paper-num">{clockTime(exam.submitted_at)}</span> }] : []),
    { label: 'Hidden tests', value: tests },
    ...(hasViva && viva
      ? [
          {
            label: 'Viva',
            value: `${answered} of ${viva.questions.length} answered${viva.finished_at ? ` · ${clockTime(viva.finished_at)}` : ''}`,
          },
        ]
      : []),
    ...(signedOff ? [{ label: 'Final mark', value: `${marks(exam.final_marks!)} / ${exam.out_of}` }] : []),
  ]

  return (
    <StudentPage>
      <main className="flex flex-wrap items-start gap-12 pt-10 pb-14">
        <section aria-labelledby="done-h" className="flex min-w-0 flex-[1_1_460px] flex-col gap-6">
          <span className="paper-cap">
            {exam.title}
            {finished ? ` · finished ${clockTime(finished)}` : ''}
          </span>
          <h1 id="done-h" className="m-0 text-[40px] leading-[1.1] font-medium tracking-[-0.025em] text-balance sm:text-[46px]">
            You’re done, {firstName(user.name)}.
          </h1>
          <p className="m-0 text-xl leading-normal text-ink-2">
            {signedOff
              ? 'Your teacher has confirmed your final mark.'
              : hasViva
                ? 'Your answer and your viva answers have reached your teacher. Marks come out after they review everything.'
                : 'Your answer has reached your teacher. Marks come out after they review it.'}
          </p>
          <NumberedList
            items={[
              hasViva ? 'Your teacher checks your code, its test results and your viva.' : 'Your teacher checks your code and its test results.',
              'They confirm the final mark. You’ll see it under My marks.',
            ]}
          />
          <div className="flex flex-wrap gap-3">
            {signedOff ? (
              <Button asChild>
                <Link to={`/student/marks/${exam.exam_id}`}>See my marks</Link>
              </Button>
            ) : (
              <Button onClick={() => signOut.mutate()} disabled={signOut.isPending}>
                Sign out and leave
              </Button>
            )}
            <Button asChild variant="secondary">
              <Link to={HOME.student}>My exams</Link>
            </Button>
          </div>
          {signOut.isError && (
            <p role="alert" className="m-0 text-base font-semibold">
              Couldn’t sign out: {signOut.error.message}. Try again.
            </p>
          )}
        </section>

        <aside aria-label="Receipt" className="flex w-full max-w-[460px] min-w-0 flex-[1_1_360px] flex-col gap-3">
          <Card lift="hero">
            <CardHeader
              title="Receipt"
              aside={<span className="paper-num text-[15px] font-semibold">{receiptNumber(exam.submitted_at ?? exam.started_at ?? exam.now, roll)}</span>}
              rule="double"
            />
            <DefinitionRows rows={rows} />
          </Card>
          <p className="m-0 text-base text-muted">Keep this number if you need to ask about your marks.</p>
        </aside>
      </main>
    </StudentPage>
  )
}
