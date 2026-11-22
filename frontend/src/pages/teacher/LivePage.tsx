// The invigilator's desk (docs/design/screens/Teacher.dc.html): the time left, four counts, and
// the register of every student, live over the exam socket. Every count on this page comes from
// the same list of seats, so the numbers always agree with each other.

import { useState } from 'react'
import { Link } from 'react-router'

import {
  Button,
  Card,
  Chip,
  ChipGroup,
  Dialog,
  DialogClose,
  ErrorBanner,
  Pager,
  StatePanel,
  StatRow,
  Table,
  Td,
  TextField,
  Th,
} from '@/components/paper'
import { ExamHeading, TeacherPage } from '@/components/teacher/Paper'
import { HOME } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { clockTime, countdown, marks } from '@/lib/format'
import { useSecondsLeft } from '@/lib/student'
import {
  bySeat,
  COPY_HINT,
  examActions,
  needsWhat,
  percent,
  type Seat,
  seatLook,
  useExamAction,
  version,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'

const PAGE_SIZE = 12

type Filter = 'all' | 'writing' | 'viva' | 'done' | 'absent' | 'flagged'

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'writing', label: 'Writing' },
  { key: 'viva', label: 'In viva' },
  { key: 'done', label: 'Done' },
  { key: 'absent', label: 'Absent' },
  { key: 'flagged', label: 'Flagged' },
]

/** A hint worth the teacher's eye: a close copy-check match, or the AI-code detector's flag */
function flagged(seat: Seat): boolean {
  return Boolean(seat.ai_flagged) || (seat.copy_match !== null && seat.copy_match >= COPY_HINT)
}

function inFilter(seat: Seat, filter: Filter): boolean {
  switch (filter) {
    case 'all':
      return true
    case 'writing':
      return seat.state === 'coding'
    case 'viva':
      return seat.state === 'submitted' || seat.state === 'viva'
    case 'done':
      return seat.state === 'scored' || seat.state === 'finalised'
    case 'absent':
      return seat.state === 'not_started'
    case 'flagged':
      return flagged(seat)
  }
}

export function LivePage() {
  const { exam, phase, connected } = useExamContext()
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)

  const seats = [...exam.sessions].sort(bySeat)
  const needle = search.trim().toLowerCase()
  const shown = seats.filter(
    (seat) =>
      inFilter(seat, filter) &&
      (!needle ||
        seat.name.toLowerCase().includes(needle) ||
        seat.seat.toLowerCase() === needle ||
        (seat.roll_no ?? '').toLowerCase().includes(needle)),
  )
  const pages = Math.max(1, Math.ceil(shown.length / PAGE_SIZE))
  const current = Math.min(page, pages - 1)
  const count = (key: Filter) => seats.filter((seat) => inFilter(seat, key)).length
  const variants = new Set(seats.map((seat) => seat.variant_id)).size

  function pick(next: Filter) {
    setFilter(next)
    setPage(0)
  }

  return (
    <TeacherPage>
      <ExamHeading
        label={phase === 'live' ? 'Invigilator’s desk · live' : 'Invigilator’s desk'}
        facts={[
          exam.problem_title,
          `${seats.length} students`,
          `${variants} ${variants === 1 ? 'variant' : 'variants'}`,
          exam.started_at && `started ${clockTime(exam.started_at)}`,
        ]
          .filter(Boolean)
          .join(' · ')}
        actions={phase === 'live' && <Clock />}
      />

      {!connected && (
        <div className="mb-6">
          <ErrorBanner title="Live updates paused.">
            Can’t reach the exam server. Students can keep working; their answers save on their computers.
          </ErrorBanner>
        </div>
      )}

      {phase === 'draft' ? (
        <StatePanel
          kind="empty"
          title="This exam hasn’t started."
          action={
            <Button asChild>
              <Link to={`${HOME.teacher}/exams/${exam.id}/setup`}>Go to setup</Link>
            </Button>
          }
        >
          Start it from Setup when the class is seated.
        </StatePanel>
      ) : seats.length === 0 ? (
        <StatePanel kind="empty" title="No students on this exam.">
          Students are seated from the class list in Setup.
        </StatePanel>
      ) : (
        <div className="flex flex-col gap-8 pb-14">
          <StatRow
            stats={[
              { label: 'Present', value: seats.length - count('absent'), suffix: `/ ${seats.length}` },
              { label: 'Handed in', value: seats.filter((seat) => seat.submitted_at).length },
              { label: 'Vivas done', value: count('done') },
              { label: 'Flagged', value: count('flagged'), suffix: 'students', flag: count('flagged') > 0 },
            ]}
          />

          <section aria-labelledby="register-h" className="flex flex-col gap-4">
            <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
              <h2 id="register-h" className="m-0 text-[26px] font-semibold">
                Register
              </h2>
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
                title={needle ? `No students match “${search.trim()}”.` : 'No students here.'}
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
                className="py-16"
              />
            ) : (
              <>
                <Register seats={shown.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE)} />
                <Pager page={current} pageSize={PAGE_SIZE} total={shown.length} onPage={setPage} />
              </>
            )}
            <p className="m-0 text-base text-muted">
              Flags and hints point you to answers worth a look. They never change a mark: every student gets the same viva.
            </p>
          </section>

          <Activity />
        </div>
      )}
    </TeacherPage>
  )
}

