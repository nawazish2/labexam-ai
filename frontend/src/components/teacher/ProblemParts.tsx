// Pieces the problem editor and the version review share: the header with its two tabs, the
// tests table, the solution editor and the card that shows how the solution did on its tests.

import { Check as CheckIcon, Loader2, Play, Plus, X } from 'lucide-react'
import { lazy, type ReactNode, Suspense, useState } from 'react'
import { NavLink } from 'react-router'

import { Pill } from '@/components/Pill'
import { Panel } from '@/components/Surface'
import { PageTitle } from '@/components/teacher/Bits'
import { Button } from '@/components/ui/button'
import { HOME } from '@/lib/auth'
import {
  inPool,
  MAX_VIVA_INPUTS,
  POOL_TARGET,
  type Problem,
  SOLUTION_LANGUAGES,
  type SolutionRun,
  STARTERS,
  type TestIn,
  useSolutionOutputs,
  type Variant,
} from '@/lib/problems'
import { type Checker, comparedBy, type Language, LANGUAGE_NAMES, VERDICTS } from '@/lib/student'
import { type Check, useSubmission } from '@/lib/teacher'
import { cn } from '@/lib/utils'

const CodeEditor = lazy(() => import('@/components/CodeEditor'))

export function ProblemHeader({
  problem,
  title,
  actions,
}: {
  problem: Problem | null
  title: string
  actions?: ReactNode
}) {
  const original = problem?.variants.find((variant) => variant.number === 0)
  const pool = problem?.variants.filter(inPool).length ?? 0
  const base = `${HOME.teacher}/problems/${problem?.id ?? 'new'}`
  const tab = 'mr-[22px] -mb-px border-b-2 px-1 py-2.5 text-sm font-medium whitespace-nowrap'
  return (
    <>
      <PageTitle
        crumbs={[{ to: `${HOME.teacher}/problems`, label: 'Problems' }, { label: title || 'New problem' }]}
        title={title || 'New problem'}
        pill={original && <CheckPill check={original.check} />}
        actions={actions}
      />
      <nav aria-label="Problem" className="flex overflow-x-auto border-b border-line">
        <NavLink
          to={base}
          end
          className={({ isActive }) => cn(tab, isActive ? 'border-ink text-ink' : 'border-transparent text-tx3 hover:text-ink')}
        >
          Problem and tests
        </NavLink>
        {problem ? (
          <NavLink
            to={`${base}/versions`}
            className={({ isActive }) =>
              cn(tab, isActive ? 'border-ink text-ink' : 'border-transparent text-tx3 hover:text-ink')
            }
          >
            Versions · {pool} of {POOL_TARGET}
          </NavLink>
        ) : (
          <span aria-disabled="true" title="Save the problem first" className={cn(tab, 'border-transparent text-line2')}>
            Versions
          </span>
        )}
      </nav>
    </>
  )
}

function CheckPill({ check }: { check: Check | null }) {
  if (check?.status === 'passed') {
    return (
      <Pill tone="green">
        <CheckIcon className="size-3" />
        Ready for exams
      </Pill>
    )
  }
  if (check?.status === 'failed') return <Pill tone="red">Not ready · your solution fails</Pill>
  return <Pill tone="grey">Checking your solution…</Pill>
}

/** A labelled field, the label above */
export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="flex min-w-0 flex-col gap-[7px]">
      <span className="text-13 font-semibold">{label}</span>
      {children}
      {hint && <span className="text-xs text-tx3">{hint}</span>}
    </label>
  )
}

export const textArea =
  'w-full min-w-0 rounded-lg bg-white px-3.5 py-3 text-sm leading-[23px] text-ink shadow-[inset_0_0_0_1px_#d2d2d7] outline-none placeholder:text-tx3 focus-visible:shadow-[inset_0_0_0_1.5px_#1d1d1f,0_0_0_4px_rgb(0_0_0/0.07)]'

const cellArea =
  'mono block max-h-40 min-h-[34px] w-full resize-none rounded-md bg-transparent px-2 py-1.5 text-13 leading-5 outline-none [field-sizing:content] hover:bg-g2 focus-visible:bg-white focus-visible:shadow-[inset_0_0_0_1.5px_#1d1d1f]'

