import type { ReactNode } from 'react'

import { Wordmark } from '@/components/paper/Layout'
import { cn } from '@/lib/utils'

/**
 * The top of an answer sheet: the wordmark, "Practical examination · Code", the time left and
 * the hand-in button. There is no nav: a student in an exam has nowhere else to go.
 */
export function ExamMasthead({
  kind,
  timeLeft,
  action,
}: {
  /** The paper's question type, such as "Code" or "SQL" */
  kind: string
  /** Already formatted, such as "1:12:40"; nothing while the clock isn't known */
  timeLeft?: string
  /** The hand-in button */
  action?: ReactNode
}) {
  return (
    <header className="flex flex-wrap items-center gap-x-8 gap-y-4 border-b-[3px] border-double border-ink pt-[22px] pb-[18px]">
      <div className="flex items-baseline gap-3.5">
        <Wordmark />
        <span className="paper-cap">Practical examination · {kind}</span>
      </div>
      <div className="flex-[1_1_40px]" />
      {timeLeft !== undefined && (
        <div className="flex flex-col items-end gap-0.5">
          <span className="paper-cap" id="time-left-label">
            Time remaining
          </span>
          <span
            className="paper-num text-[26px] leading-8 font-medium tracking-[0.02em]"
            aria-labelledby="time-left-label"
            role="timer"
          >
            {timeLeft}
          </span>
        </div>
      )}
      {action}
    </header>
  )
}

/** One "LABEL value" pair in the candidate strip. Long values are cut short with a tooltip. */
function StripItem({ label, children, title }: { label: string; children: ReactNode; title?: string }) {
  return (
    <div className="flex max-w-full min-w-0 items-baseline gap-2.5">
      <span className="paper-cap shrink-0">{label}</span>
      <span className="max-w-[24rem] min-w-0 truncate text-[19px] font-medium" title={title}>
        {children}
      </span>
    </div>
  )
}

/** A roll number written into boxes, one digit per box, as on a printed answer sheet. */
export function RollBoxes({ roll, className }: { roll: string; className?: string }) {
  return (
    <span className={cn('flex pl-[1.5px]', className)} role="img" aria-label={`Roll number ${roll}`}>
      {[...roll].map((digit, i) => (
        <span
          // Digits repeat, so the position is the only stable key
          key={i}
          aria-hidden="true"
          className="paper-num -ml-[1.5px] inline-flex h-8 w-[26px] items-center justify-center border-[1.5px] border-ink text-[17px] font-medium"
        >
          {digit}
        </span>
      ))}
    </span>
  )
}

/** Paper · Candidate · Roll no. · Seat, under the masthead. */
export function CandidateStrip({
  paper,
  candidate,
  roll,
  seat,
}: {
  paper: string
  candidate: string
  roll: string
  seat: string
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-9 gap-y-3.5 border-b border-ink py-4">
      <StripItem label="Paper" title={paper}>
        {paper}
      </StripItem>
      <StripItem label="Candidate" title={candidate}>
        {candidate}
      </StripItem>
      <div className="flex items-center gap-3">
        <span className="paper-cap">Roll no.</span>
        <RollBoxes roll={roll} />
      </div>
      <StripItem label="Seat">{seat}</StripItem>
    </div>
  )
}
