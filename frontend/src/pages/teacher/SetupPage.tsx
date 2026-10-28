import { Check, ChevronDown, Loader2, Lock, Play, Trash2, Users } from 'lucide-react'
import { Dialog } from 'radix-ui'
import { type ReactNode, useState } from 'react'
import { Link, useNavigate } from 'react-router'

import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Note, Panel } from '@/components/Surface'
import { PageTitle, PhasePill } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { HOME } from '@/lib/auth'
import { type Language, LANGUAGE_NAMES } from '@/lib/student'
import {
  aisleAfter,
  type Exam,
  examActions,
  type ExamIn,
  rowLetter,
  type Seat,
  useCreateExam,
  useDeleteExam,
  useExamAction,
  useProblems,
  useStudents,
  version,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'
import { useExamContext } from '@/lib/examContext'
import { ExamTabs } from '@/pages/teacher/ExamRoute'

const LANGUAGES: Language[] = ['cpp', 'java', 'python', 'c']

const BLANK: ExamIn = {
  title: '',
  problem_id: 0,
  duration_minutes: 90,
  languages: ['cpp', 'java', 'python'],
  rows: 6,
  cols: 8,
  test_marks: 10,
  viva_marks: 10,
}

function fromExam(exam: Exam): ExamIn {
  return {
    title: exam.title,
    problem_id: exam.problem_id,
    duration_minutes: exam.duration_minutes,
    languages: exam.languages,
    rows: exam.rows,
    cols: exam.cols,
    test_marks: exam.test_marks,
    viva_marks: exam.viva_marks,
  }
}

function same(a: ExamIn, b: ExamIn) {
  return JSON.stringify(a) === JSON.stringify(b)
}

function problemIn(form: ExamIn): string | null {
  if (!form.title.trim()) return 'Give the exam a name.'
  if (!form.problem_id) return 'Pick a problem.'
  if (!form.languages.length) return 'Allow at least one language.'
  return null
}

/** A new exam: the form alone; the seat plan comes once it exists. */
export function NewExamPage() {
  const navigate = useNavigate()
  const create = useCreateExam()
  const [form, setForm] = useState<ExamIn>(BLANK)
  const missing = problemIn(form)
  return (
    <TeacherShell>
      <PageTitle
        crumbs={[{ to: `${HOME.teacher}/exams`, label: 'Exams' }, { label: 'New exam' }]}
        title="New exam"
        sub="Start with the basics. You seat the students next, and nobody sees anything until you start it."
        actions={
          <>
            <Button variant="light" asChild>
              <Link to={`${HOME.teacher}/exams`}>Cancel</Link>
            </Button>
            <Button
              disabled={!!missing || create.isPending}
              title={missing ?? undefined}
              onClick={() =>
                create.mutate(form, {
                  onSuccess: (exam) => navigate(`${HOME.teacher}/exams/${exam.id}/setup`, { replace: true }),
                })
              }
            >
              {create.isPending && <Loader2 className="animate-spin" />}
              Create exam
            </Button>
          </>
        }
      />
      {create.isError && (
        <p role="alert" className="text-13 text-fail">
          {create.error.message}
        </p>
      )}
      <div className="grid max-w-[560px]">
        <ExamForm form={form} onChange={setForm} />
      </div>
    </TeacherShell>
  )
}

export function SetupPage() {
  const { exam, phase } = useExamContext()
  const navigate = useNavigate()
  const saved = fromExam(exam)
  // The form keeps its own copy; the live socket replacing the exam doesn't touch what's typed
  const [form, setForm] = useState<ExamIn>(saved)
  const [starting, setStarting] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const actions = examActions(exam.id)
  const save = useExamAction(exam.id, actions.save)
  const start = useExamAction(exam.id, async () => {
    if (!same(form, fromExam(exam))) await actions.save(form)
    return actions.start()
  })
  const remove = useDeleteExam(exam.id)
  const locked = phase !== 'draft'
  const dirty = !same(form, saved)
  const missing = problemIn(form)
  const versions = new Set(exam.sessions.map((seat) => seat.variant_id)).size

  return (
    <TeacherShell>
      <PageTitle
        crumbs={[{ to: `${HOME.teacher}/exams`, label: 'Exams' }, { label: exam.title }]}
        title={exam.title}
        pill={<PhasePill phase={phase} />}
        sub={
          locked
            ? 'The exam has started, so its setup is locked.'
            : 'Students see it in their list now. The question stays hidden until you start.'
        }
        actions={
          !locked && (
            <>
              <Button variant="ghost" onClick={() => setDeleting(true)}>
                <Trash2 />
                Delete
              </Button>
              <Button
                variant="light"
                disabled={!dirty || !!missing || save.isPending}
                onClick={() => save.mutate(form, { onSuccess: (exam) => setForm(fromExam(exam)) })}
              >
                {save.isPending && <Loader2 className="animate-spin" />}
                {dirty ? 'Save' : 'Saved'}
              </Button>
              <Button
                onClick={() => setStarting(true)}
                disabled={!exam.sessions.length || !!missing}
                title={exam.sessions.length ? undefined : 'Seat the students first'}
              >
                <Play className="fill-current" />
                Start exam
              </Button>
            </>
          )
        }
      />
      <ExamTabs />
      {save.isError && (
        <p role="alert" className="text-13 text-fail">
          {save.error.message}
        </p>
      )}
      <div className="grid items-start gap-5 xl:grid-cols-[420px_minmax(0,1fr)]">
        <ExamForm form={form} onChange={setForm} locked={locked} />
        <SeatPlan exam={exam} locked={locked || dirty} dirty={dirty} />
      </div>

      <ConfirmDialog
        open={starting}
        onOpenChange={setStarting}
        title="Start the exam now?"
        confirm="Start exam"
        pending={start.isPending}
        error={start.error?.message}
        onConfirm={() => start.mutate(undefined, { onSuccess: () => navigate(`${HOME.teacher}/exams/${exam.id}/live`) })}
      >
        <p>
          The clock starts for all {exam.sessions.length} students, each sees their own version ({versions}{' '}
          in this room), and the setup locks.
          {dirty && ' Your changes are saved first.'}
        </p>
      </ConfirmDialog>
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title="Delete this draft?"
        confirm="Delete"
        danger
        pending={remove.isPending}
        error={remove.error?.message}
        onConfirm={() => remove.mutate(undefined, { onSuccess: () => navigate(`${HOME.teacher}/exams`, { replace: true }) })}
      >
        <p>The exam and its seat plan go. The problem and its versions stay.</p>
      </ConfirmDialog>
    </TeacherShell>
  )
}

function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-[7px]">
      <span className="text-13 font-semibold">{label}</span>
      {children}
      {hint && <small className="text-xs text-tx3">{hint}</small>}
    </label>
  )
}

