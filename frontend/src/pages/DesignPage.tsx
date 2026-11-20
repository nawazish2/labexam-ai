// Every shared piece of the exam-paper design on one page, for checking the look before the
// screens are rebuilt with it (DESIGN.md, Phase 1). Open it at /design. It uses demo data only
// and calls no API.

import { lazy, type ReactNode, Suspense, useMemo, useState } from 'react'

import {
  AnswerSheet,
  Button,
  Card,
  CardHeader,
  CandidateStrip,
  Checkbox,
  Chip,
  ChipGroup,
  Clip,
  DefinitionRows,
  ErrorBanner,
  ExamMasthead,
  HeaderUser,
  HighlightedCode,
  Nav,
  NumberedList,
  Page,
  PageHeader,
  PageTitle,
  Pager,
  SelectField,
  Skeleton,
  StatePanel,
  StatRow,
  STUDENT_NAV,
  Table,
  Td,
  TEACHER_NAV,
  TestRow,
  TextAreaField,
  TextField,
  Th,
} from '@/components/paper'
import { RedPen, RedPenOval } from '@/components/paper/Marks'

const RuledEditor = lazy(() => import('@/components/paper/RuledEditor'))

const LONG_NAME = 'Sai Venkata Lakshmi Narasimha Rao'

const CODE = `class Node:
    def __init__(self, val):
        self.val = val
        self.next = None

def reverse_k(head, k):
    prev, curr = None, head
    count = 0
    while curr and count < k:
        nxt = curr.next
        curr.next = prev
        prev = curr
        curr = nxt
        count += 1
    if curr:
        head.next = reverse_k(curr, k)
    return prev
`

type Status = 'Writing' | 'In viva' | 'Done' | 'Absent'

interface Row {
  seat: number
  name: string
  roll: string
  status: Status
  tests: string
  similarity: number | null
  pairedWith?: string
  /** The other student in a flagged pair, by roll number */
  pairRoll?: string
  viva: string
}

// The design's demo class (DESIGN.md, section 8), cut to a page
const ROWS: Row[] = [
  { seat: 14, name: 'Aarav Mehta', roll: '2323541', status: 'In viva', tests: '5 / 6', similarity: 18, viva: '—' },
  { seat: 15, name: 'Simran Kaur', roll: '2323562', status: 'Done', tests: '6 / 6', similarity: 22, viva: '8 / 10' },
  { seat: 16, name: 'Rohit Verma', roll: '2323538', status: 'Done', tests: '6 / 6', similarity: 91, pairedWith: 'Karan S.', pairRoll: '2323529', viva: '4 / 10' },
  { seat: 17, name: LONG_NAME, roll: '2323547', status: 'Writing', tests: '—', similarity: null, viva: '—' },
  { seat: 18, name: 'Karan Singh', roll: '2323529', status: 'Done', tests: '6 / 6', similarity: 91, pairedWith: 'Rohit V.', pairRoll: '2323538', viva: '7 / 10' },
  { seat: 19, name: 'Neha Gupta', roll: '2323555', status: 'Writing', tests: '—', similarity: null, viva: '—' },
  { seat: 20, name: 'Arjun Yadav', roll: '2323533', status: 'Absent', tests: '—', similarity: null, viva: '—' },
]

const FILTERS = ['All', 'Writing', 'In viva', 'Done', 'Absent', 'Flagged'] as const
type Filter = (typeof FILTERS)[number]

const isFlagged = (row: Row) => (row.similarity ?? 0) >= 80

function matches(row: Row, filter: Filter) {
  if (filter === 'All') return true
  if (filter === 'Flagged') return isFlagged(row)
  return row.status === filter
}

