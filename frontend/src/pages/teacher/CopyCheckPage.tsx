import { Eye, Loader2, RotateCw, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { Note, Panel } from '@/components/Surface'
import { FilterChips, PageTitle, PhasePill } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { Button } from '@/components/ui/button'
import { HOME } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { firstName, marks } from '@/lib/format'
import { LANGUAGE_NAMES } from '@/lib/student'
import {
  type CopyCheck,
  type CopyPair,
  type CopySide,
  type Exam,
  useCopyCheck,
  useRunCopyCheck,
  version,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'
import { ExamTabs } from '@/pages/teacher/ExamRoute'

// Which pairs the list shows: the API keeps everything from 30 %
const FLOORS = ['30', '40', '50', '70'] as const
type Floor = (typeof FLOORS)[number]
const DEFAULT_FLOOR: Floor = '50'

/**
 * The copy check: JPlag compares every pair of handed-in answers once the exam is over, and
 * the closest pairs are read side by side with the matching lines marked.
 */
export function CopyCheckPage() {
  const { exam, phase } = useExamContext()
  const check = useCopyCheck(exam.id)
  const run = useRunCopyCheck(exam.id)
  const status = check.data?.status
  const busy = status === 'pending' || status === 'running' || run.isPending
  return (
    <TeacherShell>
      <PageTitle
        crumbs={[{ to: `${HOME.teacher}/exams`, label: 'Exams' }, { label: exam.title }]}
        title={exam.title}
        pill={<PhasePill phase={phase} />}
        sub={`${exam.sessions.length} students · ${exam.problem_title}`}
        actions={
          (status === 'done' || status === 'failed') && (
            <Button variant="light" disabled={busy} onClick={() => run.mutate()}>
              <RotateCw />
              Run again
            </Button>
          )
        }
      />
      <ExamTabs />
      {run.isError && <p className="text-sm text-fail">{run.error.message}</p>}
      {check.isPending ? (
        <Panel className="h-72 animate-pulse" />
      ) : check.isError ? (
        <Panel className="p-8 text-sm text-fail">{check.error.message}</Panel>
      ) : (
        <CheckBody exam={exam} check={check.data} live={phase === 'live'} />
      )}
    </TeacherShell>
  )
}

function CheckBody({ exam, check, live }: { exam: Exam; check: CopyCheck; live: boolean }) {
  if (check.status === 'waiting' || check.status === 'pending' || check.status === 'running') {
    const waiting = check.status === 'waiting' && live
    return (
      <>
        <Panel className="flex flex-col items-start gap-2 p-8">
          <h2 className="flex items-center gap-2.5 text-lg font-semibold tracking-tight">
            {!waiting && <Loader2 className="size-5 animate-spin text-tx3" />}
            {waiting ? 'The copy check runs when the exam is over' : 'Comparing the answers…'}
          </h2>
          <p className="max-w-[560px] text-sm text-tx2">
            {waiting
              ? 'Once every student has handed in, JPlag compares each pair of answers and lists the closest pairs here, side by side with the matching lines marked.'
              : 'JPlag is comparing every pair of handed-in answers. It takes a few seconds; this page updates by itself.'}
          </p>
        </Panel>
        <HintNote />
      </>
    )
  }
  if (check.status === 'failed') {
    return (
      <>
        <Panel className="flex flex-col items-start gap-2 p-8">
          <h2 className="text-lg font-semibold tracking-tight">The copy check didn't run</h2>
          <p className="max-w-[560px] text-sm text-tx2">{check.error}</p>
          <p className="max-w-[560px] text-sm text-tx2">
            Marks aren't affected. Try <b className="font-semibold text-ink">Run again</b>; if it fails again, the
            worker's log says more.
          </p>
        </Panel>
        <HintNote />
      </>
    )
  }
  return <Pairs exam={exam} check={check} />
}

function HintNote({ answers }: { answers?: number }) {
  return (
    <Note icon={<ShieldCheck />}>
      <b className="font-semibold text-ink">Similar code is a hint, not proof, and it never changes marks.</b> Short
      programs often look alike. Read both, and use the viva to see who understands their code.
      {answers !== undefined && ` Checked with JPlag across all ${answers} answers.`}
    </Note>
  )
}

function Pairs({ exam, check }: { exam: Exam; check: CopyCheck }) {
  const [floor, setFloor] = useState<Floor>(DEFAULT_FLOOR)
  const [chosen, setChosen] = useState<number | null>(null)
  const shown = check.pairs.filter((pair) => pair.similarity * 100 >= Number(floor))
  const pair = shown.find((p) => p.id === chosen) ?? shown[0]
  const closest = check.pairs[0]

  return (
    <>
      <HintNote answers={check.answers} />
      <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="flex flex-col gap-1.5">
          <div className="flex flex-col gap-2 px-1.5 pb-1">
            <span className="cap">Show pairs from</span>
            <FilterChips
              label="Show pairs from"
              small
              value={floor}
              onChange={setFloor}
              chips={FLOORS.map((key) => ({
                key,
                label: `${key}%`,
                count: check.pairs.filter((p) => p.similarity * 100 >= Number(key)).length,
              }))}
            />
          </div>
          {shown.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={item.id === pair?.id}
              onClick={() => setChosen(item.id)}
              className={cn(
                'flex items-center gap-3 rounded-lg px-3.5 py-3 text-left text-sm hover:bg-white/70',
                item.id === pair?.id &&
                  'bg-white shadow-[0_0_0_1.5px_#1d1d1f,0_6px_16px_-8px_rgb(0_0_0/0.25)] hover:bg-white',
              )}
            >
              <Ring value={item.similarity} size={40} />
              <span className="flex min-w-0 flex-col leading-[19px]">
                <b className="truncate font-semibold">
                  {item.first.name} · {item.second.name}
                </b>
                <span className="mono text-xs text-tx3">
                  {item.first.seat} · {item.second.seat}
                  {item.neighbours && ' · next to each other'}
                </span>
              </span>
            </button>
          ))}
          <p className="px-3.5 py-2.5 text-13 text-tx3">
            {shown.length === 0
              ? closest
                ? `No pair reaches ${floor} %. The closest is ${percent(closest.similarity)}.`
                : `No two answers are even 30 % alike.`
              : `All other pairs are below ${floor} %.`}
          </p>
          {check.skipped.length > 0 && (
            <div className="flex flex-col gap-1 px-3.5 pt-1 text-13 text-tx3">
              <span className="cap">Not compared</span>
              {check.skipped.map((item) => (
                <span key={item.session_id}>
                  <Link
                    to={`${HOME.teacher}/exams/${exam.id}/results/${item.session_id}`}
                    className="font-medium text-tx2 hover:underline"
                  >
                    {item.name}
                  </Link>{' '}
                  <span className="mono">· {item.seat}</span> · {item.reason}
                </span>
              ))}
            </div>
          )}
        </aside>
        {pair ? (
          <PairView key={pair.id} exam={exam} pair={pair} />
        ) : (
          <Panel className="flex flex-col items-start gap-2 p-8">
            <h2 className="text-lg font-semibold tracking-tight">No two answers look alike</h2>
            <p className="max-w-[560px] text-sm text-tx2">
              JPlag compared all {check.answers} answers and found no pair at {floor} % or more.
              {closest && ' Lower the bar on the left to read the closest pairs anyway.'}
            </p>
          </Panel>
        )}
      </div>
    </>
  )
}

