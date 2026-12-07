// The public front page (docs/design/screens/Landing.dc.html, lengthened 29 Nov 2026). Static:
// no data, no states. It only claims what is built: the question types not built yet say so,
// and the detector numbers are the final run's (docs/results/results.md).

import { type ReactNode, useState } from 'react'
import { Link } from 'react-router'

import {
  Button,
  Card,
  CardHeader,
  DefinitionRows,
  HighlightedCode,
  NumberedList,
  StatRow,
  TestRow,
  Tick,
  Wordmark,
} from '@/components/paper'

const ARROW = (
  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="square">
    <path d="M4 12h15M13 6l6 6-6 6" />
  </svg>
)

// Row B of a lab: seat 14 is selected initially. Each seat's variant follows the seating rule, so no
// neighbour shares one (DESIGN.md, section 8: ((seat × 5 + 8) mod 12) + 1).
const VARIANT_TOPICS: Record<string, string> = {
  '01': 'Merge sort · inversion count',
  '02': 'Insertion sort · shift count',
  '03': 'Selection sort · min-index trace',
  '04': 'QuickSort · Lomuto partition',
  '05': 'Heap sort · sift-down passes',
  '06': 'Bubble sort · swap count',
  '07': 'Counting sort · frequency prefix',
  '08': 'Radix sort · digit bucket pass',
  '09': 'Shell sort · gap sequence',
  '10': 'Binary search · lower bound',
  '11': 'QuickSelect · k-th smallest',
  '12': 'TimSort · run merge boundary',
}

const SEATS = [11, 12, 13, 14, 15, 16, 17, 18, 19].map((seat, index) => {
  const variant = String(((seat * 5 + 8) % 12) + 1).padStart(2, '0')
  return {
    seat,
    variant,
    topic: VARIANT_TOPICS[variant] ?? 'Unique variant',
    row: Math.floor(index / 3),
    col: index % 3,
  }
})
const DEFAULT_SEAT = 14

const NAV = [
  { href: '#inside', label: 'Inside a practical' },
  { href: '#papers', label: 'Papers' },
  { href: '#results', label: 'Results' },
  { href: '#faq', label: 'FAQ' },
]

const STEPS = [
  {
    title: 'Your own variant',
    text: 'Every student gets a different variant of the same question, and neighbouring seats never match.',
  },
  {
    title: 'Checked automatically',
    text: 'Hidden tests run on the work you hand in. Before that you only see the sample tests.',
  },
  {
    title: 'A short spoken viva',
    text: 'Three questions about the code you just handed in, so you show you understand it.',
  },
  {
    title: 'The teacher decides',
    text: 'The copy checker, AI detector and activity log are hints for the teacher, never automatic penalties.',
  },
]

const TYPES: { name: string; check: string; labs: string; ready: boolean }[] = [
  {
    name: 'Code',
    check: 'Hidden tests',
    labs: 'C, C++, Java, Python · DSA, OOP, DAA, OS, Compiler Design, Graphics, Cryptography',
    ready: true,
  },
  { name: 'SQL', check: 'Checked against hidden data', labs: 'DBMS lab', ready: true },
  {
    name: 'Network',
    check: 'Client and server tested together',
    labs: 'TCP/UDP sockets, CRC, Hamming code, sliding window, routing',
    ready: false,
  },
  {
    name: 'Notebook',
    check: 'Scored on a hidden dataset',
    labs: 'ML, Deep Learning, Data Science · accuracy above a threshold',
    ready: false,
  },
  {
    name: 'Hardware simulation',
    check: 'Hidden testbench or emulator checks',
    labs: 'Verilog, 8085 assembly, Octave for signals and DSP',
    ready: false,
  },
  {
    name: 'Upload + rubric',
    check: 'AI suggests a mark, the teacher confirms',
    labs: 'SRS and UML, Packet Tracer, Wireshark, Arduino, web development',
    ready: false,
  },
]

const FAIR = [
  { label: 'Marks', text: 'The teacher confirms every final mark. Nothing is cut automatically.' },
  { label: 'Hints', text: 'Copy matches, the AI detector and activity logs are shown as hints, with the reason next to each one.' },
  { label: 'Viva', text: 'Students explain their own code. It checks understanding, not how fluently they speak.' },
]

// The strip under the hero: facts about one practical, all from how the app works
const AT_A_GLANCE = [
  { label: 'Questions per paper', value: '1–4' },
  { label: 'Viva questions', value: '3' },
  { label: 'Grace after time', value: '15', suffix: 's' },
  { label: 'Automatic penalties', value: '0' },
]

