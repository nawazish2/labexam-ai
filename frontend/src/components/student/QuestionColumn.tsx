// The question on the left of the answer sheet: the student's own variant, its samples and any
// data files. Only sample tests are ever shown here; hidden tests stay hidden until hand-in.

import { useState } from 'react'

import { comparedBy, fileSize, type Question } from '@/lib/student'

export function QuestionColumn({ question, sql }: { question: Question; sql: boolean }) {
  return (
    <section aria-label="Question" className="flex min-w-0 flex-[1_1_360px] flex-col gap-[22px] lg:max-w-[470px]">
      <div className="flex items-start gap-[18px]">
        <span aria-hidden="true" className="text-[84px] leading-[0.8] font-medium italic">
          1
        </span>
        <div className="flex min-w-0 flex-col gap-2 pt-1">
          <span className="paper-cap text-ink">Your variant</span>
          <h1 className="m-0 text-[32px] leading-[1.12] font-semibold tracking-[-0.015em] text-balance break-words">
            {question.title}
          </h1>
        </div>
      </div>

      <p className="m-0 text-[19px] leading-[1.55] text-pretty whitespace-pre-wrap">{question.statement}</p>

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
            <div key={index} className="flex flex-col gap-2 border-b border-rule pb-3 last:border-b-0">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-13 font-semibold">
                  Sample {index + 1}
                  {sql && ' · the database'}
                </span>
                <CopyButton text={sample.input} label={`Copy sample ${index + 1} ${sql ? 'database' : 'input'}`} />
              </div>
              <Block label={sql ? 'Tables' : 'Input'} text={sample.input} />
              <Block label={sql ? 'Rows your query should return' : 'Output'} text={sample.expected_output || (sql ? '(no rows)' : '')} />
            </div>
          ))}
          {sql && (
            <p className="m-0 text-[15px] text-muted">
              Values are split by “ | ”. Rows are compared in any order unless your query has ORDER BY.
            </p>
          )}
        </div>
      )}

      {question.checker !== 'exact' && (
        <p className="m-0 text-[17px] leading-normal text-ink-2">{comparedBy(question.checker, question.tolerance)}</p>
      )}

      <p className="m-0 text-base leading-[1.55] text-pretty text-muted italic">
        Hidden tests run when you hand in. A short spoken viva then asks you to explain the code you wrote.
      </p>
    </section>
  )
}

function Block({ label, text }: { label: string; text: string }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="paper-cap">{label}</span>
      <pre className="m-0 max-h-48 overflow-auto font-mono text-[15px] leading-[1.7] whitespace-pre-wrap">{text || ' '}</pre>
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
