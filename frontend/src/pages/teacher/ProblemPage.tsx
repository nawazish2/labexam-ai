import { Check, Loader2, Plus, Trash2, X } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useNavigate, useParams } from 'react-router'

import { ConfirmDialog } from '@/components/ConfirmDialog'
import { CheckerFields, DataFilesPanel } from '@/components/teacher/DataFiles'
import { Note, Panel } from '@/components/Surface'
import {
  CheckCard,
  Field,
  ProblemHeader,
  SolutionCard,
  TestsEditor,
  VivaInputsEditor,
  textArea,
} from '@/components/teacher/ProblemParts'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { HOME } from '@/lib/auth'
import { whenSaved } from '@/lib/format'
import {
  filesIn,
  type FormFile,
  type Problem,
  type ProblemIn,
  STARTERS,
  useProblem,
  useProblemActions,
} from '@/lib/problems'
import { useProblems, useSubmission } from '@/lib/teacher'

/** The problem's own tab: the original's statement, limits, tests, backup viva questions and solution. */
export function ProblemPage() {
  const problemId = Number(useParams().problemId)
  const problem = useProblem(problemId)
  if (problem.isPending) {
    return (
      <TeacherShell>
        <div className="h-96 animate-pulse rounded-xl bg-white shadow-card" />
      </TeacherShell>
    )
  }
  if (problem.isError) {
    return (
      <TeacherShell>
        <p className="text-sm text-fail">Couldn't load this problem: {problem.error.message}</p>
      </TeacherShell>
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

  // The test numbers go green or red only while the tests are the ones that were checked
  const checked = useSubmission(original?.check?.submission_id)
  const verdicts =
    JSON.stringify(form.tests) === JSON.stringify(initial.tests) && original?.check?.status !== 'checking'
      ? form.tests.map((_, i) => {
          const result = checked.data?.results.find((item) => item.position === i)
          return result && result.verdict === 'passed'
        })
      : undefined

  const missing = !form.title.trim()
    ? 'Give the problem a title.'
    : !form.statement.trim()
      ? 'Write the statement.'
      : !form.solution.trim()
        ? 'Write your solution.'
        : form.tests.every((test) => test.sample)
          ? 'Add at least one hidden test: only hidden tests give marks.'
          : form.viva_fallbacks.some((item) => !item.question.trim() || !item.answer.trim())
            ? 'Finish or remove the empty backup viva question.'
            : null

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
    <TeacherShell>
      <ProblemHeader
        problem={problem}
        title={problem?.title ?? form.title.trim()}
        actions={
          <>
            <span className="text-13 text-tx3">
              {changed ? 'Not saved' : problem ? `Saved ${whenSaved(problem.updated_at)}` : ''}
            </span>
            <Button onClick={submit} disabled={!!missing || save.isPending || (!!problem && !changed)} title={missing ?? undefined}>
              {save.isPending ? <Loader2 className="animate-spin" /> : <Check />}
              Save and check
            </Button>
          </>
        }
      />

      {save.isError && (
        <p role="alert" className="rounded-lg bg-fail-tint px-3.5 py-3 text-13 text-fail">
          {save.error.message}
        </p>
      )}
      {summary && summary.exams > 0 && (
        <Note>
          {summary.exams === 1 ? 'An exam uses' : `${summary.exams} exams use`} this problem. You can change it until
          the exam starts; after that it stays as it was.
        </Note>
      )}

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-5">
          <Panel aria-label="Problem" className="flex flex-col gap-5 p-[22px]">
            <Field label="Title">
              <Input value={form.title} maxLength={200} placeholder="Balanced brackets" onChange={(event) => set({ title: event.target.value })} />
            </Field>
            <Field label="Statement" hint="Students see this exactly as written. Versions copy its style.">
              <textarea
                value={form.statement}
                rows={7}
                placeholder={'What the program reads, what it prints, and the limits.\n\nInput: …\nOutput: …'}
                onChange={(event) => set({ statement: event.target.value })}
                className={`${textArea} min-h-[160px] [field-sizing:content]`}
              />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Time limit">
                <Unit unit="seconds">
                  <Input
                    type="number"
                    min={0.1}
                    max={10}
                    step={0.1}
                    value={form.time_limit_ms / 1000}
                    onChange={(event) => set({ time_limit_ms: Math.round(Number(event.target.value) * 1000) })}
                  />
                </Unit>
              </Field>
              <Field label="Memory">
                <Unit unit="MB">
                  <Input
                    type="number"
                    min={16}
                    max={1024}
                    step={16}
                    value={form.memory_limit_mb}
                    onChange={(event) => set({ memory_limit_mb: Math.round(Number(event.target.value)) })}
                  />
                </Unit>
              </Field>
            </div>
            {raised && (
              <p className="-mt-2 text-xs text-tx3">
                Raised for the data files: pandas and scikit-learn take about 1.5 s and 100 MB just to load.
              </p>
            )}
            <CheckerFields checker={form.checker} tolerance={form.tolerance} onChange={set} />
          </Panel>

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

          <TestsEditor
            tests={form.tests}
            onChange={(tests) => set({ tests })}
            verdicts={verdicts}
            compare={form}
            solution={{ ...form, problem_id: problem?.id ?? null, files: filesIn(form.files) }}
          />

          {form.solution_language !== 'sql' && (
            <VivaInputsEditor inputs={form.viva_inputs} onChange={(viva_inputs) => set({ viva_inputs })} />
          )}

          <Panel aria-label="Backup viva questions" className="flex flex-col gap-3.5 p-[22px]">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <h2 className="text-lg font-semibold tracking-tight">Backup viva questions</h2>
              <span className="text-13 text-tx3">used only if the model can't write questions in time</span>
            </div>
            {form.viva_fallbacks.map((item, index) => (
              <div key={index} className="flex flex-col gap-2 rounded-lg bg-g1 p-3.5">
                <div className="flex items-start gap-2">
                  <textarea
                    aria-label={`Backup question ${index + 1}`}
                    value={item.question}
                    rows={1}
                    maxLength={1000}
                    placeholder="Why does your code use a stack here?"
                    onChange={(event) =>
                      set({
                        viva_fallbacks: form.viva_fallbacks.map((old, i) =>
                          i === index ? { ...old, question: event.target.value } : old,
                        ),
                      })
                    }
                    className={`${textArea} font-semibold [field-sizing:content]`}
                  />
                  <Button
                    variant="ghost"
                    size="icon"
                    className="mt-1 size-8"
                    aria-label={`Remove backup question ${index + 1}`}
                    onClick={() => set({ viva_fallbacks: form.viva_fallbacks.filter((_, i) => i !== index) })}
                  >
                    <X />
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
              <p className="text-13 text-tx2">
                None yet. Without any, a student whose viva the model can't write gets general questions about their own
                code.
              </p>
            )}
            <Button
              variant="light"
              size="sm"
              className="self-start"
              disabled={form.viva_fallbacks.length >= 5}
              onClick={() => set({ viva_fallbacks: [...form.viva_fallbacks, { question: '', answer: '' }] })}
            >
              <Plus />
              Add question
            </Button>
          </Panel>
        </div>

        <div className="flex min-w-0 flex-col gap-5 xl:sticky xl:top-6">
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
          <CheckCard variant={original} changed={changed} />
          {problem && (
            <Button variant="ghost" className="self-start text-fail hover:text-fail" onClick={() => setDeleting(true)}>
              <Trash2 />
              Delete problem
            </Button>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={`Delete ${problem?.title}?`}
        confirm="Delete"
        danger
        pending={actions.remove.isPending}
        error={actions.remove.error?.message}
        onConfirm={() => actions.remove.mutate(undefined, { onSuccess: () => navigate(`${HOME.teacher}/problems`) })}
      >
        <p>Its versions go with it. A problem an exam uses can't be deleted.</p>
      </ConfirmDialog>
    </TeacherShell>
  )
}

function Unit({ unit, children }: { unit: string; children: ReactNode }) {
  return (
    <span className="relative flex items-center [&_input]:pr-20">
      {children}
      <span className="pointer-events-none absolute right-3.5 text-13 text-tx3">{unit}</span>
    </span>
  )
}