export function DesignPage() {
  const [filter, setFilter] = useState<Filter>('All')
  const [page, setPage] = useState(0)
  const [code, setCode] = useState(CODE)
  const [loadingTable, setLoadingTable] = useState(false)

  // Every count on the page comes from ROWS, so the chips, the stats and the pager always agree
  const counts = useMemo(
    () => Object.fromEntries(FILTERS.map((f) => [f, ROWS.filter((row) => matches(row, f)).length])) as Record<Filter, number>,
    [],
  )
  const shown = ROWS.filter((row) => matches(row, filter))
  const pageSize = 5
  const pageRows = shown.slice(page * pageSize, (page + 1) * pageSize)
  const present = ROWS.filter((row) => row.status !== 'Absent').length
  // A pair is two students; count each pair once, by both roll numbers
  const pairs = new Set(ROWS.filter(isFlagged).map((row) => [row.roll, row.pairRoll].sort().join())).size

  return (
    <Page>
      <PageHeader role="Teacher" home="/design" nav={<Nav items={TEACHER_NAV} />}>
        <HeaderUser name="Prof. Ritu Malhotra" />
        <Button variant="secondary">Sign out</Button>
      </PageHeader>

      <PageTitle
        label="Design system · Phase 1"
        title="Every piece of the exam paper, on one page"
        lede="Shared components from DESIGN.md section 4, with the design's demo data. Nothing here calls the server."
      />

      <Section title="Headers" note="Teacher and student headers, then an answer sheet's masthead and candidate strip with a long name.">
        <Card lift="none" className="px-5">
          <PageHeader role="Student" nav={<Nav items={STUDENT_NAV} label="Student" />}>
            <HeaderUser name={LONG_NAME} roll="2323547" />
            <Button variant="secondary">Sign out</Button>
          </PageHeader>
        </Card>
        <Card lift="none" className="px-5">
          <ExamMasthead kind="Code" timeLeft="1:12:40" action={<Button>Hand in my answer →</Button>} />
          <CandidateStrip paper="Data Structures Lab" candidate={LONG_NAME} roll="2323547" seat="Lab 3 / 17" />
        </Card>
      </Section>

      <Section title="Colour and type" note="Light only. Red pen is for teacher flags and marks; the highlighter is for code lines.">
        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(150px,100%),1fr))] gap-3">
          {SWATCHES.map(([name, cls, use]) => (
            <div key={name} className="flex flex-col gap-1.5">
              <div className={`h-14 border-[1.5px] border-ink ${cls}`} />
              <span className="font-mono text-13 font-semibold">{name}</span>
              <span className="text-[15px] leading-snug text-muted">{use}</span>
            </div>
          ))}
        </div>
        <Card lift="none" className="flex flex-col gap-3 p-6">
          <span className="text-[46px] leading-[1.08] font-medium tracking-[-0.025em]">Page title, serif 46</span>
          <span className="text-[26px] font-semibold">Section title, serif 26</span>
          <span className="text-[19px] leading-normal">Body, serif 19. Given the head of a singly linked list and an integer <i>k</i>, reverse the nodes <i>k</i> at a time.</span>
          <span className="text-base text-muted">Caption, serif 16 in muted ink.</span>
          <span className="paper-cap">Label · mono 12 capitals</span>
          <span className="text-[54px] leading-none font-medium tabular-nums">38<span className="text-[26px] text-muted"> / 40</span></span>
        </Card>
      </Section>

      <Section title="Buttons and chips" note="Square corners, 44px tall. The red pair is for teacher screens only. Chip counts come from the table below.">
        <div className="flex flex-wrap items-center gap-3">
          <Button>Primary</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="text">Text button</Button>
          <Button disabled>Disabled</Button>
          <Button size="lg">Start my viva →</Button>
          <Button variant="pen">Review pair</Button>
          <Button variant="pen-outline">Mark as copied</Button>
        </div>
        <ChipGroup label="Show students">
          {FILTERS.map((f) => (
            <Chip
              key={f}
              label={f}
              count={counts[f]}
              selected={filter === f}
              onClick={() => {
                setFilter(f)
                setPage(0)
              }}
            />
          ))}
        </ChipGroup>
      </Section>

      <Section title="Stats and the register" note="Present, flagged and the chip counts are all worked out from the same rows. Seat 17 has a long name.">
        <StatRow
          stats={[
            { label: 'Present', value: present, suffix: `/ ${ROWS.length}` },
            { label: 'Writing', value: counts.Writing },
            { label: 'Vivas done', value: counts.Done },
            { label: 'Flagged', value: pairs, suffix: pairs === 1 ? 'pair' : 'pairs', flag: true, note: <RedPen size={28}>check!</RedPen> },
          ]}
        />
        <div className="flex flex-wrap gap-3">
          <Button variant="secondary" size="sm" onClick={() => setLoadingTable((on) => !on)}>
            {loadingTable ? 'Show the rows' : 'Show the loading state'}
          </Button>
        </div>
        <Table label="Register">
          <thead>
            <tr>
              <Th>Seat</Th>
              <Th>Student</Th>
              <Th>Roll no.</Th>
              <Th>Status</Th>
              <Th>Hidden tests</Th>
              <Th>Copy check</Th>
              <Th>Viva</Th>
              <Th>
                <span className="sr-only">Action</span>
              </Th>
            </tr>
          </thead>
          <tbody>
            {loadingTable ? (
              <tr>
                <td colSpan={8}>
                  <Skeleton rows={5} columns={6} />
                </td>
              </tr>
            ) : (
              pageRows.map((row) => (
                <tr key={row.roll}>
                  <Td mono className="text-faint">{String(row.seat).padStart(2, '0')}</Td>
                  <Td><Clip text={row.name} max="max-w-[220px]" /></Td>
                  <Td mono>{row.roll}</Td>
                  <Td><span className="paper-cap text-ink">{row.status}</span></Td>
                  <Td mono>{row.tests}</Td>
                  <Td mono>
                    {isFlagged(row) ? (
                      <span className="flex items-center gap-2.5">
                        <RedPenOval size={24}>{row.similarity}%</RedPenOval>
                        <RedPen size={24} tilt={0}>w/ {row.pairedWith}</RedPen>
                      </span>
                    ) : row.similarity === null ? '—' : `${row.similarity}%`}
                  </Td>
                  <Td mono>{row.viva}</Td>
                  <Td className="text-right">
                    {isFlagged(row) ? <Button variant="pen" size="sm">Review pair</Button> : <Button variant="text" size="sm">Open</Button>}
                  </Td>
                </tr>
              ))
            )}
          </tbody>
        </Table>
        {shown.length === 0 && <p className="m-0 text-lg text-muted italic">No students in this list.</p>}
        <Pager page={page} pageSize={pageSize} total={shown.length} onPage={setPage} />
      </Section>

      <Section title="Fields" note="Labels above, 46px tall, a blue focus ring. Errors print below the field.">
        <Card lift="none" className="grid grid-cols-[repeat(auto-fit,minmax(min(240px,100%),1fr))] gap-5 p-6">
          <TextField label="Roll number" inputMode="numeric" placeholder="7 digits" defaultValue="2323541" />
          <TextField label="Password" type="password" defaultValue="wrong" error="Wrong roll number or password." />
          <SelectField label="Lab" defaultValue="Lab 3">
            <option>Lab 2 · 40 seats</option>
            <option value="Lab 3">Lab 3 · 40 seats</option>
          </SelectField>
          <TextAreaField label="Remark" rows={3} hint="Needed when you change a mark." wrapperClassName="col-span-full" />
          <div className="col-span-full flex flex-wrap gap-x-7">
            <Checkbox label="Spoken viva after hand-in" defaultChecked />
            <Checkbox label="Copy checker" defaultChecked />
          </div>
        </Card>
      </Section>

      <Section title="Answer sheet and code" note="The editor sits on ruled paper and grows with the code. Read-only code highlights the lines a question is about.">
        <AnswerSheet
          fileName="solution.py"
          meta="Python · sandboxed"
          status={`${code.replace(/\n$/, '').split('\n').length} lines · autosaved`}
          actions={
            <>
              <Button>▶ Run sample tests</Button>
              <Button variant="secondary" onClick={() => setCode(CODE)}>Reset to last save</Button>
            </>
          }
        >
          <Suspense fallback={<StatePanel kind="loading" title="Opening the editor…" className="py-16" />}>
            <RuledEditor language="python" value={code} onChange={setCode} label="Your solution" minLines={12} />
          </Suspense>
        </AnswerSheet>
        <div className="flex flex-wrap gap-10">
          <Card className="min-w-0 flex-[1_1_420px]">
            <div className="flex flex-wrap items-baseline gap-x-3 border-b-[1.5px] border-ink px-5 py-3">
              <span className="font-mono text-sm font-semibold">solution.py</span>
              <span className="paper-cap">As submitted · read-only</span>
            </div>
            <div className="ruled">
              <HighlightedCode code={CODE.split('\n').slice(5).join('\n')} firstLine={6} highlight={[15, 16]} label="Submitted code, lines 15 and 16 highlighted" />
            </div>
            <p className="m-0 border-t border-rule px-5 py-3 text-[15px] text-muted italic">Highlighted: the lines this question is about.</p>
          </Card>
          <div className="flex min-w-0 flex-[1_1_380px] flex-col gap-6">
            <Card>
              <CardHeader title="Sample tests" aside={<span className="paper-cap">Student sees · fail in ink</span>} />
              <TestRow audience="student" status="pass" name="Sample 1" note="passed · 0.02 s" />
              <TestRow audience="student" status="fail" name="Sample 2" note="wrong output" />
              <TestRow audience="student" status="running" name="Sample 3" note="running" />
            </Card>
            <Card>
              <CardHeader title="Hidden tests" aside={<span className="paper-cap">Teacher sees · fail in red</span>} />
              <TestRow audience="teacher" status="pass" name="Hidden 5" note="passed · 0.05 s" />
              <TestRow audience="teacher" status="fail" name="Hidden 6" note="wrong output" />
              <TestRow audience="teacher" status="waiting" name="Hidden 7" note="waiting" />
            </Card>
          </div>
        </div>
      </Section>

      <Section title="Summary cards and lists" note="A double rule under a summary card's title. Lists number i. ii. iii.">
        <div className="flex flex-wrap gap-10">
          <Card className="min-w-0 flex-[1_1_320px]">
            <CardHeader title="Receipt" rule="double" />
            <DefinitionRows
              rows={[
                { label: 'Receipt no.', value: <span className="paper-num">LX-1119-2323541</span> },
                { label: 'Paper', value: 'Data Structures Lab' },
                { label: 'Candidate', value: <Clip text={LONG_NAME} max="max-w-[220px]" /> },
                { label: 'Handed in', value: '10:47' },
                { label: 'Hidden tests', value: '5 of 6 passed' },
              ]}
            />
          </Card>
          <div className="min-w-0 flex-[1_1_420px]">
            <NumberedList
              items={[
                <><b>Every seat gets its own variant.</b> Neighbours never share one.</>,
                <><b>Hidden tests run after you hand in.</b> Before that you see the samples only.</>,
                <><b>A short spoken viva</b> on the code you wrote.</>,
                <><b>Your teacher signs off every mark.</b> Hints never change marks on their own.</>,
              ]}
            />
          </div>
        </div>
      </Section>

      <Section title="Teacher's red pen" note="Teacher screens only. A student sees it first on My marks, after marks are published.">
        <div className="flex flex-wrap items-center gap-10">
          <RedPenOval size={64}>91%</RedPenOval>
          <RedPen size={30}>what if fewer than k are left?</RedPen>
          <RedPen size={40} tilt={-6}>34 / 40</RedPen>
        </div>
      </Section>

      <Section title="Loading, empty and error" note="Every screen has all three. The banner is for pages that keep working, like the answer sheet.">
        <ErrorBanner
          title="Lost connection to the exam server."
          action={<Button variant="secondary" size="sm">Retry now</Button>}
        >
          Keep writing. Your answer is saved on this computer and will sync when the network is back.
        </ErrorBanner>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(min(320px,100%),1fr))] gap-6">
          <Card lift="none"><StatePanel kind="loading" title="Opening your paper…" className="py-12">Fetching your variant.</StatePanel></Card>
          <Card lift="none"><StatePanel kind="empty" title="No exams yet." className="py-12" action={<Button>Schedule an exam</Button>}>You'll need a class list and a problem first.</StatePanel></Card>
          <Card lift="none"><StatePanel kind="error" title="Couldn't load this page." className="py-12" action={<Button>Try again</Button>}>Nothing has been lost.</StatePanel></Card>
        </div>
      </Section>
    </Page>
  )
}

