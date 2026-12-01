// Write or edit a problem (docs/design/screens/ProblemEditor.dc.html): the base problem, the
// teacher's solution and tests, and what the viva may use. Saving checks the solution against
// the tests in the sandbox; variants can be drafted once it passes.

import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'

import { Button, Card, CardHeader, Cross, Dialog, DialogClose, StatePanel, TextField, Tick } from '@/components/paper'
import { CheckerFields, DataFilesPanel } from '@/components/teacher/DataFiles'
import { TeacherPage } from '@/components/teacher/Paper'
import {
  CheckCard,
  Field,
  ProblemHeader,
  Section,
  SolutionCard,
  TestsEditor,
  textArea,
  VivaInputsEditor,
} from '@/components/teacher/ProblemParts'
import { ApiError } from '@/lib/api'
import { HOME } from '@/lib/auth'
import { whenSaved } from '@/lib/format'
import { filesIn, type FormFile, type Problem, type ProblemIn, STARTERS, useProblem, useProblemActions } from '@/lib/problems'
import { useProblems, useSubmission } from '@/lib/teacher'

/** The problem's own tab: the base problem's statement, limits, tests, viva inputs and solution. */
export function ProblemPage() {
  const problemId = Number(useParams().problemId)
  const problem = useProblem(problemId)
  if (problem.isPending) {
    return (
      <TeacherPage>
        <StatePanel kind="loading" title="Opening the problem…" />
      </TeacherPage>
    )
  }
  if (problem.isError) {
    const gone = problem.error instanceof ApiError && problem.error.status === 404
    return (
      <TeacherPage>
        <StatePanel
          kind={gone ? 'empty' : 'error'}
          title={gone ? 'This problem was deleted.' : 'Couldn’t open the problem.'}
          action={
            <div className="flex flex-wrap justify-center gap-3">
              {!gone && <Button onClick={() => problem.refetch()}>Try again</Button>}
              <Button asChild variant={gone ? 'primary' : 'secondary'}>
                <Link to={`${HOME.teacher}/problems`}>Back to problems</Link>
              </Button>
            </div>
          }
        >
          {gone ? 'It isn’t in the problem bank any more.' : problem.error.message}
        </StatePanel>
      </TeacherPage>
    )
  }
  // A save replaces the problem, and the form starts again from what was saved
  return <ProblemEditor key={problem.data.updated_at} problem={problem.data} />
}

export function NewProblemPage() {
  return <ProblemEditor problem={null} />
}

/** The form: files as listed, with the content of those not saved yet */
type ProblemForm = Omit<ProblemIn, 'files'> & { files: FormFile[] }

// pandas and scikit-learn alone take about 1.5 s and 100 MB to load
const DATA_LIMITS = { time_limit_ms: 5000, memory_limit_mb: 512 }

const BLANK: ProblemForm = {
  title: '',
  statement: '',
  solution: STARTERS.cpp,
  solution_language: 'cpp',
  time_limit_ms: 2000,
  memory_limit_mb: 256,
  tests: [
    { input: '', expected_output: '', sample: true },
    { input: '', expected_output: '', sample: false },
  ],
  viva_inputs: [],
  viva_fallbacks: [],
  checker: 'exact',
  tolerance: 0,
  files: [],
}

function fromProblem(problem: Problem): ProblemForm {
  const original = problem.variants.find((variant) => variant.number === 0)!
  return {
    title: problem.title,
    statement: original.statement,
    solution: original.solution,
    solution_language: original.solution_language,
    time_limit_ms: problem.time_limit_ms,
    memory_limit_mb: problem.memory_limit_mb,
    tests: original.tests.map(({ input, expected_output, sample }) => ({ input, expected_output, sample })),
    viva_inputs: original.viva_inputs,
    viva_fallbacks: problem.viva_fallbacks,
    checker: problem.checker,
    tolerance: problem.tolerance,
    files: problem.files,
  }
}

