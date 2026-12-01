// Set up an exam (docs/design/screens/ExamSetup.dc.html): its name, time, one to four questions
// with their marks, languages and room, then the seating plan. For every question, each seat
// gets a variant none of its neighbours have. Nothing is shown to students until the teacher
// presses Start.

import { useState } from 'react'
import { Link, useNavigate } from 'react-router'

import { Button, Card, CardHeader, Checkbox, Dialog, DialogClose, SelectField, TextField, Tick } from '@/components/paper'
import { ExamHeading, TeacherPage } from '@/components/teacher/Paper'
import { Section } from '@/components/teacher/ProblemParts'
import { HOME } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { count } from '@/lib/format'
import { type Language, LANGUAGE_NAMES } from '@/lib/student'
import {
  aisleAfter,
  type Exam,
  examActions,
  type ExamIn,
  MAX_QUESTIONS,
  type ProblemSummary,
  questionLabel,
  rowLetter,
  type Seat,
  useCreateExam,
  useDeleteExam,
  useExamAction,
  useProblems,
  useStudents,
  version,
  versions,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'

const LANGUAGES: Language[] = ['cpp', 'java', 'python', 'c']
const CODE_LANGUAGES: Language[] = ['cpp', 'java', 'python']

const BLANK: ExamIn = {
  title: '',
  questions: [{ problem_id: 0, marks: 10 }],
  duration_minutes: 90,
  languages: CODE_LANGUAGES,
  rows: 6,
  cols: 8,
  viva_marks: 10,
}

function fromExam(exam: Exam): ExamIn {
  return {
    title: exam.title,
    questions: exam.questions.map((q) => ({ problem_id: q.problem_id, marks: q.marks })),
    duration_minutes: exam.duration_minutes,
    languages: exam.languages,
    rows: exam.rows,
    cols: exam.cols,
    viva_marks: exam.viva_marks,
  }
}

function same(a: ExamIn, b: ExamIn) {
  return JSON.stringify(a) === JSON.stringify(b)
}

const testMarks = (form: ExamIn) => form.questions.reduce((sum, q) => sum + (q.marks || 0), 0)

function problemIn(form: ExamIn): string | null {
  if (!form.title.trim()) return 'Give the exam a name.'
  if (form.questions.some((q) => !q.problem_id)) {
    return form.questions.length === 1 ? 'Pick a problem.' : 'Pick a problem for every question.'
  }
  if (new Set(form.questions.map((q) => q.problem_id)).size < form.questions.length) {
    return 'Each question needs a different problem.'
  }
  if (form.questions.some((q) => !(q.marks >= 1))) return 'Give every question at least 1 mark.'
  if (!form.languages.length) return 'Allow at least one language.'
  return null
}

/**
 * The languages that go with the questions: SQL exactly when a question is an SQL problem (it is
 * answered in SQL alone), and the teacher's programming languages when any question isn't.
 */
function fitLanguages(form: ExamIn, problems: ProblemSummary[] | undefined): ExamIn {
  const sql = form.questions.map((q) => problems?.find((p) => p.id === q.problem_id)?.language === 'sql')
  const picked = sql.filter((_, i) => form.questions[i].problem_id)
  const anySql = picked.some(Boolean)
  const anyCode = picked.length === 0 || picked.some((isSql) => !isSql)
  let code: Language[] = form.languages.filter((l) => l !== 'sql')
  if (anyCode && code.length === 0) code = CODE_LANGUAGES
  return { ...form, languages: [...(anyCode ? code : []), ...(anySql ? (['sql'] as Language[]) : [])] }
}

/** A new exam: the form alone; the seating plan comes once it exists. */
export function NewExamPage() {
  const navigate = useNavigate()
  const create = useCreateExam()
  const [form, setForm] = useState<ExamIn>(BLANK)
  const missing = problemIn(form)
  return (
    <TeacherPage>
      <div className="flex flex-col gap-2 pt-7 pb-6">
        <span className="paper-cap">Exams · New</span>
        <h1 className="m-0 text-[46px] leading-[1.08] font-medium tracking-[-0.025em]">Set up a practical</h1>
        <p className="m-0 text-[19px] text-muted">Start with the basics. You seat the students next, and nobody sees anything until you start it.</p>
      </div>
      <div className="flex flex-wrap items-start gap-10 pb-14">
        <div className="flex min-w-0 flex-[1_1_640px] flex-col gap-10 pt-4">
          <ExamForm form={form} onChange={setForm} />
        </div>
        <aside aria-label="Summary" className="w-full max-w-[360px] min-w-0 flex-[1_1_300px] lg:sticky lg:top-6">
          <Summary form={form}>
            {create.isError && (
              <p role="alert" className="m-0 text-base text-red-pen">
                {create.error.message}
              </p>
            )}
            <Button
              disabled={!!missing || create.isPending}
              onClick={() => create.mutate(form, { onSuccess: (exam) => navigate(`${HOME.teacher}/exams/${exam.id}/setup`, { replace: true }) })}
            >
              {create.isPending ? 'Creating…' : 'Create and seat students'}
            </Button>
            <Button asChild variant="secondary">
              <Link to={`${HOME.teacher}/exams`}>Cancel</Link>
            </Button>
            <span className="text-base text-muted">{missing ?? 'Saved as a draft. Students see nothing yet.'}</span>
          </Summary>
        </aside>
      </div>
    </TeacherPage>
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
  const missing = problemIn(form) ?? (exam.sessions.length ? null : 'Seat the students first.')
  const variants = new Set(exam.sessions.flatMap((seat) => seat.answers.map((a) => a.variant_id))).size
  const several = exam.questions.length > 1

  return (
    <TeacherPage>
      <ExamHeading
        label="Exam setup"
        facts={
          locked
            ? 'The exam has started, so its setup is locked.'
            : `Students see it in their list now. ${exam.questions.length > 1 ? 'The questions stay' : 'The question stays'} hidden until you start.`
        }
      />
      <div className="flex flex-wrap items-start gap-10 pb-14">
        <div className="flex min-w-0 flex-[1_1_640px] flex-col gap-10 pt-4">
          <ExamForm form={form} onChange={setForm} locked={locked} />
          <SeatPlan exam={exam} locked={locked || dirty} dirty={dirty} />
        </div>
        <aside aria-label="Summary" className="flex w-full max-w-[360px] min-w-0 flex-[1_1_300px] flex-col gap-4 lg:sticky lg:top-6">
          <Summary form={form} seated={exam.sessions.length} variants={variants}>
            {save.isError && (
              <p role="alert" className="m-0 text-base text-red-pen">
                {save.error.message}
              </p>
            )}
            {locked ? (
              <Button asChild>
                <Link to={`${HOME.teacher}/exams/${exam.id}/live`}>Open the desk</Link>
              </Button>
            ) : (
              <>
                <Button onClick={() => setStarting(true)} disabled={!!missing}>
                  Start the exam
                </Button>
                {/* A greyed "Saved" button looked broken; with nothing to save it says so in words */}
                {dirty || save.isPending ? (
                  <Button
                    variant="secondary"
                    disabled={!!problemIn(form) || save.isPending}
                    onClick={() => save.mutate(form, { onSuccess: (exam) => setForm(fromExam(exam)) })}
                  >
                    {save.isPending ? 'Saving…' : 'Save changes'}
                  </Button>
                ) : (
                  <span className="flex items-center gap-2 font-mono text-13 font-semibold text-ink-2">
                    <Tick label={null} className="size-4" /> All changes saved
                  </span>
                )}
                <span className="text-base text-muted">{missing ?? 'Saved as a draft until you start it.'}</span>
              </>
            )}
          </Summary>
          {!locked && (
            <Button variant="text" className="self-start" onClick={() => setDeleting(true)}>
              Delete this draft
            </Button>
          )}
        </aside>
      </div>

      <Dialog
        open={starting}
        onOpenChange={(open) => !start.isPending && setStarting(open)}
        title="Start the exam now?"
        description={`The clock starts for all ${exam.sessions.length} students, each sees their own ${several ? `variant of each of the ${exam.questions.length} questions` : 'variant'} (${variants} in this room), and the setup locks.${dirty ? ' Your changes are saved first.' : ''}`}
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary" disabled={start.isPending}>
                Not yet
              </Button>
            </DialogClose>
            <Button
              disabled={start.isPending}
              onClick={() => start.mutate(undefined, { onSuccess: () => navigate(`${HOME.teacher}/exams/${exam.id}/live`) })}
            >
              {start.isPending ? 'Starting…' : 'Start the exam'}
            </Button>
          </>
        }
      >
        {start.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {start.error.message}
          </p>
        )}
      </Dialog>
      <Dialog
        open={deleting}
        onOpenChange={(open) => !remove.isPending && setDeleting(open)}
        title="Delete this draft?"
        description="The exam and its seating plan go. The problem and its variants stay."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary" disabled={remove.isPending}>
                Keep it
              </Button>
            </DialogClose>
            <Button
              disabled={remove.isPending}
              onClick={() => remove.mutate(undefined, { onSuccess: () => navigate(`${HOME.teacher}/exams`, { replace: true }) })}
            >
              {remove.isPending ? 'Deleting…' : 'Delete'}
            </Button>
          </>
        }
      >
        {remove.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {remove.error.message}
          </p>
        )}
      </Dialog>
    </TeacherPage>
  )
}