// What goes wrong in a lab practical today, and what VivaBench does about each
const PROBLEMS = [
  {
    problem: 'One question for the whole row',
    detail: 'Neighbours can read each other’s screens, so one good answer spreads along the bench.',
    fix: 'Every seat gets its own variant, and the eight seats around it all differ.',
  },
  {
    problem: 'An AI can write the answer',
    detail: 'A chatbot in another tab writes a lab program in seconds, and the output looks just like a student’s.',
    fix: 'A spoken viva on the student’s own code shows whether they understand what they handed in.',
  },
  {
    problem: 'Sixty vivas, one teacher',
    detail: 'With a full section, the viva shrinks to a question or two, and some students are never asked.',
    fix: 'Every student gets three questions about their own lines, scored, ready for the teacher to check.',
  },
]

// The full check on a MacBook Air, 22 Nov 2026 (Locust, 30 virtual students handing in at once)
const LOAD = [
  { label: 'Virtual students', value: '30' },
  { label: 'Failed requests', value: '0', suffix: 'of 551' },
  { label: 'Median time to a graded answer', value: '2.3', suffix: 's' },
]

// A sample answer and the viva question asked about it (the DSA paper's first question)
const SAMPLE_CODE = `int bubbleSort(vector<int>& a) {
    int swaps = 0;
    for (int i = 0; i + 1 < a.size(); i++)
        for (int j = 0; j + 1 < a.size() - i; j++)
            if (a[j] > a[j + 1]) {
                swap(a[j], a[j + 1]);
                swaps++;
            }
    return swaps;
}`

const SAMPLE_TESTS: { name: string; status: 'pass' | 'fail'; note: string }[] = [
  { name: 'Hidden 1', status: 'pass', note: 'passed · 0.01 s' },
  { name: 'Hidden 2', status: 'pass', note: 'passed · 0.01 s' },
  { name: 'Hidden 3', status: 'pass', note: 'passed · 0.02 s' },
  { name: 'Hidden 4', status: 'fail', note: 'wrong output' },
  { name: 'Hidden 5', status: 'pass', note: 'passed · 0.04 s' },
]

const SAMPLE_SQL = `SELECT d.dept_name, COUNT(e.emp_id) AS headcount
FROM departments d
LEFT JOIN employees e ON e.dept_id = d.id
GROUP BY d.dept_name
HAVING COUNT(e.emp_id) >= 3
ORDER BY headcount DESC;`

const SAMPLE_SQL_TESTS: { name: string; status: 'pass' | 'fail'; note: string }[] = [
  { name: 'Hidden dataset 1', status: 'pass', note: '4 rows matched · 0.01 s' },
  { name: 'Hidden dataset 2', status: 'pass', note: 'empty dept omitted · 0.01 s' },
  { name: 'Hidden dataset 3', status: 'pass', note: 'tie order exact · 0.02 s' },
  { name: 'Hidden dataset 4', status: 'pass', note: 'NULL dept_id ignored · 0.01 s' },
  { name: 'Hidden dataset 5', status: 'pass', note: 'boundary count = 3 · 0.02 s' },
]

const FOR_TEACHERS: ReactNode[] = [
  'Write one base problem and its solution. The AI drafts variants with their own hidden tests, and each one is run before you see it.',
  'Approve a pool of variants. Seats are filled so that no two neighbours get the same one.',
  'Watch the room live: who is coding, who has handed in, who is in the viva.',
  'Review copy matches side by side, with the matching lines highlighted.',
  'Confirm every mark. A change needs a reason, and the student sees it on their marks.',
]

const FOR_STUDENTS: ReactNode[] = [
  'Sign in with your roll number. Your question is waiting at your seat.',
  'Write your answer in C++, Java, Python or C, and run it on the sample tests as often as you like.',
  'Hand in once for the whole paper. The hidden tests run straight after.',
  'Answer three spoken questions about your own code. There are no trick questions about theory.',
  'See your marks, test by test, once the teacher has confirmed them.',
]

const PAPERS = [
  { subject: 'DSA', name: 'Data Structures', questions: ['Sorting', 'Linked list', 'Graph traversal'], lang: 'C++ · Java · Python' },
  { subject: 'OOP', name: 'Object-Oriented Programming', questions: ['Classes and objects', 'Inheritance and polymorphism', 'Exception handling'], lang: 'C++ · Java · Python' },
  { subject: 'DBMS', name: 'Database Systems', questions: ['Joins and grouping', 'Subqueries and aggregates', 'Functional dependencies'], lang: 'SQL · Python' },
  { subject: 'CN', name: 'Computer Networks', questions: ['Error detection', 'Routing algorithms', 'IP addressing and subnetting'], lang: 'C++ · Java · Python' },
  { subject: 'SE', name: 'Software Engineering', questions: ['Unit under test', 'Test-case design', 'Software metrics'], lang: 'C++ · Java · Python' },
  { subject: 'OS', name: 'Operating Systems', questions: ['CPU scheduling', 'Page replacement', 'Deadlock and disk scheduling'], lang: 'C++ · Java · Python · C' },
]

