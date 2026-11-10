import { Clock3, Hourglass, Mic, Save, ShieldCheck } from 'lucide-react'

import { Pill } from '@/components/Pill'
import { ExamHeader, Panel } from '@/components/student/StudentChrome'
import { Button } from '@/components/ui/button'
import { LANGUAGE_NAMES, type StudentExam } from '@/lib/student'

const TIPS = [
  [
    Clock3,
    'The clock is the server’s',
    'Your time doesn’t depend on this computer. At the end, your last saved code is handed in for you.',
  ],
  [
    Save,
    'Your work saves every few seconds',
    'If the Wi-Fi drops, keep typing. It saves again when the connection is back.',
  ],
  [
    Mic,
    'Hidden tests and a viva give the marks',
    'After you hand in, three short questions ask about the code you wrote. Answer out loud or type.',
  ],
  [
    ShieldCheck,
    'Pastes and leaving the window are noted',
    'Your teacher sees them as hints. They never change your marks.',
  ],
] as const

/** Before the teacher starts: the question opens by itself when the clock socket says so. */
export function WaitingRoom({ exam, connected }: { exam: StudentExam; connected: boolean }) {
  const languages = exam.languages.map((l) => LANGUAGE_NAMES[l].split(' ')[0]).join(' · ')
  return (
    <div className="flex min-h-svh flex-col lg:h-svh">
      <ExamHeader title={exam.title} seat={exam.seat}>
        {connected ? (
          <Pill tone="green" dot>
            Connected
          </Pill>
        ) : (
          <Pill tone="red" dot>
            Reconnecting…
          </Pill>
        )}
      </ExamHeader>
      <div className="grid min-h-0 grow gap-4 p-4 lg:grid-cols-[minmax(0,1fr)_420px]">
        <Panel className="flex flex-col items-center justify-center gap-[18px] p-8 text-center">
          <div className="relative grid size-[120px] place-items-center" aria-hidden="true">
            {[0, 0.9, 1.8].map((delay) => (
              <i
                key={delay}
                className="absolute inset-0 animate-ring rounded-full border-[1.5px] border-black/15"
                style={{ animationDelay: `${delay}s` }}
              />
            ))}
            <span className="grid size-16 place-items-center rounded-xl bg-ink text-white shadow-[0_12px_30px_-10px_rgb(0_0_0/0.5)]">
              <Hourglass className="size-7" />
            </span>
          </div>
          <h1 className="text-3xl font-semibold tracking-tight">Waiting for your teacher to start</h1>
          <p className="max-w-[480px] text-base text-tx2">
            Your question opens here by itself the moment the exam starts. You don’t need to
            refresh.
          </p>
          <div className="mt-1 flex flex-wrap justify-center gap-2.5">
            <Fact label="Your seat" value={exam.seat} />
            <Fact label="Time once started" value={`${exam.duration_minutes} min`} />
            <Fact label="Languages" value={languages} />
          </div>
          {document.fullscreenEnabled && (
            <Button
              variant="light"
              size="lg"
              className="mt-1.5"
              onClick={() => document.documentElement.requestFullscreen().catch(() => {})}
            >
              Go full screen now
            </Button>
          )}
        </Panel>
        <Panel className="px-6 py-[22px]">
          <h2 className="mb-1.5 text-lg font-semibold tracking-tight">Before you start</h2>
          {TIPS.map(([Icon, title, detail]) => (
            <div key={title} className="flex gap-3.5 border-t border-line py-4 first-of-type:border-t-0">
              <span className="grid size-9 shrink-0 place-items-center rounded-md bg-g1">
                <Icon className="size-4" />
              </span>
              <div className="flex flex-col gap-0.5">
                <b className="text-sm font-semibold">{title}</b>
                <span className="text-13 text-tx2">{detail}</span>
              </div>
            </div>
          ))}
        </Panel>
      </div>
    </div>
  )
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col items-start rounded-lg bg-g1 px-[18px] py-3">
      <span className="text-xs text-tx3">{label}</span>
      <b className="text-xl font-semibold tracking-tight">{value}</b>
    </div>
  )
}
