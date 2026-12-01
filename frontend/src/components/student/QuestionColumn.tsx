// The question on the left of the answer sheet: the student's own variant, its samples and any
// data files. Only sample tests are ever shown here; hidden tests stay hidden until hand-in.

import { useState } from 'react'

import { RowsTable } from '@/components/student/SqlRows'
import { sqlRows, sqlSchema } from '@/lib/sql'
import { cn } from '@/lib/utils'
import { comparedBy, fileSize, type Question } from '@/lib/student'

export function QuestionColumn({
  question,
  sql,
  number = 1,
  marks,
}: {
  question: Question
  sql: boolean
  /** Which question of the paper: 1 for Q1 */
  number?: number
  /** What its hidden tests are worth, shown when the paper has several questions */
  marks?: number
}) {
  // Every sample database has the same tables, so the first one gives the schema
  const tables = sql && question.samples.length > 0 ? sqlSchema(question.samples[0].input) : []
  return (
    <section aria-label="Question" className="flex min-w-0 flex-[1_1_360px] flex-col gap-[22px] lg:max-w-[470px]">
      <div className="flex items-start gap-[18px]">
        <span aria-hidden="true" className="text-[84px] leading-[0.8] font-medium italic">
          {number}
        </span>
        <div className="flex min-w-0 flex-col gap-2 pt-1">
          <span className="paper-cap text-ink">
            {marks === undefined ? 'Your variant' : `Your variant · ${marks} ${marks === 1 ? 'mark' : 'marks'}`}
          </span>
          <h1 className="m-0 text-[32px] leading-[1.12] font-semibold tracking-[-0.015em] text-balance break-words">
            {question.title}
          </h1>
        </div>
      </div>

      <Statement text={question.statement} />

      <dl className="m-0 flex flex-wrap gap-x-7 gap-y-1 border-y border-rule py-3 text-[17px]">
        <div className="flex items-baseline gap-2">
          <dt className="paper-cap">Time limit</dt>
          <dd className="m-0 paper-num">{question.time_limit_ms / 1000} s</dd>
        </div>
        <div className="flex items-baseline gap-2">
          <dt className="paper-cap">Memory</dt>
          <dd className="m-0 paper-num">{question.memory_limit_mb} MB</dd>
        </div>
      </dl>

      {tables.length > 0 && (
        <div className="flex flex-col gap-2.5">
          <span className="paper-cap">{tables.length === 1 ? 'The table' : 'The tables'}</span>
          <dl className="m-0 flex flex-col gap-2">
            {tables.map((table) => (
              <div key={table.name} className="flex flex-col gap-0.5">
                <dt className="font-mono text-[15px] font-semibold break-all">{table.name}</dt>
                <dd className="m-0 font-mono text-13 leading-[1.6] break-words text-ink-2">{table.columns.join(', ')}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      {question.files.length > 0 && (
        <div className="flex flex-col gap-2.5">
          <span className="paper-cap">Data {question.files.length === 1 ? 'file' : 'files'} next to your program</span>
          {question.files.map((file) => (
            <div key={file.name} className="border border-rule bg-sheet">
              <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-rule px-3 py-2">
                <span className="font-mono text-13 font-semibold break-all">{file.name}</span>
                <span className="paper-cap">
                  {fileSize(file.size)} · {file.lines} {file.lines === 1 ? 'line' : 'lines'}
                </span>
              </div>
              <pre className="m-0 max-h-32 overflow-auto px-3 py-2 font-mono text-13 leading-[1.6]">
                {file.preview || '(empty)'}
                {file.lines > 6 && <span className="text-muted">{'\n'}…</span>}
              </pre>
            </div>
          ))}
        </div>
      )}

      {question.samples.length > 0 && (
        <div className="flex flex-col gap-3">
          <span className="paper-cap">{question.samples.length === 1 ? 'Example' : 'Examples'}</span>
          {question.samples.map((sample, index) => (
            <div key={index} className="flex flex-col gap-3 border-b border-rule pb-3 last:border-b-0">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-13 font-semibold">
                  Sample {index + 1}
                </span>
                <CopyButton text={sample.input} label={`Copy sample ${index + 1} ${sql ? 'database' : 'input'}`} />
              </div>
              {sql ? (
                // The tables are listed above, so the SQL behind them is folded away until wanted
                <details className="group border border-rule bg-sheet">
                  <summary className="paper-focus flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 px-3 font-mono text-13 font-semibold [&::-webkit-details-marker]:hidden">
                    The SQL that creates and fills this database
                    <span aria-hidden="true" className="transition-transform group-open:rotate-90">›</span>
                  </summary>
                  <pre className="m-0 max-h-48 overflow-auto border-t border-rule px-3 py-2 font-mono text-13 leading-[1.7] whitespace-pre-wrap">
                    {sample.input || ' '}
                  </pre>
                </details>
              ) : (
                <Block label="Input" text={sample.input} />
              )}
              {sql ? (
                <div className="flex flex-col gap-1">
                  <span className="paper-cap">Rows your query should return</span>
                  <RowsTable rows={sqlRows(sample.expected_output)} label={`Rows expected on sample ${index + 1}`} />
                </div>
              ) : (
                <Block label="Output" text={sample.expected_output} />
              )}
            </div>
          ))}
          {sql && (
            <p className="m-0 text-[15px] text-muted">
              Rows are compared in any order unless your query has ORDER BY. The column names don’t matter, only the values.
            </p>
          )}
        </div>
      )}

      {question.checker !== 'exact' && (
        <p className="m-0 text-[17px] leading-normal text-ink-2">{comparedBy(question.checker, question.tolerance)}</p>
      )}

      <p className="m-0 text-base leading-[1.55] text-pretty text-muted italic">
        {sql
          ? 'When you hand in, a short spoken viva asks you to explain your query.'
          : 'Hidden tests run when you hand in. A short spoken viva then asks you to explain the code you wrote.'}
      </p>
    </section>
  )
}

/**
 * The statement as the teacher wrote it. Indented lines (a table's columns, a code sample) are
 * set in mono and kept on one line each, so "name TEXT," never wraps onto a line of its own.
 */
function Statement({ text }: { text: string }) {
  const parts: { indented: boolean; lines: string[] }[] = []
  for (const line of text.replace(/\s+$/, '').split('\n')) {
    const indented = /^(\s{2,}|\t)\S/.test(line)
    const last = parts.at(-1)
    if (last && last.indented === indented) last.lines.push(line)
    else parts.push({ indented, lines: [line] })
  }
  return (
    <div className="flex flex-col gap-2">
      {parts.map((part, index) =>
        part.indented ? (
          <pre key={index} className="m-0 overflow-x-auto font-mono text-[15px] leading-[1.7] text-ink-2">
            {part.lines.map((line) => line.trimStart()).join('\n')}
          </pre>
        ) : (
          <p key={index} className="m-0 text-[19px] leading-[1.55] text-pretty whitespace-pre-wrap">
            {part.lines.join('\n')}
          </p>
        ),
      )}
    </div>
  )
}

function Block({ label, text, boxed = false }: { label: string; text: string; boxed?: boolean }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="paper-cap">{label}</span>
      <pre
        className={cn(
          'm-0 max-h-48 overflow-auto font-mono leading-[1.7] whitespace-pre-wrap',
          boxed ? 'border border-rule bg-sheet px-3 py-2 text-13' : 'text-[15px]',
        )}
      >
        {text || ' '}
      </pre>
    </div>
  )
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      type="button"
      aria-label={label}
      className="paper-focus min-h-11 cursor-pointer px-1 font-mono text-13 font-semibold text-ink underline underline-offset-4"
      onClick={() =>
        navigator.clipboard?.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 1500)
        })
      }
    >
      {copied ? 'Copied' : 'Copy'}
    </button>
  )
}
