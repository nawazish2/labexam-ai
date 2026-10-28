import { Check } from 'lucide-react'
import type { ComponentProps, ReactNode } from 'react'
import { Link } from 'react-router'

import { Logo } from '@/components/Logo'
import { Button } from '@/components/ui/button'
import { HOME, useSignOut, useUser } from '@/lib/auth'
import { initials } from '@/lib/format'
import { cn } from '@/lib/utils'

/** The bar on the student's own pages (My exams, Your marks): the mark, their name, sign out. */
export function StudentTopNav() {
  const user = useUser()
  const signOut = useSignOut()
  return (
    <header className="sticky top-0 z-10 border-b border-line bg-white/88 backdrop-blur-xl">
      <div className="flex h-16 items-center gap-3.5 px-4 sm:px-10">
        <Link to={HOME.student} className="flex items-center gap-2.5">
          <Logo />
          <span className="text-base font-semibold tracking-tight">LabExam AI</span>
        </Link>
        <div className="ml-auto flex items-center gap-2.5">
          <span className="grid size-8 place-items-center rounded-full bg-line text-xs font-semibold">
            {initials(user.name)}
          </span>
          <span className="hidden flex-col leading-4 sm:flex">
            <span className="text-sm font-semibold">{user.name}</span>
            <span className="text-xs text-tx3">{user.roll_no}</span>
          </span>
          <Button
            variant="light"
            size="sm"
            className="ml-2"
            onClick={() => signOut.mutate()}
            disabled={signOut.isPending}
          >
            Sign out
          </Button>
        </div>
      </div>
      {signOut.isError && (
        <p role="alert" className="pb-3 text-center text-13 text-fail">
          Couldn't sign out: {signOut.error.message}. Try again.
        </p>
      )}
    </header>
  )
}

const STEPS = ['Read', 'Code', 'Hand in', 'Viva'] as const

/** Read, Code, Hand in, Viva: where the student is in the exam. `at` counts from 0. */
export function ExamSteps({ at }: { at: number }) {
  return (
    <ol aria-label="Exam steps" className="hidden items-center gap-2.5 lg:flex">
      {STEPS.map((step, index) => {
        const done = index < at
        const now = index === at
        return (
          <li key={step} className="flex items-center gap-2.5">
            {index > 0 && (
              <span className={cn('h-[1.5px] w-7 rounded-[1px]', done || now ? 'bg-ink' : 'bg-line2')} />
            )}
            <span
              aria-current={now ? 'step' : undefined}
              className={cn(
                'flex items-center gap-[7px] text-13 font-medium whitespace-nowrap text-tx3',
                done && 'text-tx2',
                now && 'font-semibold text-ink',
              )}
            >
              <span
                className={cn(
                  'grid size-5 place-items-center rounded-full text-cap font-semibold shadow-[inset_0_0_0_1.5px_#d2d2d7]',
                  done && 'bg-ink text-white shadow-none',
                  now && 'bg-white text-ink shadow-[inset_0_0_0_1.5px_#1d1d1f,0_0_0_4px_rgb(0_0_0/0.07)]',
                )}
              >
                {done ? <Check className="size-3" strokeWidth={3} /> : index + 1}
              </span>
              {step}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/** The bar across the top of every exam screen: the exam, who and where, the steps. */
export function ExamHeader({
  title,
  seat,
  step,
  children,
}: {
  title: string
  seat: string
  /** Which of Read, Code, Hand in, Viva is current; leave out to hide the steps */
  step?: number
  children?: ReactNode
}) {
  const user = useUser()
  return (
    <header className="flex h-[62px] shrink-0 items-center gap-4 border-b border-line bg-white/88 px-4 backdrop-blur-xl sm:px-5">
      <Logo className="size-[30px]" />
      <div className="flex min-w-0 flex-col leading-[18px]">
        <span className="truncate text-sm font-semibold tracking-tight">{title}</span>
        <span className="truncate text-xs text-tx3">
          {user.name} · {user.roll_no} · Seat {seat}
        </span>
      </div>
      <div className="mx-auto">{step !== undefined && <ExamSteps at={step} />}</div>
      {children}
    </header>
  )
}

/** A white card, the one surface every page is built from. */
export function Panel({ className, ...props }: ComponentProps<'section'>) {
  return <section className={cn('rounded-xl bg-white shadow-card', className)} {...props} />
}

/** A grey note with an icon, for reassurance under a card. */
export function Note({ icon, children }: { icon?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex items-start gap-2.5 rounded-lg bg-g1 px-3.5 py-3 text-13 text-tx2 [&_svg]:mt-0.5 [&_svg]:size-4 [&_svg]:shrink-0">
      {icon}
      <span>{children}</span>
    </div>
  )
}