function PairView({ exam, pair }: { exam: Exam; pair: CopyPair }) {
  const to = (side: CopySide) => `${HOME.teacher}/exams/${exam.id}/results/${side.session_id}`
  return (
    <Panel className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-3.5 px-[22px] py-[18px]">
        <Ring value={pair.similarity} size={52} />
        <div className="flex flex-col leading-[21px]">
          <b className="text-lg font-semibold tracking-tight">{percent(pair.similarity)} of the code matches</b>
          <span className="text-13 text-tx3">
            {pair.matches.length === 1 ? 'One matching section' : `${pair.matches.length} matching sections`},
            marked in both answers
          </span>
        </div>
        <div className="ml-auto flex gap-2">
          <Button variant="light" size="sm" asChild>
            <Link to={to(pair.first)}>Open {firstName(pair.first.name)}</Link>
          </Button>
          <Button variant="light" size="sm" asChild>
            <Link to={to(pair.second)}>Open {firstName(pair.second.name)}</Link>
          </Button>
        </div>
      </div>
      <div className="grid border-t border-line md:grid-cols-2">
        <CodeSide side={pair.first} ranges={pair.matches.map(([start, end]) => [start, end])} />
        <CodeSide
          side={pair.second}
          ranges={pair.matches.map(([, , start, end]) => [start, end])}
          className="border-t border-line md:border-t-0 md:border-l"
        />
      </div>
      <div className="flex items-start gap-2.5 border-t border-line px-[22px] py-3.5 text-13 text-tx2">
        <Eye className="mt-0.5 size-4 shrink-0" />
        <span>{pairFacts(exam, pair)}</span>
      </div>
    </Panel>
  )
}

