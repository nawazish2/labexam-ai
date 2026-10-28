import { Check, X } from 'lucide-react'
import { useState } from 'react'

import { clockTime } from '@/lib/format'
import { type Run, VERDICTS } from '@/lib/student'
import { cn } from '@/lib/utils'

/** Sample runs and compiler output under the editor. Runs never count towards marks. */
export function RunPanel({
  run,
  runNumber,
  ranAt,
  error,
}: {
  run: Run | null
  runNumber: number
  ranAt: Date | null
  error: string | null
}) {
  const [tab, setTab] = useState<'samples' | 'compiler'>('samples')
  const running = run && (run.status === 'queued' || run.status === 'grading')
  const compilerText = run?.compile_output || run?.error || null
  const shown = run?.status === 'compile_error' ? 'compiler' : tab

  return (
    <div className="flex max-h-[42%] shrink-0 flex-col gap-2.5 border-t border-line bg-g2 px-3.5 pt-2.5 pb-3.5">
      <div className="flex items-center gap-1" role="tablist">
        <Tab on={shown === 'samples'} onClick={() => setTab('samples')}>
          Sample runs
          {run?.status === 'graded' && (
            <span
              className={cn(
                'inline-flex h-[19px] items-center rounded-full px-[7px] text-cap',
                run.passed === run.total ? 'bg-pass-tint text-[#15803d]' : 'bg-fail-tint text-fail',
              )}
            >
              {run.passed} of {run.total}
            </span>
          )}
        </Tab>
        <Tab on={shown === 'compiler'} onClick={() => setTab('compiler')}>
          Compiler
          {run?.status === 'compile_error' && <span className="size-1.5 rounded-full bg-fail" />}
        </Tab>
        <span className="ml-auto hidden text-xs text-tx3 sm:inline">
          {ranAt ? `Run ${runNumber} · ${clockTime(ranAt)} · ` : ''}samples only, never marked
        </span>
      </div>

      <div className="flex min-h-0 flex-col gap-2 overflow-y-auto" role="tabpanel" aria-live="polite">
        {error && <p className="text-13 text-fail">{error}</p>}
        {!run && !error && (
          <p className="text-13 text-tx3">
            Run your code on the samples to check it before you hand in. Press Ctrl + Enter.
          </p>
        )}
        {running && (
          <p className="flex items-center gap-2 text-13 text-tx2">
            <span className="size-3.5 animate-spin rounded-full border-2 border-line border-t-ink" />
            Running on the samples…
          </p>
        )}
        {run?.status === 'failed' && (
          <p className="text-13 text-fail">
            The code runner had a problem, not your code. Run it again in a moment.
          </p>
        )}
        {shown === 'compiler' && run && !running && (
          <pre className="mono rounded-lg bg-white p-3 text-13 leading-[18px] whitespace-pre-wrap shadow-line">
            {compilerText ?? 'Compiled with no messages.'}
          </pre>
        )}
        {shown === 'samples' &&
          run?.status === 'graded' &&
          run.results.map((result, index) => {
            const ok = result.verdict === 'passed'
            return (
              <div
                key={result.position}
                className="grid overflow-hidden rounded-lg bg-white shadow-line sm:grid-cols-[150px_repeat(3,minmax(0,1fr))]"
              >
                <div className="flex items-center gap-2.5 px-3.5 py-2.5">
                  <span
                    className={cn(
                      'grid size-[22px] shrink-0 place-items-center rounded-full',
                      ok ? 'bg-pass-tint text-[#15803d]' : 'bg-fail-tint text-fail',
                    )}
                  >
                    {ok ? <Check className="size-3" strokeWidth={3} /> : <X className="size-3" strokeWidth={3} />}
                  </span>
                  <div className="flex flex-col leading-[17px]">
                    <span className="text-13 font-semibold">Sample {index + 1}</span>
                    <span className="mono text-cap text-tx3">
                      {ok ? `${result.time_ms} ms` : VERDICTS[result.verdict]}
                    </span>
                  </div>
                </div>
                <Cell label="Input" text={result.input} />
                <Cell label="Expected" text={result.expected_output} />
                <Cell
                  label="Your output"
                  text={result.output || result.stderr}
                  className={ok ? 'text-[#15803d]' : 'text-fail'}
                />
              </div>
            )
          })}
      </div>
    </div>
  )
}

function Tab({
  on,
  onClick,
  children,
}: {
  on: boolean
  onClick: () => void
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={on}
      onClick={onClick}
      className={cn(
        'flex h-[30px] cursor-pointer items-center gap-[7px] rounded-md px-3 text-13 font-medium text-tx3',
        on && 'bg-white text-ink shadow-[0_1px_3px_rgb(0_0_0/0.08),0_0_0_0.5px_rgb(0_0_0/0.06)]',
      )}
    >
      {children}
    </button>
  )
}

function Cell({ label, text, className }: { label: string; text: string; className?: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-[3px] border-t border-line px-3.5 py-2.5 sm:border-t-0 sm:border-l">
      <span className="cap">{label}</span>
      <pre className={cn('mono max-h-24 overflow-auto text-13 leading-[18px]', className)}>
        {text || ' '}
      </pre>
    </div>
  )
}
