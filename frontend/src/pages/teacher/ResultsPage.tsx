// Results (docs/design/screens/Results.dc.html): every student's suggested and final mark, the
// ones that need the teacher first. A mark reaches the student only once the teacher confirms it;
// "Confirm all ready" confirms every student whose tests and viva are both marked.

import { useState } from 'react'
import { Link } from 'react-router'

import {
  Button,
  Chip,
  ChipGroup,
  Dialog,
  DialogClose,
  Pager,
  StatePanel,
  StatRow,
  Table,
  Td,
  TextField,
  Th,
} from '@/components/paper'
import { RedPen } from '@/components/paper/Marks'
import { ExamHeading, TeacherPage } from '@/components/teacher/Paper'
import { HOME } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { clockTime, dayMonth, marks } from '@/lib/format'
import { bySeat, type Exam, LOOKS, paperText, needsWhat, type Seat, seatLook, useSignOffAll, versions } from '@/lib/teacher'

const PAGE_SIZE = 12

type Filter = 'all' | 'needs_you' | 'ready' | 'confirmed' | 'absent'

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'needs_you', label: 'Needs you' },
  { key: 'ready', label: 'Ready' },
  { key: 'confirmed', label: 'Confirmed' },
  { key: 'absent', label: 'Absent' },
]

function inFilter(seat: Seat, filter: Filter): boolean {
  const look = seatLook(seat)
  switch (filter) {
    case 'all':
      return true
    case 'needs_you':
      return look === 'needs_you'
    case 'ready':
      return look === 'ready'
    case 'confirmed':
      return look === 'signed_off'
    case 'absent':
      return look === 'not_started'
  }
}

// Who needs a look first: unscored answers, then marks to confirm, then everyone else
const ORDER = ['needs_you', 'ready', 'viva', 'tests', 'coding', 'signed_off', 'not_started']

export function ResultsPage() {
  const { exam, phase } = useExamContext()
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [confirming, setConfirming] = useState(false)
  const signOffAll = useSignOffAll(exam.id)

  const seats = [...exam.sessions].sort(
    (a, b) => ORDER.indexOf(seatLook(a)) - ORDER.indexOf(seatLook(b)) || bySeat(a, b),
  )
  const count = (key: Filter) => seats.filter((seat) => inFilter(seat, key)).length
  const ready = seats.filter((seat) => seatLook(seat) === 'ready').map((seat) => seat.id)
  const needle = search.trim().toLowerCase()
  const shown = seats.filter(
    (seat) =>
      inFilter(seat, filter) &&
      (!needle ||
        seat.name.toLowerCase().includes(needle) ||
        (seat.roll_no ?? '').toLowerCase().includes(needle) ||
        seat.seat.toLowerCase() === needle),
  )
  const pages = Math.max(1, Math.ceil(shown.length / PAGE_SIZE))
  const current = Math.min(page, pages - 1)

  // The class average counts only students whose tests and viva are both marked
  const totals = seats
    .filter((seat) => seat.state === 'scored' || seat.state === 'finalised')
    .map((seat) => seat.marks.final ?? seat.marks.total)
    .filter((total): total is number => total !== null)
  const average = totals.length ? totals.reduce((a, b) => a + b, 0) / totals.length : null
  const present = seats.length - count('absent')
  const outOf = exam.test_marks + exam.viva_marks

  function pick(next: Filter) {
    setFilter(next)
    setPage(0)
  }

  return (
    <TeacherPage>
      <ExamHeading
        label="Results"
        facts={[
          phase === 'live' ? 'Running now' : exam.ends_at && `Ended ${dayMonth(exam.ends_at)} ${clockTime(exam.ends_at)}`,
          `${seats.length} students`,
          paperText(exam.questions.map((q) => q.problem_title)),
        ]
          .filter(Boolean)
          .join(' · ')}
        actions={
          <>
            <Button variant="secondary" onClick={() => downloadCsv(exam)} disabled={!seats.length}>
              Export CSV
            </Button>
            <Button onClick={() => setConfirming(true)} disabled={!ready.length}>
              {ready.length ? `Confirm ${ready.length} ready` : 'Nothing ready to confirm'}
            </Button>
          </>
        }
      />

      {seats.length === 0 ? (
        <StatePanel kind="empty" title="No students on this exam." />
      ) : (
        <div className="flex flex-col gap-8 pb-14">
          <StatRow
            stats={[
              { label: 'Confirmed', value: count('confirmed'), suffix: `/ ${present}` },
              { label: 'Waiting for you', value: count('needs_you') + count('ready'), flag: count('needs_you') > 0 },
              { label: 'Absent', value: count('absent') },
              {
                // Until every present student is confirmed, the average is of suggested marks
                label: count('confirmed') === present && present > 0 ? 'Class average' : 'Suggested average',
                value: average === null ? '–' : marks(Math.round(average * 10) / 10),
                suffix: `/ ${outOf}`,
              },
            ]}
          />

          <section aria-label="Students" className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
              <ChipGroup label="Show students">
                {FILTERS.map((f) => (
                  <Chip key={f.key} label={f.label} count={count(f.key)} selected={filter === f.key} onClick={() => pick(f.key)} />
                ))}
              </ChipGroup>
              <div className="flex-1" />
              <TextField
                label="Find"
                type="search"
                placeholder="Name, roll no. or seat"
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value)
                  setPage(0)
                }}
                wrapperClassName="w-full sm:w-[260px]"
                className="min-h-11 text-base"
              />
            </div>
            {shown.length === 0 ? (
              <StatePanel
                kind="empty"
                title="No students match."
                className="py-16"
                action={
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setSearch('')
                      pick('all')
                    }}
                  >
                    Clear search and filter
                  </Button>
                }
              />
            ) : (
              <>
                <Table label="Marks">
                  <thead>
                    <tr>
                      <Th>Roll no.</Th>
                      <Th>Student</Th>
                      <Th>Seat</Th>
                      <Th>Variants</Th>
                      <Th className="text-right">Tests / {exam.test_marks}</Th>
                      {exam.viva_marks > 0 && <Th className="text-right">Viva / {exam.viva_marks}</Th>}
                      <Th className="text-right">Suggested / {outOf}</Th>
                      <Th className="text-right">Final / {outOf}</Th>
                      <Th>Status</Th>
                      <Th>
                        <span className="sr-only">Action</span>
                      </Th>
                    </tr>
                  </thead>
                  <tbody>
                    {shown.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE).map((seat) => (
                      <Row key={seat.id} seat={seat} exam={exam} />
                    ))}
                  </tbody>
                </Table>
                <Pager page={current} pageSize={PAGE_SIZE} total={shown.length} onPage={setPage} />
              </>
            )}
            <p className="m-0 text-base text-muted">
              Suggested marks come from the hidden tests and the viva. A student sees their mark only after you confirm it.
            </p>
          </section>
        </div>
      )}

      <Dialog
        open={confirming}
        onOpenChange={setConfirming}
        title={`Confirm ${ready.length} ${ready.length === 1 ? 'mark' : 'marks'}?`}
        description="Each suggested mark becomes final, and those students can see it with their viva feedback. You can reopen a student later; that is logged with a reason."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary">Cancel</Button>
            </DialogClose>
            <Button
              disabled={signOffAll.isPending}
              onClick={() => signOffAll.mutate(ready, { onSuccess: () => setConfirming(false) })}
            >
              {signOffAll.isPending ? 'Confirming…' : 'Confirm'}
            </Button>
          </>
        }
      >
        {signOffAll.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {signOffAll.error.message}
          </p>
        )}
      </Dialog>
    </TeacherPage>
  )
}

