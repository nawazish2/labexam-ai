// Similarity review (docs/design/screens/Plagiarism.dc.html). JPlag compares every pair of
// handed-in answers once the exam is over; the closest pairs are read here side by side, with
// the matching lines highlighted. A close match is a signal for the teacher, never a verdict:
// nothing on this page changes a mark.

import { useState } from 'react'
import { Link } from 'react-router'

import {
  Button,
  Card,
  Checkbox,
  Chip,
  ChipGroup,
  HighlightedCode,
  NumberedList,
  StatePanel,
} from '@/components/paper'
import { RedPenOval } from '@/components/paper/Marks'
import { ExamHeading, TeacherPage } from '@/components/teacher/Paper'
import { HOME } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { firstName, marks } from '@/lib/format'
import { LANGUAGE_NAMES } from '@/lib/student'
import {
  COPY_HINT,
  type CopyCheck,
  type CopyPair,
  type CopySide,
  type Exam,
  percent,
  useCopyCheck,
  useRunCopyCheck,
  version,
  paperText,
  questionLabel,
} from '@/lib/teacher'
import { cn } from '@/lib/utils'

// Which pairs the list shows: the API keeps everything from 30 %
const FLOORS = [30, 40, 50, 70] as const
type Floor = (typeof FLOORS)[number]

export function CopyCheckPage() {
  const { exam, phase } = useExamContext()
  const check = useCopyCheck(exam.id)
  const run = useRunCopyCheck(exam.id)
  const status = check.data?.status
  const busy = status === 'pending' || status === 'running' || run.isPending
  return (
    <TeacherPage>
      <ExamHeading
        label="Similarity review"
        facts={`${exam.sessions.length} students · ${paperText(exam.questions.map((q) => q.problem_title))} · checked with JPlag`}
        actions={
          (status === 'done' || status === 'failed') && (
            <Button variant="secondary" disabled={busy} onClick={() => run.mutate()}>
              Run again
            </Button>
          )
        }
      />
      {run.isError && (
        <p role="alert" className="m-0 mb-4 text-base text-red-pen">
          Couldn’t start the copy check: {run.error.message}
        </p>
      )}
      {check.isPending ? (
        <StatePanel kind="loading" title="Loading the copy check…" />
      ) : check.isError ? (
        <StatePanel kind="error" title="Couldn’t load the copy check." action={<Button onClick={() => check.refetch()}>Try again</Button>}>
          {check.error.message}
        </StatePanel>
      ) : (
        <CheckBody exam={exam} check={check.data} live={phase === 'live'} />
      )}
    </TeacherPage>
  )
}

function CheckBody({ exam, check, live }: { exam: Exam; check: CopyCheck; live: boolean }) {
  if (check.status === 'waiting' || check.status === 'pending' || check.status === 'running') {
    const waiting = check.status === 'waiting' && live
    return (
      <StatePanel kind={waiting ? 'empty' : 'loading'} title={waiting ? 'The copy check runs when the exam is over.' : 'Comparing the answers…'}>
        {waiting
          ? 'Once every student has handed in, JPlag compares each pair of answers and lists the closest pairs here.'
          : 'JPlag is comparing every pair of handed-in answers. This page updates by itself.'}
      </StatePanel>
    )
  }
  if (check.status === 'failed') {
    return (
      <StatePanel kind="error" title="The copy check didn’t run.">
        {check.error} Marks aren’t affected. Try Run again; if it fails again, the worker’s log says more.
      </StatePanel>
    )
  }
  return <Pairs exam={exam} check={check} />
}

