import { Check, Info } from 'lucide-react'
import { Link } from 'react-router'

import { Logo } from '@/components/Logo'
import { Pill } from '@/components/Pill'
import { Note, Panel } from '@/components/student/StudentChrome'
import { Button } from '@/components/ui/button'
import { HOME, useUser } from '@/lib/auth'
import { firstName, marks } from '@/lib/format'
import type { StudentExam } from '@/lib/student'

/** The end of the exam: what is known so far, and the marks once the teacher signs off. */
export function DonePage({ exam }: { exam: StudentExam }) {
  const user = useUser()
  const signedOff = exam.state === 'finalised' && exam.final_marks !== null
  const result = exam.result
  const graded = result && (result.status === 'graded' || result.status === 'compile_error')

  return (
    <div className="flex min-h-svh flex-col items-center px-4 pb-12">
      <header className="flex h-16 w-full items-center gap-2.5 sm:px-6">
        <Logo />
        <span className="text-base font-semibold tracking-tight">LabExam AI</span>
      </header>
      <div className="mt-10 flex flex-col items-center gap-3.5 text-center sm:mt-[70px]">
        <span className="grid size-[76px] place-items-center rounded-xl bg-ink text-white shadow-[0_16px_32px_-14px_rgb(0_0_0/0.45)]">
          <Check className="size-8" strokeWidth={2.6} />
        </span>
        <h1 className="mt-2 text-4xl font-semibold tracking-tight sm:text-5xl">
          You’re done, {firstName(user.name)}.
        </h1>
        <p className="max-w-[520px] text-lg text-tx2">
          {signedOff
            ? 'Your teacher has signed off your marks.'
            : exam.viva_marks > 0
              ? 'Your code and viva answers are with your teacher. You can close this page and leave the lab.'
              : 'Your code is with your teacher. You can close this page and leave the lab.'}
        </p>
      </div>
      <Panel className="mt-9 w-[520px] max-w-full px-[26px] pt-[22px] pb-[18px]">
        <div className="flex items-center justify-between gap-3 pb-3">
          <span className="text-base font-semibold tracking-tight">{exam.title}</span>
          {signedOff ? <Pill tone="green">Marks ready</Pill> : <Pill>Being marked</Pill>}
        </div>
        <Row label="Hidden tests">
          {graded ? (
            <b className="font-semibold">
              {result.passed ?? 0} / {result.total ?? 0}
            </b>
          ) : (
            <span className="text-tx3">{result ? 'Still running' : 'No code handed in'}</span>
          )}
        </Row>
        {exam.viva_marks > 0 && (
          <Row label="Viva">
            <span className="text-tx3">{signedOff ? 'Marked' : 'Your teacher is checking'}</span>
          </Row>
        )}
        <Row label="Total" strong>
          {signedOff ? (
            <span className="font-semibold">
              {marks(exam.final_marks!)} <span className="font-medium text-tx3">/ {exam.out_of}</span>
            </span>
          ) : (
            <span className="text-base font-medium text-tx3">– / {exam.out_of}</span>
          )}
        </Row>
        <div className="mt-1.5">
          <Note icon={<Info />}>
            Your teacher signs off every mark. You’ll see the final marks under My exams.
          </Note>
        </div>
      </Panel>
      <div className="mt-[26px] flex gap-2.5">
        {signedOff && (
          <Button size="lg" asChild>
            <Link to={`/student/exams/${exam.exam_id}/marks`}>See your marks</Link>
          </Button>
        )}
        <Button size="lg" variant={signedOff ? 'light' : 'default'} asChild>
          <Link to={HOME.student}>Back to my exams</Link>
        </Button>
      </div>
    </div>
  )
}

function Row({
  label,
  strong = false,
  children,
}: {
  label: string
  strong?: boolean
  children: React.ReactNode
}) {
  return (
    <div
      className={
        strong
          ? 'flex items-center justify-between border-t border-line py-3.5 text-lg font-semibold'
          : 'flex items-center justify-between border-t border-line py-3.5 text-base'
      }
    >
      <span className={strong ? '' : 'text-tx2'}>{label}</span>
      {children}
    </div>
  )
}