/** Where a student is, in a few words */
function status(seat: Seat): string {
  const look = seatLook(seat)
  switch (look) {
    case 'not_started':
      return 'Absent'
    case 'coding':
      return 'Writing'
    case 'tests':
      return 'Hidden tests running'
    case 'viva':
      return 'In viva'
    case 'ready':
      return 'Done'
    case 'needs_you':
      return needsWhat(seat)
    case 'signed_off':
      return 'Signed off'
  }
}

function Register({ seats }: { seats: Seat[] }) {
  const { exam, phase } = useExamContext()
  const extend = useExamAction(exam.id, examActions(exam.id).extendOne)
  return (
    <>
      <Table label="Register">
        <thead>
          <tr>
            <Th>Seat</Th>
            <Th>Student</Th>
            <Th>Roll no.</Th>
            <Th>Variant</Th>
            <Th>Status</Th>
            <Th>Hidden tests</Th>
            <Th>Viva</Th>
            <Th>Hints</Th>
            <Th>
              <span className="sr-only">Action</span>
            </Th>
          </tr>
        </thead>
        <tbody>
          {seats.map((seat) => {
            const look = seatLook(seat)
            const answer = seat.answer
            return (
              <tr key={seat.id}>
                <Td mono>{seat.seat}</Td>
                <Td>
                  <span className="block max-w-[200px] truncate font-medium" title={seat.name}>
                    {seat.name}
                  </span>
                </Td>
                <Td mono>{seat.roll_no ?? '—'}</Td>
                <Td mono>{version(seat.variant_number)}</Td>
                <Td className={cn(look === 'needs_you' && 'font-semibold')}>{status(seat)}</Td>
                <Td mono>
                  {answer?.status === 'graded'
                    ? `${answer.passed} / ${answer.total}`
                    : answer?.status === 'compile_error'
                      ? `0 / ${answer.total ?? '?'}`
                      : answer
                        ? 'running'
                        : '—'}
                </Td>
                <Td mono>
                  {seat.marks.viva !== null && (seat.state === 'scored' || seat.state === 'finalised')
                    ? `${marks(seat.marks.viva)} / ${exam.viva_marks}`
                    : '—'}
                </Td>
                <Td className="min-w-[160px] whitespace-normal">
                  <Hints seat={seat} />
                </Td>
                <Td className="text-right">
                  <span className="inline-flex items-center gap-1">
                    {phase === 'live' && (seat.state === 'coding' || seat.state === 'not_started') && (
                      <Button
                        variant="text"
                        size="sm"
                        onClick={() => extend.mutate({ sessionId: seat.id, minutes: 5 })}
                        disabled={extend.isPending}
                        title="Five more minutes for this student only"
                      >
                        +5 min
                      </Button>
                    )}
                    <Button asChild variant="text" size="sm">
                      <Link to={`${HOME.teacher}/exams/${exam.id}/results/${seat.id}`}>Open</Link>
                    </Button>
                  </span>
                </Td>
              </tr>
            )
          })}
        </tbody>
      </Table>
      {extend.isError && (
        <p role="alert" className="m-0 text-base text-red-pen">
          Couldn’t give extra time: {extend.error.message}
        </p>
      )}
    </>
  )
}

