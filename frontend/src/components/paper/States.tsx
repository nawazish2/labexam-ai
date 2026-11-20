import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

/** A ring turning: something is happening. */
export function Spinner({ className, label }: { className?: string; label?: string }) {
  return (
    <span
      className={cn('paper-spinner', className)}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    />
  )
}

/** Grey bars standing in for a table's rows while they load. */
export function Skeleton({ rows = 6, columns = 5 }: { rows?: number; columns?: number }) {
  return (
    <div role="status" aria-label="Loading" className="flex flex-col">
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} className="flex h-14 items-center gap-6 border-b border-rule-soft px-3.5">
          {Array.from({ length: columns }, (_, col) => (
            <span
              key={col}
              className="h-3.5 rounded-xs bg-ruled-line"
              // Uneven widths read as text, not as a striped block
              style={{ width: `${[18, 26, 12, 16, 10, 20][(row + col) % 6]}%` }}
            />
          ))}
        </div>
      ))}
    </div>
  )
}

/**
 * The whole page, or a whole section, while it loads, when there is nothing in it, or when it
 * failed: an optional spinner, a serif title, a line under it and one action.
 */
export function StatePanel({
  kind,
  title,
  children,
  action,
  className,
}: {
  kind: 'loading' | 'empty' | 'error'
  title: ReactNode
  children?: ReactNode
  action?: ReactNode
  className?: string
}) {
  return (
    <div
      role={kind === 'error' ? 'alert' : 'status'}
      className={cn('flex flex-1 flex-col items-center justify-center gap-3.5 py-[120px] text-center', className)}
    >
      {kind === 'loading' && <Spinner />}
      <p className="m-0 max-w-[760px] text-[32px] leading-[1.2] font-medium text-balance">{title}</p>
      {children && <p className="m-0 max-w-[580px] text-[19px] leading-normal text-pretty text-muted">{children}</p>}
      {action}
    </div>
  )
}

/**
 * A problem that doesn't stop the page working, such as a lost connection during the exam:
 * the sheet stays usable and this sits above it with a Retry.
 */
export function ErrorBanner({
  title,
  children,
  action,
  icon,
}: {
  title: ReactNode
  children?: ReactNode
  action?: ReactNode
  icon?: ReactNode
}) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-4 gap-y-2.5 border-[1.5px] border-ink bg-sheet px-[18px] py-3.5">
      {icon ?? <OfflineIcon />}
      <span className="text-lg font-semibold">{title}</span>
      {children && <span className="flex-[1_1_300px] text-[17px] text-ink-2">{children}</span>}
      {action}
    </div>
  )
}

function OfflineIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="square">
      <path d="M2 8.5a15 15 0 0120 0M5.5 12a10 10 0 0113 0M9 15.5a5 5 0 016 0M12 19v.5" />
      <path d="M3 3l18 18" />
    </svg>
  )
}
