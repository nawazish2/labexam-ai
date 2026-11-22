// Pieces the problem editor and the variant review share, in the exam-paper look
// (docs/design/screens/ProblemEditor.dc.html): the title block with its two tabs, numbered form
// sections, the tests table, the solution editor and the card that shows how the solution did.

import { lazy, type ReactNode, Suspense, useId, useState } from 'react'
import { NavLink } from 'react-router'

import { AnswerSheet, Button, Card, CardHeader, Cross, Spinner, Tick } from '@/components/paper'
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

const RuledEditor = lazy(() => import('@/components/paper/RuledEditor'))

/** The title block: what the page is, the problem's name, its check, and the two tabs. */
export function ProblemHeader({
  problem,
  title,
  label,
  actions,
}: {
  problem: Problem | null
  title: string
  label: string
  actions?: ReactNode
}) {
  const original = problem?.variants.find((variant) => variant.number === 0)
  const pool = problem?.variants.filter(inPool).length ?? 0
  const base = `${HOME.teacher}/problems/${problem?.id ?? 'new'}`
  const tab = '-mb-px flex min-h-11 items-center border-b-[3px] py-2 font-mono text-sm font-semibold no-underline'
  return (
    <div className="flex flex-col gap-5 pt-7 pb-6">
      <div className="flex flex-wrap items-end gap-x-7 gap-y-4">
        <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-2">
          <span className="paper-cap">{label}</span>
          <h1 className="m-0 text-[40px] leading-[1.1] font-medium tracking-[-0.025em] text-balance break-words">
            {title || 'Write a problem'}
          </h1>
          <p className="m-0 text-lg text-muted">
            {original ? <CheckLine check={original.check} /> : 'Write the base problem once. Variants are made from it.'}
          </p>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
      </div>
      <nav aria-label="Problem" className="flex flex-wrap gap-x-6 border-b border-rule">
        <NavLink
          to={base}
          end
          className={({ isActive }) => cn('paper-focus', tab, isActive ? 'border-ink text-ink' : 'border-transparent text-muted hover:text-ink')}
        >
          Problem and tests
        </NavLink>
        {problem ? (
          <NavLink
            to={`${base}/versions`}
            className={({ isActive }) =>
              cn('paper-focus', tab, isActive ? 'border-ink text-ink' : 'border-transparent text-muted hover:text-ink')
            }
          >
            Variants · {pool} of {POOL_TARGET}
          </NavLink>
        ) : (
          <span aria-disabled="true" title="Save the problem first" className={cn(tab, 'border-transparent text-faint')}>
            Variants
          </span>
        )}
      </nav>
    </div>
  )
}

function CheckLine({ check }: { check: Check | null }) {
  if (check?.status === 'passed') return 'Your solution passes its tests, so the problem is ready for exams.'
  if (check?.status === 'failed') return <b className="font-semibold text-ink">Not ready: your solution fails its tests.</b>
  return 'Checking your solution against its tests…'
}

/** A numbered part of the form, drawn like a box on an exam paper with its title in the rule. */
export function Section({
  number,
  title,
  aside,
  children,
  className,
}: {
  number?: number
  title: string
  aside?: ReactNode
  children: ReactNode
  className?: string
}) {
  const id = useId()
  return (
    <section aria-labelledby={id} className={cn('relative min-w-0 border-[1.5px] border-ink bg-sheet px-5 pt-7 pb-5', className)}>
      <h2 id={id} className="absolute -top-[15px] left-4 m-0 bg-paper px-2 text-[21px] leading-7 font-semibold">
        {number !== undefined && `${number} · `}
        {title}
      </h2>
      {aside && <div className="absolute -top-[13px] right-4 bg-paper px-2">{aside}</div>}
      <div className="flex flex-col gap-5">{children}</div>
    </section>
  )
}