// Matching sections take turns between these two, so neighbouring ones stay apart
const MARKS = [
  'bg-running-tint shadow-[inset_3px_0_0_#d97706]',
  'bg-line shadow-[inset_3px_0_0_#86868b]',
] as const

function CodeSide({ side, ranges, className }: { side: CopySide; ranges: number[][]; className?: string }) {
  const lines = side.code.replace(/\n$/, '').split('\n')
  const section = (line: number) => ranges.findIndex(([start, end]) => line >= start && line <= end)
  return (
    <div className={cn('min-w-0', className)}>
      <div className="border-b border-line bg-g2 px-4 py-2.5 text-13 font-semibold">
        {side.name}{' '}
        <span className="mono font-medium text-tx3">
          · {side.seat} · {version(side.variant_number)} · {LANGUAGE_NAMES[side.language]}
        </span>
      </div>
      <pre className="mono overflow-x-auto py-3 text-13 leading-[22px] text-[#24292f]">
        {lines.map((line, i) => {
          const index = section(i + 1)
          return (
            <span key={i} className={cn('block pr-4', index >= 0 && MARKS[index % 2])}>
              <span className="inline-block w-10 pr-3.5 text-right text-[#a1a1a6] select-none">{i + 1}</span>
              {line || ' '}
            </span>
          )
        })}
      </pre>
    </div>
  )
}

function pairFacts(exam: Exam, pair: CopyPair): string {
  const { first, second } = pair
  const facts = [
    pair.same_variant
      ? `Both students got the same version (${version(first.variant_number)}).`
      : 'Both students got different versions.',
  ]
  if (pair.neighbours) facts.push('They sat next to each other.')
  if (exam.viva_marks > 0) {
    const viva = (side: CopySide) =>
      side.marks.viva === null
        ? `${firstName(side.name)}’s viva isn’t scored yet`
        : `${firstName(side.name)}’s viva scored ${marks(side.marks.viva)} / ${exam.viva_marks}`
    facts.push(`${viva(first)}; ${viva(second)}.`)
  }
  return facts.join(' ')
}

function percent(value: number) {
  return `${Math.round(value * 100)} %`
}

/** How alike a pair is, as a ring that fills up */
function Ring({ value, size }: { value: number; size: number }) {
  const length = 2 * Math.PI * 15
  return (
    <span className="relative grid shrink-0 place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox="0 0 36 36" aria-hidden="true" className="absolute -rotate-90">
        <circle cx="18" cy="18" r="15" fill="none" stroke="#e8e8ed" strokeWidth="3.5" />
        <circle
          cx="18"
          cy="18"
          r="15"
          fill="none"
          stroke="#6e6e73"
          strokeWidth="3.5"
          strokeLinecap="round"
          strokeDasharray={length}
          strokeDashoffset={length * (1 - value)}
        />
      </svg>
      <span className={cn('font-semibold', value >= 0.995 ? 'text-[10px]' : 'text-[11px]')}>
        {Math.round(value * 100)}%
      </span>
    </span>
  )
}