function NumberInput({
  value,
  onChange,
  min,
  max,
  suffix,
  disabled,
  label,
}: {
  value: number
  onChange: (value: number) => void
  min: number
  max: number
  suffix?: string
  disabled?: boolean
  label?: string
}) {
  return (
    <span className="relative flex items-center">
      <Input
        type="number"
        inputMode="numeric"
        aria-label={label}
        min={min}
        max={max}
        value={Number.isNaN(value) ? '' : value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.valueAsNumber)}
        className="tabular-nums"
      />
      {suffix && <span className="pointer-events-none absolute right-3.5 text-sm text-tx3">{suffix}</span>}
    </span>
  )
}

function ExamForm({
  form,
  onChange,
  locked = false,
}: {
  form: ExamIn
  onChange: (form: ExamIn) => void
  locked?: boolean
}) {
  const problems = useProblems()
  const set = <K extends keyof ExamIn>(key: K, value: ExamIn[K]) => onChange({ ...form, [key]: value })
  const chosen = problems.data?.find((problem) => problem.id === form.problem_id)
  const viva = form.viva_marks > 0
  return (
    <Panel className="flex flex-col gap-5 p-[22px]">
      {locked && (
        <Note icon={<Lock />}>The exam has started. What it is set to stays as it is.</Note>
      )}
      <Field label="Exam name">
        <Input
          value={form.title}
          maxLength={200}
          disabled={locked}
          placeholder="DS Lab · Practical Exam 1"
          onChange={(event) => set('title', event.target.value)}
        />
      </Field>
      <Field
        label="Problem"
        hint="Only versions you approved that pass their own tests are handed out."
      >
        <span className="relative flex items-center">
          <select
            value={form.problem_id || ''}
            disabled={locked}
            onChange={(event) => {
              const id = Number(event.target.value)
              // An SQL problem is answered in SQL alone, and SQL answers nothing else
              const sql = problems.data?.find((problem) => problem.id === id)?.language === 'sql'
              onChange({
                ...form,
                problem_id: id,
                languages: sql ? ['sql'] : form.languages.includes('sql') ? BLANK.languages : form.languages,
              })
            }}
            className="h-[42px] w-full appearance-none rounded-lg bg-white pr-10 pl-3.5 text-sm text-ink shadow-[inset_0_0_0_1px_#d2d2d7] outline-none focus-visible:shadow-[inset_0_0_0_1.5px_#1d1d1f,0_0_0_4px_rgb(0_0_0/0.07)] disabled:opacity-50"
          >
            <option value="" disabled>
              {problems.isPending ? 'Loading problems…' : 'Pick a problem'}
            </option>
            {problems.data?.map((problem) => (
              <option key={problem.id} value={problem.id}>
                {problem.title} · {problem.pool} {problem.pool === 1 ? 'version' : 'versions'} ready
              </option>
            ))}
          </select>
          <ChevronDown className="pointer-events-none absolute right-3.5 size-4 text-tx3" />
        </span>
      </Field>
      {chosen && chosen.pool === 0 && (
        <p className="-mt-3 text-13 text-[#c2410c]">
          No version of this problem is ready yet: approve some, and check that their solutions pass.
        </p>
      )}
      {problems.data?.length === 0 && (
        <p className="text-13 text-tx2">
          There are no problems yet. <Link className="text-link" to={`${HOME.teacher}/problems`}>Add one</Link> first.
        </p>
      )}
      <Field label="Time">
        <NumberInput
          value={form.duration_minutes}
          min={5}
          max={360}
          suffix="minutes"
          disabled={locked}
          onChange={(value) => set('duration_minutes', value)}
        />
      </Field>
      <div className="flex flex-col gap-[7px]">
        <span className="text-13 font-semibold">Room size</span>
        <span className="flex items-center gap-2.5 text-sm text-tx3">
          <span className="w-[90px]">
            <NumberInput label="Rows" value={form.rows} min={1} max={26} disabled={locked} onChange={(v) => set('rows', v)} />
          </span>
          rows ×
          <span className="w-[90px]">
            <NumberInput label="Seats per row" value={form.cols} min={1} max={20} disabled={locked} onChange={(v) => set('cols', v)} />
          </span>
          seats per row
        </span>
      </div>
      <fieldset className="flex flex-col gap-[7px]">
        <legend className="mb-[7px] text-13 font-semibold">Languages</legend>
        {chosen?.language === 'sql' ? (
          <span className="flex flex-wrap items-center gap-3">
            <span className="inline-flex h-9 items-center gap-1.5 rounded-full bg-ink px-3.5 text-sm font-medium text-white">
              <Check className="size-3.5" strokeWidth={2.5} />
              SQL
            </span>
            <span className="text-13 text-tx3">An SQL problem is answered in SQL only.</span>
          </span>
        ) : (
          <span className="flex flex-wrap gap-2">
            {LANGUAGES.map((language) => {
            const on = form.languages.includes(language)
            return (
              <button
                key={language}
                type="button"
                aria-pressed={on}
                disabled={locked}
                onClick={() =>
                  set(
                    'languages',
                    on
                      ? form.languages.filter((l) => l !== language)
                      : LANGUAGES.filter((l) => l === language || form.languages.includes(l)),
                  )
                }
                className={cn(
                  'inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-sm font-medium shadow-[inset_0_0_0_1px_#d2d2d7] disabled:opacity-50',
                  on && 'bg-ink text-white shadow-none',
                )}
              >
                {on && <Check className="size-3.5" strokeWidth={2.5} />}
                {LANGUAGE_NAMES[language].split(' ')[0]}
              </button>
            )
          })}
        </span>
        )}
      </fieldset>
      <div className="grid grid-cols-2 gap-3.5">
        <Field label="Hidden tests marks">
          <NumberInput value={form.test_marks} min={1} max={100} disabled={locked} onChange={(v) => set('test_marks', v)} />
        </Field>
        <Field label="Viva marks">
          <NumberInput
            value={form.viva_marks}
            min={viva ? 1 : 0}
            max={100}
            disabled={locked || !viva}
            onChange={(v) => set('viva_marks', v)}
          />
        </Field>
      </div>
      <label className="flex items-center gap-3 rounded-lg bg-g1 px-3.5 py-3">
        <button
          type="button"
          role="switch"
          aria-checked={viva}
          disabled={locked}
          onClick={() => set('viva_marks', viva ? 0 : 10)}
          className={cn(
            'relative h-[22px] w-[38px] shrink-0 rounded-full bg-line2 transition-colors after:absolute after:top-0.5 after:left-0.5 after:size-[18px] after:rounded-full after:bg-white after:shadow-[0_1px_2px_rgb(0_0_0/0.2)] after:transition-transform disabled:opacity-50',
            viva && 'bg-pass after:translate-x-4',
          )}
        />
        <span className="flex flex-col leading-[18px]">
          <span className="text-sm font-semibold">Voice viva after hand in</span>
          <span className="text-xs text-tx2">3 questions about each student's own code</span>
        </span>
      </label>
    </Panel>
  )
}

