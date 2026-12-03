import type { ComponentProps, ReactNode } from 'react'

import { cn } from '@/lib/utils'

/** A sheet lying on the paper: ink border and a hard offset shadow, no blur, no round corners. */
export function Card({
  className,
  lift = 'default',
  ...props
}: ComponentProps<'section'> & { lift?: 'default' | 'hero' | 'phone' | 'subtle' | 'none' }) {
  return (
    <section
      className={cn(
        'border-[1.5px] border-ink bg-sheet',
        lift === 'default' && 'shadow-sheet',
        lift === 'hero' && 'shadow-sheet-lg',
        lift === 'phone' && 'shadow-sheet-sm',
        lift === 'subtle' && 'shadow-sheet-xs',
        className,
      )}
      {...props}
    />
  )
}

/**
 * The title row of a card. A summary card (a receipt, a mark) has a double rule under its title;
 * a working card (an editor, a list) has a single one.
 */
export function CardHeader({
  title,
  aside,
  rule = 'single',
  className,
}: {
  title: ReactNode
  aside?: ReactNode
  rule?: 'single' | 'double'
  className?: string
}) {
  return (
    <div
      className={cn(
        'flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2 px-5 py-4',
        rule === 'double' ? 'border-b-[3px] border-double border-ink' : 'border-b-[1.5px] border-ink',
        className,
      )}
    >
      <h2 className="m-0 text-[22px] leading-7 font-semibold text-balance">{title}</h2>
      {aside}
    </div>
  )
}

/** Label/value rows inside a card, such as a receipt or a summary. */
export function DefinitionRows({ rows }: { rows: { label: string; value: ReactNode }[] }) {
  return (
    <dl className="m-0">
      {rows.map((row) => (
        <div
          key={row.label}
          className="flex justify-between gap-3.5 border-b border-rule-soft px-5 py-[11px] last:border-b-0"
        >
          <dt className="paper-cap flex-none pt-0.5">{row.label}</dt>
          <dd className="m-0 min-w-0 text-right text-[17px] break-words">{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}

export interface Stat {
  label: string
  value: ReactNode
  /** Smaller text after the number, such as "/ 40" or "pair" */
  suffix?: ReactNode
  /** A teacher flag: the label and number in red pen. Teacher screens only. */
  flag?: boolean
  /** Something drawn in the corner, such as a red-pen "check!" */
  note?: ReactNode
}

/**
 * Big numbers between two ink rules, split by thin lines: Present 38/40 · Handed in 21 · ...
 * Every number must come from the same list the page shows (DESIGN.md rule 6).
 */
export function StatRow({ stats, className }: { stats: Stat[]; className?: string }) {
  return (
    <dl
      className={cn(
        // Two to a row on a phone, ruled between; side by side on anything wider
        'm-0 grid grid-cols-2 border-y-[1.5px] border-ink sm:grid-cols-[repeat(auto-fit,minmax(200px,1fr))]',
        className,
      )}
    >
      {stats.map((stat) => (
        <div
          key={stat.label}
          className="relative flex min-w-0 flex-col gap-1.5 border-rule px-0 py-4 max-sm:even:border-l max-sm:even:pl-4 max-sm:nth-[n+3]:border-t sm:not-first:border-l sm:not-first:pl-6"
        >
          <dt className={cn('paper-cap', stat.flag && 'text-red-pen')}>{stat.label}</dt>
          <dd
            className={cn(
              'm-0 flex items-baseline gap-2 text-[44px] tabular-nums leading-none font-medium sm:text-[54px]',
              stat.flag && 'text-red-pen',
            )}
          >
            {stat.value}
            {stat.suffix && <span className="text-[26px] font-normal text-muted">{stat.suffix}</span>}
          </dd>
          {stat.note && <div className="absolute top-3 right-4">{stat.note}</div>}
        </div>
      ))}
    </dl>
  )
}

const ROMAN = ['i', 'ii', 'iii', 'iv', 'v', 'vi', 'vii', 'viii', 'ix', 'x']

/** A list numbered i. ii. iii. in italic, each row ruled off: steps, findings, what comes next. */
export function NumberedList({ items, className }: { items: ReactNode[]; className?: string }) {
  return (
    <ol className={cn('m-0 list-none p-0', className)}>
      {items.map((item, i) => (
        <li
          key={ROMAN[i] ?? i}
          className="flex gap-4 border-b border-rule py-3.5 text-lg leading-normal first:pt-0 last:border-b-0"
        >
          <span aria-hidden="true" className="w-7 flex-none text-[19px] text-muted italic">
            {ROMAN[i] ?? i + 1}.
          </span>
          <div className="min-w-0 text-pretty">{item}</div>
        </li>
      ))}
    </ol>
  )
}
