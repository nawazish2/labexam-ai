import { Check, Copy } from 'lucide-react'
import { useState } from 'react'

import { Panel } from '@/components/student/StudentChrome'
import type { Question, Run } from '@/lib/student'
import { cn } from '@/lib/utils'

/** The student's own question on the left of the editor, with the samples and a checklist. */
export function QuestionPanel({ question, lastRun }: { question: Question; lastRun: Run | null }) {
  const finished = lastRun && lastRun.status !== 'queued' && lastRun.status !== 'grading'
  const compiles = finished ? lastRun.status !== 'compile_error' : null
  const samplesPass =
    finished && lastRun.status === 'graded' ? lastRun.passed === lastRun.total : null
  const samples = question.samples.length
  return (
    <Panel className="flex min-h-0 flex-col overflow-hidden lg:w-[372px] lg:shrink-0">
      <div className="flex min-h-0 grow flex-col gap-3 overflow-y-auto px-[22px] pt-[22px] pb-2">
        <span className="inline-flex h-6 items-center gap-[7px] self-start rounded-full bg-g1 pr-2.5 pl-2 text-xs font-medium text-tx2">
          <i className="size-2 rounded-full bg-ink" />
          Your version of the question
        </span>
        <h1 className="text-2xl font-semibold tracking-tight">{question.title}</h1>
        <div className="grid grid-cols-2 rounded-lg bg-g1">
          <Meta label="Time limit" value={`${question.time_limit_ms / 1000} s`} />
          <Meta label="Memory" value={`${question.memory_limit_mb} MB`} />
        </div>
        <p className="text-sm leading-[23px] whitespace-pre-wrap text-ink-2">{question.statement}</p>
        {samples > 0 && (
          <div className="overflow-hidden rounded-lg shadow-line">
            <div className="grid grid-cols-[54px_1fr_64px_28px] gap-2 bg-g2 py-2 pr-2 pl-3 text-cap font-semibold text-tx3">
              <span>Sample</span>
              <span>Input</span>
              <span>Output</span>
              <span />
            </div>
            {question.samples.map((sample, index) => (
              <div
                key={index}
                className="grid grid-cols-[54px_1fr_64px_28px] items-start gap-2 border-t border-line py-2 pr-2 pl-3"
              >
                <span className="mono text-13 text-tx3">{index + 1}</span>
                <pre className="mono overflow-x-auto text-13 leading-[18px]">{sample.input}</pre>
                <pre className="mono overflow-x-auto text-13 leading-[18px]">
                  {sample.expected_output}
                </pre>
                <CopyButton text={sample.input} label={`Copy sample ${index + 1} input`} />
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="shrink-0 px-4 pt-3.5 pb-4">
        <div className="flex flex-col gap-[7px] rounded-lg bg-g1 px-3.5 py-3">
          <span className="text-13 font-semibold tracking-snug">Before you hand in</span>
          <ul className="flex flex-col gap-[5px]">
            <Ready ok={compiles}>Code compiles</Ready>
            {samples > 0 && (
              <Ready ok={samplesPass}>
                {samples === 1 ? 'The sample passes' : samples === 2 ? 'Both samples pass' : `All ${samples} samples pass`}
              </Ready>
            )}
            <li className="flex items-center gap-2 text-13 text-tx2">
              <span className="grid size-4 shrink-0 place-items-center rounded-full bg-white text-cap font-semibold text-tx3 shadow-[inset_0_0_0_1px_#d2d2d7]">
                ?
              </span>
              Hidden tests run after you hand in
            </li>
          </ul>
        </div>
      </div>
    </Panel>
  )
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5 px-3 py-2.5 [&+&]:border-l-[1.5px] [&+&]:border-white">
      <span className="text-cap text-tx3">{label}</span>
      <b className="text-sm font-semibold tracking-snug">{value}</b>
    </div>
  )
}

/** ok: true passed, false failed, null not run yet */
function Ready({ ok, children }: { ok: boolean | null; children: React.ReactNode }) {
  return (
    <li className="flex items-center gap-2 text-13 text-tx2">
      <span
        className={cn(
          'grid size-4 shrink-0 place-items-center rounded-full text-cap font-semibold',
          ok === true && 'bg-pass-tint text-[#15803d]',
          ok === false && 'bg-fail-tint text-fail',
          ok === null && 'bg-white text-tx3 shadow-[inset_0_0_0_1px_#d2d2d7]',
        )}
      >
        {ok === true ? <Check className="size-2.5" strokeWidth={3} /> : ok === false ? '!' : ''}
      </span>
      {children}
      {ok === null && <span className="text-tx3">· run the samples to check</span>}
    </li>
  )
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className="grid size-6 cursor-pointer place-items-center rounded-sm bg-g1 text-tx3 hover:text-ink"
      onClick={() =>
        navigator.clipboard?.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 1500)
        })
      }
    >
      {copied ? <Check className="size-3" /> : <Copy className="size-3" />}
    </button>
  )
}
