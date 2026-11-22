// The public front page (docs/design/screens/Landing.dc.html). Static: no data, no states.
// It only claims what is built: the question types not built yet say so.

import { Link } from 'react-router'

import { Button, Card, Wordmark } from '@/components/paper'

const ARROW = (
  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="square">
    <path d="M4 12h15M13 6l6 6-6 6" />
  </svg>
)

// Row B of a lab: seat 14 is "you". Each seat's variant follows the seating rule, so no
// neighbour shares one (DESIGN.md, section 8: ((seat × 5 + 8) mod 12) + 1).
const SEATS = [11, 12, 13, 14, 15, 16, 17, 18, 19].map((seat) => ({
  seat,
  variant: String(((seat * 5 + 8) % 12) + 1).padStart(2, '0'),
}))
const MY_SEAT = 14
const MY_VARIANT = SEATS.find((s) => s.seat === MY_SEAT)?.variant

const STEPS = [
  {
    title: 'Your own variant',
    text: 'Every student gets a different version of the same question, and neighbouring seats never match.',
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

export function LandingPage() {
  return (
    <div className="paper min-h-svh bg-paper font-serif text-ink antialiased">
      <div className="mx-auto max-w-[1280px] px-5 sm:px-10">
        <header className="flex flex-wrap items-center gap-x-8 gap-y-4 border-b-[3px] border-double border-ink pt-[22px] pb-[18px]">
          <Wordmark />
          <div className="flex-[1_1_40px]" />
          <nav aria-label="Main" className="flex flex-wrap items-center gap-x-6 gap-y-1">
            <a href="#how" className="paper-focus inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink no-underline">
              How it works
            </a>
            <a href="#types" className="paper-focus inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink no-underline">
              Question types
            </a>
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
                <span className="paper-cap">Row B</span>
              </div>
              <ul className="m-0 grid list-none grid-cols-3 gap-3.5 p-[22px]">
                {SEATS.map(({ seat, variant }) => {
                  const mine = seat === MY_SEAT
                  return (
                    <li
                      key={seat}
                      className={
                        mine
                          ? 'flex flex-col gap-1 border-[1.5px] border-ink bg-highlighter p-3'
                          : 'flex flex-col gap-1 border border-rule p-3'
                      }
                    >
                      <span className={mine ? 'paper-cap text-ink' : 'paper-cap'}>Seat {seat}</span>
                      <span className={mine ? 'font-mono text-[22px] font-semibold' : 'font-mono text-[22px] font-medium'}>
                        V{variant}
                      </span>
                    </li>
                  )
                })}
              </ul>
            </Card>
            <figcaption className="text-[17px] text-muted italic">
              Seat {MY_SEAT} has variant {MY_VARIANT}. None of its neighbours share it.
            </figcaption>
          </figure>
        </section>

        <section id="how" aria-labelledby="how-h" className="scroll-mt-6 border-t-[1.5px] border-ink pt-16 pb-20">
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

        <section id="types" aria-labelledby="types-h" className="scroll-mt-6 border-t-[1.5px] border-ink pt-16 pb-20">
          <SectionHead id="types-h" title="Kinds of lab question" label="Code and SQL today, more to come" />
          <Card lift="hero">
            <ol className="m-0 list-none p-0">
              {TYPES.map((type, i) => (
                <li
                  key={type.name}
                  className="flex flex-wrap items-baseline gap-x-7 gap-y-2 border-b border-rule-soft px-[26px] py-[22px] last:border-b-0"
                >
                  <span className="w-7 flex-none font-mono text-sm font-semibold">0{i + 1}</span>
                  <div className="flex min-w-0 flex-[1_1_260px] flex-col gap-0.5">
                    <span className="flex flex-wrap items-baseline gap-x-3 text-[26px] font-semibold">
                      {type.name}
                      {!type.ready && <span className="paper-cap">Planned</span>}
                    </span>
                    <span className="text-[17px] text-muted italic">{type.check}</span>
                  </div>
                  <span className="min-w-0 flex-[2_1_340px] font-mono text-sm leading-[1.7]">{type.labs}</span>
                </li>
              ))}
            </ol>
          </Card>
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

        <section aria-label="Branches" className="flex flex-wrap items-baseline gap-x-7 gap-y-3 border-t-[1.5px] border-ink py-10">
          <span className="paper-cap">Built for</span>
          <span className="flex-[1_1_600px] text-[22px] leading-[1.6]">
            CSE · IT · AI &amp; ML · Data Science · Cyber Security · IoT · CS minor degrees
          </span>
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

        <footer className="flex flex-wrap items-center gap-x-7 gap-y-3 border-t-[3px] border-double border-ink pt-[22px] pb-9">
          <span className="text-xl font-semibold">
            LabExam <i className="font-medium">AI</i>
          </span>
          <span className="paper-cap">Fair lab practicals</span>
          <div className="flex-1" />
          <Link to="/login" className="paper-focus inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink">
            Sign in
          </Link>
        </footer>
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
