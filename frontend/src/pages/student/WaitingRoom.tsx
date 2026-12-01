// The waiting room (docs/design/screens/WaitingRoom.dc.html). The paper opens by itself when
// the teacher starts the exam: the clock socket says so. There is no countdown, because exams
// start when the teacher presses Start, not at a set time.

import { useState } from 'react'

import { Button, Card, ErrorBanner, NumberedList, Tick } from '@/components/paper'
import { ExamFrame } from '@/components/student/Paper'
import { canRecord } from '@/lib/recorder'
import { LANGUAGE_NAMES, type StudentExam } from '@/lib/student'

const RULES = [
  'Every question is your own variant. The students next to you have different ones.',
  'You can run the sample tests as often as you like. Hidden tests run after you hand in.',
  'Leaving this window and pasting are noted for your teacher as hints. They never cut marks by themselves.',
  'After you hand in, a short spoken viva asks about your code.',
]

export function WaitingRoom({ exam, connected }: { exam: StudentExam; connected: boolean }) {
  const languages = exam.languages.map((l) => LANGUAGE_NAMES[l].split(' ')[0]).join(', ')
  return (
    <ExamFrame exam={exam}>
      {!connected && (
        <div className="mt-5">
          <ErrorBanner title="Can’t reach the exam server.">
            Your paper opens on its own once the connection is back. You don’t need to refresh.
          </ErrorBanner>
        </div>
      )}
      <main className="flex flex-1 flex-wrap items-start gap-12 pt-10">
        <section aria-label="Waiting room" className="flex min-w-0 flex-[1_1_460px] flex-col gap-[22px]">
          <span className="paper-cap">Waiting room</span>
          <h1 className="m-0 text-[40px] leading-[1.1] font-medium tracking-[-0.025em] text-balance sm:text-[46px]">
            Your paper opens when your teacher starts the exam.
          </h1>
          <div className="flex items-center gap-4 border-y-[1.5px] border-ink py-[22px]" role="status">
            <span className="paper-spinner" aria-hidden="true" />
            <span className="text-[22px]">Waiting for your teacher to start…</span>
          </div>
          <dl className="m-0 flex flex-wrap gap-x-8 gap-y-2 text-[19px]">
            <Fact label="Seat" value={exam.seat} />
            {exam.answers.length > 1 && (
              <Fact label="Questions" value={`${exam.answers.length} · ${exam.test_marks + exam.viva_marks} marks`} />
            )}
            <Fact label="Time" value={`${exam.duration_minutes} minutes once it starts`} />
            <Fact label="Languages" value={languages} />
          </dl>
          <div className="flex flex-col items-start gap-1.5">
            <Button size="lg" disabled>
              Open my paper
            </Button>
            <span className="text-[15px] text-muted">It opens here by itself. You don’t need to refresh.</span>
          </div>
        </section>

        <aside aria-label="Before you start" className="flex max-w-[520px] min-w-0 flex-[1_1_420px] flex-col gap-6">
          <Card>
            <div className="border-b-[1.5px] border-ink px-5 py-3.5">
              <h2 className="m-0 text-[21px] font-semibold">Before you start</h2>
            </div>
            <div className="flex items-center gap-3.5 border-b border-rule-soft px-5 py-4">
              <Tick label="Done" />
              <span className="flex-1 text-lg">Signed in at seat {exam.seat}</span>
            </div>
            {exam.viva_marks > 0 && <MicCheck />}
          </Card>
          <NumberedList items={RULES} />
        </aside>
      </main>
    </ExamFrame>
  )
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline gap-2">
      <dt className="paper-cap">{label}</dt>
      <dd className="m-0">{value}</dd>
    </div>
  )
}

/** Asks for the microphone once, so the viva doesn't stop on a permission prompt later. */
function MicCheck() {
  const [state, setState] = useState<'idle' | 'testing' | 'ok' | 'blocked'>('idle')

  async function test() {
    setState('testing')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      for (const track of stream.getTracks()) track.stop()
      setState('ok')
    } catch {
      setState('blocked')
    }
  }

  if (!canRecord) {
    return (
      <div className="flex items-center gap-3.5 px-5 py-4">
        <span aria-hidden="true" className="m-0.5 size-[18px] flex-none border-[1.5px] border-ink" />
        <span className="text-lg">This page can’t use the microphone, so you’ll type your viva answers.</span>
      </div>
    )
  }
  return (
    <div className="flex flex-wrap items-center gap-x-3.5 gap-y-2.5 px-5 py-4">
      {state === 'ok' ? (
        <Tick label="Done" />
      ) : (
        <span aria-hidden="true" className="m-0.5 size-[18px] flex-none border-[1.5px] border-ink" />
      )}
      <span className="flex-[1_1_180px] text-lg" aria-live="polite">
        {state === 'ok'
          ? 'Microphone works'
          : state === 'blocked'
            ? 'The microphone is blocked. Allow it in the browser, or type your answers in the viva.'
            : 'Test your microphone now, so the viva doesn’t stop to ask. If it fails, you can type.'}
      </span>
      {state !== 'ok' && (
        <Button variant="secondary" size="sm" onClick={test} disabled={state === 'testing'}>
          {state === 'testing' ? 'Testing…' : state === 'blocked' ? 'Try again' : 'Test microphone'}
        </Button>
      )}
    </div>
  )
}
