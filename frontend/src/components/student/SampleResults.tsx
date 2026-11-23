// "Sample test results" under the answer sheet. Sample runs never count towards marks, and
// they never include a hidden test (the API leaves those out too).

import { useId } from 'react'

import { Cross, TestRow, Tick } from '@/components/paper'
import { RowsTable } from '@/components/student/SqlRows'
import { sqlRows } from '@/lib/sql'
import { clockTime, count } from '@/lib/format'
import { type Run, type RunResult, VERDICTS } from '@/lib/student'

export function SampleResults({
  run,
  ranAt,
  error,
  samples,
  sql = false,
}: {
  run: Run | null
  ranAt: Date | null
  error: string | null
  /** How many samples the question has, for the rows before the first run */
  samples: number
  /** An SQL answer: its output is rows, shown as tables */
  sql?: boolean
}) {
  const heading = useId()
  const running = run !== null && (run.status === 'queued' || run.status === 'grading')
  const compiler = run?.compile_output || run?.error || null

  return (
    <section aria-labelledby={heading} className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline gap-x-6 gap-y-2 border-b border-ink pb-2.5">
        <h2 id={heading} className="m-0 text-2xl font-semibold">
          {sql ? 'Result on sample data' : 'Sample test results'}
        </h2>
        <span className={running ? 'paper-cap paper-pulse' : 'paper-cap'} aria-live="polite">
          {running ? (sql ? 'Running your query…' : 'Running in the sandbox…') : ranAt ? `Last run ${clockTime(ranAt)}` : 'Not run yet'}
        </span>
      </div>

      {error && (
        <p role="alert" className="m-0 text-[17px] font-semibold">
          {error}
        </p>
      )}

      {run?.status === 'failed' && (
        <p className="m-0 text-[17px]">The code runner had a problem, not your code. Run it again in a moment.</p>
      )}

      {run?.status === 'compile_error' && (
        <div className="border-[1.5px] border-ink bg-sheet">
          <div className="border-b border-rule px-4 py-2.5">
            <span className="font-mono text-13 font-semibold">{sql ? 'Your query didn’t run' : 'Your code didn’t compile'}</span>
          </div>
          <pre className="m-0 max-h-60 overflow-auto px-4 py-3 font-mono text-13 leading-[1.6] whitespace-pre-wrap">
            {compiler ?? 'No message from the compiler.'}
          </pre>
        </div>
      )}

      {(run === null || running) && samples > 0 && (
        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(200px,100%),1fr))] border-t border-l border-rule">
          {Array.from({ length: samples }, (_, i) => (
            <TestRow
              key={i}
              layout="tile"
              audience="student"
              status={running ? 'running' : 'waiting'}
              name={`Sample ${i + 1}`}
              note={running ? 'running' : 'not run yet'}
            />
          ))}
        </div>
      )}

      {run?.status === 'graded' && sql && (
        <div className="flex flex-col gap-6">
          {run.results.map((result, i) => (
            <SqlResult key={result.position} result={result} n={i + 1} several={run.results.length > 1} />
          ))}
        </div>
      )}

      {run?.status === 'graded' && !sql && (
        <div className="flex flex-col gap-3">
          <div className="grid grid-cols-[repeat(auto-fit,minmax(min(200px,100%),1fr))] border-t border-l border-rule">
            {run.results.map((result, i) => (
              <TestRow
                key={result.position}
                layout="tile"
                audience="student"
                status={result.verdict === 'passed' ? 'pass' : 'fail'}
                name={`Sample ${i + 1}`}
                note={result.verdict === 'passed' ? `${(result.time_ms / 1000).toFixed(2)} s` : VERDICTS[result.verdict].toLowerCase()}
              />
            ))}
          </div>
          {/* A failed sample shows what came out, next to what was expected: samples are public */}
          {run.results
            .filter((result) => result.verdict !== 'passed')
            .map((result) => {
              const n = run.results.indexOf(result) + 1
              return (
                <div key={result.position} className="grid border border-rule bg-sheet sm:grid-cols-3">
                  <Cell label={`Sample ${n} · input`} text={result.input} />
                  <Cell label="Expected" text={result.expected_output} />
                  <Cell label="Your output" text={result.output || result.stderr} />
                </div>
              )
            })}
        </div>
      )}

      <p className="m-0 text-[17px] leading-normal text-ink-2">
        {sql
          ? 'Your query runs on the sample data here. After you hand in, it is checked against hidden data with different rows.'
          : 'These are the sample tests only. The hidden tests run after you hand in, and their results come with your marks.'}
      </p>
    </section>
  )
}

function Cell({ label, text }: { label: string; text: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-1 border-rule px-4 py-3 not-first:border-t sm:not-first:border-t-0 sm:not-first:border-l">
      <span className="paper-cap">{label}</span>
      <pre className="m-0 max-h-32 overflow-auto font-mono text-13 leading-[1.6] whitespace-pre-wrap">{text || ' '}</pre>
    </div>
  )
}

/** One sample database: the rows the query returned, and whether they are the expected ones */
function SqlResult({ result, n, several }: { result: RunResult; n: number; several: boolean }) {
  const yours = sqlRows(result.output)
  const expected = sqlRows(result.expected_output)
  const passed = result.verdict === 'passed'
  const compared = !passed && result.verdict !== 'runtime_error'
  return (
    <div className="flex flex-col gap-2.5">
      <span className="paper-cap">
        {several && `Sample ${n} · `}
        {passed && `${count(yours.length, 'row')} · `}
        {result.time_ms} ms
      </span>
      {result.verdict === 'runtime_error' ? (
        <pre className="m-0 max-h-40 overflow-auto border border-rule bg-sheet px-4 py-3 font-mono text-13 leading-[1.6] whitespace-pre-wrap">
          {result.stderr || 'No message from the database.'}
        </pre>
      ) : !compared ? (
        <RowsTable rows={yours} label={`Rows your query returned on sample ${n}`} />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="flex min-w-0 flex-col gap-1.5">
            <span className="paper-cap">Rows expected · {expected.length}</span>
            <RowsTable rows={expected} label={`Rows expected on sample ${n}`} />
          </div>
          <div className="flex min-w-0 flex-col gap-1.5">
            <span className="paper-cap">Your rows · {yours.length}</span>
            <RowsTable rows={yours} label={`Rows your query returned on sample ${n}`} />
          </div>
        </div>
      )}
      <p className="m-0 flex items-center gap-2.5 text-[17px]">
        {passed ? <Tick label={null} /> : <Cross label={null} />}
        {passed
          ? 'Matches the expected output for the sample data.'
          : result.verdict === 'wrong_answer'
            ? 'Doesn’t match the expected rows yet.'
            : result.verdict === 'runtime_error'
              ? 'Your query stopped with an error. Fix it and run it again.'
              : `${VERDICTS[result.verdict]}.`}
      </p>
    </div>
  )
}
