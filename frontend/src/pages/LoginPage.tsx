import { type FormEvent, useRef, useState } from 'react'
import { Navigate, useLocation } from 'react-router'

import { ArrowRight, Info } from 'lucide-react'

import { Logo } from '@/components/Logo'
import { Pill } from '@/components/Pill'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError, type Role } from '@/lib/api'
import { HOME, useMe, useSignIn } from '@/lib/auth'
import { cn } from '@/lib/utils'

// The art beside the form: a seat plan where neighbours differ, a viva question, hidden tests
const SEATS = ['10', '11', '12', '01', '02', '03', '01', '02', '03', '04', '05', '06', '04', '05', '06', '07', '08', '09']
const WAVE = [30, 55, 80, 45, 95, 60, 35, 70, 100, 50, 75, 40, 85, 55, 30, 65, 90, 45, 25, 60, 35, 50]

function problem(error: Error): string {
  if (error instanceof ApiError) {
    return error.status >= 500
      ? 'The server ran into a problem. Try again in a moment.'
      : error.message
  }
  return "Can't reach the server. Check that it is running, then try again."
}

export function LoginPage() {
  const me = useMe()
  const signIn = useSignIn()
  const location = useLocation()
  const [role, setRole] = useState<Role>('student')
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const passwordInput = useRef<HTMLInputElement>(null)

  if (me.isPending) return null
  if (me.data) {
    // Back to the page that sent them here, if it belongs to their role
    const from: unknown = location.state?.from
    const home = HOME[me.data.role]
    const target = typeof from === 'string' && from.startsWith(home) ? from : home
    return <Navigate to={target} replace />
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    signIn.mutate(
      { login: login.trim(), password },
      {
        onError: () => {
          setPassword('')
          passwordInput.current?.focus()
        },
      },
    )
  }

  const error = signIn.error ? problem(signIn.error) : null

  const student = role === 'student'

  return (
    <div className="grid min-h-svh bg-white lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <div className="flex items-center gap-2.5">
          <Logo />
          <span className="text-base font-semibold tracking-tight">LabExam AI</span>
        </div>
        <main className="mx-auto my-auto flex w-full max-w-[380px] flex-col gap-[22px] py-12">
          <div className="flex flex-col gap-2">
            <h1 className="text-3xl font-semibold tracking-tight">Sign in</h1>
            <p className="text-base text-tx2">
              {student
                ? 'Use the roll number and password your teacher gave you.'
                : 'Use your college email and password.'}
            </p>
          </div>
          <div role="tablist" aria-label="I am a" className="grid grid-cols-2 rounded-lg bg-g1 p-1">
            {(['student', 'teacher'] as const).map((option) => (
              <button
                key={option}
                type="button"
                role="tab"
                aria-selected={role === option}
                onClick={() => {
                  setRole(option)
                  signIn.reset()
                }}
                className={
                  role === option
                    ? 'h-9 cursor-pointer rounded-md bg-white text-sm font-semibold shadow-[0_1px_3px_rgb(0_0_0/0.1),0_0_0_0.5px_rgb(0_0_0/0.05)]'
                    : 'h-9 cursor-pointer rounded-md text-sm font-medium text-tx2'
                }
              >
                {option === 'student' ? 'Student' : 'Teacher'}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="flex flex-col gap-[18px]">
            <div className="flex flex-col gap-[7px]">
              <Label htmlFor="login" className="text-13 font-semibold">
                {student ? 'Roll number' : 'Email'}
              </Label>
              <Input
                id="login"
                name="username"
                value={login}
                onChange={(event) => setLogin(event.target.value)}
                autoComplete="username"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                inputMode={student ? 'text' : 'email'}
                autoFocus
                required
                aria-invalid={error ? true : undefined}
              />
            </div>
            <div className="flex flex-col gap-[7px]">
              <Label htmlFor="password" className="text-13 font-semibold">
                Password
              </Label>
              <Input
                id="password"
                name="password"
                type="password"
                ref={passwordInput}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="current-password"
                required
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? 'sign-in-error' : undefined}
              />
            </div>
            {error && (
              <p id="sign-in-error" role="alert" className="text-13 text-fail">
                {error}
              </p>
            )}
            <Button type="submit" size="lg" className="w-full" disabled={signIn.isPending}>
              {signIn.isPending ? 'Signing in…' : 'Sign in'}
              {!signIn.isPending && <ArrowRight />}
            </Button>
          </form>

          <div className="flex items-start gap-2.5 rounded-lg bg-g1 px-3.5 py-3 text-13 text-tx2">
            <Info className="mt-0.5 size-4 shrink-0" />
            <span>
              {student
                ? 'Forgot your password? Your teacher can reset it in a few seconds.'
                : 'Teacher accounts are made on the server. Ask whoever runs it to reset yours.'}
            </span>
          </div>
        </main>
        <p className="text-13 text-tx3">LabExam AI · runs on your college’s own server</p>
      </div>

      <div className="hidden p-4 lg:block" aria-hidden="true">
        <div className="relative h-full min-h-[760px] overflow-hidden rounded-2xl bg-g1">
          <div className="absolute inset-x-14 top-16 flex flex-col gap-3.5">
            <span className="text-sm font-semibold text-tx3">For C++, Java and Python labs</span>
            <h2 className="max-w-[520px] text-5xl font-semibold tracking-tight">
              Every seat gets its own question.
            </h2>
            <p className="max-w-[470px] text-lg text-ink-2">
              Then a short viva on your own code shows what you really understand. Hints never
              cost you marks.
            </p>
          </div>
          <Glass className="top-[360px] left-14 w-[360px]">
            <div className="mb-3 flex items-center justify-between">
              <span className="cap">Lab 3 · seat plan</span>
              <Pill tone="teal" className="h-[22px]">
                8 / 8 differ
              </Pill>
            </div>
            <div className="grid grid-cols-6 gap-1.5">
              {SEATS.map((seat, i) => (
                <i
                  key={i}
                  className={
                    i === 15
                      ? 'mono grid h-[30px] place-items-center rounded-md bg-ink text-cap font-semibold text-white not-italic'
                      : 'mono grid h-[30px] place-items-center rounded-md bg-white text-cap font-semibold text-black/50 not-italic'
                  }
                >
                  {seat}
                </i>
              ))}
            </div>
          </Glass>
          <Glass className="top-[520px] right-14 w-[330px]">
            <div className="flex items-center gap-2">
              <span className="size-[7px] rounded-full bg-viva" />
              <span className="cap text-[#2d5f6b]">Viva · question 2 of 3</span>
            </div>
            <p className="mt-2.5 text-base font-semibold tracking-snug">
              “What would go wrong if you removed the sort on line 11?”
            </p>
            <div className="mt-3 flex h-[30px] items-center gap-[3px]">
              {WAVE.map((height, i) => (
                <i key={i} className="flex-1 rounded-[2px] bg-viva" style={{ height: `${height}%` }} />
              ))}
            </div>
          </Glass>
          <Glass className="bottom-16 left-[120px] w-[280px] px-[18px] py-3.5">
            <div className="flex items-baseline justify-between">
              <span className="cap">Hidden tests</span>
              <span className="font-semibold">9 / 10</span>
            </div>
            <div className="mt-[9px] grid grid-cols-10 gap-[3px]">
              {Array.from({ length: 10 }, (_, i) => (
                <i key={i} className={i === 6 ? 'h-1.5 rounded-[2px] bg-line' : 'h-1.5 rounded-[2px] bg-pass'} />
              ))}
            </div>
          </Glass>
        </div>
      </div>
    </div>
  )
}

function Glass({ className, children }: { className: string; children: React.ReactNode }) {
  return (
    <div
      className={cn(
        'absolute rounded-xl bg-white/78 px-5 py-[18px] shadow-[0_0_0_1px_rgb(255_255_255/0.6),0_24px_50px_-18px_rgb(15_23_42/0.35)] backdrop-blur-[18px]',
        className,
      )}
    >
      {children}
    </div>
  )
}
