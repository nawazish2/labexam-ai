// The class list (docs/design/screens/Students.dc.html): import students from a CSV file, fix a
// typo, give someone a new password, and print the sign-in slips. Passwords are shown once,
// straight after they are made, because nobody can look them up again.

import { type ReactNode, useRef, useState } from 'react'

import { Button, Card, CardHeader, Dialog, DialogClose, Pager, StatePanel, Table, Td, TextField, Th } from '@/components/paper'
import { TeacherPage } from '@/components/teacher/Paper'
import {
  type ImportResult,
  type NewLogin,
  oneStudentCsv,
  type StudentIn,
  useImport,
  useImportCheck,
  useStudentActions,
} from '@/lib/students'
import { type StudentSummary, useStudents } from '@/lib/teacher'
import { cn } from '@/lib/utils'

const PAGE = 12

export function StudentsPage() {
  const students = useStudents()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<StudentSummary | null>(null)
  const [resetting, setResetting] = useState<StudentSummary | null>(null)
  const [file, setFile] = useState<{ name: string; text: string } | null>(null)
  const [logins, setLogins] = useState<NewLogin[] | null>(null)
  // Passwords can't be looked up again, so new ones join those still on screen; a student's newer
  // password replaces their older one
  const addLogins = (fresh: NewLogin[]) =>
    setLogins((shown) => [...(shown ?? []).filter((old) => !fresh.some((login) => login.roll_no === old.roll_no)), ...fresh])
  const actions = useStudentActions()

  const all = students.data ?? []
  const needle = search.trim().toLowerCase()
  const shown = all.filter(
    (student) => !needle || student.name.toLowerCase().includes(needle) || student.roll_no.toLowerCase().includes(needle),
  )
  const pages = Math.max(1, Math.ceil(shown.length / PAGE))
  const current = Math.min(page, pages - 1)

  const importCard = <ImportCard onFile={setFile} busy={file !== null} />

  return (
    <TeacherPage>
      <div className="flex flex-wrap items-end gap-x-7 gap-y-4 pt-7 pb-6">
        <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-2">
          <span className="paper-cap">Class list</span>
          <h1 className="m-0 text-[46px] leading-[1.08] font-medium tracking-[-0.025em]">Students</h1>
          <p className="m-0 text-[19px] text-muted">
            {students.isSuccess &&
              `${all.length} ${all.length === 1 ? 'student' : 'students'} · they sign in with their roll number`}
          </p>
        </div>
        <Button variant="secondary" onClick={() => setAdding(true)}>
          Add one student
        </Button>
      </div>

      {file && (
        <ImportCheck
          key={file.name + file.text.length}
          file={file}
          onCancel={() => setFile(null)}
          onDone={(added) => {
            setFile(null)
            if (added.length) addLogins(added)
          }}
        />
      )}
      {logins && <Passwords logins={logins} onDone={() => setLogins(null)} />}

      {students.isPending ? (
        <StatePanel kind="loading" title="Loading the class…" />
      ) : students.isError ? (
        <StatePanel kind="error" title="Couldn’t load the class." action={<Button onClick={() => students.refetch()}>Try again</Button>}>
          {students.error.message}
        </StatePanel>
      ) : all.length === 0 ? (
        <div className="flex flex-wrap items-start gap-10 pb-14">
          <StatePanel kind="empty" title="No students yet." className="flex-[1_1_480px] py-16">
            Import the class from a CSV file with name, roll number and email columns. A sheet saved as CSV works. Each
            student gets a password you can print on a slip.
          </StatePanel>
          <div className="w-full max-w-[360px] flex-[1_1_300px]">{importCard}</div>
        </div>
      ) : (
        <div className="flex flex-wrap items-start gap-10 pb-14">
          <section aria-label="All students" className="flex min-w-0 flex-[1_1_640px] flex-col gap-3">
            <div className="flex flex-wrap items-end gap-x-5 gap-y-3">
              <h2 className="m-0 text-[26px] font-semibold">
                All students{' '}
                <span className="paper-cap align-middle">
                  {all.length} {all.length === 1 ? 'student' : 'students'}
                </span>
              </h2>
              <div className="flex-1" />
              <TextField
                label="Find"
                type="search"
                value={search}
                placeholder="Name or roll number"
                onChange={(event) => {
                  setSearch(event.target.value)
                  setPage(0)
                }}
                wrapperClassName="w-full sm:w-[280px]"
              />
            </div>
            <Table label="Students">
              <thead>
                <tr>
                  <Th>Roll no.</Th>
                  <Th>Name</Th>
                  <Th>Email</Th>
                  <Th className="text-right">Exams</Th>
                  <Th>
                    <span className="sr-only">Actions</span>
                  </Th>
                </tr>
              </thead>
              <tbody>
                {shown.length === 0 ? (
                  <tr>
                    <Td colSpan={5} className="text-muted italic">
                      No student matches “{search.trim()}”.
                    </Td>
                  </tr>
                ) : (
                  shown.slice(current * PAGE, (current + 1) * PAGE).map((student) => (
                    <tr key={student.id}>
                      <Td mono>{student.roll_no}</Td>
                      <Td className="font-medium">
                        <span className="block max-w-[260px] truncate" title={student.name}>
                          {student.name}
                        </span>
                      </Td>
                      <Td className="text-ink-2">
                        <span className="block max-w-[260px] truncate" title={student.email}>
                          {student.email}
                        </span>
                      </Td>
                      <Td mono className="text-right">
                        {student.exams}
                      </Td>
                      <Td className="text-right">
                        <span className="inline-flex gap-1">
                          <Button variant="text" size="sm" onClick={() => setEditing(student)}>
                            Edit
                          </Button>
                          <Button variant="text" size="sm" onClick={() => setResetting(student)}>
                            New password
                          </Button>
                        </span>
                      </Td>
                    </tr>
                  ))
                )}
              </tbody>
            </Table>
            <Pager page={current} pageSize={PAGE} total={shown.length} onPage={setPage} />
            <p className="m-0 text-base text-muted">
              A student who has sat an exam can’t be removed, so their marks stay on record.
            </p>
          </section>
          <aside aria-label="Import and passwords" className="flex w-full max-w-[360px] min-w-0 flex-[1_1_300px] flex-col gap-6">
            {importCard}
            <Card>
              <CardHeader title="Passwords" />
              <div className="flex flex-col gap-3 px-5 py-4 text-[17px] leading-normal">
                <p className="m-0">
                  A new password is shown once, right after it is made, with slips to print, cut and hand out before
                  the exam.
                </p>
                <p className="m-0 text-base text-muted">
                  A student who forgets theirs gets a new one from New password. The old one stops working at once.
                </p>
              </div>
            </Card>
          </aside>
        </div>
      )}

      {adding && (
        <AddStudent
          onClose={() => setAdding(false)}
          onAdded={(added) => {
            setAdding(false)
            addLogins(added)
          }}
        />
      )}
      {editing && <EditStudent student={editing} onClose={() => setEditing(null)} />}
      <Dialog
        open={resetting !== null}
        onOpenChange={(open) => {
          // Not while the new password is on its way: it is shown only once
          if (!open && !actions.resetPassword.isPending) {
            setResetting(null)
            actions.resetPassword.reset()
          }
        }}
        title={`A new password for ${resetting?.name}?`}
        description="The old password stops working at once. The new one is shown only once, so you can hand it over."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary" disabled={actions.resetPassword.isPending}>
                Cancel
              </Button>
            </DialogClose>
            <Button
              disabled={actions.resetPassword.isPending}
              onClick={() =>
                resetting &&
                actions.resetPassword.mutate(resetting.id, {
                  onSuccess: (login) => {
                    setResetting(null)
                    addLogins([login])
                  },
                })
              }
            >
              {actions.resetPassword.isPending ? 'Making it…' : 'Make a new password'}
            </Button>
          </>
        }
      >
        {actions.resetPassword.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {actions.resetPassword.error.message}
          </p>
        )}
      </Dialog>
    </TeacherPage>
  )
}