function SeatPlan({ exam, locked, dirty }: { exam: Exam; locked: boolean; dirty: boolean }) {
  const [selected, setSelected] = useState<number | null>(null)
  const [pasting, setPasting] = useState(false)
  const at = new Map(exam.sessions.map((seat) => [`${seat.row}:${seat.col}`, seat]))
  const chosen = exam.sessions.find((seat) => seat.id === selected) ?? null
  const near = (seat: Seat) =>
    chosen !== null && seat.id !== chosen.id && Math.abs(seat.row - chosen.row) <= 1 && Math.abs(seat.col - chosen.col) <= 1
  const clash = chosen && exam.sessions.some((seat) => near(seat) && seat.variant_id === chosen.variant_id)
  const aisle = aisleAfter(exam.cols)
  const columns = [
    `repeat(${aisle}, minmax(74px, 1fr))`,
    aisle < exam.cols ? `16px repeat(${exam.cols - aisle}, minmax(74px, 1fr))` : '',
  ].join(' ')

  return (
    <Panel aria-label="Seat plan" className="flex min-w-0 flex-col gap-4 p-[22px]">
      <div className="flex flex-wrap items-start gap-3">
        <div className="flex flex-col gap-0.5">
          <h2 className="text-lg font-semibold tracking-tight">Seat plan</h2>
          <p className="text-13 text-tx2">
            {exam.sessions.length} of {exam.rows * exam.cols} seats filled · no two neighbours, in any
            direction, share a version
          </p>
        </div>
        {!locked && (
          <Button variant="light" className="ml-auto" onClick={() => setPasting(true)}>
            <Users />
            {exam.sessions.length ? 'Change seats' : 'Seat students'}
          </Button>
        )}
      </div>
      {dirty && <Note>Save your changes before changing the seats.</Note>}
      <p className="cap border-b border-line pb-2.5 text-center">Front of the lab · teacher's desk</p>
      <div className="overflow-x-auto pb-1">
        <div className="grid gap-2" style={{ gridTemplateColumns: columns }}>
          {Array.from({ length: exam.rows }, (_, row) =>
            Array.from({ length: exam.cols }, (_, col) => {
              const seat = at.get(`${row}:${col}`)
              const label = `${rowLetter(row)}${col + 1}`
              const cell = seat ? (
                <button
                  key={label}
                  type="button"
                  onClick={() => setSelected(seat.id === selected ? null : seat.id)}
                  aria-pressed={seat.id === selected}
                  className={cn(
                    'mono flex flex-col rounded-md bg-g1 px-2.5 py-2 text-left text-cap leading-[15px] text-tx2 hover:bg-line',
                    near(seat) && 'bg-white shadow-[inset_0_0_0_1.5px_#1d1d1f]',
                    near(seat) && seat.variant_id === chosen?.variant_id && 'shadow-[inset_0_0_0_1.5px_#b91c1c]',
                    seat.id === selected && 'bg-ink text-white hover:bg-ink',
                  )}
                >
                  <span className="font-semibold">
                    {label} · {version(seat.variant_number)}
                  </span>
                  <span className={seat.id === selected ? 'text-white/70' : 'text-tx3'}>{seat.roll_no}</span>
                </button>
              ) : (
                <span
                  key={label}
                  className="mono flex min-h-[46px] items-start rounded-md px-2.5 py-2 text-cap text-tx3 outline-1 -outline-offset-1 outline-line2 outline-dashed"
                >
                  {label}
                </span>
              )
              return col === aisle && aisle < exam.cols ? [<span key={`${label}-aisle`} aria-hidden="true" />, cell] : cell
            }),
          )}
        </div>
      </div>
      <p className="text-13 text-tx2">
        {chosen ? (
          clash ? (
            <span className="text-fail">
              {chosen.seat} shares {version(chosen.variant_number)} with a neighbour. Seat the students again.
            </span>
          ) : (
            <>
              {chosen.name} at {chosen.seat} gets {version(chosen.variant_number)}; the outlined neighbours all
              get other versions.
            </>
          )
        ) : (
          'V is the version each seat gets. Select a seat to check its neighbours.'
        )}
      </p>
      {pasting && <SeatDialog exam={exam} onClose={() => setPasting(false)} />}
    </Panel>
  )
}

