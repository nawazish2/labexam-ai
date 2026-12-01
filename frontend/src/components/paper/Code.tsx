import type { CSSProperties, ReactNode } from 'react'

import { Card } from '@/components/paper/Surfaces'
import { cn } from '@/lib/utils'

/**
 * Read-only code on ruled paper, with line numbers in the margin. Highlighted lines get the
 * yellow highlighter and a bold number: the lines a viva question is about, or two answers'
 * matching lines in a copy check. The highlighter marks code lines and nothing else.
 */
export function HighlightedCode({
  code,
  firstLine = 1,
  highlight = [],
  label,
  wrap = false,
  className,
}: {
  code: string
  /** The number of the first line shown, when showing part of a file */
  firstLine?: number
  /** Line numbers (as numbered in the file) to highlight */
  highlight?: number[]
  /** What the code is, for screen readers */
  label: string
  /** Wrap long lines inside the box instead of scrolling sideways (narrow panels) */
  wrap?: boolean
  className?: string
}) {
  const marked = new Set(highlight)
  const lines = code.replace(/\n$/, '').split('\n')
  return (
    <figure className={cn('m-0 overflow-x-auto py-3', className)} aria-label={label}>
      <pre className="m-0 font-mono text-[15px] leading-[28px]">
        {lines.map((text, i) => {
          const n = firstLine + i
          const on = marked.has(n)
          return (
            <div key={n} className={cn('flex', !wrap && 'min-w-fit', on && 'bg-highlighter')}>
              <span
                aria-hidden="true"
                className={cn(
                  'w-14 flex-none border-r-[1.5px] border-margin-red pr-3 text-right text-13 leading-[28px] select-none',
                  on ? 'font-semibold text-ink' : 'text-faint',
                )}
              >
                {n}
              </span>
              <code className={cn('pr-6 pl-4', wrap ? 'min-w-0 [overflow-wrap:anywhere] whitespace-pre-wrap' : 'whitespace-pre')}>
                {on && <span className="sr-only">Highlighted: </span>}
                {text || ' '}
              </code>
            </div>
          )
        })}
      </pre>
    </figure>
  )
}

/**
 * The answer sheet: a card with the file name and language across the top, the ruled writing
 * area, and the Run / Reset buttons along the bottom.
 */
export function AnswerSheet({
  fileName,
  meta,
  status,
  actions,
  children,
  className,
}: {
  /** Such as "solution.py" */
  fileName: string
  /** Such as "Python 3.11 · sandboxed" */
  meta?: ReactNode
  /** Right side of the top row, such as "17 lines · autosaved" */
  status?: ReactNode
  /** The footer buttons */
  actions?: ReactNode
  /** The editor, or HighlightedCode for a read-only copy */
  children: ReactNode
  className?: string
}) {
  return (
    <Card className={className}>
      <div className="flex flex-wrap items-center gap-x-[18px] gap-y-2.5 border-b-[1.5px] border-ink px-[18px] py-3">
        <span className="font-mono text-sm font-semibold">{fileName}</span>
        {meta && <span className="paper-cap">{meta}</span>}
        <div className="flex-1" />
        {status && (
          <span className="paper-cap" aria-live="polite">
            {status}
          </span>
        )}
      </div>
      {/* The writing area starts 12px down, so the ruled lines start there too */}
      <div className="ruled" style={{ '--ruled-offset': '12px' } as CSSProperties}>
        {children}
      </div>
      {actions && <div className="flex flex-wrap gap-3 border-t-[1.5px] border-ink px-[18px] py-3.5">{actions}</div>}
    </Card>
  )
}
