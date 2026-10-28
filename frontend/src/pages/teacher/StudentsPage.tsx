import { FileText, KeyRound, Loader2, Plus, Printer, Upload } from 'lucide-react'
import { Dialog } from 'radix-ui'
import { type ReactNode, useRef, useState } from 'react'

import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Panel } from '@/components/Surface'
import { PageTitle, SearchBox } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { initials } from '@/lib/format'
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

export function StudentsPage() {
  const students = useStudents()
  const [search, setSearch] = useState('')
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<StudentSummary | null>(null)
  const [resetting, setResetting] = useState<StudentSummary | null>(null)
  const [file, setFile] = useState<{ name: string; text: string } | null>(null)
  const [logins, setLogins] = useState<NewLogin[] | null>(null)
  const picker = useRef<HTMLInputElement>(null)
  // Passwords can't be looked up again, so new ones join those still on screen; a student's newer
  // password replaces their older one
  const addLogins = (fresh: NewLogin[]) =>
    setLogins((shown) => [
      ...(shown ?? []).filter((old) => !fresh.some((login) => login.roll_no === old.roll_no)),
      ...fresh,
    ])
  const actions = useStudentActions()

  const needle = search.trim().toLowerCase()
  const shown = (students.data ?? []).filter(
    (student) =>
      !needle || student.name.toLowerCase().includes(needle) || student.roll_no.toLowerCase().includes(needle),
  )
  const count = students.data?.length ?? 0

  return (
    <TeacherShell>
      <PageTitle
        title="Students"
        sub={`${count} ${count === 1 ? 'student' : 'students'} · they sign in with their roll number`}
        actions={
          <>
            <Button variant="light" onClick={() => setAdding(true)}>
              <Plus />
              Add one student
            </Button>
            <Button onClick={() => picker.current?.click()}>
              <Upload />
              Import CSV
            </Button>
            <input
              ref={picker}
              type="file"
              accept=".csv,text/csv,text/plain"
              className="hidden"
              aria-label="CSV file of students"
              onChange={async (event) => {
                const chosen = event.target.files?.[0]
                event.target.value = ''
                if (chosen) setFile({ name: chosen.name, text: await chosen.text() })
              }}
            />
          </>
        }
      />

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

      <Panel aria-label="All students">
        <div className="flex flex-wrap items-center gap-3 px-[22px] pt-[18px] pb-3.5">
          <h2 className="text-lg font-semibold tracking-tight">All students</h2>
          <SearchBox
            value={search}
            onChange={setSearch}
            placeholder="Search by name or roll number"
            className="ml-auto w-full sm:w-[260px]"
          />
        </div>
        {students.isPending ? (
          <div className="m-[22px] mt-0 h-48 animate-pulse rounded-lg bg-g1" />
        ) : students.isError ? (
          <p className="px-[22px] pb-6 text-sm text-fail">Couldn't load the students: {students.error.message}</p>
        ) : count === 0 ? (
          <div className="flex flex-col items-start gap-2 border-t border-g1 px-[22px] py-6">
            <p className="text-sm font-semibold">No students yet</p>
            <p className="max-w-[560px] text-13 text-tx2">
              Import the class from a CSV file with name, roll number and email columns (a sheet saved as CSV
              works). Each student gets a password you can print on a slip.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-y border-line text-left text-xs text-tx3">
                  <th className="py-2.5 pr-3.5 pl-[22px] font-semibold">Name</th>
                  <th className="px-3.5 font-semibold">Roll number</th>
                  <th className="px-3.5 font-semibold">Email</th>
                  <th className="px-3.5 font-semibold">Exams</th>
                  <th className="pr-[22px]" />
                </tr>
              </thead>
              <tbody>
                {shown.map((student) => (
                  <tr key={student.id} className="border-b border-g1 last:border-0">
                    <td className="py-2.5 pr-3.5 pl-[22px]">
                      <span className="flex items-center gap-3">
                        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-line text-cap font-semibold text-ink">
                          {initials(student.name)}
                        </span>
                        <span className="font-semibold whitespace-nowrap">{student.name}</span>
                      </span>
                    </td>
                    <td className="mono px-3.5 text-13">{student.roll_no}</td>
                    <td className="px-3.5 text-tx2">{student.email}</td>
                    <td className="px-3.5 tabular-nums">{student.exams}</td>
                    <td className="py-2 pr-[22px]">
                      <span className="flex justify-end gap-1.5">
                        <Button variant="light" size="sm" onClick={() => setEditing(student)}>
                          Edit
                        </Button>
                        <Button variant="light" size="sm" onClick={() => setResetting(student)}>
                          Reset password
                        </Button>
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {count > 0 && (
          <p className="border-t border-g1 px-[22px] py-3.5 text-13 text-tx3">
            Showing {shown.length} of {count}. A student who has sat an exam can't be removed, so their marks stay on
            record.
          </p>
        )}
      </Panel>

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
      <ConfirmDialog
        open={resetting !== null}
        onOpenChange={(open) => {
          // Not while the new password is on its way: it is shown only once
          if (!open && !actions.resetPassword.isPending) {
            setResetting(null)
            actions.resetPassword.reset()
          }
        }}
        title={`A new password for ${resetting?.name}?`}
        confirm="Make a new password"
        pending={actions.resetPassword.isPending}
        error={actions.resetPassword.error?.message}
        onConfirm={() =>
          resetting &&
          actions.resetPassword.mutate(resetting.id, {
            onSuccess: (login) => {
              setResetting(null)
              addLogins([login])
            },
          })
        }
      >
        <p>The old password stops working at once. The new one is shown only once, so you can hand it over.</p>
      </ConfirmDialog>
    </TeacherShell>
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
    <section
      aria-label="Check before importing"
      className="flex flex-col gap-4 rounded-xl bg-white p-[22px] shadow-[0_0_0_2px_#1d1d1f,0_20px_40px_-28px_rgb(0_0_0/0.25)]"
    >
      <div className="flex flex-wrap items-center gap-3">
        <span className="grid size-10 place-items-center rounded-md bg-g1">
          <FileText className="size-4" />
        </span>
        <span className="flex min-w-0 flex-col leading-5">
          <span className="text-base font-semibold">Check before importing</span>
          <span className="truncate text-13 text-tx3">{file.name} · columns: name, roll no, email</span>
        </span>
        <span className="ml-auto flex gap-2">
          {/* Once Import is pressed the accounts are being made, and their passwords must not be lost */}
          <Button variant="light" onClick={onCancel} disabled={save.isPending}>
            Cancel
          </Button>
          <Button
            disabled={!ready || save.isPending}
            onClick={() => save.mutate({ csv: file.text, dry_run: false }, { onSuccess: (done) => done.problems.length === 0 && onDone(done.added) })}
          >
            {save.isPending && <Loader2 className="animate-spin" />}
            {result && result.problems.length === 0
              ? result.added.length
                ? `Import ${result.added.length} ${result.added.length === 1 ? 'student' : 'students'}`
                : 'Nothing new to import'
              : 'Import'}
          </Button>
        </span>
      </div>
      {check.isPending && (
        <p className="flex items-center gap-2 text-13 text-tx2">
          <Loader2 className="size-4 animate-spin" />
          Checking the file…
        </p>
      )}
      {check.isError && <p className="text-13 text-fail">{check.error.message}</p>}
      {result && (
        <div className="grid gap-2.5 md:grid-cols-[repeat(3,minmax(0,150px))_minmax(0,1fr)]">
          <Count value={result.problems.length ? '–' : result.added.length} label="new students" tone="text-[#15803d]" />
          <Count value={result.already_there.length} label="already here, skipped" />
          <Count value={result.problems.length} label={result.problems.length === 1 ? 'row to fix' : 'rows to fix'} tone={result.problems.length ? 'text-fail' : undefined} bad={result.problems.length > 0} />
          {result.problems.length > 0 ? (
            <ul className="flex max-h-48 flex-col gap-2 overflow-y-auto rounded-lg p-3.5 shadow-[inset_0_0_0_1px_#fecaca]">
              {result.problems.map((problem, i) => (
                <li key={i} className="flex items-start gap-3 text-13">
                  <span className="shrink-0 rounded-full bg-fail-tint px-2 py-0.5 text-xs font-medium text-fail">
                    Line {problem.line}
                  </span>
                  <span>{problem.message}</span>
                </li>
              ))}
              <li className="text-xs text-tx3">Fix the file and choose it again. Nothing is added until every row is right.</li>
            </ul>
          ) : (
            <p className="self-center text-13 text-tx2">Every row is fine.</p>
          )}
        </div>
      )}
      {save.isError && <p className="text-13 text-fail">{save.error.message}</p>}
      <p className="text-13 text-tx3">
        Nothing is saved until you press Import. Passwords are shown once, right after importing, so you can print slips.
      </p>
    </section>
  )
}

function Count({ value, label, tone, bad = false }: { value: ReactNode; label: string; tone?: string; bad?: boolean }) {
  return (
    <div className={cn('flex flex-col gap-0.5 rounded-lg bg-g1 px-4 py-3', bad && 'bg-[#fef2f2]')}>
      <span className={cn('text-2xl font-semibold tracking-tight', tone)}>{value}</span>
      <span className="text-13 text-tx2">{label}</span>
    </div>
  )
}

/** New passwords, shown this once, with slips to print and cut. */
function Passwords({ logins, onDone }: { logins: NewLogin[]; onDone: () => void }) {
  const [confirming, setConfirming] = useState(false)
  return (
    <Panel aria-label="New passwords" className="flex flex-col gap-4 p-[22px]">
      <div className="flex flex-wrap items-center gap-3">
        <span className="grid size-10 place-items-center rounded-md bg-pass-tint text-[#15803d]">
          <KeyRound className="size-4" />
        </span>
        <span className="flex flex-col leading-5">
          <span className="text-base font-semibold">
            {logins.length === 1 ? 'A new password' : `${logins.length} new passwords`}
          </span>
          <span className="text-13 text-tx3">Shown only now. Print the slips or copy them before you leave this page.</span>
        </span>
        <span className="ml-auto flex gap-2">
          <Button variant="light" onClick={() => printSlips(logins)}>
            <Printer />
            Print slips
          </Button>
          <Button onClick={() => setConfirming(true)}>Done</Button>
        </span>
      </div>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {logins.map((login) => (
          <li key={login.roll_no} className="flex flex-col rounded-lg bg-g1 px-4 py-3">
            <span className="text-13 font-semibold">{login.name}</span>
            <span className="mono text-xs text-tx3">{login.roll_no}</span>
            <span className="mono mt-1 text-base font-semibold tracking-wide">{login.password}</span>
          </li>
        ))}
      </ul>
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title="Hide these passwords?"
        confirm="Hide them"
        cancel="Keep showing"
        onConfirm={() => {
          setConfirming(false)
          onDone()
        }}
      >
        <p>They can't be shown again. A student who loses theirs gets a new one from Reset password.</p>
      </ConfirmDialog>
    </Panel>
  )
}

function printSlips(logins: NewLogin[]) {
  const page = window.open('', '_blank', 'width=800,height=900')
  if (!page) return
  const escape = (text: string) =>
    text.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!)
  const slips = logins
    .map(
      (login) => `<div class="slip"><b>${escape(login.name)}</b><span>Roll number</span><code>${escape(login.roll_no)}</code><span>Password</span><code>${escape(login.password ?? '')}</code></div>`,
    )
    .join('')
  page.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>LabExam AI sign-in slips</title><style>
    body{font:14px system-ui,sans-serif;margin:24px;color:#1d1d1f}
    .grid{display:grid;grid-template-columns:repeat(2,1fr);gap:0}
    .slip{border:1px dashed #86868b;padding:14px 16px;display:flex;flex-direction:column;gap:2px;break-inside:avoid}
    b{font-size:15px;margin-bottom:6px}span{font-size:11px;color:#6e6e73;text-transform:uppercase;letter-spacing:.06em}
    code{font:600 16px ui-monospace,monospace;margin-bottom:4px}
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
  children,
}: {
  initial: StudentIn
  submit: (student: StudentIn) => void
  pending: boolean
  error?: ReactNode
  children?: ReactNode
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
      {(
        [
          ['name', 'Name', 'Simran Kaur', 'text'],
          ['roll_no', 'Roll number', '2323512', 'text'],
          ['email', 'Email', 'simran.k@college.edu', 'email'],
        ] as const
      ).map(([key, label, placeholder, type]) => (
        <label key={key} className="flex flex-col gap-[7px]">
          <span className="text-13 font-semibold">{label}</span>
          <Input
            type={type}
            value={form[key]}
            placeholder={placeholder}
            onChange={(event) => setForm({ ...form, [key]: event.target.value })}
          />
        </label>
      ))}
      {error}
      <div className="flex items-center gap-2.5">
        {children}
        <Dialog.Close asChild>
          <Button variant="light" className="ml-auto" disabled={pending}>
            Cancel
          </Button>
        </Dialog.Close>
        <Button type="submit" disabled={!ready || pending}>
          {pending && <Loader2 className="animate-spin" />}
          Save
        </Button>
      </div>
    </form>
  )
}

function FormDialog({
  title,
  onClose,
  busy = false,
  children,
}: {
  title: string
  onClose: () => void
  /** Saving: the dialog stays open, so the answer (a new password) isn't lost */
  busy?: boolean
  children: ReactNode
}) {
  return (
    <Dialog.Root open onOpenChange={(open) => !open && !busy && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/25 backdrop-blur-[2px]" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed top-1/2 left-1/2 z-50 flex w-[min(440px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-xl bg-white p-6 shadow-hero"
        >
          <Dialog.Title className="text-xl font-semibold tracking-tight">{title}</Dialog.Title>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

function AddStudent({ onClose, onAdded }: { onClose: () => void; onAdded: (added: NewLogin[]) => void }) {
  const add = useImport()
  const problems = add.data?.problems ?? []
  return (
    <FormDialog title="Add one student" onClose={onClose} busy={add.isPending}>
      <StudentForm
        initial={{ name: '', roll_no: '', email: '' }}
        pending={add.isPending}
        submit={(student) =>
          add.mutate(
            { csv: oneStudentCsv(student), dry_run: false },
            {
              onSuccess: (result) => {
                if (result.problems.length === 0 && result.added.length) onAdded(result.added)
              },
            },
          )
        }
        error={
          (add.isError || problems.length > 0 || add.data?.already_there.length) && (
            <p role="alert" className="text-13 text-fail">
              {add.error?.message ??
                problems[0]?.message ??
                'This student is already in the class.'}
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
  return (
    <FormDialog title={`Edit ${student.name}`} onClose={onClose} busy={update.isPending}>
      <StudentForm
        initial={{ name: student.name, roll_no: student.roll_no, email: student.email }}
        pending={update.isPending}
        submit={(changes) => update.mutate({ id: student.id, ...changes }, { onSuccess: onClose })}
        error={update.isError && <p role="alert" className="text-13 text-fail">{update.error.message}</p>}
      >
        <Button type="button" variant="ghost" className="text-fail" onClick={() => setRemoving(true)}>
          Remove
        </Button>
      </StudentForm>
      <ConfirmDialog
        open={removing}
        onOpenChange={setRemoving}
        title={`Remove ${student.name}?`}
        confirm="Remove"
        danger
        pending={remove.isPending}
        error={remove.error?.message}
        onConfirm={() => remove.mutate(student.id, { onSuccess: onClose })}
      >
        <p>Their account goes. A student who has sat an exam can't be removed, so their marks stay on record.</p>
      </ConfirmDialog>
    </FormDialog>
  )
}