/** One student per line: a roll number, and a seat after it if they have a fixed one. */
function SeatDialog({ exam, onClose }: { exam: Exam; onClose: () => void }) {
  const students = useStudents()
  const seat = useExamAction(exam.id, examActions(exam.id).seat)
  const [text, setText] = useState(() =>
    [...exam.sessions]
      .sort((a, b) => a.row - b.row || a.col - b.col)
      .map((s) => `${s.roll_no} ${s.seat}`)
      .join('\n'),
  )
  const lines = text
    .split('\n')
    .map((line) => line.trim().split(/[\s,;\t]+/).filter(Boolean))
    .filter((parts) => parts.length > 0)
  const everyone = () =>
    setText((students.data ?? []).map((student) => student.roll_no).join('\n'))

  return (
    <Dialog.Root open onOpenChange={(open) => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/25 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100svh-32px)] w-[min(520px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-xl bg-white p-6 shadow-hero">
          <Dialog.Title className="text-xl font-semibold tracking-tight">Seat the students</Dialog.Title>
          <Dialog.Description className="text-sm text-tx2">
            One roll number per line. Add a seat after it (like <span className="mono">2323512 C4</span>) to fix
            where a student sits; everyone else fills the free seats row by row. Each seat then gets a version
            none of its neighbours have.
          </Dialog.Description>
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={12}
            spellCheck={false}
            aria-label="Roll numbers"
            className="mono min-h-0 grow resize-none rounded-lg px-3.5 py-3 text-13 shadow-[inset_0_0_0_1px_#d2d2d7] outline-none focus-visible:shadow-[inset_0_0_0_1.5px_#1d1d1f,0_0_0_4px_rgb(0_0_0/0.07)]"
          />
          <div className="flex items-center gap-2 text-13 text-tx3">
            {lines.length} students
            {students.data && students.data.length > 0 && (
              <Button variant="link" size="sm" className="h-auto px-0" onClick={everyone}>
                Use the whole class ({students.data.length})
              </Button>
            )}
          </div>
          {seat.isError && (
            <p role="alert" className="text-13 text-fail">
              {seat.error.message}
            </p>
          )}
          <div className="flex justify-end gap-2.5">
            <Dialog.Close asChild>
              <Button variant="light">Cancel</Button>
            </Dialog.Close>
            <Button
              disabled={!lines.length || seat.isPending}
              onClick={() =>
                seat.mutate(
                  lines.map(([roll_no, place]) => ({ roll_no, seat: place ?? null })),
                  { onSuccess: onClose },
                )
              }
            >
              {seat.isPending && <Loader2 className="animate-spin" />}
              Seat {lines.length} students
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
