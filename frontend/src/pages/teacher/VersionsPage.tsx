import { Check, ChevronDown, Loader2, Pencil, Plus, ShieldCheck, Sparkles, X } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { Link, useParams } from 'react-router'

import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Pill } from '@/components/Pill'
import { Note, Panel } from '@/components/Surface'
import {
  CheckCard,
  Field,
  ProblemHeader,
  SolutionCard,
  TestsEditor,
  textArea,
  VivaInputsEditor,
} from '@/components/teacher/ProblemParts'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { apiGet, type Health } from '@/lib/api'
import { HOME } from '@/lib/auth'
import {
  type Generation,
  inPool,
  POOL_TARGET,
  type Problem,
  sizeChange,
  SOLUTION_LANGUAGES,
  useGeneration,
  useProblem,
  useProblemActions,
  type Variant,
  type VariantIn,
} from '@/lib/problems'
import { LANGUAGE_NAMES } from '@/lib/student'
import { cn } from '@/lib/utils'

/** The versions tab: asking the model for more, then reviewing and approving each one. */
export function VersionsPage() {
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
  return <Versions problem={problem.data} />
}

type Editing = { variant: Variant | null } | null

function Versions({ problem }: { problem: Problem }) {
  const generation = useGeneration(problem.id)
  const actions = useProblemActions(problem.id)
  const [chosen, setChosen] = useState<number | null>(null)
  const [editing, setEditing] = useState<Editing>(null)

  const original = problem.variants.find((variant) => variant.number === 0)!
  const versions = [...problem.variants].sort((a, b) => a.number - b.number)
  const waiting = versions.filter((variant) => !variant.approved)
  const approved = versions.filter((variant) => variant.approved)
  const pool = versions.filter(inPool).length
  const busy = generation.data ? generation.data.queued + generation.data.running : 0
  const want = Math.min(15, Math.max(1, POOL_TARGET - versions.length - busy))
  const originalPasses = original.check?.status === 'passed'
  const selected =
    versions.find((variant) => variant.id === chosen) ?? waiting[0] ?? approved.find((v) => v.number > 0) ?? original

  return (
    <TeacherShell>
      <ProblemHeader
        problem={problem}
        title={problem.title}
        actions={
          <>
            <Ring value={pool} />
            <Button
              variant="light"
              disabled={!originalPasses || actions.generate.isPending}
              title={originalPasses ? undefined : 'Your solution has to pass its tests first'}
              onClick={() => actions.generate.mutate(want)}
            >
              {actions.generate.isPending ? <Loader2 className="animate-spin" /> : <Sparkles />}
              Make {want} more
            </Button>
          </>
        }
      />

      {actions.generate.isError && (
        <p role="alert" className="rounded-lg bg-fail-tint px-3.5 py-3 text-13 text-fail">
          {actions.generate.error.message}
        </p>
      )}
      {!originalPasses && (
        <Note>
          {original.check?.status === 'checking' ? 'Your solution is still being checked. ' : "Your solution doesn't pass its own tests yet. "}
          Versions are made from the original, so{' '}
          <Link to={`${HOME.teacher}/problems/${problem.id}`} className="font-medium text-ink underline underline-offset-2">
            fix it on Problem and tests
          </Link>{' '}
          first.
        </Note>
      )}
      {generation.data && <Progress generation={generation.data} />}

      <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
        <nav aria-label="Versions" className="flex flex-col gap-1">
          <ListHead>Waiting for you · {waiting.length}</ListHead>
          {waiting.length === 0 && <p className="px-3 pb-2 text-13 text-tx3">Nothing to review.</p>}
          {waiting.map((variant) => (
            <ListItem key={variant.id} variant={variant} title={problem.title} on={editing ? editing.variant?.id === variant.id : variant.id === selected.id} onClick={() => choose(variant.id)} />
          ))}
          <ListHead>Approved · {approved.length}</ListHead>
          {approved.map((variant) => (
            <ListItem key={variant.id} variant={variant} title={problem.title} on={editing ? editing.variant?.id === variant.id : variant.id === selected.id} onClick={() => choose(variant.id)} />
          ))}
          <Button variant="light" size="sm" className="mt-3 self-start" onClick={() => setEditing({ variant: null })}>
            <Plus />
            Write your own version
          </Button>
        </nav>

        {editing ? (
          <VersionEditor
            key={editing.variant?.id ?? 'new'}
            problem={problem}
            variant={editing.variant}
            onClose={(saved) => {
              setEditing(null)
              if (saved) setChosen(saved)
            }}
          />
        ) : (
          <Detail
            problem={problem}
            original={original}
            variant={selected}
            onEdit={() => setEditing({ variant: selected })}
            onRemoved={() => setChosen(null)}
          />
        )}
      </div>
    </TeacherShell>
  )

  function choose(id: number) {
    setChosen(id)
    setEditing(null)
  }
}