/** Drop a CSV file here or choose one; the rows are checked on the server before anything is saved. */
function ImportCard({ onFile, busy }: { onFile: (file: { name: string; text: string }) => void; busy: boolean }) {
  const picker = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const read = async (chosen: File | undefined) => {
    if (chosen) onFile({ name: chosen.name, text: await chosen.text() })
  }
  return (
    <Card>
      <CardHeader title="Import a class list" />
      <div className="flex flex-col gap-3 px-5 py-4">
        <button
          type="button"
          disabled={busy}
          onClick={() => picker.current?.click()}
          onDragOver={(event) => {
            event.preventDefault()
            setOver(true)
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(event) => {
            event.preventDefault()
            setOver(false)
            void read(event.dataTransfer.files[0])
          }}
          className={cn(
            'paper-focus flex min-h-[140px] cursor-pointer flex-col items-center justify-center gap-1 border-[1.5px] border-dashed border-ink bg-transparent px-4 text-center disabled:cursor-not-allowed disabled:border-faint disabled:text-faint',
            over && 'bg-sheet-input',
          )}
        >
          <span className="text-lg font-semibold">Drop a CSV, or choose a file</span>
          <span className="text-base text-muted">Columns: name, roll number, email</span>
        </button>
        <input
          ref={picker}
          type="file"
          accept=".csv,text/csv,text/plain"
          className="hidden"
          aria-label="CSV file of students"
          onChange={(event) => {
            const chosen = event.target.files?.[0]
            event.target.value = ''
            void read(chosen)
          }}
        />
        <p className="m-0 text-base text-muted">
          Students already in the class are skipped, not added twice. Nothing is saved until you press Import.
        </p>
      </div>
    </Card>
  )
}

/** What the file would add, checked on the server first; nothing is saved until Import. */
function ImportCheck({
  file,
  onCancel,
  onDone,
}: {
  file: { name: string; text: string }
  onCancel: () => void
  onDone: (added: NewLogin[]) => void
}) {
  const check = useImportCheck(file.text)
  const save = useImport()
  // The final import checks the file again: a row can clash with a student added since the dry run
  const result: ImportResult | undefined = save.data?.problems.length ? save.data : check.data
  const ready = result && result.problems.length === 0 && result.added.length > 0

  return (
    <Card lift="hero" aria-label="Check before importing" className="mb-8">
      <CardHeader
        title="Check before importing"
        aside={<span className="max-w-full truncate font-mono text-13 text-muted">{file.name}</span>}
      />
      <div className="flex flex-col gap-4 px-5 py-4">
        {check.isPending && <p className="m-0 text-lg text-muted">Checking the file…</p>}
        {check.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {check.error.message}
          </p>
        )}
        {result && (
          <div className="flex flex-wrap gap-x-10 gap-y-3">
            <Count value={result.problems.length ? '–' : result.added.length} label="new students" />
            <Count value={result.already_there.length} label="already here, skipped" />
            <Count value={result.problems.length} label={result.problems.length === 1 ? 'row to fix' : 'rows to fix'} />
          </div>
        )}
        {result && result.problems.length > 0 && (
          <ul className="m-0 flex max-h-56 list-none flex-col gap-2 overflow-y-auto border-t border-rule p-0 pt-3">
            {result.problems.map((problem, i) => (
              <li key={i} className="flex items-baseline gap-3 text-[17px]">
                <span className="paper-num w-16 flex-none text-sm">Line {problem.line}</span>
                <span>{problem.message}</span>
              </li>
            ))}
            <li className="text-base text-muted">Fix the file and choose it again. Nothing is added until every row is right.</li>
          </ul>
        )}
        {save.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {save.error.message}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3 border-t border-rule pt-4">
          <span className="flex-[1_1_240px] text-base text-muted">Passwords are shown once, right after importing.</span>
          {/* Once Import is pressed the accounts are being made, and their passwords must not be lost */}
          <Button variant="secondary" onClick={onCancel} disabled={save.isPending}>
            Cancel
          </Button>
          <Button
            disabled={!ready || save.isPending}
            onClick={() =>
              save.mutate(
                { csv: file.text, dry_run: false },
                { onSuccess: (done) => done.problems.length === 0 && onDone(done.added) },
              )
            }
          >
            {save.isPending
              ? 'Importing…'
              : result && result.problems.length === 0
                ? result.added.length
                  ? `Import ${result.added.length} ${result.added.length === 1 ? 'student' : 'students'}`
                  : 'Nothing new to import'
                : 'Import'}
          </Button>
        </div>
      </div>
    </Card>
  )
}

function Count({ value, label }: { value: ReactNode; label: string }) {
  return (
    <div className="flex items-baseline gap-2">
      <span className="paper-num text-[32px] leading-none">{value}</span>
      <span className="text-lg text-ink-2">{label}</span>
    </div>
  )
}

/** New passwords, shown this once, with slips to print and cut. */
function Passwords({ logins, onDone }: { logins: NewLogin[]; onDone: () => void }) {
  const [confirming, setConfirming] = useState(false)
  return (
    <Card lift="hero" aria-label="New passwords" className="mb-8">
      <CardHeader
        title={logins.length === 1 ? 'A new password' : `${logins.length} new passwords`}
        aside={
          <span className="flex gap-2">
            <Button variant="secondary" size="sm" onClick={() => printSlips(logins)}>
              Print slips
            </Button>
            <Button size="sm" onClick={() => setConfirming(true)}>
              Done
            </Button>
          </span>
        }
      />
      <p className="m-0 px-5 pt-4 text-base text-muted">Shown only now. Print the slips or copy them before you leave this page.</p>
      <ul className="m-0 grid list-none gap-0 p-5 sm:grid-cols-2 lg:grid-cols-3">
        {logins.map((login) => (
          <li key={login.roll_no} className="-mt-px -ml-px flex flex-col gap-0.5 border border-dashed border-rule px-4 py-3">
            <span className="truncate text-[17px] font-semibold" title={login.name}>
              {login.name}
            </span>
            <span className="paper-num text-13 text-muted">{login.roll_no}</span>
            <span className="paper-num mt-1 text-lg font-semibold tracking-wide">{login.password}</span>
          </li>
        ))}
      </ul>
      <Dialog
        open={confirming}
        onOpenChange={setConfirming}
        title="Hide these passwords?"
        description="They can’t be shown again. A student who loses theirs gets a new one from New password."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary">Keep showing</Button>
            </DialogClose>
            <Button
              onClick={() => {
                setConfirming(false)
                onDone()
              }}
            >
              Hide them
            </Button>
          </>
        }
      />
    </Card>
  )
}