/** Spare inputs for the viva: the student says what their own code prints for one of them. */
export function VivaInputsEditor({ inputs, onChange }: { inputs: string[]; onChange: (inputs: string[]) => void }) {
  return (
    <Panel aria-label="Viva inputs" className="flex flex-col gap-3.5 p-[22px]">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-lg font-semibold tracking-tight">Viva inputs</h2>
        <span className="text-13 text-tx3">optional · never shown before the viva</span>
        <Button
          variant="light"
          size="sm"
          className="ml-auto"
          disabled={inputs.length >= MAX_VIVA_INPUTS}
          onClick={() => onChange([...inputs, ''])}
        >
          <Plus />
          Add input
        </Button>
      </div>
      {inputs.map((input, index) => (
        <div key={index} className="flex items-start gap-2">
          <textarea
            aria-label={`Viva input ${index + 1}`}
            value={input}
            rows={1}
            maxLength={10_000}
            placeholder={'5\n3 1 4 1 5'}
            onChange={(event) => onChange(inputs.map((old, i) => (i === index ? event.target.value : old)))}
            className={`${textArea} mono text-13 [field-sizing:content]`}
          />
          <Button
            variant="ghost"
            size="icon"
            className="mt-1 size-8"
            aria-label={`Remove viva input ${index + 1}`}
            onClick={() => onChange(inputs.filter((_, i) => i !== index))}
          >
            <X />
          </Button>
        </div>
      ))}
      <p className="text-13 text-tx2">
        In the viva each student is asked what their own code prints for one of these, and the answer is checked by
        running their code. Keep them small enough to work out by hand. Without any, the question uses an input the
        model picks, or a sample.
      </p>
    </Panel>
  )
}

