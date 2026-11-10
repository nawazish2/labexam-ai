import { type FormEvent, useRef, useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'

import { ArrowRight, Info } from 'lucide-react'

import { Logo } from '@/components/Logo'
import { QuestionPapers } from '@/components/QuestionPapers'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError, type Role } from '@/lib/api'
import { HOME, useMe, useSignIn } from '@/lib/auth'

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
        <Link to="/" className="flex items-center gap-2.5 self-start">
          <Logo />
          <span className="text-base font-semibold tracking-tight">LabExam AI</span>
        </Link>
        <main className="mx-auto my-auto flex w-full max-w-[380px] flex-col gap-[22px] py-12">
          <div className="flex flex-col gap-2">
            <h1 className="text-4xl font-semibold">Sign in</h1>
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
        <div className="flex h-full min-h-[760px] flex-col overflow-hidden rounded-xl bg-g1 px-14 pt-16">
          <span className="cap">Lab practicals · C++ · Java · Python</span>
          <h2 className="mt-5 text-[52px] leading-[1.04] font-semibold tracking-[-0.045em]">
            <span className="block">Same exam.</span>
            <span className="block text-pen">A different question</span>
            <span className="block">at every seat.</span>
          </h2>
          <p className="mt-6 max-w-[470px] text-lg text-tx2">
            Then a short viva on your own code shows what you understand. Hints never cost you
            marks.
          </p>
          <div className="lx mx-auto mt-auto translate-y-12 !overflow-visible !bg-transparent">
            <QuestionPapers />
          </div>
        </div>
      </div>
    </div>
  )
}