/** Pastes and leaving the window in grey; a close copy match or the detector's flag in red pen. */
function Hints({ seat }: { seat: Seat }) {
  const { exam } = useExamContext()
  const quiet: string[] = []
  if (seat.pastes > 0) quiet.push(seat.pastes === 1 ? '1 paste' : `${seat.pastes} pastes`)
  if (seat.focus_lost > 0) quiet.push(`left ${seat.focus_lost}×`)
  const copy = seat.copy_match !== null && seat.copy_match >= COPY_HINT
  if (!quiet.length && !copy && !seat.ai_flagged) return <span className="text-faint">—</span>
  return (
    <span className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      {copy && (
        <Link to={`${HOME.teacher}/exams/${exam.id}/copy`} className="red-pen -my-3 inline-block py-3 text-xl leading-none whitespace-nowrap" title="Copy check: review the pair">
          copy {percent(seat.copy_match!)}
        </Link>
      )}
      {seat.ai_flagged && seat.ai_score !== null && (
        <span className="red-pen text-xl leading-none whitespace-nowrap" title="The AI-code detector’s hint">
          AI-like {percent(seat.ai_score)}
        </span>
      )}
      {quiet.length > 0 && <span className="text-base text-muted">{quiet.join(' · ')}</span>}
    </span>
  )
}

/** Time left on the server's clock, extra time for everyone, and ending the exam. */
function Clock() {
  const { exam, offset } = useExamContext()
  const left = useSecondsLeft(exam.ends_at, offset)
  const [ending, setEnding] = useState(false)
  const extend = useExamAction(exam.id, examActions(exam.id).extend)
  const end = useExamAction(exam.id, examActions(exam.id).end)

  return (
    <>
      <div className="flex flex-col items-end gap-0.5">
        <span className="paper-cap" id="desk-left">
          Time remaining
        </span>
        <span className="paper-num text-[26px] leading-8 font-medium" role="timer" aria-labelledby="desk-left">
          {left === null ? '--:--' : countdown(left)}
        </span>
      </div>
      <Button variant="secondary" onClick={() => extend.mutate(5)} disabled={extend.isPending}>
        +5 min for everyone
      </Button>
      <Button onClick={() => setEnding(true)}>End exam</Button>
      {extend.isError && (
        <p role="alert" className="m-0 basis-full text-right text-base text-red-pen">
          {extend.error.message}
        </p>
      )}
      <Dialog
        open={ending}
        onOpenChange={setEnding}
        title="End the exam now?"
        description="Everyone still writing has their last autosave handed in, and their viva starts. This can’t be undone."
        actions={
          <>
            <DialogClose asChild>
              <Button variant="secondary">Keep it running</Button>
            </DialogClose>
            <Button onClick={() => end.mutate(undefined, { onSuccess: () => setEnding(false) })} disabled={end.isPending}>
              {end.isPending ? 'Ending…' : 'End exam'}
            </Button>
          </>
        }
      >
        {end.isError && (
          <p role="alert" className="m-0 text-base text-red-pen">
            {end.error.message}
          </p>
        )}
      </Dialog>
    </>
  )
}

function Activity() {
  const { activity, connected } = useExamContext()
  return (
    <Card aria-labelledby="activity-h">
      <div className="flex items-baseline gap-4 border-b-[1.5px] border-ink px-5 py-3.5">
        <h2 id="activity-h" className="m-0 text-[21px] font-semibold">
          Activity
        </h2>
        <span className="paper-cap">{connected ? 'Live' : 'Paused'}</span>
      </div>
      {activity.length === 0 ? (
        <p className="m-0 px-5 py-4 text-lg text-muted">What students do appears here as it happens.</p>
      ) : (
        <ol className="m-0 max-h-[320px] list-none overflow-y-auto p-0">
          {activity.slice(0, 30).map((item) => (
            <li key={item.id} className="flex gap-4 border-b border-rule-soft px-5 py-2.5 text-[17px] last:border-b-0">
              <span className="paper-num w-12 flex-none pt-0.5 text-13 text-muted">{clockTime(item.at)}</span>
              <span className="min-w-0">
                <b className="font-semibold">{item.name}</b> {item.text}
              </span>
            </li>
          ))}
        </ol>
      )}
    </Card>
  )
}
