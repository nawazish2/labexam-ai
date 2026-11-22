// Printed SQL rows as a ruled table (the rows come from sqlRows in lib/sql.ts).

import { cn } from '@/lib/utils'

/** Printed rows as a ruled table. With no rows it says so instead of drawing an empty box. */
export function RowsTable({ rows, label, className }: { rows: string[][]; label: string; className?: string }) {
  if (rows.length === 0) {
    return <p className={cn('m-0 font-mono text-13 text-muted', className)}>(no rows)</p>
  }
  return (
    <div className={cn('relative max-h-72 min-w-0 overflow-auto border border-rule bg-sheet', className)}>
      <table className="w-full border-collapse font-mono text-13 leading-[1.5]">
        <caption className="sr-only">{label}</caption>
        <tbody>
          {rows.map((row, r) => (
            <tr key={r} className="not-last:border-b not-last:border-rule-soft">
              {row.map((value, c) => (
                <td key={c} className={cn('px-3 py-1.5 align-top whitespace-pre', value === 'NULL' && 'text-muted italic')}>
                  {value}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