function ProblemEditor({ problem }: { problem: Problem | null }) {
  const navigate = useNavigate()
  const [initial] = useState(() => (problem ? fromProblem(problem) : BLANK))
  const [form, setForm] = useState(initial)
  const [deleting, setDeleting] = useState(false)
  const actions = useProblemActions(problem?.id ?? null)
  const summary = useProblems().data?.find((item) => item.id === problem?.id)
  const original = problem?.variants.find((variant) => variant.number === 0) ?? null
  const changed = JSON.stringify(form) !== JSON.stringify(initial)
  const save = problem ? actions.update : actions.create
  const [raised, setRaised] = useState(false)
  const set = (change: Partial<ProblemForm>) => setForm((before) => ({ ...before, ...change }))

  // The tests get a tick or a cross only while they are the ones that were checked
  const checked = useSubmission(original?.check?.submission_id)
  const verdicts =
    JSON.stringify(form.tests) === JSON.stringify(initial.tests) && original?.check?.status !== 'checking'
      ? form.tests.map((_, i) => {
          const result = checked.data?.results.find((item) => item.position === i)
          return result && result.verdict === 'passed'
        })
      : undefined

  // What the problem needs before it can be saved, in the order the form asks for it
  const needs = [
    { done: !!form.title.trim(), text: 'A title' },
    { done: !!form.statement.trim(), text: 'The statement' },
    { done: !!form.solution.trim(), text: 'Your solution' },
    { done: form.tests.some((test) => !test.sample), text: 'At least one hidden test (only hidden tests give marks)' },
    {
      done: form.viva_fallbacks.every((item) => item.question.trim() && item.answer.trim()),
      text: 'No empty backup viva question',
    },
  ]
  const missing = needs.find((need) => !need.done)
  const passes = !changed && original?.check?.status === 'passed'

  const submit = () =>
    save.mutate(
      {
        ...form,
        title: form.title.trim(),
        statement: form.statement.trim(),
        viva_fallbacks: form.viva_fallbacks.map((item) => ({ question: item.question.trim(), answer: item.answer.trim() })),
        files: filesIn(form.files),
        viva_inputs: form.solution_language === 'sql' ? [] : form.viva_inputs.filter((input) => input.trim()),
      },
      { onSuccess: (saved) => !problem && navigate(`${HOME.teacher}/problems/${saved.id}`, { replace: true }) },
    )

  return (
    <TeacherPage>
      <ProblemHeader problem={problem} title={problem?.title ?? form.title.trim()} label={problem ? 'Problems · Edit' : 'Problems · New'} />

      <div className="flex flex-wrap items-start gap-10 pb-14">
        <div className="flex min-w-0 flex-[1_1_640px] flex-col gap-10 pt-4">
          {summary && summary.exams > 0 && (
            <p className="m-0 border-l-[3px] border-ink pl-4 text-lg text-ink-2">
              {summary.exams === 1 ? 'An exam uses' : `${summary.exams} exams use`} this problem. You can change it until the
              exam starts; after that it stays as it was.
            </p>
          )}

          <Section number={1} title="Base problem">
            <TextField label="Title" value={form.title} maxLength={200} placeholder="Balanced brackets" onChange={(event) => set({ title: event.target.value })} />
            <Field label="Statement" hint="Students see this exactly as written. Variants copy its style.">
              <textarea
                value={form.statement}
                rows={7}
                placeholder={'What the program reads, what it prints, and the limits.\n\nInput: …\nOutput: …'}
                onChange={(event) => set({ statement: event.target.value })}
                className={`${textArea} min-h-[180px] [field-sizing:content]`}
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField
                label="Time limit, seconds"
                type="number"
                min={0.1}
                max={10}
                step={0.1}
                value={form.time_limit_ms / 1000}
                onChange={(event) => set({ time_limit_ms: Math.round(Number(event.target.value) * 1000) })}
              />
              <TextField
                label="Memory, MB"
                type="number"
                min={16}
                max={1024}
                step={16}
                value={form.memory_limit_mb}
                onChange={(event) => set({ memory_limit_mb: Math.round(Number(event.target.value)) })}
              />
            </div>
            {raised && (
              <p className="-mt-2 m-0 text-base text-muted">
                Raised for the data files: pandas and scikit-learn take about 1.5 s and 100 MB just to load.
              </p>
            )}
            <CheckerFields checker={form.checker} tolerance={form.tolerance} onChange={set} />
          </Section>

          <Section number={2} title="Solution and tests">
            <SolutionCard
              language={form.solution_language}
              solution={form.solution}
              onChange={({ language, solution }) =>
                set({
                  ...(language ? { solution_language: language } : {}),
                  ...(solution !== undefined ? { solution } : {}),
                })
              }
            />
            <TestsEditor
              tests={form.tests}
              onChange={(tests) => set({ tests })}
              verdicts={verdicts}
              compare={form}
              solution={{ ...form, problem_id: problem?.id ?? null, files: filesIn(form.files) }}
            />
            <Optional summary="Data files, for ML labs" open={form.files.length > 0}>
              <DataFilesPanel
                files={form.files}
                onChange={(files, added) => {
                  const low = form.time_limit_ms < DATA_LIMITS.time_limit_ms || form.memory_limit_mb < DATA_LIMITS.memory_limit_mb
                  if (added && form.files.length === 0 && low) {
                    set({
                      files,
                      time_limit_ms: Math.max(form.time_limit_ms, DATA_LIMITS.time_limit_ms),
                      memory_limit_mb: Math.max(form.memory_limit_mb, DATA_LIMITS.memory_limit_mb),
                    })
                    setRaised(true)
                  } else {
                    set({ files })
                  }
                }}
              />
            </Optional>
          </Section>

          <Section number={3} title="Viva">
            {form.solution_language !== 'sql' && (
              <VivaInputsEditor inputs={form.viva_inputs} onChange={(viva_inputs) => set({ viva_inputs })} />
            )}
            <Optional summary="Backup questions, if the model can’t write them" open={form.viva_fallbacks.length > 0}>
              <div className="flex flex-col gap-3">
                <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                  <h3 className="m-0 text-lg font-semibold">Backup questions</h3>
                  <span className="paper-cap">only if the model can’t write questions in time</span>
                </div>
                {form.viva_fallbacks.map((item, index) => (
                  <div key={index} className="flex flex-col gap-2 border-l-[3px] border-rule pl-4">
                    <div className="flex items-start gap-2">
                      <textarea
                        aria-label={`Backup question ${index + 1}`}
                        value={item.question}
                        rows={1}
                        maxLength={1000}
                        placeholder="Why does your code use a stack here?"
                        onChange={(event) =>
                          set({
                            viva_fallbacks: form.viva_fallbacks.map((old, i) => (i === index ? { ...old, question: event.target.value } : old)),
                          })
                        }
                        className={`${textArea} font-semibold [field-sizing:content]`}
                      />
                      <Button
                        variant="text"
                        size="sm"
                        aria-label={`Remove backup question ${index + 1}`}
                        onClick={() => set({ viva_fallbacks: form.viva_fallbacks.filter((_, i) => i !== index) })}
                      >
                        Remove
                      </Button>
                    </div>
                    <textarea
                      aria-label={`What a good answer to question ${index + 1} covers`}
                      value={item.answer}
                      rows={2}
                      maxLength={2000}
                      placeholder="A good answer covers: …"
                      onChange={(event) =>
                        set({
                          viva_fallbacks: form.viva_fallbacks.map((old, i) => (i === index ? { ...old, answer: event.target.value } : old)),
                        })
                      }
                      className={`${textArea} [field-sizing:content]`}
                    />
                  </div>
                ))}
                {form.viva_fallbacks.length === 0 && (
                  <p className="m-0 text-base text-muted">
                    None yet. Without any, a student whose viva the model can’t write gets general questions about their own
                    code.
                  </p>
                )}
                <Button
                  variant="secondary"
                  size="sm"
                  className="self-start"
                  disabled={form.viva_fallbacks.length >= 5}
                  onClick={() => set({ viva_fallbacks: [...form.viva_fallbacks, { question: '', answer: '' }] })}
                >
                  Add a backup question
                </Button>
              </div>
            </Optional>
          </Section>
        </div>

        <aside aria-label="Save" className="flex w-full max-w-[380px] min-w-0 flex-[1_1_300px] flex-col gap-6 lg:sticky lg:top-6">
          <Card>
            <CardHeader title="Before variants" rule="double" />
            <div className="flex flex-col gap-4 px-5 py-4">
              <ul className="m-0 flex list-none flex-col gap-2 p-0">
                {needs.map((need) => (
                  <li key={need.text} className="flex items-start gap-2.5 text-[17px]">
                    {need.done ? <Tick label="Done" className="mt-1 size-4" /> : <Cross label="Not yet" className="mt-1 size-4" />}
                    <span className={need.done ? 'text-ink-2' : 'font-semibold'}>{need.text}</span>
                  </li>
                ))}
                <li className="flex items-start gap-2.5 text-[17px]">
                  {passes ? <Tick label="Done" className="mt-1 size-4" /> : <Cross label="Not yet" className="mt-1 size-4" />}
                  <span className={passes ? 'text-ink-2' : 'font-semibold'}>Your solution passes every test</span>
                </li>
              </ul>
              {save.isError && (
                <p role="alert" className="m-0 text-base text-red-pen">
                  {save.error.message}
                </p>
              )}
              <Button onClick={submit} disabled={!!missing || save.isPending || (!!problem && !changed)}>
                {save.isPending ? 'Saving…' : 'Save and check'}
              </Button>
              {problem && passes && (
                <Button asChild variant="secondary">
                  <Link to={`${HOME.teacher}/problems/${problem.id}/versions`}>Draft and review variants</Link>
                </Button>
              )}
              <span className="text-base text-muted" aria-live="polite">
                {changed ? 'Not saved yet.' : problem ? `Saved ${whenSaved(problem.updated_at)}.` : ''}
                {missing && changed && ` Still needed: ${missing.text.toLowerCase()}.`}
              </span>
            </div>
          </Card>
          <CheckCard variant={original} changed={changed} />
          {problem && (
            <Button variant="text" className="self-start" onClick={() => setDeleting(true)}>
              Delete this problem
            </Button>
          )}
        </aside>
      </div>

      <Dialog
        open={deleting}
        onOpenChange={(open) => !actions.remove.isPending && setDeleting(open)}
        title={`Delete ${problem?.title}?`}
        description="Its variants go with it. A problem an exam uses can’t be deleted."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary" disabled={actions.remove.isPending}>
                Keep it
              </Button>
            </DialogClose>
            <Button
              disabled={actions.remove.isPending}
              onClick={() => actions.remove.mutate(undefined, { onSuccess: () => navigate(`${HOME.teacher}/problems`) })}
            >
              {actions.remove.isPending ? 'Deleting…' : 'Delete'}
            </Button>
          </>
        }
      >
        {actions.remove.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {actions.remove.error.message}
          </p>
        )}
      </Dialog>
    </TeacherPage>
  )
}

/** A part most problems leave empty: folded until it has something, so the form stays short. */
function Optional({ summary, open, children }: { summary: string; open: boolean; children: React.ReactNode }) {
  const [shown, setShown] = useState(open)
  return (
    <details open={shown} onToggle={(event) => setShown(event.currentTarget.open)} className="group">
      <summary className="cursor-pointer list-none text-lg font-semibold text-ink-2 hover:text-ink group-open:mb-3 [&::-webkit-details-marker]:hidden">
        <span aria-hidden="true" className="mr-2 inline-block font-mono group-open:rotate-90">›</span>
        {summary}
      </summary>
      {children}
    </details>
  )
}