/** The summary card beside the form: the exam in a few lines, and its buttons. */
function Summary({ form, seated, variants, children }: { form: ExamIn; seated?: number; variants?: number; children: React.ReactNode }) {
  const problems = useProblems()
  const titles = form.questions.map((q) => problems.data?.find((item) => item.id === q.problem_id)?.title ?? 'Not picked yet')
  const tests = testMarks(form)
  const rows: [string, string][] = [
    // One line per question, never cut short
    titles.length === 1 ? ['Question', titles[0]] : ['Questions', titles.map((t, i) => `${questionLabel(i)} ${t}`).join('\n')],
    ['Time', `${form.duration_minutes || 0} minutes`],
    ['Languages', form.languages.map((language) => LANGUAGE_NAMES[language].split(' ')[0]).join(', ') || 'None'],
    ['Marks', form.viva_marks > 0 ? `${tests} tests + ${form.viva_marks} viva` : `${tests} tests, no viva`],
    ['Room', `${form.rows} × ${form.cols} seats`],
  ]
  if (seated !== undefined) rows.push(['Seated', seated ? `${count(seated, 'student')} · ${count(variants ?? 0, 'variant')}` : 'Nobody yet'])
  return (
    <Card>
      <CardHeader title="Summary" rule="double" />
      <dl className="m-0 flex flex-col">
        {rows.map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between gap-4 border-b border-rule px-5 py-2.5">
            <dt className="paper-cap flex-none">{label}</dt>
            <dd className="m-0 min-w-0 text-right text-[17px] break-words whitespace-pre-line">
              {value}
            </dd>
          </div>
        ))}
      </dl>
      <div className="flex flex-col gap-2.5 px-5 py-4">{children}</div>
    </Card>
  )
}

