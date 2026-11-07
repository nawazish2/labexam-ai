import { Check, Download } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { Link } from 'react-router'

import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Pill } from '@/components/Pill'
import { Panel } from '@/components/Surface'
import { PageTitle, PhasePill, SearchBox, Tile } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { HOME } from '@/lib/auth'
import { clockTime, dayMonth, marks } from '@/lib/format'
import {
  bySeat,
  type Exam,
  hintChips,
  LOOKS,
  needsWhat,
  type Seat,
  type SeatLook,
  seatLook,
  useSignOffAll,
  version,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'
import { useExamContext } from '@/lib/examContext'
import { ExamTabs } from '@/pages/teacher/ExamRoute'

// Who needs a look first: unscored answers, then marks to sign off, then everyone else
const ORDER: SeatLook[] = ['needs_you', 'ready', 'viva', 'tests', 'coding', 'signed_off', 'not_started']

export function ResultsPage() {
  const { exam, phase } = useExamContext()
  const [search, setSearch] = useState('')
  const [confirming, setConfirming] = useState(false)
  const signOffAll = useSignOffAll(exam.id)

  const seats = exam.sessions
    .map((seat) => ({ seat, look: seatLook(seat) }))
    .sort((a, b) => ORDER.indexOf(a.look) - ORDER.indexOf(b.look) || bySeat(a.seat, b.seat))
  const count = (look: SeatLook) => seats.filter((item) => item.look === look).length
  const ready = seats.filter((item) => item.look === 'ready').map((item) => item.seat.id)
  const needle = search.trim().toLowerCase()
  const shown = seats.filter(
    ({ seat }) =>
      !needle ||
      seat.name.toLowerCase().includes(needle) ||
      (seat.roll_no ?? '').toLowerCase().includes(needle) ||
      seat.seat.toLowerCase() === needle,
  )
  // A student who never sat the exam isn't part of the class average (nor of the Exams list's)
  const sat = seats.filter((item) => item.look !== 'not_started')
  const totals = sat
    .map(({ seat }) => seat.marks.final ?? seat.marks.total)
    .filter((total): total is number => total !== null)
  const average = (values: (number | null)[]) => {
    const known = values.filter((value): value is number => value !== null)
    return known.length ? known.reduce((a, b) => a + b, 0) / known.length : null
  }
  const classAverage = average(totals)
  const outOf = exam.test_marks + exam.viva_marks

  const sub =
    phase === 'live'
      ? `Running now · ${exam.sessions.length} students · ${exam.problem_title}`
      : `${exam.ends_at ? `Ended ${dayMonth(exam.ends_at)} ${clockTime(exam.ends_at)} · ` : ''}${exam.sessions.length} students · ${exam.problem_title}`

  return (
    <TeacherShell>
      <PageTitle
        crumbs={[{ to: `${HOME.teacher}/exams`, label: 'Exams' }, { label: exam.title }]}
        title={exam.title}
        pill={<PhasePill phase={phase} />}
        sub={sub}
        actions={
          <>
            <Button variant="light" onClick={() => downloadCsv(exam)} disabled={!seats.length}>
              <Download />
              Export CSV
            </Button>
            <Button onClick={() => setConfirming(true)} disabled={!ready.length}>
              <Check />
              {ready.length ? `Sign off ${ready.length} ready` : 'Nothing to sign off'}
            </Button>
          </>
        }
      />
      <ExamTabs />

      <section aria-label="Marking" className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
        <Tile label="Need your score" dot="bg-flag" value={count('needs_you')} sub="with answers the model couldn’t score" />
        <Tile label="Ready to sign off" dot="bg-ink" value={count('ready')} sub="tests and viva both marked" />
        <Tile label="Signed off" dot="bg-pass" value={count('signed_off')} sub="students can see these marks" />
        <Tile
          label="Class average"
          value={classAverage !== null ? marks(Math.round(classAverage * 10) / 10) : '–'}
          out={`/ ${outOf}`}
          sub={
            classAverage !== null
              ? `tests ${marks(Math.round((average(sat.map((s) => s.seat.marks.tests)) ?? 0) * 10) / 10)} · viva ${marks(Math.round((average(sat.map((s) => s.seat.marks.viva)) ?? 0) * 10) / 10)}`
              : 'once marks are in'
          }
        >
          <Spread totals={totals} outOf={outOf} />
        </Tile>
      </section>

      <Panel aria-label="Students">
        <div className="flex flex-wrap items-center gap-3 px-[22px] pt-[18px] pb-3.5">
          <h2 className="text-lg font-semibold tracking-tight">Students</h2>
          <span className="text-13 text-tx3">needs a look first</span>
          <SearchBox value={search} onChange={setSearch} placeholder="Find a student" className="ml-auto w-full sm:w-[240px]" />
        </div>
        {seats.length === 0 ? (
          <p className="px-[22px] pb-6 text-sm text-tx3">No students are seated in this exam.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-y border-line text-left text-xs font-semibold whitespace-nowrap text-tx3">
                  <th className="py-2.5 pr-3.5 pl-[22px] font-semibold">Seat</th>
                  <th className="px-3.5 font-semibold">Student</th>
                  <th className="px-3.5 font-semibold">Version</th>
                  <th className="px-3.5 font-semibold">Tests /{exam.test_marks}</th>
                  {exam.viva_marks > 0 && <th className="px-3.5 font-semibold">Viva /{exam.viva_marks}</th>}
                  <th className="px-3.5 font-semibold">Total /{outOf}</th>
                  <th className="px-3.5 font-semibold">Status</th>
                  <th className="px-3.5 font-semibold">Hints · never change marks</th>
                  <th className="pr-[22px]" />
                </tr>
              </thead>
              <tbody>
                {shown.map(({ seat, look }) => (
                  <Row key={seat.id} seat={seat} look={look} exam={exam} />
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="border-t border-g1 px-[22px] py-3.5 text-13 text-tx3">
          Showing {shown.length} of {seats.length}
        </p>
      </Panel>

      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={`Sign off ${ready.length} ${ready.length === 1 ? 'student' : 'students'}?`}
        confirm="Sign off"
        pending={signOffAll.isPending}
        error={signOffAll.error?.message}
        onConfirm={() => signOffAll.mutate(ready, { onSuccess: () => setConfirming(false) })}
      >
        <p>
          Their marks become final and they can see them, with the viva feedback. You can reopen a
          student later; that is logged with a reason.
        </p>
      </ConfirmDialog>
    </TeacherShell>
  )
}

function Row({ seat, look, exam }: { seat: Seat; look: SeatLook; exam: Exam }) {
  const total = seat.marks.final ?? seat.marks.total
  const to = `${HOME.teacher}/exams/${exam.id}/results/${seat.id}`
  const status =
    look === 'needs_you'
      ? needsWhat(seat)
      : look === 'not_started' && exam.status === 'ended'
        ? "Didn't sit"
        : LOOKS[look].name
  const action =
    look === 'needs_you' ? 'Score' : look === 'ready' ? 'Review' : look === 'signed_off' ? 'View' : 'Open'
  const num = (value: number | null) => (value === null ? '–' : marks(value))
  return (
    <tr className="border-b border-g1 last:border-0">
      <td className="mono py-3 pr-3.5 pl-[22px] text-13 text-tx2">{seat.seat}</td>
      <td className="px-3.5">
        <Link to={to} className="font-semibold whitespace-nowrap hover:underline">
          {seat.name}
        </Link>
        <span className="mono block text-xs text-tx3">{seat.roll_no}</span>
      </td>
      <td className="mono px-3.5 text-13">{version(seat.variant_number)}</td>
      <td className="px-3.5 font-semibold tabular-nums">{num(seat.marks.tests)}</td>
      {exam.viva_marks > 0 && <td className="px-3.5 font-semibold tabular-nums">{num(seat.marks.viva)}</td>}
      <td className="px-3.5 font-semibold tabular-nums">{num(total)}</td>
      <td className="px-3.5">
        <Pill tone={LOOKS[look].tone}>{status}</Pill>
      </td>
      <td className="px-3.5">
        <span className="flex flex-wrap gap-1.5">
          {hintChips(seat).map((chip) => (
            <HintChip key={chip}>{chip}</HintChip>
          ))}
          {!hintChips(seat).length && <span className="text-tx3">–</span>}
        </span>
      </td>
      <td className="py-2.5 pr-[22px] text-right">
        <Button variant={action === 'Score' ? 'default' : 'light'} size="sm" asChild>
          <Link to={to}>{action}</Link>
        </Button>
      </td>
    </tr>
  )
}

function HintChip({ children }: { children: ReactNode }) {
  return <span className="inline-flex h-[22px] items-center rounded-full bg-g1 px-2 text-xs text-tx2">{children}</span>
}

/** How the totals spread, as ten little bars from 0 to full marks. */
function Spread({ totals, outOf }: { totals: number[]; outOf: number }) {
  if (totals.length < 2) return null
  const bins = Array.from({ length: 10 }, () => 0)
  for (const total of totals) bins[Math.min(9, Math.floor((total / outOf) * 10))] += 1
  const top = Math.max(...bins)
  return (
    <span aria-hidden="true" className="flex h-10 items-end gap-[3px]">
      {bins.map((n, i) => (
        <span
          key={i}
          className={cn('w-1.5 rounded-[2px]', n === top ? 'bg-ink' : 'bg-line2')}
          style={{ height: `${Math.max(8, (n / top) * 100)}%` }}
        />
      ))}
    </span>
  )
}

function downloadCsv(exam: Exam) {
  const header = ['Seat', 'Roll no', 'Name', 'Version', 'Tests', 'Viva', 'Total', 'Out of', 'Status', 'Pastes', 'Left window', 'AI score', 'Copy match']
  const rows = [...exam.sessions].sort(bySeat).map((seat) => {
    const look = seatLook(seat)
    return [
      seat.seat,
      seat.roll_no ?? '',
      seat.name,
      version(seat.variant_number),
      seat.marks.tests ?? '',
      seat.marks.viva ?? '',
      seat.marks.final ?? seat.marks.total ?? '',
      seat.marks.out_of,
      look === 'needs_you' ? needsWhat(seat) : LOOKS[look].name,
      seat.pastes,
      seat.focus_lost,
      seat.ai_score ?? '',
      seat.copy_match ?? '',
    ]
  })
  const cell = (value: string | number) => {
    const text = String(value)
    // Quote anything with a comma or quote, and stop a spreadsheet reading a cell as a formula
    const safe = /^[=+\-@]/.test(text) ? `'${text}` : text
    return /[",\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe
  }
  const csv = [header, ...rows].map((row) => row.map(cell).join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${exam.title.replace(/[^\w ·-]+/g, '').trim() || 'exam'} marks.csv`
  link.click()
  URL.revokeObjectURL(url)
}