// The final detector run (docs/results/results.md): UniXcoder at the calibrated threshold
const DETECTOR = [
  { label: 'Real student code flagged', value: '2.5', suffix: '%' },
  { label: 'Unseen GPT-4o code caught', value: '78', suffix: '%' },
  { label: 'F1 on the test split', value: '0.90' },
]

// A copy-check pair: two students' answers with the matching lines highlighted
const COPY_A = `def count_vowels(s):
    total = 0
    for ch in s.lower():
        if ch in "aeiou":
            total += 1
    return total`
const COPY_B = `def vowels(text):
    n = 0
    for c in text.lower():
        if c in "aeiou":
            n += 1
    return n`

// A signed marks sheet for a three-question paper: tests per question, then the viva
const MARKS = [
  { label: 'Q.1 · hidden tests', value: '10 / 10' },
  { label: 'Q.2 · hidden tests', value: '8 / 10' },
  { label: 'Q.3 · hidden tests', value: '6 / 10' },
  { label: 'Viva · 3 questions', value: '7 / 10' },
  { label: 'Total', value: '31 / 40' },
]

const FAQ: { q: string; a: string }[] = [
  {
    q: 'Does the AI detector cut marks?',
    a: 'No. Marks come only from the hidden tests and the viva. The detector, the copy checker and the activity log are hints that point the teacher at an answer, with the reason shown. A flagged student gets the same viva as everyone else.',
  },
  {
    q: 'What if a student is nervous or speaks slowly in the viva?',
    a: 'The viva checks whether they understand their own code, not how fluently they speak. Each answer is scored 0 to 2, and the teacher can change any score with a reason.',
  },
  {
    q: 'Can two neighbours copy from each other?',
    a: 'Not easily. Every question has its own pool of variants, and the seating rule makes sure the eight seats around a student all have a different variant, on every question of the paper.',
  },
  {
    q: 'Which labs can use it today?',
    a: 'Any lab where the answer is a program or a SQL query: DSA, OOP, DBMS, Operating Systems, Computer Networks algorithms, Software Engineering testing, and more. Six ready-made papers come with it. Network, notebook, hardware and upload questions are planned.',
  },
  {
    q: 'Can I write my own questions?',
    a: 'Yes. Write a base problem and its solution, add variants by hand or let the AI draft them, and approve the ones you want. A paper can have one to four questions, each with its own marks.',
  },
  {
    q: 'How long does the viva take?',
    a: 'Three questions, two minutes each, so about six minutes. It starts shortly after the student hands in, so nobody waits in a queue for the teacher.',
  },
  {
    q: 'What if the server restarts in the middle of an exam?',
    a: 'Answers are saved as students type, and a hand-in that arrives while code can’t be run waits and is graded as soon as it can. Both were tested by switching parts off mid-exam.',
  },
]