function Ring({ value }: { value: number }) {
  const r = 21
  const length = 2 * Math.PI * r
  const fill = Math.min(1, value / POOL_TARGET)
  return (
    <span className="mr-2 flex items-center gap-3">
      <svg viewBox="0 0 50 50" className="size-[50px] -rotate-90" aria-hidden="true">
        <circle cx="25" cy="25" r={r} fill="none" strokeWidth="5" className="stroke-line" />
        <circle
          cx="25"
          cy="25"
          r={r}
          fill="none"
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={`${fill * length} ${length}`}
          className={value >= POOL_TARGET - 5 ? 'stroke-pass' : 'stroke-running'}
        />
      </svg>
      <span className="flex flex-col leading-5">
        <span className="text-xl font-semibold tracking-tight tabular-nums">
          {value} of {POOL_TARGET}
        </span>
        <span className="text-13 text-tx3">versions ready</span>
      </span>
    </span>
  )
}

function Progress({ generation }: { generation: Generation }) {
  const busy = generation.queued + generation.running
  // Same query as the home page's system card
  const health = useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/health'),
    refetchInterval: 10_000,
    retry: false,
    enabled: busy > 0,
  })
  const modelDown = busy > 0 && health.data !== undefined && health.data.ollama !== 'ok'
  const latest = generation.attempts[0]
  const failed = generation.failed[0]
  // A job that gave up after the last version that came in
  const gaveUp =
    !busy && failed?.finished_at && (!latest || new Date(failed.finished_at) > new Date(latest.created_at)) ? failed : null
  if (!busy && !gaveUp) return null
  const rejected = latest && !latest.accepted ? latest : null
  return (
    <Panel aria-live="polite" className="flex flex-wrap items-center gap-4 px-[22px] py-4">
      <span className="grid size-10 shrink-0 place-items-center rounded-md bg-white shadow-card">
        <Sparkles className={cn('size-4', busy && !modelDown && 'animate-pulse')} />
      </span>
      <span className="flex min-w-0 flex-1 flex-col leading-5">
        <span className="text-sm font-semibold">
          {modelDown
            ? `${busy} ${busy === 1 ? 'version is' : 'versions are'} waiting for the language model`
            : busy
              ? `Writing ${busy} ${busy === 1 ? 'version' : 'versions'} on the local model`
              : "The model couldn't finish a version"}
        </span>
        <span className="text-13 text-tx2">
          {modelDown
            ? health.data?.ollama === 'no_model'
              ? `Ollama is running but ${health.data.ollama_model} isn't pulled. Pull it on the server and they start.`
              : "Ollama isn't running on the server. Start it and they are written then; after a few tries a version gives up."
            : busy
            ? `A minute or two each. You can leave this page; it keeps going.${rejected?.reason ? ` The last try was rejected: ${lower(rejected.reason)}` : ''}`
            : (gaveUp?.error ?? 'Try asking for it again.')}
        </span>
      </span>
      {busy > 0 && !modelDown && (
        <span className="relative h-1.5 w-[220px] max-w-full overflow-hidden rounded-full bg-g1">
          <span className="absolute inset-y-0 w-1/3 animate-slide rounded-full bg-ink" />
        </span>
      )}
    </Panel>
  )
}

const lower = (text: string) => text.charAt(0).toLowerCase() + text.slice(1)

function ListHead({ children }: { children: ReactNode }) {
  return <p className="px-3 pt-3 pb-1.5 text-cap font-semibold tracking-[0.06em] text-tx3 uppercase">{children}</p>
}