function ExamForm({ form, onChange, locked = false }: { form: ExamIn; onChange: (form: ExamIn) => void; locked?: boolean }) {
  const problems = useProblems()
  const set = <K extends keyof ExamIn>(key: K, value: ExamIn[K]) => onChange({ ...form, [key]: value })
  const setQuestions = (questions: ExamIn['questions']) => onChange(fitLanguages({ ...form, questions }, problems.data))
  const viva = form.viva_marks > 0
  const number = (value: number) => (Number.isNaN(value) ? '' : value)
  const several = form.questions.length > 1
  const sqlOnly = form.languages.length === 1 && form.languages[0] === 'sql'
  const hasSql = form.languages.includes('sql')
  const tests = testMarks(form)
  return (
    <>
      <Section number={1} title="The exam">
        {locked && <p className="m-0 text-lg text-ink-2">The exam has started. What it is set to stays as it is.</p>}
        <TextField
          label="Exam name"
          value={form.title}
          maxLength={200}
          disabled={locked}
          placeholder="DS Lab · Practical exam 1"
          onChange={(event) => set('title', event.target.value)}
        />
        <TextField
          label="Time, minutes"
          type="number"
          inputMode="numeric"
          min={5}
          max={360}
          value={number(form.duration_minutes)}
          disabled={locked}
          onChange={(event) => set('duration_minutes', event.target.valueAsNumber)}
          wrapperClassName="max-w-[220px]"
        />
      </Section>

      <Section
        number={2}
        title="Questions"
        aside={
          !locked &&
          form.questions.length < MAX_QUESTIONS && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() =>
                // A new question is worth as much as the last one, so the marks stay equal
                setQuestions([...form.questions, { problem_id: 0, marks: form.questions.at(-1)?.marks || 10 }])
              }
            >
              Add a question
            </Button>
          )
        }
      >
        <p className="m-0 text-lg text-ink-2">
          Up to {MAX_QUESTIONS} questions, like a real practical paper. Each has its own variants: students sitting next to
          each other get different variants of every question. Only variants you approved that pass their own tests are
          handed out.
        </p>
        <ol className="m-0 flex list-none flex-col gap-4 p-0">
          {form.questions.map((question, index) => {
            const chosen = problems.data?.find((problem) => problem.id === question.problem_id)
            const taken = new Set(form.questions.filter((_, i) => i !== index).map((q) => q.problem_id))
            const change = (next: Partial<ExamIn['questions'][number]>) =>
              setQuestions(form.questions.map((q, i) => (i === index ? { ...q, ...next } : q)))
            return (
              <li key={index} className="flex flex-wrap items-start gap-x-4 gap-y-2 border-b border-rule pb-4 last:border-b-0">
                <span aria-hidden="true" className="w-9 pt-9 font-mono text-[17px] font-semibold">
                  {questionLabel(index)}
                </span>
                <SelectField
                  // "Q1" is already beside it; screen readers get it from aria-label
                  label="Problem"
                  aria-label={several ? `${questionLabel(index)} problem` : undefined}
                  value={question.problem_id || ''}
                  disabled={locked}
                  error={chosen && chosen.pool === 0 ? 'No variant of this problem is ready yet: approve some first.' : undefined}
                  wrapperClassName="min-w-0 flex-[1_1_300px]"
                  onChange={(event) => change({ problem_id: Number(event.target.value) })}
                >
                  <option value="" disabled>
                    {problems.isPending ? 'Loading problems…' : 'Pick a problem'}
                  </option>
                  {problems.data?.map((problem) => (
                    <option key={problem.id} value={problem.id} disabled={taken.has(problem.id)}>
                      {problem.title}
                      {problem.language === 'sql' ? ' (SQL)' : ''} · {problem.pool} {problem.pool === 1 ? 'variant' : 'variants'} ready
                    </option>
                  ))}
                </SelectField>
                <TextField
                  label="Marks"
                  type="number"
                  inputMode="numeric"
                  min={1}
                  max={100}
                  value={number(question.marks)}
                  disabled={locked}
                  onChange={(event) => change({ marks: event.target.valueAsNumber })}
                  wrapperClassName="w-[120px]"
                />
                {several && !locked && (
                  <Button
                    variant="text"
                    size="sm"
                    className="mt-8"
                    aria-label={`Remove ${questionLabel(index)}`}
                    onClick={() => setQuestions(form.questions.filter((_, i) => i !== index))}
                  >
                    Remove
                  </Button>
                )}
              </li>
            )
          })}
        </ol>
        {problems.data?.length === 0 && (
          <p className="-mt-2 m-0 text-base text-muted">
            There are no problems yet. <Link to={`${HOME.teacher}/problems/new`}>Write one</Link> first.
          </p>
        )}
        <fieldset className="m-0 flex min-w-0 flex-col gap-2 border-0 p-0">
          <legend className="mb-2 p-0 font-mono text-13 font-semibold tracking-[0.04em]">Languages</legend>
          {sqlOnly ? (
            <p className="m-0 text-lg text-ink-2">SQL only: every question is an SQL problem, answered in SQL.</p>
          ) : (
            <>
              <div className="flex flex-wrap gap-x-6 gap-y-2">
                {LANGUAGES.map((language) => {
                  const on = form.languages.includes(language)
                  return (
                    <Checkbox
                      key={language}
                      label={LANGUAGE_NAMES[language].split(' ')[0]}
                      checked={on}
                      disabled={locked}
                      onChange={() =>
                        set(
                          'languages',
                          on
                            ? form.languages.filter((l) => l !== language)
                            : [
                                ...LANGUAGES.filter((l) => l === language || form.languages.includes(l)),
                                ...(hasSql ? (['sql'] as Language[]) : []),
                              ],
                        )
                      }
                    />
                  )
                })}
              </div>
              {hasSql && (
                <p className="m-0 text-base text-muted">The SQL questions are answered in SQL; these languages are for the others.</p>
              )}
            </>
          )}
        </fieldset>
      </Section>

      <Section number={3} title="Marks and room">
        <div className="flex flex-col gap-3">
          <Checkbox
            label={`Spoken viva after hand-in: 3 questions on the student’s own code${several ? ', spread over their answers' : ''}`}
            checked={viva}
            disabled={locked}
            onChange={() => set('viva_marks', viva ? 0 : 10)}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <span className="font-mono text-13 font-semibold tracking-[0.04em]">Hidden tests marks</span>
              <span className="paper-num flex min-h-11 items-center text-[19px]">
                {tests}
                {several && (
                  <span className="ml-2 text-base text-muted">({form.questions.map((q) => q.marks || 0).join(' + ')})</span>
                )}
              </span>
            </div>
            <TextField
              label="Viva marks"
              type="number"
              inputMode="numeric"
              min={viva ? 1 : 0}
              max={100}
              value={number(form.viva_marks)}
              disabled={locked || !viva}
              onChange={(event) => set('viva_marks', event.target.valueAsNumber)}
            />
          </div>
          <p className="m-0 text-base text-muted">
            Marks come only from the hidden tests and the viva. The copy check and activity hints never change a mark.
          </p>
        </div>
        <div className="flex flex-wrap gap-4">
          <TextField
            wrapperClassName="w-36"
            label="Rows"
            type="number"
            inputMode="numeric"
            min={1}
            max={26}
            value={number(form.rows)}
            disabled={locked}
            onChange={(event) => set('rows', event.target.valueAsNumber)}
          />
          <TextField
            wrapperClassName="w-36"
            label="Seats per row"
            type="number"
            inputMode="numeric"
            min={1}
            max={20}
            value={number(form.cols)}
            disabled={locked}
            onChange={(event) => set('cols', event.target.valueAsNumber)}
          />
        </div>
      </Section>
    </>
  )
}