export function LandingPage() {
  const [selectedSeat, setSelectedSeat] = useState(DEFAULT_SEAT)
  const [previewTab, setPreviewTab] = useState<'code' | 'sql'>('code')

  const activeSeat = SEATS.find((s) => s.seat === selectedSeat) ?? SEATS[3]
  const neighbourCount = SEATS.filter(
    (s) => s.seat !== activeSeat.seat && Math.abs(s.row - activeSeat.row) <= 1 && Math.abs(s.col - activeSeat.col) <= 1,
  ).length

  return (
    <div className="paper min-h-svh bg-paper font-serif text-ink antialiased">
      <div className="mx-auto max-w-[1280px] px-5 sm:px-10">
        <header className="flex flex-wrap items-center gap-x-8 gap-y-4 border-b-[3px] border-double border-ink bg-paper pt-[22px] pb-[18px] md:sticky md:top-0 md:z-20 md:shadow-[16px_0_0_var(--color-paper),-16px_0_0_var(--color-paper)]">
          <Wordmark />
          <div className="flex-[1_1_40px]" />
          <nav aria-label="Main" className="flex flex-wrap items-center gap-x-6 gap-y-1">
            <a href="#how" className="paper-focus paper-nav-link inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink no-underline">
              How it works
            </a>
            {NAV.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="paper-focus paper-nav-link inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink no-underline max-md:hidden"
              >
                {item.label}
              </a>
            ))}
            <Button asChild>
              <Link to="/login">Sign in</Link>
            </Button>
          </nav>
        </header>

        <section aria-label="Introduction" className="flex flex-wrap items-center gap-14 pt-14 pb-20 sm:pt-20 sm:pb-24">
          <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-7">
            <span className="paper-cap">For CS branches · lab practical exams</span>
            <h1 className="m-0 text-[44px] leading-[1.04] font-medium tracking-[-0.03em] text-balance sm:text-[68px] sm:leading-[1.02]">
              A lab practical where every seat gets <i>its own</i> question.
            </h1>
            <p className="m-0 max-w-[560px] text-[20px] leading-normal text-pretty sm:text-[22px]">
              Each student gets a unique variant. Their code is checked on hidden tests, a short spoken viva asks
              about what they wrote, and the teacher always makes the final call.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button asChild>
                <Link to="/login">Sign in to your lab {ARROW}</Link>
              </Button>
              <Button asChild variant="secondary">
                <a href="#how">See how it works</a>
              </Button>
            </div>
          </div>

          <figure className="m-0 flex max-w-[520px] min-w-0 flex-[1_1_420px] flex-col gap-3.5">
            <Card lift="hero">
              <div className="flex justify-between gap-3 border-b-[1.5px] border-ink px-[18px] py-3">
                <span className="font-mono text-sm font-semibold">Lab 3 · seating plan</span>
                <span className="paper-cap">Row B · click a seat</span>
              </div>
              <ul className="m-0 grid list-none grid-cols-3 gap-3 p-[20px]" aria-label="Lab seating plan">
                {SEATS.map(({ seat, variant, row, col }) => {
                  const mine = seat === activeSeat.seat
                  const neighbour =
                    !mine && Math.abs(row - activeSeat.row) <= 1 && Math.abs(col - activeSeat.col) <= 1
                  return (
                    <li key={seat}>
                      <button
                        type="button"
                        aria-pressed={mine}
                        onClick={() => setSelectedSeat(seat)}
                        className={
                          mine
                            ? 'paper-focus flex w-full cursor-pointer flex-col gap-1 border-[1.5px] border-ink bg-highlighter p-3 text-left transition-colors duration-150'
                            : neighbour
                              ? 'paper-focus flex w-full cursor-pointer flex-col gap-1 border border-dashed border-ink/55 bg-sheet-input p-3 text-left transition-colors duration-150 hover:border-ink'
                              : 'paper-focus flex w-full cursor-pointer flex-col gap-1 border border-rule bg-transparent p-3 text-left transition-colors duration-150 hover:border-ink'
                        }
                      >
                        <span className={mine ? 'paper-cap text-ink' : 'paper-cap'}>Seat {seat}</span>
                        <span
                          className={
                            mine
                              ? 'paper-num text-[22px] font-semibold text-ink'
                              : 'paper-num text-[22px] font-medium text-ink'
                          }
                        >
                          V{variant}
                        </span>
                      </button>
                    </li>
                  )
                })}
              </ul>
              <div className="flex flex-wrap items-baseline justify-between gap-2 border-t-[1.5px] border-ink bg-sheet-input px-[18px] py-3">
                <span className="paper-cap text-ink">
                  Seat {activeSeat.seat} · V{activeSeat.variant}
                </span>
                <span className="font-mono text-13 font-medium text-ink-2">{activeSeat.topic}</span>
              </div>
            </Card>
            <figcaption className="text-[17px] text-muted italic">
              Seat {activeSeat.seat} has variant V{activeSeat.variant}. None of its {neighbourCount} neighbours share it.
            </figcaption>
          </figure>
        </section>

        <section aria-label="At a glance" className="pb-20">
          <StatRow stats={AT_A_GLANCE} />
        </section>

        <section aria-labelledby="problem-h" className="border-t-[1.5px] border-ink pt-16 pb-20">
          <SectionHead id="problem-h" title="Why lab practicals need fixing" label="Three problems, three answers" />
          <ul className="m-0 grid list-none gap-6 p-0 lg:grid-cols-3">
            {PROBLEMS.map((item) => (
              <li key={item.problem}>
                <Card lift="subtle" className="flex h-full flex-col">
                  <div className="flex flex-col gap-2.5 px-6 pt-6 pb-5">
                    <span className="paper-cap">The problem</span>
                    <h3 className="m-0 text-2xl leading-tight font-semibold">{item.problem}</h3>
                    <p className="m-0 text-lg leading-[1.55] text-pretty text-ink-2">{item.detail}</p>
                  </div>
                  <div className="mt-auto flex flex-col gap-2.5 border-t-[3px] border-double border-ink px-6 pt-5 pb-6">
                    <span className="paper-cap text-ink">What VivaBench does</span>
                    <p className="m-0 text-lg leading-[1.55] text-pretty">{item.fix}</p>
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        </section>

        <section id="how" aria-labelledby="how-h" className="scroll-mt-6 md:scroll-mt-28 border-t-[1.5px] border-ink pt-16 pb-20">
          <SectionHead id="how-h" title="How a practical runs" label="Four steps, about two hours" />
          <ol className="m-0 grid list-none grid-cols-[repeat(auto-fit,minmax(min(260px,100%),1fr))] border-t border-rule p-0">
            {STEPS.map((step, i) => (
              <li key={step.title} className="flex flex-col gap-3 border-b border-rule py-7 pr-7">
                <span aria-hidden="true" className="text-[52px] leading-none font-medium italic">
                  {['i', 'ii', 'iii', 'iv'][i]}.
                </span>
                <h3 className="m-0 text-2xl font-semibold">{step.title}</h3>
                <p className="m-0 text-lg leading-[1.55] text-pretty">{step.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="inside" aria-labelledby="inside-h" className="scroll-mt-6 md:scroll-mt-28 border-t-[1.5px] border-ink pt-16 pb-20">
          <div className="mb-10 flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
            <div className="flex flex-col gap-2">
              <span className="paper-cap">What a student hands in, and what happens next</span>
              <h2 id="inside-h" className="m-0 text-[34px] leading-[1.1] font-medium tracking-[-0.02em] sm:text-[42px]">
                Inside a practical
              </h2>
            </div>
            <div
              role="tablist"
              aria-label="Practical format preview"
              className="inline-flex border-[1.5px] border-ink bg-sheet"
            >
              {(
                [
                  { id: 'code', label: 'Code · C++' },
                  { id: 'sql', label: 'SQL · DBMS' },
                ] as const
              ).map((tab) => {
                const active = previewTab === tab.id
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setPreviewTab(tab.id)}
                    className={
                      active
                        ? 'paper-focus min-h-11 cursor-pointer bg-ink px-4 font-mono text-13 font-semibold text-sheet first:border-r-[1.5px] first:border-ink'
                        : 'paper-focus min-h-11 cursor-pointer bg-transparent px-4 font-mono text-13 font-semibold text-ink hover:bg-sheet-input first:border-r-[1.5px] first:border-ink'
                    }
                  >
                    {tab.label}
                  </button>
                )
              })}
            </div>
          </div>

          {previewTab === 'code' ? (
            <div className="grid gap-10 lg:grid-cols-2">
              <div className="flex min-w-0 flex-col gap-4">
                <Card>
                  <CardHeader title="Hidden tests" aside={<span className="paper-cap">Example · after hand-in</span>} />
                  <div>
                    {SAMPLE_TESTS.map((t) => (
                      <TestRow key={t.name} audience="student" status={t.status} name={t.name} note={t.note} />
                    ))}
                    <div className="flex items-baseline justify-between gap-3 px-5 py-4">
                      <span className="paper-cap text-ink">Passed</span>
                      <span className="font-mono text-[22px] font-semibold tabular-nums">4 / 5</span>
                    </div>
                  </div>
                </Card>
                <p className="m-0 text-[17px] text-muted italic">
                  Before hand-in a student only sees the sample tests. The hidden ones decide the test marks.
                </p>
              </div>
              <div className="flex min-w-0 flex-col gap-4">
                <Card>
                  <CardHeader title="Viva" aside={<span className="paper-cap">Question 2 of 3</span>} />
                  <HighlightedCode code={SAMPLE_CODE} highlight={[7]} label="The student's handed-in answer, line 7 highlighted" />
                  <div className="border-t-[1.5px] border-ink px-5 py-5">
                    <p className="m-0 text-xl leading-normal text-pretty">
                      “On line 7 you count a swap. For the input <span className="font-mono text-[17px]">3 2 1</span>,
                      what does your function return, and why?”
                    </p>
                  </div>
                </Card>
                <p className="m-0 text-[17px] text-muted italic">
                  An example. Asked out loud about the student’s own code, answered by voice, scored 0 to 2.
                </p>
              </div>
            </div>
          ) : (
            <div className="grid gap-10 lg:grid-cols-2">
              <div className="flex min-w-0 flex-col gap-4">
                <Card>
                  <CardHeader title="Hidden datasets" aside={<span className="paper-cap">DBMS · SQLite runner</span>} />
                  <div>
                    {SAMPLE_SQL_TESTS.map((t) => (
                      <TestRow key={t.name} audience="student" status={t.status} name={t.name} note={t.note} />
                    ))}
                    <div className="flex items-baseline justify-between gap-3 px-5 py-4">
                      <span className="paper-cap text-ink">Passed</span>
                      <span className="font-mono text-[22px] font-semibold tabular-nums">5 / 5</span>
                    </div>
                  </div>
                </Card>
                <p className="m-0 text-[17px] text-muted italic">
                  Queries run in an isolated SQLite sandbox against hidden edge-case tables, never just the sample rows.
                </p>
              </div>
              <div className="flex min-w-0 flex-col gap-4">
                <Card>
                  <CardHeader title="SQL viva" aside={<span className="paper-cap">Question 1 of 3</span>} />
                  <HighlightedCode code={SAMPLE_SQL} highlight={[5]} label="The student's SQL query, line 5 highlighted" />
                  <div className="border-t-[1.5px] border-ink px-5 py-5">
                    <p className="m-0 text-xl leading-normal text-pretty">
                      “Line 5 filters with <span className="font-mono text-[17px]">HAVING</span> instead of{' '}
                      <span className="font-mono text-[17px]">WHERE</span>. What happens if you move that check into{' '}
                      <span className="font-mono text-[17px]">WHERE</span>?”
                    </p>
                  </div>
                </Card>
                <p className="m-0 text-[17px] text-muted italic">
                  Questions target the exact joins, aggregates, and clauses the student wrote—never raw table DDL.
                </p>
              </div>
            </div>
          )}
        </section>

        <section aria-labelledby="who-h" className="border-t-[1.5px] border-ink pt-16 pb-20">
          <h2 id="who-h" className="sr-only">
            For teachers and students
          </h2>
          <div className="grid gap-10 lg:grid-cols-2">
            <Card lift="subtle">
              <CardHeader title="For teachers" rule="double" aside={<span className="paper-cap">Set, watch, confirm</span>} />
              <div className="px-5 pt-5 pb-3">
                <NumberedList items={FOR_TEACHERS} />
              </div>
            </Card>
            <Card lift="subtle">
              <CardHeader title="For students" rule="double" aside={<span className="paper-cap">Code, explain, done</span>} />
              <div className="px-5 pt-5 pb-3">
                <NumberedList items={FOR_STUDENTS} />
              </div>
            </Card>
          </div>
        </section>

        <section id="types" aria-labelledby="types-h" className="scroll-mt-6 md:scroll-mt-28 border-t-[1.5px] border-ink pt-16 pb-20">
          <SectionHead id="types-h" title="Kinds of lab question" label="Code and SQL today, more to come" />
          <Card lift="hero">
            <ol className="m-0 list-none p-0">
              {TYPES.filter((type) => type.ready).map((type, i) => (
                <li
                  key={type.name}
                  className="flex flex-wrap items-baseline gap-x-7 gap-y-2 border-b border-rule-soft px-[26px] py-[22px] last:border-b-0"
                >
                  <span className="w-7 flex-none font-mono text-sm font-semibold">0{i + 1}</span>
                  <div className="flex min-w-0 flex-[1_1_260px] flex-col gap-0.5">
                    <span className="text-[26px] font-semibold">{type.name}</span>
                    <span className="text-[17px] text-muted italic">{type.check}</span>
                  </div>
                  <span className="min-w-0 flex-[2_1_340px] font-mono text-sm leading-[1.7]">{type.labs}</span>
                </li>
              ))}
            </ol>
          </Card>
          <div className="mt-10 flex flex-col gap-4">
            <span className="paper-cap">Planned next</span>
            <ul className="m-0 grid list-none grid-cols-1 border-t border-rule p-0 sm:grid-cols-2 lg:grid-cols-4">
              {TYPES.filter((type) => !type.ready).map((type) => (
                <li key={type.name} className="flex flex-col gap-1 border-b border-rule py-4 sm:pr-6">
                  <span className="text-xl font-semibold">{type.name}</span>
                  <span className="text-base leading-snug text-muted italic">{type.check}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="papers" aria-labelledby="papers-h" className="scroll-mt-6 md:scroll-mt-28 border-t-[1.5px] border-ink pt-16 pb-20">
          <SectionHead id="papers-h" title="Six papers, ready to set" label="3 questions × 5 hand-written variants each" />
          <ul className="m-0 grid list-none grid-cols-1 gap-6 p-0 sm:grid-cols-2 lg:grid-cols-3">
            {PAPERS.map((paper) => (
              <li key={paper.subject}>
                <Card lift="subtle" className="flex h-full flex-col">
                  <div className="flex items-baseline justify-between gap-3 border-b-[3px] border-double border-ink px-5 py-4">
                    <span className="font-mono text-[22px] font-semibold">{paper.subject}</span>
                    <span className="paper-cap">Lab</span>
                  </div>
                  <div className="flex flex-1 flex-col gap-4 px-5 py-5">
                    <span className="text-xl leading-tight font-semibold">{paper.name}</span>
                    <ol className="m-0 flex list-none flex-col gap-2 p-0">
                      {paper.questions.map((q, i) => (
                        <li key={q} className="flex gap-3 text-[17px] leading-snug">
                          <span className="w-8 flex-none font-mono text-sm font-semibold pt-0.5">Q.{i + 1}</span>
                          {q}
                        </li>
                      ))}
                    </ol>
                    <span className="mt-auto border-t border-rule pt-3 font-mono text-13">{paper.lang}</span>
                  </div>
                </Card>
              </li>
            ))}
          </ul>
          <p className="m-0 mt-8 max-w-[720px] text-lg leading-[1.55] text-pretty">
            Load them with one command and seat a whole section. Or write your own paper of one to four questions, mixing code
            and SQL, each with its own marks.
          </p>
        </section>

        <section aria-labelledby="fair-h" className="flex flex-wrap gap-10 border-t-[1.5px] border-ink pt-16 pb-20">
          <h2 id="fair-h" className="m-0 flex-[1_1_320px] text-[36px] leading-[1.1] font-medium tracking-[-0.02em] sm:text-[44px]">
            Fair to students, <i>in the teacher’s hands.</i>
          </h2>
          <ul className="m-0 flex flex-[2_1_520px] list-none flex-col p-0">
            {FAIR.map((item) => (
              <li key={item.label} className="flex gap-[18px] border-t border-rule py-[18px] last:border-b">
                <span className="paper-cap w-[90px] flex-none pt-[5px] text-ink">{item.label}</span>
                <span className="text-xl leading-normal">{item.text}</span>
              </li>
            ))}
          </ul>
        </section>

        <section id="results" aria-labelledby="results-h" className="scroll-mt-6 md:scroll-mt-28 border-t-[1.5px] border-ink pt-16 pb-20">
          <SectionHead id="results-h" title="Tested, with real numbers" label="Load test · AI detector" />
          <div className="flex flex-col gap-4">
            <span className="paper-cap text-ink">A full section handing in at once</span>
            <StatRow stats={LOAD} />
            <p className="m-0 text-[17px] text-muted italic">
              30 virtual students on one MacBook Air, with real compilers and real hidden tests. Median hand-in: 160 ms.
            </p>
          </div>
          <div className="mt-14 flex flex-col gap-4">
            <span className="paper-cap text-ink">The AI-code detector · final run, calibrated</span>
            <StatRow stats={DETECTOR} />
          </div>
          <div className="mt-10 grid gap-10 lg:grid-cols-[3fr_2fr]">
            <p className="m-0 text-xl leading-normal text-pretty">
              Trained on 32,000 programs, half by people and half by AI models, then tested on code it never saw: real student submissions,
              and GPT-4o code that was kept out of training on purpose. Its threshold is set so that at most 5% of honest
              code is flagged. It beats the two baselines, TF-IDF (F1 0.88) and MOSS-style fingerprints (0.73).
            </p>
            <Card lift="none" className="flex flex-col gap-2.5 p-6">
              <span className="paper-cap text-ink">Where it falls short</span>
              <p className="m-0 text-lg leading-[1.55] text-pretty">
                Human code that an AI only tidied up is caught 9% of the time. That is why the detector is a hint and the
                viva decides.
              </p>
            </Card>
          </div>
        </section>

        <section aria-labelledby="desk-h" className="border-t-[1.5px] border-ink pt-16 pb-20">
          <SectionHead id="desk-h" title="What the teacher sees" label="Hints to look at, marks to sign" />
          <div className="grid gap-10 lg:grid-cols-[3fr_2fr]">
            <div className="flex min-w-0 flex-col gap-4">
              <Card>
                <CardHeader title="Copy check" aside={<span className="paper-cap">Q.2 · seats 21 and 34 · 83% alike</span>} />
                <div className="grid sm:grid-cols-2">
                  <div className="min-w-0 border-rule max-sm:border-b sm:border-r">
                    <span className="paper-cap block px-5 pt-3">Seat 21</span>
                    <HighlightedCode code={COPY_A} highlight={[3, 4, 5]} label="Seat 21's answer, lines 3 to 5 match" />
                  </div>
                  <div className="min-w-0">
                    <span className="paper-cap block px-5 pt-3">Seat 34</span>
                    <HighlightedCode code={COPY_B} highlight={[3, 4, 5]} label="Seat 34's answer, lines 3 to 5 match" />
                  </div>
                </div>
              </Card>
              <p className="m-0 text-[17px] text-muted italic">
                JPlag compares every pair of answers to the same question, even with renamed variables. The teacher looks,
                and both students still take their viva.
              </p>
            </div>
            <div className="flex min-w-0 flex-col gap-4">
              <Card>
                <CardHeader title="Marks sheet" rule="double" aside={<span className="paper-cap">One student · 3 questions</span>} />
                <DefinitionRows rows={MARKS} />
                <div className="flex items-baseline justify-between gap-3 border-t-[1.5px] border-ink px-5 py-4">
                  <span className="paper-cap text-ink">Confirmed by the teacher</span>
                  <Tick label="Confirmed" />
                </div>
              </Card>
              <p className="m-0 text-[17px] text-muted italic">
                Only the hidden tests and the viva give marks. A change needs a written reason.
              </p>
            </div>
          </div>
        </section>

        <section aria-label="Branches" className="flex flex-wrap items-baseline gap-x-7 gap-y-3 border-t-[1.5px] border-ink py-10">
          <span className="paper-cap">Built for</span>
          <span className="flex-[1_1_600px] text-[22px] leading-[1.6]">
            CSE · IT · AI &amp; ML · Data Science · Cyber Security · IoT · CS minor degrees
          </span>
        </section>

        <section id="faq" aria-labelledby="faq-h" className="scroll-mt-6 md:scroll-mt-28 border-t-[1.5px] border-ink pt-16 pb-14">
          <SectionHead id="faq-h" title="Questions teachers ask" label="FAQ" />
          <div className="border-t-[1.5px] border-ink">
            {FAQ.map((item) => (
              <details key={item.q} className="group border-b border-rule">
                <summary className="paper-focus flex min-h-11 cursor-pointer list-none items-baseline justify-between gap-6 py-5 [&::-webkit-details-marker]:hidden">
                  <span className="text-[22px] leading-snug font-semibold text-balance">{item.q}</span>
                  <span aria-hidden="true" className="flex-none font-mono text-2xl leading-none transition-transform group-open:rotate-45">
                    +
                  </span>
                </summary>
                <p className="m-0 max-w-[760px] pb-6 text-lg leading-[1.6] text-pretty">{item.a}</p>
              </details>
            ))}
          </div>
        </section>

        <Card lift="hero" className="mt-6 mb-[72px] flex flex-wrap items-center gap-x-10 gap-y-6 p-8 sm:p-14">
          <div className="flex flex-[1_1_420px] flex-col gap-2.5">
            <h2 className="m-0 text-[40px] leading-[1.1] font-medium tracking-[-0.02em]">Ready for your practical?</h2>
            <p className="m-0 text-[19px] leading-normal text-muted">
              Students sign in with roll number and password. Teachers sign in with college email.
            </p>
          </div>
          <Button asChild>
            <Link to="/login">Sign in to your lab {ARROW}</Link>
          </Button>
        </Card>

        <footer className="flex flex-wrap items-center gap-x-7 gap-y-3 border-t-[3px] border-double border-ink pt-[22px] pb-4">
          <span className="text-xl font-semibold">
            Viva<i className="font-medium">Bench</i>
          </span>
          <span className="paper-cap">Fair lab practicals</span>
          <div className="flex-1" />
          <nav aria-label="Footer" className="flex flex-wrap gap-x-6">
            {[{ href: '#how', label: 'How it works' }, ...NAV].map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="paper-focus inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink no-underline"
              >
                {item.label}
              </a>
            ))}
            <Link to="/login" className="paper-focus inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink">
              Sign in
            </Link>
          </nav>
        </footer>
        <p className="m-0 pb-9 text-[15px] text-muted">
          A B.Tech final-year project. Marks come only from hidden tests and the viva; the teacher confirms every one.
        </p>
      </div>
    </div>
  )
}

function SectionHead({ id, title, label }: { id: string; title: string; label: string }) {
  return (
    <div className="mb-10 flex flex-wrap items-baseline gap-x-6 gap-y-2">
      <h2 id={id} className="m-0 text-[36px] leading-[1.1] font-medium tracking-[-0.02em] sm:text-[44px]">
        {title}
      </h2>
      <span className="paper-cap">{label}</span>
    </div>
  )
}
