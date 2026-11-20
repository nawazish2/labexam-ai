import type { ComponentProps, ReactNode } from 'react'

import { cn } from '@/lib/utils'

/** A table on a sheet. It scrolls sideways inside its own box, never the page. */
export function Table({ className, children, label }: { className?: string; children: ReactNode; label?: string }) {
  return (
    // A scrolling region gets focus so keyboard users can scroll it too. "relative" keeps
    // screen-reader-only text inside the box instead of widening the page.
    <div className={cn('relative overflow-x-auto border-[1.5px] border-ink bg-sheet', className)} tabIndex={0} role="region" aria-label={label}>
      <table className="w-full border-collapse">{children}</table>
    </div>
  )
}

/** A column head: mono capitals, ink rule under it. */
export function Th({ className, ...props }: ComponentProps<'th'>) {
  return (
    <th
      scope="col"
      className={cn(
        'paper-cap border-b-[1.5px] border-ink px-3.5 py-3 text-left tracking-[0.1em] whitespace-nowrap',
        className,
      )}
      {...props}
    />
  )
}

/** A cell. `mono` for roll numbers, variants and scores, so the digits line up. */
export function Td({ className, mono, ...props }: ComponentProps<'td'> & { mono?: boolean }) {
  return (
    <td
      className={cn(
        'h-14 border-b border-rule-soft px-3.5 whitespace-nowrap',
        mono ? 'paper-num text-sm' : 'text-[17px]',
        className,
      )}
      {...props}
    />
  )
}

/** Text that is cut short with "…" and shows in full on hover, for long names and titles. */
export function Clip({ text, className, max = 'max-w-[300px]' }: { text: string; className?: string; max?: string }) {
  return (
    <span className={cn('block truncate', max, className)} title={text}>
      {text}
    </span>
  )
}

/** "Showing 1–12 of 38", with Previous / Next. The numbers come from the list being shown. */
export function Pager({
  page,
  pageSize,
  total,
  onPage,
  noun = 'students',
}: {
  /** From 0 */
  page: number
  pageSize: number
  total: number
  onPage: (page: number) => void
  noun?: string
}) {
  const first = total === 0 ? 0 : page * pageSize + 1
  const last = Math.min(total, (page + 1) * pageSize)
  const pages = Math.max(1, Math.ceil(total / pageSize))
  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center justify-between gap-3 py-3">
      <span className="text-base text-muted" aria-live="polite">
        Showing{' '}
        <span className="paper-num text-ink">
          {first}–{last}
        </span>{' '}
        of <span className="paper-num text-ink">{total}</span> {noun}
      </span>
      <div className="flex gap-2">
        <button
          type="button"
          className="paper-focus min-h-11 cursor-pointer border-[1.5px] border-ink px-3.5 font-mono text-13 font-semibold disabled:cursor-not-allowed disabled:border-faint disabled:text-faint"
          disabled={page === 0}
          onClick={() => onPage(page - 1)}
        >
          Previous
        </button>
        <button
          type="button"
          className="paper-focus min-h-11 cursor-pointer border-[1.5px] border-ink px-3.5 font-mono text-13 font-semibold disabled:cursor-not-allowed disabled:border-faint disabled:text-faint"
          disabled={page >= pages - 1}
          onClick={() => onPage(page + 1)}
        >
          Next
        </button>
      </div>
    </nav>
  )
}
