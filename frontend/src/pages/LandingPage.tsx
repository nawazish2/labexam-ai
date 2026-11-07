import { ArrowDown, ArrowRight, Check, Code2, FileCheck2, Mic, ShieldCheck, Sparkles } from 'lucide-react'
import { Link } from 'react-router'

import { Logo } from '@/components/Logo'

const steps = [
  { number: '01', icon: Sparkles, title: 'A different question at every seat', text: 'Create a problem once and generate variants for your lab. Teachers review and approve questions before the exam.' },
  { number: '02', icon: Code2, title: 'Real code, fairly assessed', text: 'Students write and run code in the browser. Hidden tests check their submission consistently against the same criteria.' },
  { number: '03', icon: Mic, title: 'Understanding has a voice', text: 'A short viva asks students about their own code, giving them a chance to explain the thinking behind their solution.' },
]

export function LandingPage() {
  return (
    <div className="min-h-svh bg-white text-ink">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5 sm:px-10">
        <Link to="/" className="flex items-center gap-2.5 font-semibold tracking-tight"><Logo /> LabExam AI</Link>
        <nav aria-label="Main navigation" className="flex items-center gap-6 text-sm font-medium">
          <a href="#how-it-works" className="hidden text-tx2 hover:text-ink sm:block">How it works</a>
          <a href="#for-teachers" className="hidden text-tx2 hover:text-ink sm:block">For teachers</a>
          <Link to="/login" className="rounded-full bg-ink px-5 py-2.5 text-white transition hover:bg-ink-2">Sign in <span aria-hidden="true">↗</span></Link>
        </nav>
      </header>

      <main>
        <section className="mx-auto grid max-w-7xl items-center gap-14 px-6 pb-20 pt-16 sm:px-10 lg:grid-cols-[1fr_1fr] lg:pb-28 lg:pt-24">
          <div>
            <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-line px-3 py-1.5 text-xs font-semibold text-tx2"><span className="size-2 rounded-full bg-pass" /> BUILT FOR THE LAB</div>
            <h1 className="max-w-[650px] text-5xl font-semibold leading-[1.08] tracking-[-0.045em] sm:text-[64px] lg:text-[72px]">A clearer picture of <span className="text-viva">what students know.</span></h1>
            <p className="mt-7 max-w-[510px] text-lg leading-8 text-tx2">Practical exams that go beyond the final answer. Give every student their own question, assess their code, and hear their understanding in a short viva.</p>
            <div className="mt-9 flex flex-wrap items-center gap-4">
              <Link to="/login" className="inline-flex items-center gap-3 rounded-full bg-ink px-6 py-4 text-sm font-semibold text-white transition hover:bg-ink-2">Get started <ArrowRight className="size-4" /></Link>
              <a href="#how-it-works" className="inline-flex items-center gap-2 px-3 py-4 text-sm font-semibold">Explore how it works <ArrowDown className="size-4" /></a>
            </div>
            <p className="mt-10 text-13 text-tx3">For teachers and students · Runs on your college’s own server</p>
          </div>

          <div className="relative overflow-hidden rounded-2xl bg-g1 p-5 sm:p-8" aria-label="Illustration of a lab exam workflow">
            <div className="mb-8 flex items-center justify-between text-xs font-semibold text-tx3"><span>THE PRACTICAL EXAM, REIMAGINED</span><span>✳</span></div>
            <div className="rounded-xl bg-white p-5 shadow-hero sm:p-7">
              <div className="flex items-center justify-between border-b border-line pb-5"><div><p className="cap">Your workspace</p><p className="mt-1 font-semibold">Programming lab</p></div><span className="rounded-full bg-pass-tint px-3 py-1 text-xs font-semibold text-pass">In progress</span></div>
              <div className="grid gap-5 pt-6 sm:grid-cols-[1fr_1.1fr]">
                <div><p className="cap">Your question</p><h2 className="mt-3 text-xl font-semibold tracking-tight">Find the missing number</h2><p className="mt-2 text-13 leading-6 text-tx2">Write a program to find the missing value in a sequence.</p><span className="mt-5 inline-block rounded-md bg-coding-tint px-2.5 py-1 text-xs font-semibold text-coding">Python</span></div>
                <div className="mono rounded-lg bg-ink p-4 text-xs leading-7 text-white/80"><div className="mb-2 flex gap-1.5"><span className="size-2 rounded-full bg-white/30" /><span className="size-2 rounded-full bg-white/30" /><span className="size-2 rounded-full bg-white/30" /></div><p><span className="text-white/35">01</span> &nbsp;def find_missing(nums):</p><p><span className="text-white/35">02</span> &nbsp;&nbsp;&nbsp; n = len(nums) + 1</p><p><span className="text-white/35">03</span> &nbsp;&nbsp;&nbsp; total = n * (n + 1) // 2</p><p><span className="text-white/35">04</span> &nbsp;&nbsp;&nbsp; return total - sum(nums)</p></div>
              </div>
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-2"><div className="rounded-xl bg-white p-5 shadow-card"><div className="flex items-center gap-2 text-xs font-semibold text-viva"><Mic className="size-4" /> VIVA QUESTION</div><p className="mt-3 text-sm font-semibold leading-6">“Why did you choose this approach?”</p></div><div className="rounded-xl bg-white p-5 shadow-card"><div className="flex items-center justify-between text-xs font-semibold text-tx3"><span>HIDDEN TESTS</span><span className="text-pass">9 / 10</span></div><div className="mt-5 grid grid-cols-10 gap-1">{Array.from({ length: 10 }, (_, i) => <span key={i} className={`h-2 rounded-sm ${i === 9 ? 'bg-line' : 'bg-pass'}`} />)}</div><p className="mt-3 text-xs text-tx3">Illustrative example</p></div></div>
          </div>
        </section>

        <section id="how-it-works" className="scroll-mt-8 bg-g1 px-6 py-20 sm:px-10 sm:py-28">
          <div className="mx-auto max-w-7xl"><div className="grid gap-5 md:grid-cols-2"><p className="cap">A BETTER WAY TO ASSESS</p><div><h2 className="text-4xl font-semibold tracking-tight sm:text-5xl">From question to confidence.</h2><p className="mt-5 max-w-lg text-lg leading-8 text-tx2">A thoughtful workflow for the whole practical exam, from preparation to the final review.</p></div></div>
            <div className="mt-16 grid gap-4 md:grid-cols-3">{steps.map(({ number, icon: Icon, title, text }) => <article key={number} className="flex min-h-[285px] flex-col rounded-xl bg-white p-7"><div className="flex items-center justify-between"><Icon className="size-6 text-viva" /><span className="mono text-xs text-tx3">{number} / 03</span></div><h3 className="mt-auto pt-12 text-xl font-semibold tracking-tight">{title}</h3><p className="mt-3 text-sm leading-6 text-tx2">{text}</p></article>)}</div>
          </div>
        </section>

        <section id="for-teachers" className="mx-auto grid max-w-7xl scroll-mt-8 gap-12 px-6 py-20 sm:px-10 sm:py-28 lg:grid-cols-2 lg:gap-24"><div><p className="cap">TEACHERS STAY IN CONTROL</p><h2 className="mt-5 max-w-lg text-4xl font-semibold tracking-tight sm:text-5xl">Better evidence. Human judgment.</h2><p className="mt-6 max-w-lg text-lg leading-8 text-tx2">See the full picture of each student’s work and make the final call with confidence.</p></div><div className="divide-y divide-line border-y border-line">{[{ icon: FileCheck2, title: 'Marks that reflect the work', text: 'Marks come from hidden tests and the viva. Teachers review and sign off every final mark.' }, { icon: ShieldCheck, title: 'Integrity signals, not penalties', text: 'Copy checks, AI-code detection and activity logs are hints for teacher review. They never deduct marks on their own.' }, { icon: Check, title: 'Designed for your lab', text: 'Run exams on your college’s own server, with support for C++, Java and Python.' }].map(({icon: Icon, title, text}) => <div key={title} className="flex gap-5 py-6"><div className="grid size-10 shrink-0 place-items-center rounded-lg bg-g1"><Icon className="size-5 text-viva" /></div><div><h3 className="font-semibold">{title}</h3><p className="mt-2 text-sm leading-6 text-tx2">{text}</p></div></div>)}</div></section>

        <section className="px-6 pb-6 sm:px-10 sm:pb-10"><div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-8 rounded-2xl bg-ink px-8 py-12 text-white sm:px-14 sm:py-16 md:flex-row md:items-end"><div><p className="cap !text-white/50">READY WHEN YOU ARE</p><h2 className="mt-4 max-w-xl text-4xl font-semibold tracking-tight sm:text-5xl">Make room for real understanding.</h2><p className="mt-5 text-white/65">Sign in to your college’s LabExam AI workspace.</p></div><Link to="/login" className="inline-flex shrink-0 items-center gap-3 rounded-full bg-white px-6 py-4 text-sm font-semibold text-ink transition hover:bg-g1">Sign in <ArrowRight className="size-4" /></Link></div></section>
      </main>
      <footer className="mx-auto flex max-w-7xl flex-col gap-4 px-6 py-8 text-13 text-tx3 sm:flex-row sm:items-center sm:justify-between sm:px-10"><div className="flex items-center gap-2 font-semibold text-ink"><Logo className="size-6" /> LabExam AI</div><p>Made for more meaningful practical exams.</p><a href="#how-it-works" className="hover:text-ink">Back to the top ↑</a></footer>
    </div>
  )
}
