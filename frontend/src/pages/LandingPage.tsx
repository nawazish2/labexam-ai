import {
  ArrowRight,
  BookOpen,
  Check,
  ClipboardCheck,
  Keyboard,
  type LucideIcon,
  Mic,
  Shuffle,
  Terminal,
  WifiOff,
} from 'lucide-react'
import { Link } from 'react-router'

import { Brand } from '@/components/Logo'
import { ProductPreview } from '@/components/ProductPreview'
import { Button } from '@/components/ui/button'
import { HOME, useMe } from '@/lib/auth'
import { cn } from '@/lib/utils'

const STEPS: { icon: LucideIcon; title: string; text: string }[] = [
  {
    icon: Shuffle,
    title: 'A question of their own',
    text: 'The teacher approves 10 to 15 versions of a problem, and neighbouring seats never get the same one.',
  },
  {
    icon: Terminal,
    title: 'Hidden tests mark the code',
    text: 'C++, Java and Python run in a locked-down sandbox, against tests the students never see.',
  },
  {
    icon: Mic,
    title: 'A viva on their own code',
    text: 'Three short questions about the code they just wrote, answered out loud or typed.',
  },
  {
    icon: ClipboardCheck,
    title: 'The teacher signs off',
    text: 'Every mark is reviewed before it is final, and the teacher can change any AI score.',
  },
]

const HINTS = ['AI-style code score', 'Copy similarity', 'Tab switches and pastes']

const TEACHER_POINTS = [
  'Write one problem and get a checked pool of variants',
  'Watch every seat live: coding, tests, viva, done',
  'Review a student on one page: code, tests and viva transcript',
  'Sign off marks in one go, with every change logged',
]

// Seat states for the small seat plan, matching the live view's colours
const STATES = {
  coding: { label: 'Coding', dot: 'bg-blue-500' },
  viva: { label: 'In viva', dot: 'bg-violet-500' },
  done: { label: 'Done', dot: 'bg-emerald-500' },
}
const SEAT_STATES = 'ccvcccccccdccvccccvcccdc'

function SectionHeading({ eyebrow, title, text }: { eyebrow: string; title: string; text: string }) {
  return (
    <div className="mx-auto max-w-2xl text-center">
      <p className="text-sm font-medium text-brand">{eyebrow}</p>
      <h2 className="mt-2 text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
        {title}
      </h2>
      <p className="mt-4 text-pretty text-muted-foreground">{text}</p>
    </div>
  )
}

function SeatPlan() {
  return (
    <div className="rounded-2xl border bg-card p-5 shadow-sm">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-sm">
        <span className="font-medium">Seat plan · Lab 3</span>
        <span className="text-xs text-muted-foreground">No two neighbours share a variant</span>
      </div>
      <div className="mt-4 rounded-md bg-muted py-1 text-center text-xs text-muted-foreground">
        Front of the lab
      </div>
      <div className="mt-3 grid grid-cols-6 gap-2">
        {Array.from(SEAT_STATES).map((code, index) => {
          const row = Math.floor(index / 6)
          const col = index % 6
          const state = STATES[code === 'v' ? 'viva' : code === 'd' ? 'done' : 'coding']
          return (
            <div
              key={index}
              className="relative flex aspect-square flex-col items-center justify-center rounded-lg border bg-background text-xs"
            >
              <span className={cn('absolute top-1.5 right-1.5 size-1.5 rounded-full', state.dot)} />
              <span className="text-[10px] text-muted-foreground">
                {String.fromCharCode(65 + row)}
                {col + 1}
              </span>
              <span className="font-mono font-medium">V{((3 * row + col + 9) % 12) + 1}</span>
            </div>
          )
        })}
      </div>
      <div className="mt-4 flex flex-wrap gap-4 text-xs text-muted-foreground">
        {Object.values(STATES).map((state) => (
          <span key={state.label} className="flex items-center gap-1.5">
            <span className={cn('size-1.5 rounded-full', state.dot)} />
            {state.label}
          </span>
        ))}
      </div>
    </div>
  )
}