const SWATCHES: [string, string, string][] = [
  ['paper', 'bg-paper', 'Page background'],
  ['sheet', 'bg-sheet', 'Cards, tables, panels'],
  ['sheet-input', 'bg-sheet-input', 'Inputs'],
  ['ink', 'bg-ink', 'Text, rules, primary buttons'],
  ['ink-2', 'bg-ink-2', 'Secondary text'],
  ['muted', 'bg-muted', 'Captions, labels'],
  ['faint', 'bg-faint', 'Line numbers, disabled'],
  ['rule', 'bg-rule', 'Thin dividers'],
  ['ruled-line', 'bg-ruled-line', 'Ruled lines, skeletons'],
  ['margin-red', 'bg-margin-red', 'Margin line'],
  ['red-pen', 'bg-red-pen', 'Teacher flags and marks only'],
  ['blue-ink', 'bg-blue-ink', 'Pass ticks, focus'],
  ['highlighter', 'bg-highlighter', 'Code lines only'],
]

function Section({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-5 border-t-[1.5px] border-ink pt-6 pb-12">
      <div className="flex flex-col gap-1">
        <h2 className="m-0 text-[26px] font-semibold">{title}</h2>
        <p className="m-0 max-w-[760px] text-[17px] text-pretty text-muted">{note}</p>
      </div>
      {children}
    </section>
  )
}
