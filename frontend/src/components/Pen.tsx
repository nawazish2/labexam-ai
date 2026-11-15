import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

// Marks made in the examiner's blue pen. They are only for what a person decided or signed:
// a total, a tick, a signature. Never for state, which has its own colours.

/** A hand-drawn tick. */
export function PenTick({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 30 22" fill="none" aria-hidden="true" className={cn('h-4 w-[22px] shrink-0', className)}>
      <path d="M3 12l7 7L27 3" stroke="var(--color-pen)" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/** Handwriting with a pen loop drawn around it, the way a total is circled on a marked paper. */
export function PenCircle({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <span className={cn('hand relative inline-block px-[0.55em] py-[0.18em] whitespace-nowrap', className)}>
      {children}
      <svg
        viewBox="0 0 116 42"
        fill="none"
        preserveAspectRatio="none"
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 size-full overflow-visible"
      >
        <path
          d="M60 4C28 2 4 10 4 21c0 12 26 18 56 17 30-1 52-8 52-19C112 8 86 2 50 6"
          stroke="var(--color-pen)"
          strokeWidth="2"
          strokeLinecap="round"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
    </span>
  )
}

/** A signature line: who signed, in handwriting, over a dashed rule. */
export function Signature({ label, name, className }: { label: ReactNode; name: string; className?: string }) {
  return (
    <div className={cn('flex items-end justify-between gap-3 border-t border-dashed border-line2 pt-4', className)}>
      <span className="text-13 text-tx3">{label}</span>
      <span className="hand pr-1 text-[28px]">{name}</span>
    </div>
  )
}