/** A labelled field, the label above, the hint under */
export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="flex min-w-0 flex-col gap-1.5">
      <span className="font-mono text-13 font-semibold tracking-[0.04em]">{label}</span>
      {children}
      {hint && <span className="text-base text-muted">{hint}</span>}
    </label>
  )
}

/** A text box on paper, for the statement and other long text */
export const textArea =
  'paper-focus box-border w-full min-w-0 rounded-xs border-[1.5px] border-ink bg-sheet-input px-3.5 py-2.5 font-serif text-lg leading-normal text-ink placeholder:text-faint'

/** The same, for inputs and outputs that must keep their spacing */
const monoArea =
  'paper-focus box-border block max-h-40 min-h-[38px] w-full resize-none rounded-xs border border-rule bg-sheet-input px-2.5 py-1.5 font-mono text-13 leading-5 text-ink [field-sizing:content] placeholder:text-faint focus-visible:border-ink'

/** One choice out of a few, as square buttons: Sample or Hidden, the solution's language */
export function Segmented<T extends string | boolean>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  options: { key: T; label: string }[]
  onChange: (value: T) => void
}) {
  return (
    <span role="radiogroup" aria-label={label} className="inline-flex flex-wrap">
      {options.map((option) => (
        <button
          key={String(option.key)}
          type="button"
          role="radio"
          aria-checked={value === option.key}
          onClick={() => onChange(option.key)}
          className={cn(
            'paper-focus -ml-[1.5px] min-h-11 sm:min-h-[38px] cursor-pointer border-[1.5px] border-ink px-3 font-mono text-13 font-semibold whitespace-nowrap first:ml-0',
            value === option.key ? 'bg-ink text-sheet' : 'bg-transparent text-ink hover:bg-sheet-input',
          )}
        >
          {option.label}
        </button>
      ))}
    </span>
  )
}

