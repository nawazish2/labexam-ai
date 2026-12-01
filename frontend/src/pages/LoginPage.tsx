// Sign in (docs/design/screens/SignIn.dc.html). Students use a roll number, teachers an email;
// the API takes either in one field. States: empty (button off with a hint), signing in,
// wrong details, too many tries, server unreachable, then on to the user's home page.

import { type FormEvent, useRef, useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'

import { Button, Card, Spinner, TextField, Wordmark } from '@/components/paper'
import { ApiError, type Role } from '@/lib/api'
import { HOME, useMe, useSignIn } from '@/lib/auth'
import { cn } from '@/lib/utils'

/** What went wrong, as a title and a line under it */
function problem(error: Error, student: boolean): { title: string; body: string } {
  if (!(error instanceof ApiError)) {
    return {
      title: "Can't reach the exam server.",
      body: 'Check the Wi-Fi, or ask the invigilator whether the server is running. Then try again.',
    }
  }
  if (error.status === 429) return { title: 'Too many wrong tries.', body: error.message }
  if (error.status >= 500) {
    return { title: 'The server ran into a problem.', body: 'Try again in a moment.' }
  }
  return {
    title: student ? 'That roll number and password don’t match.' : 'That email and password don’t match.',
    body: student
      ? 'Check your roll number and type the password again. After a few wrong tries you’ll have to wait a minute.'
      : 'Check your email and type the password again. After a few wrong tries you’ll have to wait a minute.',
  }
}

export function LoginPage() {
  const me = useMe()
  const signIn = useSignIn()
  const location = useLocation()
  const [role, setRole] = useState<Role>('student')
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [capsLock, setCapsLock] = useState(false)
  const passwordInput = useRef<HTMLInputElement>(null)

  if (me.isPending) return <div className="min-h-svh bg-paper" />
  if (me.data) {
    // Back to the page that sent them here, if it belongs to their role
    const from: unknown = location.state?.from
    const home = HOME[me.data.role]
    const target = typeof from === 'string' && from.startsWith(home) ? from : home
    return <Navigate to={target} replace />
  }

  const student = role === 'student'
  const empty = !login.trim() || !password
  const error = signIn.error ? problem(signIn.error, student) : null

  function pick(next: Role) {
    setRole(next)
    setLogin('')
    signIn.reset()
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (empty || signIn.isPending) return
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

  return (
    <div className="paper min-h-svh bg-paper font-serif text-ink antialiased">
      <div className="mx-auto flex min-h-svh w-full max-w-[1440px] flex-col px-5 pb-10 sm:px-10">
        <header className="flex flex-wrap items-center gap-x-8 gap-y-4 border-b-[3px] border-double border-ink pt-[22px] pb-[18px]">
          <Wordmark to="/" />
          <div className="flex-[1_1_40px]" />
          <Link to="/" className="paper-focus inline-flex min-h-11 items-center font-mono text-sm font-semibold text-ink">
            Back to home
          </Link>
        </header>

        <main className="flex flex-1 flex-wrap items-center justify-center gap-14 py-10 sm:py-14">
          <div className="flex max-w-[460px] flex-[1_1_380px] flex-col gap-[18px]">
            <span className="paper-cap">Sign in</span>
            <h1 className="m-0 text-[44px] leading-[1.04] font-medium tracking-[-0.03em] text-balance sm:text-[56px]">
              Take your seat.
            </h1>
            <p className="m-0 text-xl leading-[1.55] text-pretty text-ink-2">
              Students use the roll number and password your teacher handed out. Teachers use their college email.
            </p>
            <p className="m-0 text-[17px] text-muted italic">Exams need a laptop. On a phone you can see your exams and marks.</p>
          </div>

          <Card lift="hero" className="max-w-[520px] min-w-0 flex-[1_1_440px]" aria-label="Sign in form">
            <div role="tablist" aria-label="I am a" className="grid grid-cols-2 border-b-[1.5px] border-ink">
              {(['student', 'teacher'] as const).map((option) => {
                const on = role === option
                return (
                  <button
                    key={option}
                    type="button"
                    role="tab"
                    aria-selected={on}
                    onClick={() => pick(option)}
                    className={cn(
                      'paper-focus min-h-14 cursor-pointer font-mono text-sm font-semibold first:border-r-[1.5px] first:border-ink',
                      on ? 'bg-ink text-sheet' : 'bg-transparent text-ink hover:bg-sheet-input',
                    )}
                  >
                    {option === 'student' ? 'Student' : 'Teacher'}
                  </button>
                )
              })}
            </div>

            <form onSubmit={handleSubmit} className="flex flex-col gap-[22px] p-6 sm:p-8" noValidate>
              {error && (
                <div role="alert" className="flex items-start gap-3 border-[1.5px] border-red-pen bg-sheet-input px-4 py-3.5">
                  <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="var(--color-red-pen)" strokeWidth="2.2" strokeLinecap="square" className="mt-0.5 flex-none">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M12 7v6M12 16v1" />
                  </svg>
                  <div className="flex flex-col gap-0.5">
                    <span className="text-lg font-semibold text-red-pen">{error.title}</span>
                    <span className="text-[17px] leading-[1.45]">{error.body}</span>
                  </div>
                </div>
              )}

              <TextField
                key={role}
                label={student ? 'Roll number' : 'College email'}
                name="username"
                value={login}
                onChange={(event) => setLogin(event.target.value)}
                autoComplete="username"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                inputMode={student ? 'text' : 'email'}
                type={student ? 'text' : 'email'}
                placeholder={student ? '2323541' : 'name@college.ac.in'}
                className={student ? 'font-mono tracking-[0.08em]' : undefined}
                hint={student ? 'As on your admit card.' : undefined}
                autoFocus
              />
              <TextField
                ref={passwordInput}
                label="Password"
                name="password"
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="current-password"
                onKeyDown={(event) => setCapsLock(event.getModifierState('CapsLock'))}
                onKeyUp={(event) => setCapsLock(event.getModifierState('CapsLock'))}
                onBlur={() => setCapsLock(false)}
                hint={
                  capsLock
                    ? 'Caps Lock is on. Passwords care about capital letters.'
                    : student
                      ? 'Lost it? Ask your teacher to print a new one.'
                      : 'Forgot it? Whoever runs the exam server can reset it.'
                }
              />

              <div className="flex flex-col gap-2">
                <Button type="submit" size="lg" className="w-full" disabled={empty || signIn.isPending} aria-describedby="submit-hint">
                  {signIn.isPending ? (
                    <>
                      <Spinner className="size-4 border-2 border-sheet border-r-transparent" />
                      Signing in…
                    </>
                  ) : (
                    'Sign in'
                  )}
                </Button>
                {empty && !signIn.isPending && (
                  <span id="submit-hint" className="text-center text-[15px] text-muted">
                    {student ? 'Enter your roll number and password.' : 'Enter your email and password.'}
                  </span>
                )}
              </div>
            </form>
          </Card>
        </main>
      </div>
    </div>
  )
}
