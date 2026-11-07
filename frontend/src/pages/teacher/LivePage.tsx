import { AppWindow, ArrowRight, ClipboardPaste, LayoutGrid, List, Loader2, ScanSearch, WifiOff } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Pill } from '@/components/Pill'
import { Panel } from '@/components/Surface'
import { FilterChips, SearchBox } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { HOME } from '@/lib/auth'
import { clockTime, countdown, initials, marks } from '@/lib/format'
import { useSecondsLeft } from '@/lib/student'
import {
  aisleAfter,
  bySeat,
  examActions,
  hintChips,
  LOOKS,
  needsWhat,
  percent,
  rowLetter,
  type Seat,
  type SeatLook,
  seatLook,
  useExamAction,
  version,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'
import { useExamContext } from '@/lib/examContext'
import { ExamTabs } from '@/pages/teacher/ExamRoute'

type Filter = 'all' | Exclude<SeatLook, 'signed_off'>

const DOTS: Record<SeatLook, string> = {
  not_started: 'bg-tx3',
  coding: 'bg-coding',
  tests: 'bg-running',
  viva: 'bg-viva',
  ready: 'bg-ink',
  needs_you: 'bg-flag',
  signed_off: 'bg-pass',
}

export function LivePage() {
  const { exam, phase, connected } = useExamContext()
  const [selected, setSelected] = useState<number | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [view, setView] = useState<'seats' | 'list'>('seats')

  const seats = [...exam.sessions].sort(bySeat)
  const looks = new Map(seats.map((seat) => [seat.id, seatLook(seat)]))
  const count = (look: SeatLook) => seats.filter((seat) => looks.get(seat.id) === look).length
  const needle = search.trim().toLowerCase()
  const matches = (seat: Seat) =>
    (filter === 'all' || looks.get(seat.id) === filter) &&
    (!needle ||
      seat.name.toLowerCase().includes(needle) ||
      seat.seat.toLowerCase() === needle ||
      (seat.roll_no ?? '').toLowerCase().includes(needle))
  const current = seats.find((seat) => seat.id === selected) ?? null
  const needing = seats.filter((seat) => looks.get(seat.id) === 'needs_you')
  const versions = new Set(seats.map((seat) => seat.variant_id)).size

  return (
    <TeacherShell compact>
      <header className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="flex min-w-0 flex-col">
          <div className="flex items-center gap-2.5">
            <h1 className="truncate text-2xl font-semibold tracking-tight">{exam.title}</h1>
            {phase === 'live' ? (
              <Pill tone="green" live>
                Live
              </Pill>
            ) : (
              <Pill tone="grey">Ended</Pill>
            )}
          </div>
          <p className="text-13 text-tx3">
            {exam.rows} × {exam.cols} seats · {seats.length} students · {versions} versions
            {exam.started_at && ` · started ${clockTime(exam.started_at)}`}
          </p>
        </div>
        <ExamTabs segmented />
        <div className="ml-auto flex flex-wrap items-center gap-2.5">
          {!connected && (
            <Pill tone="orange">
              <WifiOff className="size-3" />
              Reconnecting
            </Pill>
          )}
          <Clock />
        </div>
      </header>

      {phase === 'draft' ? (
        <Panel className="p-8 text-sm text-tx2">The exam hasn't started. Start it from Setup.</Panel>
      ) : (
        <>
          <section aria-label="Where everyone is" className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
            {(['coding', 'tests', 'viva', 'ready', 'needs_you'] as const).map((look) => (
              <button
                key={look}
                type="button"
                onClick={() => setFilter(filter === look ? 'all' : look)}
                aria-pressed={filter === look}
                className={cn(
                  'flex flex-col gap-0.5 rounded-xl bg-white px-[18px] pt-[13px] pb-3 text-left shadow-card hover:shadow-[0_0_0_1px_#d2d2d7]',
                  filter === look && 'shadow-[0_0_0_2px_#1d1d1f]',
                )}
              >
                <span className="flex items-center gap-2 text-13 font-medium text-tx2">
                  <span className={cn('size-[7px] rounded-full', DOTS[look])} />
                  {look === 'needs_you' ? 'Needs you' : LOOKS[look].name}
                </span>
                <span className="text-3xl font-semibold tracking-tight">{count(look)}</span>
                <span className="text-xs text-tx3">
                  {seats.length ? `${Math.round((count(look) / seats.length) * 100)}% of the class` : '–'}
                </span>
              </button>
            ))}
          </section>

          <div
            className={cn(
              'grid items-start gap-3.5',
              // A wide lab needs the whole width; the side cards then sit underneath
              exam.cols <= 6 ? 'xl:grid-cols-[minmax(0,1fr)_330px]' : '2xl:grid-cols-[minmax(0,1fr)_330px]',
            )}
          >
            <Panel className="flex min-w-0 flex-col gap-3.5 p-5" aria-label="Seat map">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-lg font-semibold tracking-tight">The lab</h2>
                <span className="text-13 text-tx3">
                  Neighbours never share a version · grey icons are hints, never marks
                </span>
                <div role="radiogroup" aria-label="Show as" className="ml-auto flex gap-0.5 rounded-full bg-g1 p-[3px]">
                  {(
                    [
                      ['seats', 'Seats', LayoutGrid],
                      ['list', 'List', List],
                    ] as const
                  ).map(([key, label, Icon]) => (
                    <button
                      key={key}
                      type="button"
                      role="radio"
                      aria-checked={view === key}
                      onClick={() => setView(key)}
                      className={cn(
                        'flex h-[30px] items-center gap-1.5 rounded-full px-3.5 text-13 text-tx3',
                        view === key && 'bg-white font-medium text-ink shadow-[0_1px_3px_rgb(0_0_0/0.1)]',
                      )}
                    >
                      <Icon className="size-3.5" />
                      {label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <FilterChips<Filter>
                  small
                  label="Show seats"
                  value={filter}
                  onChange={setFilter}
                  chips={[
                    { key: 'all', label: 'All', count: seats.length },
                    ...(['not_started', 'coding', 'tests', 'viva', 'ready', 'needs_you'] as const)
                      .filter((look) => look !== 'not_started' || count(look) > 0)
                      .map((look) => ({ key: look, label: LOOKS[look].name, count: count(look), dot: DOTS[look] })),
                  ]}
                />
                <SearchBox
                  value={search}
                  onChange={setSearch}
                  placeholder="Find a student or seat"
                  className="ml-auto h-[30px] w-full bg-g1 shadow-none sm:w-[200px]"
                />
              </div>
              {view === 'seats' ? (
                <Floor
                  seats={seats}
                  rows={exam.rows}
                  cols={exam.cols}
                  selected={selected}
                  onSelect={setSelected}
                  matches={matches}
                  testMarks={exam.test_marks}
                />
              ) : (
                <SeatList seats={seats.filter(matches)} examId={exam.id} onSelect={setSelected} />
              )}
            </Panel>

            <div
              className={cn(
                'grid items-start gap-3.5',
                exam.cols <= 6 ? 'xl:grid-cols-1' : 'md:grid-cols-2 2xl:grid-cols-1',
              )}
            >
              {needing.length > 0 && <NeedsYou seats={needing} examId={exam.id} />}
              {current && <Selected seat={current} />}
              <ActivityFeed />
            </div>
          </div>
        </>
      )}
    </TeacherShell>
  )
}

/** Time left on the server's clock, extra time for everyone, and ending the exam. */
function Clock() {
  const { exam, phase, offset } = useExamContext()
  const left = useSecondsLeft(exam.ends_at, offset)
  const [ending, setEnding] = useState(false)
  const extend = useExamAction(exam.id, examActions(exam.id).extend)
  const end = useExamAction(exam.id, examActions(exam.id).end)

  if (phase !== 'live' || left === null) {
    return exam.ends_at ? <span className="text-13 text-tx3">Ended {clockTime(exam.ends_at)}</span> : null
  }
  const total =
    exam.started_at && exam.ends_at
      ? (new Date(exam.ends_at).getTime() - new Date(exam.started_at).getTime()) / 1000
      : exam.duration_minutes * 60
  const fraction = Math.min(1, left / Math.max(1, total))
  return (
    <>
      <div className="flex h-12 items-center gap-3 rounded-lg bg-white px-4 shadow-card">
        <svg viewBox="0 0 36 36" className="size-7 -rotate-90" aria-hidden="true">
          <circle cx="18" cy="18" r="15" fill="none" stroke="#e8e8ed" strokeWidth="4" />
          <circle
            cx="18"
            cy="18"
            r="15"
            fill="none"
            stroke="#1d1d1f"
            strokeWidth="4"
            strokeLinecap="round"
            strokeDasharray={`${fraction * 94.25} 94.25`}
          />
        </svg>
        <span className="flex flex-col leading-4">
          <span className="mono text-lg font-semibold" role="timer">
            {countdown(left)}
          </span>
          <span className="text-cap text-tx3">left of {Math.round(total / 60)} min · server clock</span>
        </span>
      </div>
      <Button variant="light" onClick={() => extend.mutate(5)} disabled={extend.isPending}>
        {extend.isPending && <Loader2 className="animate-spin" />}
        +5 min for everyone
      </Button>
      <Button variant="light" className="text-fail" onClick={() => setEnding(true)}>
        End exam
      </Button>
      {extend.isError && (
        <p role="alert" className="w-full text-right text-13 text-fail">
          {extend.error.message}
        </p>
      )}
      <ConfirmDialog
        open={ending}
        onOpenChange={setEnding}
        title="End the exam now?"
        confirm="End exam"
        cancel="Keep it running"
        danger
        pending={end.isPending}
        error={end.error?.message}
        onConfirm={() => end.mutate(undefined, { onSuccess: () => setEnding(false) })}
      >
        <p>
          Everyone still coding has their last autosave handed in, and their viva starts. This can't be
          undone.
        </p>
      </ConfirmDialog>
    </>
  )
}

function Floor({
  seats,
  rows,
  cols,
  selected,
  onSelect,
  matches,
  testMarks,
}: {
  seats: Seat[]
  rows: number
  cols: number
  selected: number | null
  onSelect: (id: number) => void
  matches: (seat: Seat) => boolean
  testMarks: number
}) {
  const at = new Map(seats.map((seat) => [`${seat.row}:${seat.col}`, seat]))
  const aisle = aisleAfter(cols)
  const columns = [
    '14px',
    `repeat(${aisle}, minmax(112px, 1fr))`,
    aisle < cols ? `24px repeat(${cols - aisle}, minmax(112px, 1fr))` : '',
  ].join(' ')
  return (
    <div className="overflow-x-auto pb-1">
      <div className="grid gap-[7px]" style={{ gridTemplateColumns: columns }}>
        {Array.from({ length: rows }, (_, row) => (
          <div key={row} className="contents">
            <span className="self-center text-cap text-tx3">{rowLetter(row)}</span>
            {Array.from({ length: cols }, (_, col) => {
              const seat = at.get(`${row}:${col}`)
              const cell = seat ? (
                <SeatCard
                  key={col}
                  seat={seat}
                  on={seat.id === selected}
                  dim={!matches(seat)}
                  onSelect={() => onSelect(seat.id)}
                  testMarks={testMarks}
                />
              ) : (
                <span
                  key={col}
                  className="mono flex min-h-[66px] items-start rounded-lg px-3 py-2 text-cap text-line2 outline-1 -outline-offset-1 outline-line outline-dashed"
                >
                  {rowLetter(row)}
                  {col + 1}
                </span>
              )
              return col === aisle && aisle < cols ? (
                <div key={col} className="contents">
                  <span aria-hidden="true" />
                  {cell}
                </div>
              ) : (
                cell
              )
            })}
          </div>
        ))}
      </div>
    </div>
  )
}

function SeatCard({
  seat,
  on,
  dim,
  onSelect,
  testMarks,
}: {
  seat: Seat
  on: boolean
  dim: boolean
  onSelect: () => void
  testMarks: number
}) {
  const look = seatLook(seat)
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={on}
      aria-label={`${seat.seat}, ${seat.name}, ${LOOKS[look].name}`}
      className={cn(
        'flex min-w-0 flex-col gap-0.5 rounded-lg bg-white px-3 pt-2 pb-[9px] text-left shadow-[0_0_0_1px_#e8e8ed] transition-opacity hover:shadow-[0_0_0_1px_#d2d2d7,0_4px_14px_-6px_rgb(0_0_0/0.15)]',
        on && 'shadow-[0_0_0_2px_#1d1d1f,0_10px_24px_-10px_rgb(0_0_0/0.3)] hover:shadow-[0_0_0_2px_#1d1d1f]',
        dim && 'opacity-35',
      )}
    >
      <span className="flex items-center gap-2 whitespace-nowrap">
        <span className="mono text-cap text-tx3">
          {seat.seat} · {version(seat.variant_number)}
        </span>
        <Hints seat={seat} />
      </span>
      <span className="truncate text-13 font-semibold tracking-snug">{seat.name}</span>
      {/* The marks drop under the state when a full row leaves the seat too narrow for both */}
      <span className="mt-[3px] flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-1">
        <span className={cn('inline-flex h-5 items-center gap-[5px] rounded-full px-[7px] text-cap font-medium whitespace-nowrap', TINTS[look])}>
          <span className={cn('size-[5px] rounded-full', DOTS[look], (look === 'coding' || look === 'tests' || look === 'viva') && 'animate-breathe')} />
          {look === 'tests' ? 'Tests' : look === 'ready' ? 'Ready' : look === 'needs_you' ? 'Needs you' : LOOKS[look].name}
        </span>
        <span className="mono ml-auto text-cap whitespace-nowrap text-tx3">
          <SeatMeta seat={seat} look={look} testMarks={testMarks} />
        </span>
      </span>
    </button>
  )
}

const TINTS: Record<SeatLook, string> = {
  not_started: 'bg-g1 text-tx2',
  coding: 'bg-[#eff6ff] text-coding',
  tests: 'bg-[#fffbeb] text-running',
  viva: 'bg-[#f0f6f7] text-viva',
  ready: 'bg-white text-ink shadow-[inset_0_0_0_1px_#1d1d1f]',
  needs_you: 'bg-[#fff7ed] text-flag',
  signed_off: 'bg-pass-tint text-[#15803d]',
}

function SeatMeta({ seat, look, testMarks }: { seat: Seat; look: SeatLook; testMarks: number }) {
  if (look === 'coding') {
    return seat.saved_at ? <span title="Last autosave">{clockTime(seat.saved_at)}</span> : null
  }
  if (look === 'tests') {
    return (
      <span className="inline-block h-1 w-[26px] overflow-hidden rounded-[2px] bg-g1 align-middle">
        <span className="block h-full w-1/2 animate-pulse rounded-[2px] bg-running" />
      </span>
    )
  }
  if (look === 'ready' || look === 'signed_off') {
    const total = seat.marks.final ?? seat.marks.total
    return total !== null ? (
      // One decimal, so 16.67/20 fits a seat in a full row; the Results tab has the exact marks
      <b className="font-semibold text-ink" title={`${marks(total)} of ${seat.marks.out_of}`}>
        {marks(Math.round(total * 10) / 10)}/{seat.marks.out_of}
      </b>
    ) : null
  }
  if (seat.answer && seat.marks.tests !== null) {
    return (
      <span title="Hidden-test marks">
        {marks(seat.marks.tests)}/{testMarks}
      </span>
    )
  }
  return null
}

/** Pastes and leaving the window, as small grey counts: hints for the teacher, never marks. */
function Hints({ seat }: { seat: Seat }) {
  if (!seat.pastes && !seat.focus_lost && !seat.ai_flagged) return null
  return (
    <span className="mono ml-auto flex items-center gap-2 text-cap text-tx3" title="Hints only, never marks">
      {seat.pastes > 0 && (
        <span className="flex items-center gap-[3px]" aria-label={`${seat.pastes} pastes`}>
          <ClipboardPaste className="size-[11px]" />
          {seat.pastes}
        </span>
      )}
      {seat.focus_lost > 0 && (
        <span className="flex items-center gap-[3px]" aria-label={`Left the window ${seat.focus_lost} times`}>
          <AppWindow className="size-[11px]" />
          {seat.focus_lost}
        </span>
      )}
      {seat.ai_flagged && seat.ai_score !== null && (
        <span className="flex items-center gap-[3px]" aria-label={`The AI-code detector gives ${percent(seat.ai_score)}`}>
          <ScanSearch className="size-[11px]" />
          {Math.round(seat.ai_score * 100)}
        </span>
      )}
    </span>
  )
}

function SeatList({ seats, examId, onSelect }: { seats: Seat[]; examId: number; onSelect: (id: number) => void }) {
  if (!seats.length) return <p className="py-6 text-center text-sm text-tx3">No student matches.</p>
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-line text-left text-xs font-semibold text-tx3">
            <th className="py-2.5 pr-3.5 font-semibold">Seat</th>
            <th className="px-3.5 font-semibold">Student</th>
            <th className="px-3.5 font-semibold">Version</th>
            <th className="px-3.5 font-semibold">Status</th>
            <th className="px-3.5 font-semibold">Hints</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {seats.map((seat) => {
            const look = seatLook(seat)
            return (
              <tr key={seat.id} className="border-b border-g1 last:border-0">
                <td className="mono py-2.5 pr-3.5 text-13 text-tx2">{seat.seat}</td>
                <td className="px-3.5">
                  <button type="button" className="font-semibold whitespace-nowrap hover:underline" onClick={() => onSelect(seat.id)}>
                    {seat.name}
                  </button>
                  <span className="block text-xs text-tx3">{seat.roll_no}</span>
                </td>
                <td className="mono px-3.5 text-13">{version(seat.variant_number)}</td>
                <td className="px-3.5">
                  <Pill tone={LOOKS[look].tone}>{look === 'needs_you' ? needsWhat(seat) : LOOKS[look].name}</Pill>
                </td>
                <td className="px-3.5">
                  <Hints seat={seat} />
                </td>
                <td className="py-2 pl-3.5 text-right">
                  <Button variant="light" size="sm" asChild>
                    <Link to={`${HOME.teacher}/exams/${examId}/results/${seat.id}`}>Open</Link>
                  </Button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function NeedsYou({ seats, examId }: { seats: Seat[]; examId: number }) {
  return (
    <section aria-label="Needs you" className="rounded-xl bg-[#fff7ed] px-4 pt-3.5 pb-2 shadow-[0_0_0_1px_#fed7aa]">
      <div className="flex items-center gap-2 pb-2.5">
        <span className="size-[7px] rounded-full bg-flag" />
        <h2 className="text-sm font-semibold text-[#c2410c]">{seats.length} need you</h2>
        <span className="ml-auto text-xs text-[#c2410c]/80">not about marks</span>
      </div>
      <ul>
        {seats.map((seat) => (
          <li key={seat.id} className="flex items-center gap-2.5 border-t border-[#fed7aa] py-2.5">
            <span className="mono w-7 text-cap text-[#c2410c]">{seat.seat}</span>
            <span className="flex min-w-0 flex-col leading-[18px]">
              <span className="truncate text-13 font-semibold">{seat.name}</span>
              <span className="truncate text-xs text-[#c2410c]">{needsWhat(seat)}</span>
            </span>
            <Button variant="light" size="sm" className="ml-auto" asChild>
              <Link to={`${HOME.teacher}/exams/${examId}/results/${seat.id}`}>Open</Link>
            </Button>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Selected({ seat }: { seat: Seat }) {
  const { exam, phase } = useExamContext()
  const look = seatLook(seat)
  const extend = useExamAction(exam.id, examActions(exam.id).extendOne)
  const answer = seat.answer
  return (
    <Panel aria-label={`Seat ${seat.seat}`} className="flex flex-col gap-4 p-[18px]">
      <div className="flex items-center gap-3">
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-line text-sm font-semibold">
          {initials(seat.name)}
        </span>
        <span className="flex min-w-0 flex-col leading-5">
          <span className="truncate text-base font-semibold tracking-snug">{seat.name}</span>
          <span className="truncate text-13 text-tx3">
            {seat.roll_no} · Seat {seat.seat} · Version {String(seat.variant_number).padStart(2, '0')}
          </span>
        </span>
      </div>
      <div className={cn('flex items-center gap-2 rounded-lg px-3.5 py-3 text-13 font-medium', TINTS[look])}>
        <span className={cn('size-[7px] rounded-full', DOTS[look])} />
        {look === 'needs_you' ? needsWhat(seat) : LOOKS[look].name}
        {seat.deadline && seat.state === 'coding' && (
          <span className="ml-auto text-xs font-normal">due {clockTime(seat.deadline)}</span>
        )}
      </div>
      <div className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between text-13">
          <span className="text-tx2">Hidden tests</span>
          <span className="font-semibold">
            {answer?.status === 'graded' ? `${answer.passed} / ${answer.total}` : answer ? 'running' : '–'}
          </span>
        </div>
        {answer?.status === 'graded' && answer.total ? (
          <span className="grid gap-[3px]" style={{ gridTemplateColumns: `repeat(${answer.total}, 1fr)` }}>
            {Array.from({ length: answer.total }, (_, i) => (
              <span key={i} className={cn('h-1.5 rounded-[2px]', i < (answer.passed ?? 0) ? 'bg-pass' : 'bg-line')} />
            ))}
          </span>
        ) : null}
      </div>
      {hintChips(seat).length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-tx3">
          {hintChips(seat).map((chip) => (
            <Pill key={chip} tone="grey">
              {chip}
            </Pill>
          ))}
          hints only, not counted
        </div>
      )}
      <div className="flex gap-2">
        <Button className="grow" asChild>
          <Link to={`${HOME.teacher}/exams/${exam.id}/results/${seat.id}`}>
            Open student
            <ArrowRight />
          </Link>
        </Button>
        {phase === 'live' && (seat.state === 'coding' || seat.state === 'not_started') && (
          <Button
            variant="light"
            onClick={() => extend.mutate({ sessionId: seat.id, minutes: 5 })}
            disabled={extend.isPending}
            title="Five more minutes for this student only"
          >
            +5 min
          </Button>
        )}
      </div>
      {extend.isError && <p className="text-13 text-fail">{extend.error.message}</p>}
    </Panel>
  )
}

function ActivityFeed() {
  const { activity, connected } = useExamContext()
  return (
    <Panel aria-label="Activity" className="flex flex-col gap-3.5 p-[18px]">
      <div className="flex items-center">
        <h2 className="text-lg font-semibold tracking-tight">Activity</h2>
        <span className={cn('ml-auto flex items-center gap-1.5 text-xs', connected ? 'text-tx3' : 'text-flag')}>
          <span className={cn('size-1.5 rounded-full', connected ? 'animate-breathe bg-pass' : 'bg-flag')} />
          {connected ? 'Live' : 'Reconnecting'}
        </span>
      </div>
      {activity.length === 0 ? (
        <p className="text-13 text-tx3">What students do appears here as it happens.</p>
      ) : (
        <ol className="relative flex max-h-[360px] flex-col gap-3.5 overflow-y-auto before:absolute before:top-1.5 before:bottom-1.5 before:left-[52px] before:w-px before:bg-line">
          {activity.map((item) => (
            <li key={item.id} className="grid grid-cols-[40px_8px_minmax(0,1fr)] items-start gap-3 text-13 text-tx2">
              <span className="mono pt-px text-cap text-tx3">{clockTime(item.at)}</span>
              <span className={cn('relative mt-1.5 size-[7px] rounded-full', TONE_DOTS[item.tone] ?? 'bg-tx3')} />
              <span>
                <b className="font-semibold text-ink">{item.name}</b> {item.text}
              </span>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  )
}

const TONE_DOTS: Record<string, string> = {
  blue: 'bg-coding',
  amber: 'bg-running',
  teal: 'bg-viva',
  orange: 'bg-flag',
  green: 'bg-pass',
  dark: 'bg-ink',
  grey: 'bg-line2',
}