function ListItem({
  variant,
  title,
  on,
  onClick,
}: {
  variant: Variant
  title: string
  on: boolean
  onClick: () => void
}) {
  const status = variant.check?.status
  return (
    <button
      type="button"
      aria-current={on ? 'true' : undefined}
      onClick={onClick}
      className={cn(
        'flex h-12 items-center gap-3 rounded-lg px-3 text-left text-sm hover:bg-white',
        on && 'bg-white shadow-[0_0_0_1.5px_#1d1d1f]',
      )}
    >
      <span className="mono w-6 shrink-0 text-13 text-tx3">{String(variant.number).padStart(2, '0')}</span>
      <span className={cn('min-w-0 flex-1 truncate', variant.approved && !on ? 'text-tx2' : 'font-medium')}>
        {name(variant, title)}
      </span>
      {status === 'failed' ? (
        <Pill tone="red">Check failed</Pill>
      ) : status !== 'passed' ? (
        <Pill tone="grey">Checking</Pill>
      ) : variant.approved ? (
        <Check className="size-4 text-pass" aria-label="Approved" />
      ) : (
        <Pill tone="amber">Review</Pill>
      )}
    </button>
  )
}

function name(variant: Variant, problemTitle = 'Original') {
  if (variant.number === 0) return `${problemTitle} · original`
  return variant.title ?? `Version ${variant.number}`
}