export function LandingPage() {
  const me = useMe()
  const cta = me.data
    ? { to: HOME[me.data.role], label: 'Open your dashboard' }
    : { to: '/login', label: 'Sign in' }

  return (
    <div className="min-h-svh">
      <header className="sticky top-0 z-40 border-b border-border/60 bg-background/70 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-6 px-4 sm:px-6">
          <Brand to="/" />
          <nav aria-label="Sections" className="hidden items-center gap-1 text-sm md:flex">
            {[
              ['#how', 'How it works'],
              ['#fair', 'Fairness'],
              ['#teachers', 'For teachers'],
            ].map(([href, label]) => (
              <a
                key={href}
                href={href}
                className="rounded-md px-3 py-1.5 text-muted-foreground transition-colors hover:text-foreground"
              >
                {label}
              </a>
            ))}
          </nav>
          <Button asChild size="sm" className="ml-auto">
            <Link to={cta.to} viewTransition>
              {cta.label}
            </Link>
          </Button>
        </div>
      </header>

      <main>
        <section className="relative isolate overflow-hidden">
          <div aria-hidden="true" className="absolute inset-0 -z-10 backdrop-grid" />
          <div className="mx-auto max-w-6xl px-4 pt-16 pb-14 text-center sm:px-6 sm:pt-24 motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-bottom-2 motion-safe:duration-700">
            <p className="inline-flex items-center gap-2 rounded-full border bg-card/70 px-3 py-1 text-xs font-medium text-muted-foreground shadow-xs backdrop-blur">
              <span className="size-1.5 rounded-full bg-brand" />
              For lab practicals in C++, Java and Python
            </p>
            <h1 className="mx-auto mt-6 max-w-3xl text-4xl leading-[1.05] font-semibold tracking-tight text-balance sm:text-6xl">
              Lab exams that reward <span className="text-brand">understanding</span>.
            </h1>
            <p className="mx-auto mt-6 max-w-2xl text-lg text-pretty text-muted-foreground">
              Every student gets their own version of the problem. Hidden tests mark the code,
              then a short viva checks that they understand what they wrote. The teacher signs off
              every mark.
            </p>
            <div className="mt-9 flex flex-wrap justify-center gap-3">
              <Button asChild size="lg" className="h-11 px-6">
                <Link to={cta.to} viewTransition>
                  {cta.label}
                  <ArrowRight />
                </Link>
              </Button>
              <Button asChild size="lg" variant="outline" className="h-11 px-6">
                <a href="#how">See how it works</a>
              </Button>
            </div>
          </div>
          <div className="mx-auto max-w-5xl px-4 pb-20 sm:px-6 sm:pb-28 motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-bottom-4 motion-safe:duration-1000">
            <ProductPreview />
          </div>
        </section>

        <section id="how" className="scroll-mt-16 border-t bg-card/50 py-20 sm:py-28">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <SectionHeading
              eyebrow="How it works"
              title="From seat to signed-off mark"
              text="One exam, four steps. Students only ever see their own question, and only the hidden tests and the viva give marks."
            />
            <ol className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map(({ icon: Icon, title, text }, index) => (
                <li key={title} className="rounded-2xl border bg-card p-6 shadow-xs">
                  <div className="flex items-center justify-between">
                    <span className="flex size-10 items-center justify-center rounded-xl bg-brand-soft text-brand-soft-foreground">
                      <Icon className="size-5" />
                    </span>
                    <span className="font-mono text-xs text-muted-foreground">0{index + 1}</span>
                  </div>
                  <h3 className="mt-5 font-semibold">{title}</h3>
                  <p className="mt-2 text-sm text-pretty text-muted-foreground">{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="fair" className="scroll-mt-16 py-20 sm:py-28">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <SectionHeading
              eyebrow="Fair by design"
              title="Marks come from what students can show"
              text="Suspicion never costs marks. The detector and the copy checker only tell the teacher where to look."
            />
            <div className="mt-14 grid gap-4 lg:grid-cols-3">
              <div className="flex flex-col justify-between gap-8 rounded-2xl border bg-card p-6 shadow-xs sm:p-8 lg:col-span-2 lg:row-span-2">
                <div>
                  <h3 className="text-xl font-semibold tracking-tight">
                    Only the hidden tests and the viva give marks
                  </h3>
                  <p className="mt-2 max-w-xl text-pretty text-muted-foreground">
                    The AI-code detector, the copy checker and the activity log are hints for the
                    teacher. They are shown in grey and never take marks away.
                  </p>
                </div>
                <div className="grid grid-cols-[1fr_auto_1fr_auto_1fr] items-center gap-2 sm:gap-3">
                  <div className="rounded-xl border bg-background p-3 sm:p-4">
                    <div className="text-xs text-muted-foreground">Hidden tests</div>
                    <div className="mt-1 text-2xl font-semibold tracking-tight">/10</div>
                  </div>
                  <span className="text-center text-muted-foreground">+</span>
                  <div className="rounded-xl border bg-background p-3 sm:p-4">
                    <div className="text-xs text-muted-foreground">Viva</div>
                    <div className="mt-1 text-2xl font-semibold tracking-tight">/10</div>
                  </div>
                  <span className="text-center text-muted-foreground">=</span>
                  <div className="rounded-xl border border-brand/30 bg-brand-soft p-3 text-brand-soft-foreground sm:p-4">
                    <div className="text-xs">Final mark</div>
                    <div className="mt-1 text-2xl font-semibold tracking-tight">/20</div>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="text-muted-foreground">Hints only:</span>
                  {HINTS.map((hint) => (
                    <span
                      key={hint}
                      className="rounded-full border bg-muted px-3 py-1 text-xs text-muted-foreground"
                    >
                      {hint}
                    </span>
                  ))}
                </div>
              </div>
              <FeatureCard
                icon={WifiOff}
                title="Runs on the lab network"
                text="One laptop runs everything, AI models included. No internet and no cloud service during the exam."
              />
              <FeatureCard
                icon={Keyboard}
                title="Never stuck"
                text="If the microphone or the AI model fails, students type their answers and the teacher's own questions take over."
              />
            </div>
          </div>
        </section>

        <section id="teachers" className="scroll-mt-16 border-t bg-card/50 py-20 sm:py-28">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 sm:px-6 lg:grid-cols-2">
            <div>
              <p className="text-sm font-medium text-brand">For teachers</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
                Less checking, more teaching
              </h2>
              <p className="mt-4 text-pretty text-muted-foreground">
                Set the exam up once. LabExam AI hands out the questions, marks the code, runs the
                vivas and points out what needs a second look.
              </p>
              <ul className="mt-8 grid gap-3">
                {TEACHER_POINTS.map((point) => (
                  <li key={point} className="flex gap-3 text-sm">
                    <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-brand-soft text-brand-soft-foreground">
                      <Check className="size-3" />
                    </span>
                    {point}
                  </li>
                ))}
              </ul>
            </div>
            <SeatPlan />
          </div>
        </section>

        <section className="py-20 sm:py-28">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            {/* Deep teal in both light and dark, so the closing call to action reads as the brand */}
            <div className="relative isolate overflow-hidden rounded-3xl bg-teal-950 px-6 py-14 text-center text-teal-50 ring-1 ring-white/10 sm:px-12">
              <div
                aria-hidden="true"
                className="absolute inset-0 -z-10 bg-[radial-gradient(50%_80%_at_50%_0%,color-mix(in_oklch,var(--brand)_45%,transparent),transparent)]"
              />
              <BookOpen className="mx-auto size-8 opacity-80" />
              <h2 className="mx-auto mt-4 max-w-xl text-3xl font-semibold tracking-tight text-balance">
                Ready for the practical?
              </h2>
              <p className="mx-auto mt-3 max-w-md text-pretty text-teal-100/80">
                Sign in with the roll number and password from your teacher.
              </p>
              <Button asChild size="lg" className="mt-8 h-11 bg-white px-6 text-teal-950 hover:bg-teal-50">
                <Link to={cta.to} viewTransition>
                  {cta.label}
                  <ArrowRight />
                </Link>
              </Button>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <Brand to="/" />
          <p>A B.Tech project by Nawazish Khan, Sharanjit Kaur and Shreya Gupta.</p>
        </div>
      </footer>
    </div>
  )
}

function FeatureCard({ icon: Icon, title, text }: { icon: LucideIcon; title: string; text: string }) {
  return (
    <div className="rounded-2xl border bg-card p-6 shadow-xs">
      <span className="flex size-10 items-center justify-center rounded-xl bg-brand-soft text-brand-soft-foreground">
        <Icon className="size-5" />
      </span>
      <h3 className="mt-5 font-semibold">{title}</h3>
      <p className="mt-2 text-sm text-pretty text-muted-foreground">{text}</p>
    </div>
  )
}
