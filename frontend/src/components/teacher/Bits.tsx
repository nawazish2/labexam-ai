// Small pieces the teacher pages share: the page title, filter chips, the search box, an
// exam's lifecycle track and its status pill.

import { Check, ChevronRight, Search } from 'lucide-react'
import { Fragment, type ReactNode } from 'react'
import { Link } from 'react-router'

import { Pill } from '@/components/Pill'
import { PHASE_NAMES, type Phase } from '@/lib/teacher'
import { cn } from '@/lib/utils'

export function PageTitle({
  crumbs,
  eyebrow,
  title,
  pill,
  sub,
  actions,
}: {
  crumbs?: { to?: string; label: string }[]
  /** A line above the title, like today's date */
  eyebrow?: string
  title: ReactNode
  pill?: ReactNode
  sub?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div className="flex flex-wrap items-end gap-4">
      <div className="flex min-w-0 flex-col gap-1">
        {crumbs && (
          <nav aria-label="Breadcrumb" className="mb-1 flex flex-wrap items-center gap-1.5 text-13 text-tx3">
            {crumbs.map((crumb, index) => (
              <Fragment key={index}>
                {index > 0 && <ChevronRight className="size-3" />}
                {crumb.to ? (
                  <Link to={crumb.to} className="hover:text-ink">
                    {crumb.label}
                  </Link>
                ) : (
                  <span aria-current="page">{crumb.label}</span>
                )}
              </Fragment>
            ))}
          </nav>
        )}
        {eyebrow && <p className="text-13 text-tx3">{eyebrow}</p>}
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
          {pill}
        </div>
        {sub && <p className="text-base text-tx2">{sub}</p>}
      </div>
      {actions && <div className="ml-auto flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  )
}

export interface Chip<K extends string> {
  key: K
  label: string
  count?: number
  /** A coloured dot, in a state colour */
  dot?: string
}

export function FilterChips<K extends string>({
  label,
  chips,
  value,
  onChange,
  small = false,
}: {
  label: string
  chips: Chip<K>[]
  value: K
  onChange: (key: K) => void
  small?: boolean
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex flex-wrap gap-1.5">
      {chips.map((chip) => {
        const on = chip.key === value
        return (
          <button
            key={chip.key}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(chip.key)}
            className={cn(
              'inline-flex items-center gap-[7px] rounded-full px-[13px] text-13 font-medium whitespace-nowrap text-tx2 shadow-[inset_0_0_0_1px_#d2d2d7] hover:text-ink',
              small ? 'h-[30px] px-[11px] shadow-[inset_0_0_0_1px_#e8e8ed]' : 'h-8',
              on && 'bg-ink text-white shadow-none hover:text-white',
            )}
          >
            {chip.dot && <span className={cn('size-1.5 rounded-full', chip.dot)} />}
            {chip.label}
            {chip.count !== undefined && <span className="font-medium opacity-60">{chip.count}</span>}
          </button>
        )
      })}
    </div>
  )
}

export function SearchBox({
  value,
  onChange,
  placeholder,
  className,
}: {
  value: string
  onChange: (value: string) => void
  placeholder: string
  className?: string
}) {
  return (
    <label
      className={cn(
        'flex h-9 items-center gap-2 rounded-full bg-white px-3.5 text-13 shadow-[inset_0_0_0_1px_#d2d2d7] focus-within:shadow-[inset_0_0_0_1.5px_#1d1d1f,0_0_0_4px_rgb(0_0_0/0.07)]',
        className,
      )}
    >
      <Search className="size-3.5 shrink-0 text-tx3" />
      <input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="w-full min-w-0 bg-transparent outline-none placeholder:text-tx3"
      />
    </label>
  )
}

const PHASES: Phase[] = ['draft', 'live', 'marking', 'signed_off']

/** Draft, Live, Marking, Signed off, with the exam's place on it. */
export function Lifecycle({ phase }: { phase: Phase }) {
  const at = PHASES.indexOf(phase)
  return (
    <ol aria-label={`Exam is ${PHASE_NAMES[phase]}`} className="flex items-center gap-1.5">
      {PHASES.map((step, index) => {
        // Signed off is the end: nothing after it is "now"
        const done = index < at || (phase === 'signed_off' && index === at)
        const now = index === at && phase !== 'signed_off'
        return (
          <li key={step} className="flex items-center gap-1.5">
            {index > 0 && <span className="h-px w-4 shrink-0 bg-line2" />}
            <span
              className={cn(
                'flex items-center gap-1.5 text-xs whitespace-nowrap text-tx3',
                done && 'text-tx2',
                now && 'font-semibold text-ink',
              )}
            >
              <span
                className={cn(
                  'size-2 shrink-0 rounded-full bg-line',
                  done && 'bg-ink',
                  now && 'bg-white shadow-[inset_0_0_0_2px_#1d1d1f]',
                )}
              />
              {PHASE_NAMES[step]}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

export function PhasePill({ phase, children }: { phase: Phase; children?: ReactNode }) {
  switch (phase) {
    case 'draft':
      return <Pill tone="grey">Draft</Pill>
    case 'live':
      return (
        <Pill tone="green" live>
          {children ?? 'Live'}
        </Pill>
      )
    case 'marking':
      return <Pill tone="orange">{children ?? 'Marking'}</Pill>
    case 'signed_off':
      return (
        <Pill tone="grey">
          <Check className="size-3" strokeWidth={2.5} />
          Signed off
        </Pill>
      )
  }
}

/** A big number with a label, for the rows of counts on the home page and results. */
export function Tile({
  label,
  dot,
  value,
  out,
  sub,
  children,
  className,
}: {
  label: string
  dot?: string
  value: ReactNode
  out?: ReactNode
  sub?: ReactNode
  children?: ReactNode
  className?: string
}) {
  return (
    <div className={cn('flex min-w-0 items-end justify-between gap-2 rounded-xl bg-white px-5 py-4 shadow-card', className)}>
      <div className="flex min-w-0 flex-col gap-1">
        <span className="flex items-center gap-2 text-13 font-medium text-tx2">
          {dot && <span className={cn('size-[7px] rounded-full', dot)} />}
          {label}
        </span>
        <span className="text-3xl font-semibold tracking-tight">
          {value}
          {out && <span className="text-base font-medium text-tx3"> {out}</span>}
        </span>
        {sub && <span className="truncate text-xs text-tx3">{sub}</span>}
      </div>
      {children}
    </div>
  )
}