/** The tests, each with its input and expected output, shown to students as a sample or hidden. */
export function TestsEditor({
  tests,
  onChange,
  verdicts,
  solution,
  compare = { checker: 'exact', tolerance: 0 },
}: {
  tests: TestIn[]
  onChange: (tests: TestIn[]) => void
  /** Each test's tile colour from the last check, when it matches what is shown */
  verdicts?: (boolean | undefined)[]
  /** The solution as it is in the form, to fill the expected outputs from */
  solution: SolutionRun
  /** How outputs are compared, to say so under the table */
  compare?: { checker: Checker; tolerance: number }
}) {
  const samples = tests.filter((test) => test.sample).length
  const sql = solution.solution_language === 'sql'
  const fill = useSolutionOutputs()
  const [fillError, setFillError] = useState<string | null>(null)
  const fillOutputs = () => {
    setFillError(null)
    fill.mutate(
      { ...solution, inputs: tests.map((test) => test.input) },
      {
        onSuccess: ({ compile_error, outputs }) => {
          if (compile_error) return setFillError(`Your solution doesn't compile: ${compile_error}`)
          // A run that failed keeps the output that was there, and says which test it was
          const failed = outputs.findIndex((run) => run.status !== 'Accepted')
          onChange(tests.map((test, i) => (outputs[i]?.status === 'Accepted' ? { ...test, expected_output: outputs[i].output } : test)))
          if (failed >= 0) {
            // A Python traceback ends with the line that says what went wrong
            const error = outputs[failed].stderr.trim().split('\n').at(-1) || outputs[failed].status
            setFillError(`Test ${failed + 1}: ${error}. Its output is unchanged.`)
          }
        },
        onError: (error) => setFillError(error.message),
      },
    )
  }
  const set = (index: number, change: Partial<TestIn>) =>
    onChange(tests.map((test, i) => (i === index ? { ...test, ...change } : test)))
  return (
    <Panel aria-label="Tests">
      <div className="flex flex-wrap items-center gap-3 px-[22px] pt-[18px] pb-3.5">
        <h2 className="text-lg font-semibold tracking-tight">Tests</h2>
        <span className="text-13 text-tx3">
          {samples} {samples === 1 ? 'sample' : 'samples'} · {tests.length - samples} hidden
        </span>
        <Button
          variant="light"
          size="sm"
          className="ml-auto"
          disabled={fill.isPending || !solution.solution.trim()}
          title="Runs your solution on every input and puts what it prints in Output"
          onClick={fillOutputs}
        >
          {fill.isPending ? <Loader2 className="animate-spin" /> : <Play />}
          Fill outputs from solution
        </Button>
        <Button
          variant="light"
          size="sm"
          disabled={tests.length >= 50 || fill.isPending}
          onClick={() => onChange([...tests, { input: '', expected_output: '', sample: false }])}
        >
          <Plus />
          Add test
        </Button>
      </div>
      {fillError && (
        <p role="alert" className="mx-[22px] mb-3 rounded-lg bg-fail-tint px-3.5 py-2.5 text-13 whitespace-pre-wrap text-fail">
          {fillError}
        </p>
      )}
      {/* Locked while outputs are filled, so the answer can't overwrite edits made meanwhile */}
      <fieldset disabled={fill.isPending} className="min-w-0 overflow-x-auto disabled:opacity-60">
        <table className="w-full min-w-[620px] text-sm">
          <thead>
            <tr className="border-y border-line text-left text-xs text-tx3">
              <th className="w-10 py-2.5 pl-[22px]">#</th>
              <th className="px-2">{sql ? 'Database: SQL that makes and fills the tables' : 'Input'}</th>
              <th className="px-2">{sql ? 'Rows the query returns' : 'Output'}</th>
              <th className="w-[172px] px-2">Shown as</th>
              <th className="w-12 pr-[22px]" />
            </tr>
          </thead>
          <tbody>
            {tests.map((test, index) => (
              <tr key={index} className="border-b border-line align-top last:border-0">
                <td className="py-3.5 pl-[22px]">
                  <span
                    className={cn(
                      'text-13 tabular-nums',
                      verdicts?.[index] === true && 'text-[#15803d]',
                      verdicts?.[index] === false && 'font-semibold text-fail',
                    )}
                  >
                    {index + 1}
                  </span>
                </td>
                <td className="px-0.5 py-1.5">
                  <textarea
                    aria-label={`Test ${index + 1} input`}
                    value={test.input}
                    rows={1}
                    wrap="off"
                    placeholder={sql ? 'CREATE TABLE …; INSERT INTO … VALUES …;' : '(nothing)'}
                    onChange={(event) => set(index, { input: event.target.value })}
                    className={cellArea}
                  />
                </td>
                <td className="px-0.5 py-1.5">
                  <textarea
                    aria-label={`Test ${index + 1} expected output`}
                    value={test.expected_output}
                    rows={1}
                    wrap="off"
                    onChange={(event) => set(index, { expected_output: event.target.value })}
                    className={cellArea}
                  />
                </td>
                <td className="px-2 py-2">
                  <span role="radiogroup" aria-label={`Test ${index + 1} shown as`} className="inline-flex rounded-full bg-g1 p-[3px]">
                    {[true, false].map((sample) => (
                      <button
                        key={String(sample)}
                        type="button"
                        role="radio"
                        aria-checked={test.sample === sample}
                        onClick={() => set(index, { sample })}
                        className={cn(
                          'h-[26px] rounded-full px-3 text-13 text-tx3',
                          test.sample === sample && 'bg-white font-medium text-ink shadow-[0_1px_3px_rgb(0_0_0/0.1)]',
                        )}
                      >
                        {sample ? 'Sample' : 'Hidden'}
                      </button>
                    ))}
                  </span>
                </td>
                <td className="py-2 pr-[22px] text-right">
                  <Button
                    variant="ghost"
                    size="icon"
                    className="size-8"
                    aria-label={`Remove test ${index + 1}`}
                    disabled={tests.length === 1}
                    onClick={() => onChange(tests.filter((_, i) => i !== index))}
                  >
                    <X />
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </fieldset>
      <p className="border-t border-line px-[22px] py-3.5 text-13 text-tx3">
        {sql
          ? 'Each test is its own database. Rows print one per line with values split by " | ", sorted unless the query has ORDER BY. Samples are shown to students; only hidden tests give marks.'
          : `Samples are shown to students; only hidden tests give marks. ${comparedBy(compare.checker, compare.tolerance)}`}
      </p>
    </Panel>
  )
}

/** The solution in Monaco, with the language switch in its header. */
export function SolutionCard({
  title = 'Your solution',
  language,
  solution,
  onChange,
  languages = SOLUTION_LANGUAGES,
}: {
  title?: string
  language: Language
  solution: string
  /** The languages to pick from, when not all of them fit */
  languages?: readonly Language[]
  onChange: (change: { language?: Language; solution?: string }) => void
}) {
  return (
    <Panel aria-label={title} className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-[22px] py-3.5">
        <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
        <span role="radiogroup" aria-label="Language" className="ml-auto inline-flex rounded-full bg-g1 p-[3px]">
          {languages.map((option) => (
            <button
              key={option}
              type="button"
              role="radio"
              aria-checked={language === option}
              onClick={() =>
                onChange({
                  language: option,
                  // An untouched starter follows the language
                  ...(solution.trim() === '' || solution === STARTERS[language] ? { solution: STARTERS[option] } : {}),
                })
              }
              className={cn(
                'h-[26px] rounded-full px-3 text-13 whitespace-nowrap text-tx3',
                language === option && 'bg-white font-medium text-ink shadow-[0_1px_3px_rgb(0_0_0/0.1)]',
              )}
            >
              {LANGUAGE_NAMES[option].replace(/ \d+$/, '')}
            </button>
          ))}
        </span>
      </div>
      <div className="h-[440px]">
        <Suspense
          fallback={
            <div className="flex h-full items-center justify-center gap-2 text-13 text-tx3">
              <Loader2 className="size-4 animate-spin" />
              Loading the editor…
            </div>
          }
        >
          <CodeEditor
            language={language}
            value={solution}
            onChange={(next) => onChange({ solution: next })}
            label={`${title}, in ${LANGUAGE_NAMES[language]}`}
          />
        </Suspense>
      </div>
    </Panel>
  )
}

/** How the saved solution did on the saved tests, one tile per test. */
export function CheckCard({ variant, changed }: { variant: Variant | null; changed: boolean }) {
  const check = variant?.check ?? null
  const submission = useSubmission(check?.submission_id)
  const results = submission.data?.results ?? []
  const graded = check?.status !== 'checking' && submission.data !== undefined
  const firstFail = results.find((result) => result.verdict !== 'passed')
  const slowest = Math.max(0, ...results.map((result) => result.time_ms))

  let head: ReactNode
  let sub: ReactNode
  if (!variant || !check) {
    head = 'Not checked yet'
    sub = 'Saving runs your solution against every test in the sandbox.'
  } else if (!graded) {
    head = 'Checking in the sandbox…'
    sub = 'Your solution is running against every test. This takes a few seconds.'
  } else if (check.status === 'passed') {
    head = `Passes all ${results.length} tests`
    sub = `Checked in the sandbox · slowest ${slowest} ms`
  } else if (submission.data?.status === 'compile_error') {
    head = "Your solution doesn't compile"
    sub = 'Fix it and save again.'
  } else if (firstFail) {
    head = `Fails test ${firstFail.position + 1}`
    sub = `${VERDICTS[firstFail.verdict]}. Either the solution or the test's expected output is wrong.`
  } else {
    head = "The check couldn't run"
    sub = submission.data?.error ?? 'Save again to retry.'
  }
  const passed = graded && check?.status === 'passed'
  const failed = graded && check?.status === 'failed'

  return (
    <Panel aria-label="Solution check" aria-live="polite" className="flex flex-col gap-4 p-[22px]">
      <div className="flex items-start gap-3.5">
        <span
          className={cn(
            'grid size-10 shrink-0 place-items-center rounded-md',
            passed ? 'bg-pass-tint text-[#15803d]' : failed ? 'bg-fail-tint text-fail' : 'bg-g1 text-tx3',
          )}
        >
          {passed ? (
            <CheckIcon className="size-5" />
          ) : failed ? (
            <X className="size-5" />
          ) : check ? (
            <Loader2 className="size-5 animate-spin" />
          ) : (
            <CheckIcon className="size-5" />
          )}
        </span>
        <span className="flex flex-col leading-5">
          <span className="text-base font-semibold">{head}</span>
          <span className="text-13 text-tx2">{sub}</span>
        </span>
      </div>
      {graded && results.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {results.map((result) => (
            <span
              key={result.test_case_id}
              title={`Test ${result.position + 1}: ${VERDICTS[result.verdict]} · ${result.time_ms} ms`}
              className={cn(
                'grid h-8 min-w-10 place-items-center rounded-md px-2 text-xs font-semibold tabular-nums',
                result.verdict === 'passed' ? 'bg-pass-tint text-[#15803d]' : 'bg-fail-tint text-fail',
              )}
            >
              {result.position + 1}
            </span>
          ))}
        </div>
      )}
      {graded && submission.data?.status === 'compile_error' && submission.data.compile_output && (
        <pre className="mono max-h-48 overflow-auto rounded-lg bg-g1 p-3 text-xs leading-5 whitespace-pre-wrap">
          {submission.data.compile_output}
        </pre>
      )}
      {graded && firstFail && (
        <div className="grid gap-2 text-xs sm:grid-cols-2">
          <span className="flex flex-col gap-1">
            <span className="font-semibold text-tx3">Expected</span>
            <pre className="mono max-h-32 overflow-auto rounded-md bg-g1 p-2.5 leading-5">{firstFail.expected_output || ' '}</pre>
          </span>
          <span className="flex flex-col gap-1">
            <span className="font-semibold text-tx3">The solution printed</span>
            <pre className="mono max-h-32 overflow-auto rounded-md bg-fail-tint/50 p-2.5 leading-5">
              {firstFail.output || firstFail.stderr || ' '}
            </pre>
          </span>
        </div>
      )}
      <p className="text-13 text-tx3">
        {changed
          ? 'You have changes that are not saved. Saving checks them again.'
          : 'Students only get a problem once its solution passes every test. Versions are checked the same way.'}
      </p>
    </Panel>
  )
}
