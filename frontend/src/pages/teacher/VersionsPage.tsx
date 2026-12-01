// Review the variants (docs/design/screens/VariantReview.dc.html). The AI drafts variants of the
// base problem, each with its own solution and tests, and the sandbox checks that the solution
// passes them. The teacher reads each one, approves it, edits it, or writes their own.

import { useQuery } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { Link, useParams } from 'react-router'

import { Button, Card, CardHeader, Cross, Dialog, DialogClose, Spinner, StatePanel, TextField, Tick } from '@/components/paper'
import { TeacherPage } from '@/components/teacher/Paper'
import { CheckCard, Field, ProblemHeader, Section, SolutionCard, TestsEditor, textArea, VivaInputsEditor } from '@/components/teacher/ProblemParts'
import { apiGet, ApiError, type Health } from '@/lib/api'
import { HOME } from '@/lib/auth'
import {
  type Generation,
  inPool,
  POOL_MIN,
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
import { version } from '@/lib/teacher'
import { cn } from '@/lib/utils'


export function VersionsPage() {
  const problemId = Number(useParams().problemId)
  const problem = useProblem(problemId)
  if (problem.isPending) {
    return (
      <TeacherPage>
        <StatePanel kind="loading" title="Opening the variants…" />
      </TeacherPage>
    )
  }
  if (problem.isError) {
    const gone = problem.error instanceof ApiError && problem.error.status === 404
    return (
      <TeacherPage>
        <StatePanel
          kind={gone ? 'empty' : 'error'}
          title={gone ? 'This problem was deleted.' : 'Couldn’t open the variants.'}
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
  return <Versions problem={problem.data} />
}

type Editing = { variant: Variant | null } | null

/** "Base" or "V07", the same name as on every other page */
const vName = (variant: Variant) => version(variant.number)

function Versions({ problem }: { problem: Problem }) {
  const generation = useGeneration(problem.id)
  const actions = useProblemActions(problem.id)
  const [chosen, setChosen] = useState<number | null>(null)
  const [editing, setEditing] = useState<Editing>(null)

  const original = problem.variants.find((variant) => variant.number === 0)!
  const versions = [...problem.variants].sort((a, b) => a.number - b.number)
  const drafted = versions.filter((variant) => variant.number > 0)
  const waiting = drafted.filter((variant) => !variant.approved)
  const approved = drafted.filter((variant) => variant.approved)
  const pool = versions.filter(inPool).length
  const busy = generation.data ? generation.data.queued + generation.data.running : 0
  const want = Math.min(15, Math.max(1, POOL_TARGET - versions.length - busy))
  const originalPasses = original.check?.status === 'passed'
  const failing = drafted.filter((variant) => variant.check?.status === 'failed')
  const selected = versions.find((variant) => variant.id === chosen) ?? waiting[0] ?? approved[0] ?? original
  const choose = (id: number) => {
    setChosen(id)
    setEditing(null)
  }

  const draft = (
    <Button
      variant="secondary"
      className="w-full"
      disabled={!originalPasses || actions.generate.isPending}
      title={originalPasses ? `Asks the AI for ${want} more` : 'Your solution has to pass its tests first'}
      onClick={() => actions.generate.mutate(want)}
    >
      {actions.generate.isPending ? 'Asking the AI…' : 'Draft more variants'}
    </Button>
  )

  return (
    <TeacherPage>
      <ProblemHeader problem={problem} title={problem.title} label="Review the variants" />

      {!originalPasses && (
        <p className="m-0 mb-6 border-l-[3px] border-ink pl-4 text-lg text-ink-2">
          {original.check?.status === 'checking' ? 'Your solution is still being checked. ' : 'Your solution doesn’t pass its own tests yet. '}
          Variants are made from the base problem, so{' '}
          <Link to={`${HOME.teacher}/problems/${problem.id}`}>fix it on Problem and tests</Link> first.
        </p>
      )}
      {actions.generate.isError && (
        <p role="alert" className="m-0 mb-6 text-base text-red-pen">
          {actions.generate.error.message}
        </p>
      )}
      {generation.data && <Progress generation={generation.data} />}

      <div className="flex flex-wrap items-start gap-10 pb-14">
        <aside aria-label="Variants" className="flex w-full max-w-[340px] min-w-0 flex-[1_1_280px] flex-col gap-6">
          <Card>
            <div className="flex flex-col gap-1 border-b-[3px] border-double border-ink px-5 py-4">
              <span className="paper-cap">Approved and passing</span>
              <span className="flex items-baseline gap-2">
                <span className="paper-num text-[54px] leading-none">{pool}</span>
                <span className="text-xl text-muted">{pool < POOL_MIN ? `of ${POOL_MIN} needed` : 'ready'}</span>
              </span>
              {inPool(original) && pool > 1 && (
                <span className="text-base text-muted">
                  Your base and {pool - 1} {pool === 2 ? 'variant' : 'variants'}
                </span>
              )}
            </div>
            <div className="flex flex-col gap-3 px-5 py-4">
              <p className="m-0 text-[17px] leading-normal text-ink-2">
                {pool >= POOL_MIN
                  ? 'Enough for an exam: students next to each other get different variants.'
                  : `Approve ${POOL_MIN - pool} more so students next to each other get different variants.`}
                {failing.length > 0 &&
                  ` ${failing.map(vName).join(', ')} ${failing.length === 1 ? 'fails' : 'fail'} its own tests and needs a look.`}
              </p>
              {draft}
            </div>
          </Card>

          <nav aria-label="Variant list" className="flex flex-col">
            <ListHead>Waiting for you · {waiting.length}</ListHead>
            {waiting.length === 0 && <p className="m-0 py-2 text-base text-muted">Nothing to review.</p>}
            {waiting.map((variant) => (
              <ListItem key={variant.id} variant={variant} on={isOn(variant)} onClick={() => choose(variant.id)} />
            ))}
            <ListHead>Approved · {approved.length}</ListHead>
            {approved.length === 0 && <p className="m-0 py-2 text-base text-muted">None yet.</p>}
            {approved.map((variant) => (
              <ListItem key={variant.id} variant={variant} on={isOn(variant)} onClick={() => choose(variant.id)} />
            ))}
            <ListHead>Your base problem</ListHead>
            <ListItem variant={original} title={problem.title} on={isOn(original)} onClick={() => choose(original.id)} />
            <Button variant="secondary" size="sm" className="mt-4 self-start" onClick={() => setEditing({ variant: null })}>
              Write your own variant
            </Button>
          </nav>
        </aside>

        <div className="flex min-w-0 flex-[1_1_640px] flex-col gap-6">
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
          ) : drafted.length === 0 && selected === original && !busy ? (
            <StatePanel
              kind="empty"
              title="No variants drafted yet."
              className="py-16"
              action={
                <Button disabled={!originalPasses || actions.generate.isPending} onClick={() => actions.generate.mutate(want)}>
                  {actions.generate.isPending ? 'Asking the AI…' : `Draft ${want} variants`}
                </Button>
              }
            >
              The AI writes each one with its own solution and tests, and the sandbox checks them. You approve the ones
              you like, or write your own.
            </StatePanel>
          ) : (
            <Detail key={selected.id} problem={problem} original={original} variant={selected} onEdit={() => setEditing({ variant: selected })} onRemoved={() => setChosen(null)} />
          )}
        </div>
      </div>
    </TeacherPage>
  )

  function isOn(variant: Variant) {
    return editing ? editing.variant?.id === variant.id : variant.id === selected.id
  }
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
  // A job that gave up after the last variant that came in
  const gaveUp =
    !busy && failed?.finished_at && (!latest || new Date(failed.finished_at) > new Date(latest.created_at)) ? failed : null
  if (!busy && !gaveUp) return null
  const rejected = latest && !latest.accepted ? latest : null
  return (
    <div aria-live="polite" className="mb-8 flex flex-wrap items-center gap-x-4 gap-y-2 border-[1.5px] border-ink bg-sheet px-[18px] py-3.5">
      {busy > 0 && !modelDown && <Spinner />}
      <span className="text-lg font-semibold">
        {modelDown
          ? `${busy} ${busy === 1 ? 'variant is' : 'variants are'} waiting for the language model`
          : busy
            ? `Drafting ${busy} ${busy === 1 ? 'variant' : 'variants'}…`
            : 'The AI couldn’t finish a variant'}
      </span>
      <span className="flex-[1_1_300px] text-[17px] text-ink-2">
        {modelDown
          ? health.data?.ollama === 'no_model'
            ? `Ollama is running but ${health.data.ollama_model} isn’t pulled. Pull it on the server and they start.`
            : 'Ollama isn’t running on the server. Start it and they are written then; after a few tries a variant gives up.'
          : busy
            ? `A minute or two each. You can leave this page; it keeps going.${rejected?.reason ? ` The last try was rejected: ${lower(rejected.reason)}` : ''}`
            : (gaveUp?.error ?? 'Try asking for it again.')}
      </span>
    </div>
  )
}

const lower = (text: string) => text.charAt(0).toLowerCase() + text.slice(1)

function ListHead({ children }: { children: ReactNode }) {
  return <p className="paper-cap m-0 border-b-[1.5px] border-ink pt-5 pb-2">{children}</p>
}

function ListItem({ variant, title, on, onClick }: { variant: Variant; title?: string; on: boolean; onClick: () => void }) {
  const status = variant.check?.status
  return (
    <button
      type="button"
      aria-current={on ? 'true' : undefined}
      onClick={onClick}
      className={cn(
        'paper-focus flex min-h-12 w-full cursor-pointer items-center gap-3 border-b border-rule bg-transparent px-3 py-2 text-left',
        on ? 'bg-sheet shadow-[inset_3px_0_0_var(--color-ink)]' : 'hover:bg-sheet',
      )}
    >
      <span className="paper-num w-10 flex-none text-sm font-semibold">{vName(variant)}</span>
      <span className={cn('min-w-0 flex-1 truncate text-[17px]', on && 'font-medium')}>{title ?? variant.title ?? `Variant ${variant.number}`}</span>
      {status === 'failed' ? (
        <span className="flex items-center gap-1 font-mono text-13 font-semibold">
          <Cross label={null} className="size-4" />
          Fails
        </span>
      ) : status === 'checking' ? (
        <Spinner className="size-4 border-2" label="Checking" />
      ) : status !== 'passed' ? (
        <span className="font-mono text-13 text-muted">Not checked</span>
      ) : variant.approved || variant.number === 0 ? (
        <Tick label={variant.number === 0 ? 'Passes' : 'Approved'} className="size-4" />
      ) : (
        <span className="font-mono text-13 text-muted">Review</span>
      )}
    </button>
  )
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
    <section aria-label={isOriginal ? 'Your base problem' : vName(variant)} className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="flex min-w-0 flex-[1_1_320px] flex-col gap-1">
          <span className="paper-cap">
            {isOriginal ? 'Your base problem' : `${vName(variant)} · ${variant.approved ? 'approved' : 'waiting for you'}`}
          </span>
          <h2 className="m-0 text-[30px] leading-tight font-semibold break-words">
            {isOriginal ? problem.title : (variant.title ?? `Variant ${variant.number}`)}
          </h2>
        </div>
        <div className="flex flex-wrap gap-2.5">
          {isOriginal ? (
            <Button asChild variant="secondary">
              <Link to={`${HOME.teacher}/problems/${problem.id}`}>Edit on Problem and tests</Link>
            </Button>
          ) : (
            <>
              <Button variant="text" onClick={() => setRemoving(true)}>
                Remove
              </Button>
              <Button variant="secondary" onClick={onEdit}>
                Edit
              </Button>
              {variant.approved ? (
                <Button variant="secondary" disabled={toggle.isPending} onClick={() => toggle.mutate({ id: variant.id, approved: false })}>
                  Take back approval
                </Button>
              ) : (
                <Button
                  disabled={toggle.isPending || failed}
                  title={failed ? 'Its solution fails its own tests. Edit it first.' : undefined}
                  onClick={() => toggle.mutate({ id: variant.id, approved: true })}
                >
                  {toggle.isPending ? 'Approving…' : 'Approve'}
                </Button>
              )}
            </>
          )}
        </div>
      </div>
      {toggle.isError && (
        <p role="alert" className="m-0 text-base text-red-pen">
          {toggle.error.message}
        </p>
      )}

      <dl className="m-0 grid gap-x-8 gap-y-3 border-y-[1.5px] border-ink py-4 sm:grid-cols-3">
        <Fact label="Its own solution">
          {variant.check?.status === 'passed' ? (
            <span className="flex items-center gap-2">
              <Tick label={null} className="size-4" />
              Passes {variant.tests.length} / {variant.tests.length}
            </span>
          ) : failed ? (
            <span className="flex items-center gap-2 font-semibold">
              <Cross label={null} className="size-4" />
              Fails its tests
            </span>
          ) : (
            <span className="flex items-center gap-2 text-ink-2">
              <Spinner className="size-4 border-2" />
              Checking
            </span>
          )}
        </Fact>
        <Fact label="Solution length vs base">{isOriginal ? '–' : sizeChange(variant.size?.tokens ?? 0, original.size?.tokens ?? 0)}</Fact>
        <Fact label="Branching vs base">{isOriginal ? '–' : sizeChange(variant.size?.complexity ?? 0, original.size?.complexity ?? 0)}</Fact>
      </dl>

      <div className={cn('grid gap-5', !isOriginal && 'xl:grid-cols-2')}>
        {!isOriginal && <Statement label="Base problem" variant={original} />}
        <Statement label={isOriginal ? 'Base problem' : vName(variant)} variant={variant} lifted={!isOriginal} />
      </div>

      {failed && <CheckCard variant={variant} changed={false} />}

      <details className="group border-[1.5px] border-ink bg-sheet">
        <summary className="paper-focus flex min-h-12 cursor-pointer list-none flex-wrap items-center gap-x-3 px-4 py-2">
          <span className="font-mono text-sm font-semibold">
            <span className="inline-block transition-transform group-open:rotate-90">›</span> Solution and tests
          </span>
          <span className="paper-cap">
            {LANGUAGE_NAMES[variant.solution_language]} · {variant.tests.length} tests
            {variant.viva_inputs.length > 0 && ` · ${variant.viva_inputs.length} viva ${variant.viva_inputs.length === 1 ? 'input' : 'inputs'}`}
          </span>
        </summary>
        <div className="flex flex-col gap-4 border-t-[1.5px] border-ink p-4">
          <pre className="m-0 max-h-[360px] overflow-auto border border-rule bg-sheet-input p-3.5 font-mono text-13 leading-5">{variant.solution}</pre>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  {['Test', 'Input', 'Expected', 'Shown as'].map((head) => (
                    <th key={head} className="paper-cap border-b-[1.5px] border-ink px-2 py-2 text-left">
                      {head}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {variant.tests.map((test, index) => (
                  <tr key={test.id} className="border-b border-rule-soft align-top">
                    <td className="paper-num px-2 py-2 text-sm">{index + 1}</td>
                    <td className="max-w-[260px] px-2 py-2 font-mono text-13 break-all whitespace-pre-wrap">{clip(test.input)}</td>
                    <td className="max-w-[200px] px-2 py-2 font-mono text-13 break-all whitespace-pre-wrap">{clip(test.expected_output)}</td>
                    <td className="px-2 py-2 text-base text-ink-2">{test.sample ? 'Sample' : 'Hidden'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </details>

      <p className="m-0 text-base text-muted">
        {isOriginal
          ? 'Your own problem. Variants are written from it and checked the same way.'
          : `Checked by running the variant’s own solution against its own tests in the sandbox. ${samples} ${samples === 1 ? 'sample is' : 'samples are'} shown to students and ${variant.tests.length - samples} stay hidden.`}
        {!isOriginal && !variant.approved && ' Students only get it once you approve it.'}
      </p>

      <Dialog
        open={removing}
        onOpenChange={(open) => !actions.removeVariant.isPending && setRemoving(open)}
        title={`Remove ${vName(variant)}?`}
        description="It is deleted for good. Students already seated with it keep it until they are seated again."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary" disabled={actions.removeVariant.isPending}>
                Keep it
              </Button>
            </DialogClose>
            <Button
              disabled={actions.removeVariant.isPending}
              onClick={() =>
                actions.removeVariant.mutate(variant.id, {
                  onSuccess: () => {
                    setRemoving(false)
                    onRemoved()
                  },
                })
              }
            >
              {actions.removeVariant.isPending ? 'Removing…' : 'Remove'}
            </Button>
          </>
        }
      >
        {actions.removeVariant.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {actions.removeVariant.error.message}
          </p>
        )}
      </Dialog>
    </section>
  )
}

const clip = (text: string) => (text.length > 400 ? `${text.slice(0, 400)}…` : text)

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <dt className="paper-cap">{label}</dt>
      <dd className="m-0 text-lg">{children}</dd>
    </div>
  )
}

function Statement({ label, variant, lifted = false }: { label: string; variant: Variant; lifted?: boolean }) {
  const example = variant.tests.find((test) => test.sample)
  return (
    <Card lift={lifted ? 'default' : 'none'} className={cn('flex min-w-0 flex-col', !lifted && 'border-rule')}>
      <CardHeader title={label} className={cn(!lifted && 'border-rule')} />
      <p className="m-0 max-h-[320px] overflow-y-auto px-5 py-4 text-[17px] leading-relaxed whitespace-pre-wrap text-ink-2">{variant.statement}</p>
      {example && (
        <p className="m-0 truncate border-t border-rule px-5 py-3 font-mono text-13">
          {oneLine(example.input)} <span className="text-muted">→</span> {oneLine(example.expected_output)}
        </p>
      )}
    </Card>
  )
}

const oneLine = (text: string) => text.trim().replace(/\s*\n\s*/g, ' ⏎ ')

/** Writing a variant by hand, or fixing one the AI wrote. */
function VersionEditor({ problem, variant, onClose }: { problem: Problem; variant: Variant | null; onClose: (savedId?: number) => void }) {
  const actions = useProblemActions(problem.id)
  const original = problem.variants.find((item) => item.number === 0)!
  const start = variant ?? original
  // A variant of an SQL problem is SQL too, and a variant of any other problem isn't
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
  const missing = !form.statement.trim() ? 'Write the statement.' : form.tests.every((test) => test.sample) ? 'Add at least one hidden test.' : null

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
    <div className="flex min-w-0 flex-col gap-10 pt-4">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="flex min-w-0 flex-[1_1_320px] flex-col gap-1">
          <span className="paper-cap">{variant ? `Edit ${vName(variant)}` : 'A new variant'}</span>
          <p className="m-0 text-[17px] text-ink-2">
            {variant
              ? 'Saving checks its solution against its tests again. Whether it is approved stays as it was.'
              : 'This starts from your base problem. A variant you write is approved from the start, once its solution passes.'}
          </p>
        </div>
        <div className="flex gap-2.5">
          <Button variant="secondary" onClick={() => onClose()}>
            Cancel
          </Button>
          <Button onClick={submit} disabled={!!missing || save.isPending} title={missing ?? undefined}>
            {save.isPending ? 'Saving…' : 'Save and check'}
          </Button>
        </div>
      </div>
      {save.isError && (
        <p role="alert" className="-mt-6 m-0 text-base text-red-pen">
          {save.error.message}
        </p>
      )}
      <Section number={1} title="The question">
        <TextField
          label="Title"
          hint="Optional. Only you see it, in this list."
          value={form.title ?? ''}
          maxLength={200}
          placeholder="Valid tag sequence"
          onChange={(event) => set({ title: event.target.value })}
        />
        <Field label="Statement">
          <textarea
            value={form.statement}
            rows={7}
            onChange={(event) => set({ statement: event.target.value })}
            className={`${textArea} min-h-[180px] [field-sizing:content]`}
          />
        </Field>
      </Section>
      <Section number={2} title="Solution and tests">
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
            // The problem's saved data files, which every variant shares
            problem_id: problem.id,
            files: problem.files.map(({ name }) => ({ name })),
          }}
        />
      </Section>
      {form.solution_language !== 'sql' && (
        <Section number={3} title="Viva">
          <VivaInputsEditor inputs={form.viva_inputs} onChange={(viva_inputs) => set({ viva_inputs })} />
        </Section>
      )}
    </div>
  )
}