/** Spare inputs for the viva: the student says what their own code prints for one of them. */
export function VivaInputsEditor({ inputs, onChange }: { inputs: string[]; onChange: (inputs: string[]) => void }) {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h3 className="m-0 text-lg font-semibold">Viva inputs</h3>
        <span className="paper-cap">optional · never shown before the viva</span>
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
            className={monoArea}
          />
          <Button variant="text" size="sm" aria-label={`Remove viva input ${index + 1}`} onClick={() => onChange(inputs.filter((_, i) => i !== index))}>
            Remove
          </Button>
        </div>
      ))}
      <p className="m-0 text-base text-muted">
        In the viva each student is asked what their own code prints for one of these, and the answer is checked by
        running their code. Keep them small enough to work out by hand. Without any, the question uses an input the model
        picks, or a sample.
      </p>
      <Button variant="secondary" size="sm" className="self-start" disabled={inputs.length >= MAX_VIVA_INPUTS} onClick={() => onChange([...inputs, ''])}>
        Add a viva input
      </Button>
    </div>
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
  /** Each test's tick or cross from the last check, when it matches what is shown */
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
          if (compile_error) return setFillError(`Your solution doesn’t compile: ${compile_error}`)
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
  const set = (index: number, change: Partial<TestIn>) => onChange(tests.map((test, i) => (i === index ? { ...test, ...change } : test)))
  const th = 'paper-cap border-b-[1.5px] border-ink px-2.5 py-2.5 text-left tracking-[0.1em] whitespace-nowrap'
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-2">
        <h3 className="m-0 text-lg font-semibold">Tests</h3>
        <span className="paper-cap">
          {samples} {samples === 1 ? 'sample' : 'samples'} · {tests.length - samples} hidden
        </span>
        <div className="flex-1" />
        <Button
          variant="secondary"
          size="sm"
          disabled={fill.isPending || !solution.solution.trim()}
          title="Runs your solution on every input and puts what it prints in Expected"
          onClick={fillOutputs}
        >
          {fill.isPending ? 'Running your solution…' : 'Fill expected from my solution'}
        </Button>
      </div>
      {fillError && (
        <p role="alert" className="m-0 text-base whitespace-pre-wrap text-red-pen">
          {fillError}
        </p>
      )}
      {/* Locked while outputs are filled, so the answer can't overwrite edits made meanwhile */}
      <div className="relative min-w-0 overflow-x-auto border-[1.5px] border-ink bg-sheet" tabIndex={0} role="region" aria-label="Tests">
        <fieldset disabled={fill.isPending} className="m-0 border-0 p-0 disabled:opacity-60">
          <table className="w-full min-w-[640px] border-collapse">
            <thead>
              <tr>
                <th className={cn(th, 'w-12')}>Test</th>
                <th className={th}>{sql ? 'Database: SQL that makes the tables' : 'Input'}</th>
                <th className={th}>{sql ? 'Rows the query returns' : 'Expected'}</th>
                <th className={cn(th, 'w-[170px]')}>Shown to students</th>
                <th className={cn(th, 'w-20')}>
                  <span className="sr-only">Remove</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {tests.map((test, index) => (
                <tr key={index} className="border-b border-rule-soft align-top last:border-0">
                  <td className="px-2.5 py-3">
                    <span className="flex items-center gap-1.5">
                      <span className="paper-num text-sm">{index + 1}</span>
                      {verdicts?.[index] === true && <Tick className="size-4" />}
                      {verdicts?.[index] === false && <Cross className="size-4" />}
                    </span>
                  </td>
                  <td className="px-1.5 py-2">
                    <textarea
                      aria-label={`Test ${index + 1} input`}
                      value={test.input}
                      rows={1}
                      wrap="off"
                      placeholder={sql ? 'CREATE TABLE …; INSERT INTO … VALUES …;' : '(nothing)'}
                      onChange={(event) => set(index, { input: event.target.value })}
                      className={monoArea}
                    />
                  </td>
                  <td className="px-1.5 py-2">
                    <textarea
                      aria-label={`Test ${index + 1} expected output`}
                      value={test.expected_output}
                      rows={1}
                      wrap="off"
                      onChange={(event) => set(index, { expected_output: event.target.value })}
                      className={monoArea}
                    />
                  </td>
                  <td className="px-2.5 py-2">
                    <Segmented
                      label={`Test ${index + 1} shown to students`}
                      value={test.sample}
                      options={[
                        { key: true, label: 'Sample' },
                        { key: false, label: 'Hidden' },
                      ]}
                      onChange={(sample) => set(index, { sample })}
                    />
                  </td>
                  <td className="px-1.5 py-2 text-right">
                    <Button
                      variant="text"
                      size="sm"
                      aria-label={`Remove test ${index + 1}`}
                      disabled={tests.length === 1}
                      onClick={() => onChange(tests.filter((_, i) => i !== index))}
                    >
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </fieldset>
      </div>
      <p className="m-0 text-base text-muted">
        {sql
          ? 'Each test is its own database. Rows print one per line with values split by " | ", sorted unless the query has ORDER BY. Samples are shown to students; only hidden tests give marks.'
          : `Samples are shown to students; only hidden tests give marks. ${comparedBy(compare.checker, compare.tolerance)}`}
      </p>
      <Button
        variant="secondary"
        size="sm"
        className="self-start"
        disabled={tests.length >= 50 || fill.isPending}
        onClick={() => onChange([...tests, { input: '', expected_output: '', sample: false }])}
      >
        Add a test
      </Button>
    </div>
  )
}

const FILE_NAMES: Record<Language, string> = {
  cpp: 'solution.cpp',
  c: 'solution.c',
  java: 'Main.java',
  python: 'solution.py',
  sql: 'query.sql',
}

/** The solution on a ruled answer sheet, with the language switch above it. */
export function SolutionCard({
  title = 'Reference solution',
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
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h3 className="m-0 text-lg font-semibold">{title}</h3>
        <div className="flex-1" />
        <Segmented
          label="Language"
          value={language}
          options={languages.map((option) => ({ key: option, label: LANGUAGE_NAMES[option].replace(/ \d+$/, '') }))}
          onChange={(option) =>
            onChange({
              language: option,
              // An untouched starter follows the language
              ...(solution.trim() === '' || solution === STARTERS[language] ? { solution: STARTERS[option] } : {}),
            })
          }
        />
      </div>
      <AnswerSheet fileName={FILE_NAMES[language]} meta={LANGUAGE_NAMES[language]}>
        <Suspense
          fallback={
            <div className="flex h-[300px] items-center justify-center gap-3 text-lg text-muted">
              <Spinner />
              Loading the editor…
            </div>
          }
        >
          <RuledEditor
            language={language}
            value={solution}
            onChange={(next) => onChange({ solution: next })}
            label={`${title}, in ${LANGUAGE_NAMES[language]}`}
            minLines={12}
          />
        </Suspense>
      </AnswerSheet>
    </div>
  )
}

/** How the saved solution did on the saved tests: a tick or cross per test. */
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
    head = 'Your solution doesn’t compile'
    sub = 'Fix it and save again.'
  } else if (firstFail) {
    head = `Fails test ${firstFail.position + 1}`
    sub = `${VERDICTS[firstFail.verdict]}. Either the solution or the test’s expected output is wrong.`
  } else {
    head = 'The check couldn’t run'
    sub = submission.data?.error ?? 'Save again to retry.'
  }

  return (
    <Card aria-label="Solution check" aria-live="polite">
      <CardHeader title="Solution check" />
      <div className="flex flex-col gap-3 px-5 py-4">
        <div className="flex items-start gap-3">
          {graded && check?.status === 'passed' ? (
            <Tick label={null} className="mt-1" />
          ) : graded && check?.status === 'failed' ? (
            <Cross label={null} className="mt-1" />
          ) : check ? (
            <Spinner className="mt-1" />
          ) : null}
          <span className="flex flex-col">
            <span className="text-lg font-semibold">{head}</span>
            <span className="text-base text-ink-2">{sub}</span>
          </span>
        </div>
        {graded && results.length > 0 && (
          <ul className="m-0 flex list-none flex-wrap gap-x-3 gap-y-1.5 p-0">
            {results.map((result) => (
              <li
                key={result.test_case_id}
                title={`Test ${result.position + 1}: ${VERDICTS[result.verdict]} · ${result.time_ms} ms`}
                className="flex items-center gap-1"
              >
                <span className="paper-num text-sm">{result.position + 1}</span>
                {result.verdict === 'passed' ? <Tick className="size-4" /> : <Cross className="size-4" />}
              </li>
            ))}
          </ul>
        )}
        {graded && submission.data?.status === 'compile_error' && submission.data.compile_output && (
          <pre className="m-0 max-h-48 overflow-auto border border-rule bg-sheet-input p-3 font-mono text-xs leading-5 whitespace-pre-wrap">
            {submission.data.compile_output}
          </pre>
        )}
        {graded && firstFail && (
          <div className="grid gap-2 sm:grid-cols-2">
            <span className="flex min-w-0 flex-col gap-1">
              <span className="paper-cap">Expected</span>
              <pre className="m-0 max-h-32 overflow-auto border border-rule bg-sheet-input p-2.5 font-mono text-xs leading-5">
                {firstFail.expected_output || ' '}
              </pre>
            </span>
            <span className="flex min-w-0 flex-col gap-1">
              <span className="paper-cap">The solution printed</span>
              <pre className="m-0 max-h-32 overflow-auto border border-ink bg-sheet-input p-2.5 font-mono text-xs leading-5">
                {firstFail.output || firstFail.stderr || ' '}
              </pre>
            </span>
          </div>
        )}
        <p className="m-0 text-base text-muted">
          {changed
            ? 'You have changes that aren’t saved. Saving checks them again.'
            : 'Students only get a problem once its solution passes every test. Variants are checked the same way.'}
        </p>
      </div>
    </Card>
  )
}