function SeatPlan({ exam, locked, dirty }: { exam: Exam; locked: boolean; dirty: boolean }) {
  const [selected, setSelected] = useState<number | null>(null)
  const [pasting, setPasting] = useState(false)
  const at = new Map(exam.sessions.map((seat) => [`${seat.row}:${seat.col}`, seat]))
  const chosen = exam.sessions.find((seat) => seat.id === selected) ?? null
  const near = (seat: Seat) =>
    chosen !== null && seat.id !== chosen.id && Math.abs(seat.row - chosen.row) <= 1 && Math.abs(seat.col - chosen.col) <= 1
  // Two seats share a variant when they got the same one for any question
  const shares = (a: Seat, b: Seat) => a.answers.some((answer, i) => answer.variant_id === b.answers[i]?.variant_id)
  const clash = chosen && exam.sessions.some((seat) => near(seat) && shares(seat, chosen))
  // Every seat checked against every neighbour, so the line under the plan is a real check
  const anyClash = exam.sessions.some((a) =>
    exam.sessions.some((b) => a.id !== b.id && Math.abs(a.row - b.row) <= 1 && Math.abs(a.col - b.col) <= 1 && shares(a, b)),
  )
  const several = exam.questions.length > 1
  const aisle = aisleAfter(exam.cols)
  const columns = [`repeat(${aisle}, minmax(78px, 1fr))`, aisle < exam.cols ? `20px repeat(${exam.cols - aisle}, minmax(78px, 1fr))` : ''].join(' ')

  return (
    <Section
      number={4}
      title="Seating plan"
      aside={
        !locked && (
          <Button variant="secondary" size="sm" onClick={() => setPasting(true)}>
            {exam.sessions.length ? 'Change seats' : 'Seat students'}
          </Button>
        )
      }
    >
      <p className="m-0 text-lg text-ink-2">
        {exam.sessions.length} of {exam.rows * exam.cols} seats filled.{' '}
        {several
          ? 'Each seat gets a variant of every question; no two seats side by side, or front and back, share one.'
          : 'Each seat gets a variant; no two seats side by side, or front and back, share one.'}
      </p>
      {dirty && <p className="m-0 font-semibold">Save your changes before changing the seats.</p>}
      <p className="paper-cap m-0 border-b border-rule pb-2.5 text-center">Front · teacher’s desk</p>
      <div className="overflow-x-auto pb-1" tabIndex={0} role="region" aria-label="Seats">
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
                  aria-label={`${label}, ${seat.name}, ${versions(seat)}`}
                  className={cn(
                    'paper-focus flex min-h-12 cursor-pointer flex-col items-center justify-center border-[1.5px] border-ink bg-sheet-input px-2 py-1.5 font-mono leading-tight',
                    near(seat) && 'border-dashed bg-sheet',
                    seat.id === selected && 'bg-ink text-sheet',
                  )}
                >
                  <span className={cn('text-[11px]', seat.id === selected ? 'text-sheet/80' : 'text-muted')}>{label}</span>
                  {several ? (
                    <span className="text-[11px] font-semibold whitespace-nowrap">
                      {seat.answers.map((a) => version(a.variant_number)).join(' ')}
                    </span>
                  ) : (
                    <span className="text-sm font-semibold">{versions(seat)}</span>
                  )}
                </button>
              ) : (
                <span key={label} className="flex min-h-12 items-center justify-center border border-dashed border-rule font-mono text-[11px] text-faint">
                  {label}
                </span>
              )
              return col === aisle && aisle < exam.cols ? [<span key={`${label}-aisle`} aria-hidden="true" />, cell] : cell
            }),
          )}
        </div>
      </div>
      <p className="m-0 flex items-start gap-2.5 text-[17px]">
        {chosen ? (
          clash ? (
            <span className="font-semibold">{chosen.seat} shares a variant with a neighbour. Seat the students again.</span>
          ) : (
            <span>
              {chosen.name} at {chosen.seat} gets{' '}
              {several
                ? chosen.answers.map((a) => `${version(a.variant_number)} of ${questionLabel(a.position)}`).join(', ')
                : versions(chosen)}
              ; the dashed neighbours all get other {several ? 'variants of each question' : 'variants'}.
            </span>
          )
        ) : exam.sessions.length === 0 ? (
          <span className="text-muted">Nobody is seated yet.</span>
        ) : anyClash ? (
          <span className="font-semibold">Two neighbouring seats share a variant. Seat the students again.</span>
        ) : (
          <>
            <Tick label={null} className="mt-1 size-4" />
            <span>
              Checked: no neighbouring seats share a variant{several ? ' of any question' : ''}. Select a seat to see who
              sits there.
            </span>
          </>
        )}
      </p>
      {pasting && <SeatDialog exam={exam} onClose={() => setPasting(false)} />}
    </Section>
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

  return (
    <Dialog
      open
      onOpenChange={(open) => !open && !seat.isPending && onClose()}
      title="Seat the students"
      description="One roll number per line. Add a seat after it, like 2323512 C4, to fix where a student sits; everyone else fills the free seats row by row."
      actions={
        <>
          <DialogClose asChild>
            <Button variant="secondary" disabled={seat.isPending}>
              Cancel
            </Button>
          </DialogClose>
          <Button
            disabled={!lines.length || seat.isPending}
            onClick={() => seat.mutate(lines.map(([roll_no, place]) => ({ roll_no, seat: place ?? null })), { onSuccess: onClose })}
          >
            {seat.isPending ? 'Seating…' : `Seat ${count(lines.length, 'student')}`}
          </Button>
        </>
      }
    >
      <textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        rows={10}
        spellCheck={false}
        aria-label="Roll numbers"
        className="paper-focus box-border min-h-0 w-full resize-none rounded-xs border-[1.5px] border-ink bg-sheet-input px-3.5 py-2.5 font-mono text-sm leading-6"
      />
      <div className="flex flex-wrap items-center gap-3 text-base text-muted">
        {count(lines.length, 'student')}
        {students.data && students.data.length > 0 && (
          <Button variant="text" size="sm" onClick={() => setText(students.data.map((student) => student.roll_no).join('\n'))}>
            Use the whole class ({students.data.length})
          </Button>
        )}
      </div>
      {seat.isError && (
        <p role="alert" className="m-0 text-base text-red-pen">
          {seat.error.message}
        </p>
      )}
    </Dialog>
  )
}