function Detail({
  problem,
  original,
  variant,
  onEdit,
  onRemoved,
}: {
  problem: Problem
  original: Variant
  variant: Variant
  onEdit: () => void
  onRemoved: () => void
}) {
  const actions = useProblemActions(problem.id)
  const [removing, setRemoving] = useState(false)
  const isOriginal = variant.number === 0
  const samples = variant.tests.filter((test) => test.sample).length
  const failed = variant.check?.status === 'failed'
  const toggle = actions.approve

  return (
    <Panel aria-label={name(variant, problem.title)} className="flex min-w-0 flex-col gap-5 p-[22px]">
      <div className="flex flex-wrap items-center gap-3.5">
        <span className="mono grid size-11 shrink-0 place-items-center rounded-md bg-g1 text-sm font-semibold">
          {String(variant.number).padStart(2, '0')}
        </span>
        <span className="flex min-w-0 flex-col">
          <span className="text-cap font-semibold tracking-[0.06em] text-tx3 uppercase">
            {isOriginal ? 'Your original' : `Version ${variant.number} · ${variant.approved ? 'approved' : 'waiting for you'}`}
          </span>
          <span className="text-2xl font-semibold tracking-tight">{isOriginal ? problem.title : name(variant)}</span>
        </span>
        <span className="ml-auto flex flex-wrap gap-2">
          {isOriginal ? (
            <Button variant="light" asChild>
              <Link to={`${HOME.teacher}/problems/${problem.id}`}>
                <Pencil />
                Edit on Problem and tests
              </Link>
            </Button>
          ) : (
            <>
              <Button variant="light" className="text-fail hover:text-fail" onClick={() => setRemoving(true)}>
                Remove
              </Button>
              <Button variant="light" onClick={onEdit}>
                <Pencil />
                Edit
              </Button>
              {variant.approved ? (
                <Button
                  variant="light"
                  disabled={toggle.isPending}
                  onClick={() => toggle.mutate({ id: variant.id, approved: false })}
                >
                  <X />
                  Take back
                </Button>
              ) : (
                <Button
                  disabled={toggle.isPending || failed}
                  title={failed ? 'Its solution fails its own tests. Edit it first.' : undefined}
                  onClick={() => toggle.mutate({ id: variant.id, approved: true })}
                >
                  {toggle.isPending ? <Loader2 className="animate-spin" /> : <Check />}
                  Approve
                </Button>
              )}
            </>
          )}
        </span>
      </div>
      {toggle.isError && <p className="text-13 text-fail">{toggle.error.message}</p>}

      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Its own solution">
          {variant.check?.status === 'passed' ? (
            <span className="flex items-center gap-1.5 text-[#15803d]">
              <Check className="size-4" />
              Passes {variant.tests.length} of {variant.tests.length}
            </span>
          ) : failed ? (
            <span className="text-fail">Fails its tests</span>
          ) : (
            <span className="flex items-center gap-1.5 text-tx2">
              <Loader2 className="size-4 animate-spin" />
              Checking
            </span>
          )}
        </Stat>
        <Stat label="Solution length vs original">
          {isOriginal ? '–' : sizeChange(variant.size?.tokens ?? 0, original.size?.tokens ?? 0)}
        </Stat>
        <Stat label="Branching vs original">
          {isOriginal ? '–' : sizeChange(variant.size?.complexity ?? 0, original.size?.complexity ?? 0)}
        </Stat>
      </div>

      <div className={cn('grid gap-3', !isOriginal && 'md:grid-cols-2')}>
        {!isOriginal && <Statement label="Original" variant={original} />}
        <Statement label={isOriginal ? 'Original' : `Version ${variant.number}`} variant={variant} highlight={!isOriginal} />
      </div>

      {failed && <CheckCard variant={variant} changed={false} />}

      <details className="group rounded-lg shadow-[inset_0_0_0_1px_#e8e8ed]">
        <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm font-medium">
          <ChevronDown className="size-4 transition-transform group-open:rotate-180" />
          Solution and tests
          <span className="text-13 font-normal text-tx3">
            {LANGUAGE_NAMES[variant.solution_language]} · {variant.tests.length} tests
            {variant.viva_inputs.length > 0 &&
              ` · ${variant.viva_inputs.length} viva ${variant.viva_inputs.length === 1 ? 'input' : 'inputs'}`}
          </span>
        </summary>
        <div className="flex flex-col gap-3 border-t border-line p-4">
          <pre className="mono max-h-[360px] overflow-auto rounded-lg bg-g1 p-3.5 text-xs leading-5">{variant.solution}</pre>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-tx3">
                  <th className="w-8 py-1.5">#</th>
                  <th className="px-2">Input</th>
                  <th className="px-2">Output</th>
                  <th className="px-2">Shown as</th>
                </tr>
              </thead>
              <tbody>
                {variant.tests.map((test, index) => (
                  <tr key={test.id} className="border-t border-line align-top">
                    <td className="py-1.5 text-tx3">{index + 1}</td>
                    <td className="mono max-w-[260px] px-2 py-1.5 break-all whitespace-pre-wrap">{clip(test.input)}</td>
                    <td className="mono max-w-[200px] px-2 py-1.5 break-all whitespace-pre-wrap">{clip(test.expected_output)}</td>
                    <td className="px-2 py-1.5 text-tx2">{test.sample ? 'Sample' : 'Hidden'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </details>

      <Note icon={<ShieldCheck />}>
        {isOriginal
          ? 'Your own problem. Versions are written from it and checked the same way.'
          : `Checked by running the version's own solution against its own tests in the sandbox. ${samples} ${samples === 1 ? 'sample is' : 'samples are'} shown to students and ${variant.tests.length - samples} stay hidden.`}
        {!isOriginal && !variant.approved && ' Students only get it once you approve it.'}
      </Note>

      <ConfirmDialog
        open={removing}
        onOpenChange={setRemoving}
        title={`Remove version ${variant.number}?`}
        confirm="Remove"
        danger
        pending={actions.removeVariant.isPending}
        error={actions.removeVariant.error?.message}
        onConfirm={() =>
          actions.removeVariant.mutate(variant.id, {
            onSuccess: () => {
              setRemoving(false)
              onRemoved()
            },
          })
        }
      >
        <p>It is deleted for good. Students already seated with it keep it until they are seated again.</p>
      </ConfirmDialog>
    </Panel>
  )
}

const clip = (text: string) => (text.length > 400 ? `${text.slice(0, 400)}…` : text)

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1 rounded-lg bg-g1 px-4 py-3">
      <span className="text-13 text-tx3">{label}</span>
      <span className="text-lg font-semibold tracking-tight">{children}</span>
    </div>
  )
}

function Statement({ label, variant, highlight = false }: { label: string; variant: Variant; highlight?: boolean }) {
  const example = variant.tests.find((test) => test.sample)
  return (
    <div
      className={cn(
        'flex min-w-0 flex-col gap-3 rounded-xl p-5',
        highlight ? 'bg-white shadow-[inset_0_0_0_1.5px_#6b9aa6]' : 'bg-g1',
      )}
    >
      <span className={cn('text-cap font-semibold tracking-[0.06em] uppercase', highlight ? 'text-[#2d5f6b]' : 'text-tx3')}>
        {label}
      </span>
      <p className="max-h-[320px] overflow-y-auto text-sm leading-[23px] whitespace-pre-wrap text-ink-2">{variant.statement}</p>
      {example && (
        <p className={cn('mono truncate rounded-lg px-3.5 py-2.5 text-13', highlight ? 'bg-g1' : 'bg-white')}>
          {oneLine(example.input)} <span className="text-tx3">→</span> {oneLine(example.expected_output)}
        </p>
      )}
    </div>
  )
}

const oneLine = (text: string) => text.trim().replace(/\s*\n\s*/g, ' ⏎ ')

/** Writing a version by hand, or fixing one the model wrote. */
function VersionEditor({
  problem,
  variant,
  onClose,
}: {
  problem: Problem
  variant: Variant | null
  onClose: (savedId?: number) => void
}) {
  const actions = useProblemActions(problem.id)
  const original = problem.variants.find((item) => item.number === 0)!
  const start = variant ?? original
  // A version of an SQL problem is SQL too, and a version of any other problem isn't
  const languages = SOLUTION_LANGUAGES.filter((option) => (option === 'sql') === (original.solution_language === 'sql'))
  const [form, setForm] = useState<VariantIn>(() => ({
    title: variant ? variant.title : '',
    statement: start.statement,
    solution: start.solution,
    solution_language: start.solution_language,
    tests: start.tests.map(({ input, expected_output, sample }) => ({ input, expected_output, sample })),
    viva_inputs: start.viva_inputs,
  }))
  const save = variant ? actions.updateVariant : actions.addVariant
  const set = (change: Partial<VariantIn>) => setForm((before) => ({ ...before, ...change }))
  const missing = !form.statement.trim()
    ? 'Write the statement.'
    : form.tests.every((test) => test.sample)
      ? 'Add at least one hidden test.'
      : null

  const submit = () => {
    const body = {
      ...form,
      title: form.title?.trim() || null,
      statement: form.statement.trim(),
      viva_inputs: form.viva_inputs.filter((input) => input.trim()),
    }
    if (variant) {
      actions.updateVariant.mutate({ id: variant.id, ...body }, { onSuccess: () => onClose(variant.id) })
    } else {
      actions.addVariant.mutate(body, {
        onSuccess: (saved) => onClose(saved.variants.reduce((a, b) => (b.number > a.number ? b : a)).id),
      })
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-5">
      <Panel aria-label={variant ? `Edit version ${variant.number}` : 'Your own version'} className="flex flex-col gap-5 p-[22px]">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-xl font-semibold tracking-tight">
            {variant ? `Edit version ${variant.number}` : 'Your own version'}
          </h2>
          <span className="ml-auto flex gap-2">
            <Button variant="light" onClick={() => onClose()}>
              Cancel
            </Button>
            <Button onClick={submit} disabled={!!missing || save.isPending} title={missing ?? undefined}>
              {save.isPending ? <Loader2 className="animate-spin" /> : <Check />}
              Save and check
            </Button>
          </span>
        </div>
        {save.isError && <p className="text-13 text-fail">{save.error.message}</p>}
        <p className="text-13 text-tx2">
          {variant
            ? 'Saving checks its solution against its tests again. Whether it is approved stays as it was.'
            : 'This starts from your original. A version you write is approved from the start, once its solution passes.'}
        </p>
        <Field label="Title" hint="Optional. Only you see it, in this list.">
          <Input value={form.title ?? ''} maxLength={200} placeholder="Valid tag sequence" onChange={(event) => set({ title: event.target.value })} />
        </Field>
        <Field label="Statement">
          <textarea
            value={form.statement}
            rows={7}
            onChange={(event) => set({ statement: event.target.value })}
            className={`${textArea} min-h-[160px] [field-sizing:content]`}
          />
        </Field>
      </Panel>
      <SolutionCard
        title="Its solution"
        language={form.solution_language}
        languages={languages}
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
        compare={problem}
        solution={{
          ...form,
          time_limit_ms: problem.time_limit_ms,
          memory_limit_mb: problem.memory_limit_mb,
          // The problem's saved data files, which every version shares
          problem_id: problem.id,
          files: problem.files.map(({ name }) => ({ name })),
        }}
      />
      {form.solution_language !== 'sql' && (
        <VivaInputsEditor inputs={form.viva_inputs} onChange={(viva_inputs) => set({ viva_inputs })} />
      )}
    </div>
  )
}
