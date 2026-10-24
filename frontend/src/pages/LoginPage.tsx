import { type FormEvent, useRef, useState } from 'react'
import { Navigate, useLocation } from 'react-router'

import { Logo } from '@/components/Logo'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError } from '@/lib/api'
import { HOME, useMe, useSignIn } from '@/lib/auth'

const STEPS = [
  ['A unique question', 'Neighbouring seats never get the same variant.'],
  ['Hidden tests', 'C++, Java and Python run in a locked-down sandbox.'],
  ['A viva on your own code', 'Three short questions, answered out loud or typed.'],
]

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

  return (
    <div className="grid min-h-svh bg-muted/40 lg:grid-cols-[11fr_10fr]">
      <section className="hidden flex-col justify-between gap-12 bg-teal-950 px-[clamp(1.5rem,6vw,5.5rem)] py-14 text-teal-50 lg:flex">
        <div className="flex items-center gap-2.5">
          <Logo onDark className="size-8" />
          <span className="text-lg font-semibold tracking-tight">LabExam AI</span>
        </div>
        <div className="max-w-lg">
          <h1 className="text-4xl leading-tight font-semibold tracking-tight xl:text-5xl">
            Fair lab practical exams.
          </h1>
          <p className="mt-4 text-lg leading-relaxed text-teal-100">
            Every student gets their own question, the code is marked on hidden tests, and a short
            viva checks that they understand what they wrote.
          </p>
          <ol className="mt-10 grid gap-5">
            {STEPS.map(([title, detail], index) => (
              <li key={title} className="flex items-start gap-3.5">
                <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-teal-900 text-sm font-semibold text-teal-200">
                  {index + 1}
                </span>
                <span>
                  <strong className="block font-semibold">{title}</strong>
                  <span className="text-teal-200/80">{detail}</span>
                </span>
              </li>
            ))}
          </ol>
        </div>
        <p className="text-sm text-teal-200/80">
          The teacher reviews and signs off every final mark.
        </p>
      </section>

      <main className="flex items-center justify-center px-6 py-12">
        <div className="grid w-full max-w-sm gap-6">
          <div className="flex items-center gap-2.5 lg:hidden">
            <Logo />
            <span className="font-semibold tracking-tight">LabExam AI</span>
          </div>
          <div>
            <h2 className="text-2xl font-semibold tracking-tight">Sign in</h2>
            <p className="mt-1.5 text-muted-foreground">
              Students use the roll number and password from their teacher.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="grid gap-4">
            <div className="grid gap-2">
              <Label htmlFor="login">Roll number or email</Label>
              <Input
                id="login"
                name="username"
                value={login}
                onChange={(event) => setLogin(event.target.value)}
                autoComplete="username"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                autoFocus
                required
                aria-invalid={error ? true : undefined}
                className="h-11 bg-background"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="password">Password</Label>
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
                className="h-11 bg-background"
              />
            </div>
            {error && (
              <p id="sign-in-error" role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <Button type="submit" className="h-11 w-full" disabled={signIn.isPending}>
              {signIn.isPending ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>

          <p className="text-sm text-muted-foreground">
            Forgot your password? Ask your teacher to reset it from the Students page.
          </p>
        </div>
      </main>
    </div>
  )
}
