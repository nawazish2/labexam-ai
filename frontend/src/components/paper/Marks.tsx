import type { ReactNode } from 'react'

import { Spinner } from '@/components/paper/States'
import { cn } from '@/lib/utils'

/*
 * Red pen is the teacher's: a flag on a pair, a mark, a remark. It must never appear on a
 * student's exam screens; a student first sees it on My marks, once marks are published.
 * tests/paperRules.test.ts checks that student pages don't import it.
 */

/** Red handwriting, slightly turned, like a note in the margin. */
export function RedPen({
  children,
  size = 26,
  tilt = -3,
  className,
}: {
  children: ReactNode
  /** Font size in px, 22 to 64 */
  size?: number
  /** Degrees; 0 for none */
  tilt?: number
  className?: string
}) {
  return (
    <span
      className={cn('red-pen inline-block whitespace-nowrap', className)}
      style={{ fontSize: size, transform: tilt ? `rotate(${tilt}deg)` : undefined }}
    >
      {children}
    </span>
  )
}

/** A number circled in red pen by hand, such as a 91% match. */
export function RedPenOval({ children, size = 26, className }: { children: ReactNode; size?: number; className?: string }) {
  return (
    <span
      className={cn(
        'red-pen inline-flex items-center justify-center border-2 border-red-pen px-[0.45em] py-[0.12em] whitespace-nowrap',
        className,
      )}
      style={{ fontSize: size, borderRadius: '50% 44% 52% 46%', transform: 'rotate(-4deg)' }}
    >
      {children}
    </span>
  )
}

/** A pass tick in blue ink. */
export function Tick({ className, label = 'Passed' }: { className?: string; label?: string | null }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={cn('size-[22px] flex-none', className)}
      role={label ? 'img' : undefined}
      aria-label={label ?? undefined}
      aria-hidden={label ? undefined : true}
      fill="none"
      stroke="var(--color-blue-ink)"
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M4 13l5 5L20 5" />
    </svg>
  )
}

/** A fail cross: ink on a student's screen, red on a teacher's. */
export function Cross({ className, red = false, label = 'Failed' }: { className?: string; red?: boolean; label?: string | null }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={cn('size-[22px] flex-none', className)}
      role={label ? 'img' : undefined}
      aria-label={label ?? undefined}
      aria-hidden={label ? undefined : true}
      fill="none"
      stroke={red ? 'var(--color-red-pen)' : 'var(--color-ink)'}
      strokeWidth="2.6"
      strokeLinecap="round"
    >
      <path d="M5 5l14 14M19 5L5 19" />
    </svg>
  )
}

export type TestStatus = 'pass' | 'fail' | 'running' | 'waiting'

/**
 * One test: its icon, its mono name, a note. Pass and fail differ by icon, not colour alone.
 * Before hand-in a student only ever sees sample tests here; hidden tests come after.
 */
export function TestRow({
  status,
  name,
  note,
  audience,
  layout = 'row',
}: {
  status: TestStatus
  name: string
  note?: ReactNode
  /** A failed test is printed in red only for the teacher */
  audience: 'student' | 'teacher'
  /** "row" for a list, "tile" for a grid of tests */
  layout?: 'row' | 'tile'
}) {
  return (
    <div
      className={cn(
        'flex items-center gap-3.5',
        layout === 'row' ? 'border-b border-rule-soft px-5 py-[15px]' : 'border-r border-b border-rule bg-sheet px-4 py-3.5',
      )}
    >
      {status === 'pass' && <Tick />}
      {status === 'fail' && <Cross red={audience === 'teacher'} />}
      {status === 'running' && <Spinner className="m-[3px] size-4" label="Running" />}
      {status === 'waiting' && (
        <span role="img" aria-label="Waiting" className="m-1 size-3.5 flex-none rounded-full border-2 border-muted" />
      )}
      <div className={cn('flex min-w-0', layout === 'row' ? 'items-baseline gap-4' : 'flex-col')}>
        <span className={cn('font-mono font-semibold', layout === 'row' ? 'w-[110px] flex-none text-[15px]' : 'text-13')}>
          {name}
        </span>
        {note && <span className={cn('text-muted', layout === 'row' ? 'text-[17px]' : 'text-sm')}>{note}</span>}
      </div>
    </div>
  )
}