function Row({ seat, exam }: { seat: Seat; exam: Exam }) {
  const look = seatLook(seat)
  const to = `${HOME.teacher}/exams/${exam.id}/results/${seat.id}`
  const num = (value: number | null) => (value === null ? '–' : marks(value))
  // Marks mean something once there is an answer (tests) or a finished viva (viva and total)
  const scored = seat.state === 'scored' || seat.state === 'finalised'
  const status =
    look === 'needs_you'
      ? needsWhat(seat)
      : look === 'not_started'
        ? exam.status === 'ended'
          ? 'Absent'
          : 'Not started'
        : look === 'signed_off'
          ? 'Confirmed'
          : look === 'ready'
            ? 'Ready to confirm'
            : look === 'coding'
              ? 'Writing'
              : LOOKS[look].name
  const action = look === 'needs_you' ? 'Score' : look === 'ready' ? 'Review' : 'Open'
  return (
    <tr>
      <Td mono>{seat.roll_no ?? '—'}</Td>
      <Td>
        <Link to={to} className="block max-w-[240px] truncate font-medium" title={seat.name}>
          {seat.name}
        </Link>
      </Td>
      <Td mono>{seat.seat}</Td>
      <Td mono>{versions(seat)}</Td>
      <Td mono className="text-right">
        {seat.answers.some((a) => a.status !== null) ? num(seat.marks.tests) : '–'}
      </Td>
      {exam.viva_marks > 0 && (
        <Td mono className="text-right">
          {scored ? num(seat.marks.viva) : '–'}
        </Td>
      )}
      <Td mono className="text-right">
        {scored ? num(seat.marks.total) : '–'}
      </Td>
      <Td className="text-right">
        {seat.marks.final !== null ? <RedPen size={24}>{marks(seat.marks.final)}</RedPen> : <span className="text-faint">–</span>}
      </Td>
      <Td className={look === 'needs_you' ? 'font-semibold' : undefined}>{status}</Td>
      <Td className="text-right">
        <Button asChild variant={action === 'Score' ? 'primary' : 'text'} size="sm">
          <Link to={to}>{action}</Link>
        </Button>
      </Td>
    </tr>
  )
}

function downloadCsv(exam: Exam) {
  const header = ['Seat', 'Roll no', 'Name', 'Variants', 'Tests', 'Viva', 'Total', 'Out of', 'Status', 'Pastes', 'Left window', 'AI score', 'Copy match']
  const rows = [...exam.sessions].sort(bySeat).map((seat) => {
    const look = seatLook(seat)
    return [
      seat.seat,
      seat.roll_no ?? '',
      seat.name,
      versions(seat),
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