function printSlips(logins: NewLogin[]) {
  const page = window.open('', '_blank', 'width=800,height=900')
  if (!page) return
  const escape = (text: string) => text.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!)
  const slips = logins
    .map(
      (login) =>
        `<div class="slip"><b>${escape(login.name)}</b><span>Roll number</span><code>${escape(login.roll_no)}</code><span>Password</span><code>${escape(login.password ?? '')}</code></div>`,
    )
    .join('')
  page.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>LabExam AI sign-in slips</title><style>
    body{font:15px Georgia,serif;margin:24px;color:#1D1B16}
    .grid{display:grid;grid-template-columns:repeat(2,1fr)}
    .slip{border:1px dashed #5E584C;padding:14px 16px;display:flex;flex-direction:column;gap:2px;break-inside:avoid}
    b{font-size:16px;margin-bottom:6px}span{font:11px ui-monospace,monospace;color:#5E584C;text-transform:uppercase;letter-spacing:.1em}
    code{font:600 17px ui-monospace,monospace;margin-bottom:4px}
  </style></head><body><div class="grid">${slips}</div></body></html>`)
  page.document.close()
  page.focus()
  page.print()
}

function StudentForm({
  initial,
  submit,
  pending,
  error,
  extra,
}: {
  initial: StudentIn
  submit: (student: StudentIn) => void
  pending: boolean
  error?: ReactNode
  /** A button on the left of the row, such as Remove */
  extra?: ReactNode
}) {
  const [form, setForm] = useState(initial)
  const ready = form.name.trim() && form.roll_no.trim() && form.email.trim()
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (ready) submit({ name: form.name.trim(), roll_no: form.roll_no.trim(), email: form.email.trim() })
      }}
    >
      <TextField label="Name" value={form.name} placeholder="Simran Kaur" onChange={(e) => setForm({ ...form, name: e.target.value })} />
      <TextField
        label="Roll number"
        value={form.roll_no}
        placeholder="2323512"
        className="font-mono tracking-[0.06em]"
        onChange={(e) => setForm({ ...form, roll_no: e.target.value })}
      />
      <TextField
        label="Email"
        type="email"
        value={form.email}
        placeholder="simran.k@college.edu"
        onChange={(e) => setForm({ ...form, email: e.target.value })}
      />
      {error}
      <div className="flex flex-wrap items-center gap-3 border-t border-rule pt-4">
        {extra}
        <div className="flex-1" />
        <DialogClose asChild>
          <Button variant="secondary" disabled={pending}>
            Cancel
          </Button>
        </DialogClose>
        <Button type="submit" disabled={!ready || pending}>
          {pending ? 'Saving…' : 'Save'}
        </Button>
      </div>
    </form>
  )
}

/** A dialog that holds a form; it stays open while saving, so a new password isn't lost. */
function FormDialog({ title, onClose, busy, children }: { title: string; onClose: () => void; busy: boolean; children: ReactNode }) {
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()} title={title}>
      {children}
    </Dialog>
  )
}

function AddStudent({ onClose, onAdded }: { onClose: () => void; onAdded: (added: NewLogin[]) => void }) {
  const add = useImport()
  const problems = add.data?.problems ?? []
  const message = add.error?.message ?? problems[0]?.message ?? (add.data?.already_there.length ? 'This student is already in the class.' : null)
  return (
    <FormDialog title="Add one student" onClose={onClose} busy={add.isPending}>
      <StudentForm
        initial={{ name: '', roll_no: '', email: '' }}
        pending={add.isPending}
        submit={(student) =>
          add.mutate(
            { csv: oneStudentCsv(student), dry_run: false },
            { onSuccess: (result) => result.problems.length === 0 && result.added.length && onAdded(result.added) },
          )
        }
        error={
          message && (
            <p role="alert" className="m-0 text-base text-red-pen">
              {message}
            </p>
          )
        }
      />
    </FormDialog>
  )
}

function EditStudent({ student, onClose }: { student: StudentSummary; onClose: () => void }) {
  const { update, remove } = useStudentActions()
  const [removing, setRemoving] = useState(false)
  if (removing) {
    return (
      <Dialog
        open
        onOpenChange={(open) => !open && !remove.isPending && setRemoving(false)}
        title={`Remove ${student.name}?`}
        description="Their account goes. A student who has sat an exam can’t be removed, so their marks stay on record."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary" disabled={remove.isPending}>
                Keep them
              </Button>
            </DialogClose>
            <Button disabled={remove.isPending} onClick={() => remove.mutate(student.id, { onSuccess: onClose })}>
              {remove.isPending ? 'Removing…' : 'Remove'}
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
    )
  }
  return (
    <FormDialog title={`Edit ${student.name}`} onClose={onClose} busy={update.isPending}>
      <StudentForm
        initial={{ name: student.name, roll_no: student.roll_no, email: student.email }}
        pending={update.isPending}
        submit={(changes) => update.mutate({ id: student.id, ...changes }, { onSuccess: onClose })}
        error={
          update.isError && (
            <p role="alert" className="m-0 text-base text-red-pen">
              {update.error.message}
            </p>
          )
        }
        extra={
          <Button type="button" variant="text" onClick={() => setRemoving(true)}>
            Remove student
          </Button>
        }
      />
    </FormDialog>
  )
}