function Pairs({ exam, check }: { exam: Exam; check: CopyCheck }) {
  const [floor, setFloor] = useState<Floor>(50)
  const [chosen, setChosen] = useState<number | null>(null)
  const shown = check.pairs.filter((pair) => pair.similarity * 100 >= floor)
  const pair = shown.find((p) => p.id === chosen) ?? shown[0]
  const closest = check.pairs[0]

  return (
    <div className="flex flex-wrap items-start gap-10 pb-14">
      <aside aria-label="Pairs" className="flex w-full max-w-[320px] min-w-0 flex-[1_1_260px] flex-col gap-4">
        <div className="flex flex-col gap-2">
          <span className="paper-cap">Show pairs from</span>
          <ChipGroup label="Show pairs from">
            {FLOORS.map((key) => (
              <Chip
                key={key}
                label={`${key}%`}
                count={check.pairs.filter((p) => p.similarity * 100 >= key).length}
                selected={floor === key}
                onClick={() => setFloor(key)}
              />
            ))}
          </ChipGroup>
        </div>
        <ul className="m-0 list-none border-t-[1.5px] border-ink p-0">
          {shown.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                aria-pressed={item.id === pair?.id}
                onClick={() => setChosen(item.id)}
                className={cn(
                  'paper-focus flex w-full cursor-pointer items-center gap-3 border-b border-rule bg-transparent px-3 py-3 text-left',
                  item.id === pair?.id ? 'bg-sheet shadow-[inset_3px_0_0_var(--color-ink)]' : 'hover:bg-sheet',
                )}
              >
                <span className={cn('w-14 flex-none text-[24px] leading-none', item.similarity >= COPY_HINT ? 'red-pen' : 'paper-num text-lg')}>
                  {percent(item.similarity)}
                </span>
                <span className="flex min-w-0 flex-col">
                  <span className="truncate text-[17px] font-medium">
                    {item.first.name} · {item.second.name}
                  </span>
                  <span className="font-mono text-13 text-muted">
                    {exam.questions.length > 1 && `${questionLabel(item.position)} · `}
                    {item.first.seat} · {item.second.seat}
                    {item.neighbours && ' · next to each other'}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
        <p className="m-0 text-base text-muted">
          {shown.length === 0
            ? closest
              ? `No pair reaches ${floor}%. The closest is ${percent(closest.similarity)}.`
              : 'No two answers are even 30% alike.'
            : `All other pairs are below ${floor}%. ${check.answers} answers compared.`}
        </p>
        {check.skipped.length > 0 && (
          <div className="flex flex-col gap-1.5">
            <span className="paper-cap">Not compared</span>
            {check.skipped.map((item) => (
              <span key={item.session_id} className="text-base">
                <Link to={`${HOME.teacher}/exams/${exam.id}/results/${item.session_id}`}>{item.name}</Link>{' '}
                <span className="font-mono text-13">· {item.seat}</span> · {item.reason}
              </span>
            ))}
          </div>
        )}
      </aside>

      {pair ? (
        <PairView key={pair.id} exam={exam} pair={pair} />
      ) : (
        <StatePanel kind="empty" title="No two answers look alike." className="flex-[1_1_560px] py-16">
          JPlag compared all {check.answers} answers and found no pair at {floor}% or more.
          {closest && ' Lower the bar on the left to read the closest pairs anyway.'}
        </StatePanel>
      )}
    </div>
  )
}

function PairView({ exam, pair }: { exam: Exam; pair: CopyPair }) {
  const [marked, setMarked] = useState(true)
  const to = (side: CopySide) => `${HOME.teacher}/exams/${exam.id}/results/${side.session_id}`
  const flagged = pair.similarity >= COPY_HINT
  return (
    <section aria-label="The pair" className="flex min-w-0 flex-[1_1_640px] flex-col gap-6">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        {flagged ? (
          <RedPenOval size={40}>{percent(pair.similarity)}</RedPenOval>
        ) : (
          <span className="paper-num text-[40px]">{percent(pair.similarity)}</span>
        )}
        <div className="flex min-w-0 flex-col gap-1">
          <span className="text-[24px] font-semibold">
            of the code matches{exam.questions.length > 1 && ` · ${questionLabel(pair.position)}`}
          </span>
          <span className="text-base text-muted">
            {pair.matches.length === 1 ? 'One matching section' : `${pair.matches.length} matching sections`}, highlighted in
            both answers
          </span>
        </div>
        <div className="flex-1" />
        <Checkbox label="Highlight matching lines" checked={marked} onChange={(event) => setMarked(event.target.checked)} />
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Side side={pair.first} lines={marked ? linesIn(pair.matches.map(([a, b]) => [a, b])) : []} />
        <Side side={pair.second} lines={marked ? linesIn(pair.matches.map(([, , a, b]) => [a, b])) : []} />
      </div>

      <div className="flex flex-col gap-3">
        <h3 className="m-0 text-[21px] font-semibold">What we found</h3>
        <NumberedList items={findings(exam, pair)} />
      </div>

      <div className="flex flex-col gap-3 border-t-[1.5px] border-ink pt-4">
        <p className="m-0 text-lg leading-normal">
          <b className="font-semibold">A signal, not a verdict.</b> Short programs often look alike. Read both, and use the viva
          to see who understands their code. Nothing here changes a mark.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button asChild variant="secondary">
            <Link to={to(pair.first)}>Open {firstName(pair.first.name)}</Link>
          </Button>
          <Button asChild variant="secondary">
            <Link to={to(pair.second)}>Open {firstName(pair.second.name)}</Link>
          </Button>
        </div>
      </div>
    </section>
  )
}

/** Every line number inside the given inclusive ranges */
function linesIn(ranges: number[][]): number[] {
  return ranges.flatMap(([start, end]) => Array.from({ length: end - start + 1 }, (_, i) => start + i))
}

function Side({ side, lines }: { side: CopySide; lines: number[] }) {
  return (
    <Card className="min-w-0">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b-[1.5px] border-ink px-4 py-3">
        <span className="max-w-full truncate text-[19px] font-semibold" title={side.name}>
          {side.name}
        </span>
        <span className="paper-cap">
          {side.seat} · {version(side.variant_number)} · {LANGUAGE_NAMES[side.language]}
        </span>
      </div>
      <div className="ruled" style={{ '--ruled-offset': '12px' } as React.CSSProperties}>
        <HighlightedCode wrap code={side.code} highlight={lines} label={`${side.name}’s answer`} />
      </div>
    </Card>
  )
}

function findings(exam: Exam, pair: CopyPair): string[] {
  const { first, second } = pair
  const facts = [
    pair.same_variant
      ? `Both students got the same variant (${version(first.variant_number)}).`
      : `They got different variants (${version(first.variant_number)} and ${version(second.variant_number)}), so matching code is less likely by chance.`,
    pair.neighbours ? 'They sat next to each other.' : 'They didn’t sit next to each other.',
  ]
  if (exam.viva_marks > 0) {
    const viva = (side: CopySide) =>
      side.marks.viva === null
        ? `${firstName(side.name)}’s viva isn’t scored yet`
        : `${firstName(side.name)}’s viva scored ${marks(side.marks.viva)} / ${exam.viva_marks}`
    facts.push(`${viva(first)}; ${viva(second)}.`)
  }
  return facts
}
