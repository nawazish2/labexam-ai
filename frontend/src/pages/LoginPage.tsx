import { ArrowLeft, Eye, EyeOff } from 'lucide-react'
import { type FormEvent, useRef, useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'

import { Brand } from '@/components/Logo'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError } from '@/lib/api'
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
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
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
    <div className="relative isolate flex min-h-svh flex-col">
      <div aria-hidden="true" className="absolute inset-0 -z-10 backdrop-grid" />
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-4 sm:px-6">
        <Brand to="/" />
        <Button asChild variant="ghost" size="sm" className="text-muted-foreground">
          <Link to="/" viewTransition>
            <ArrowLeft />
            Home
          </Link>
        </Button>
      </header>

      {/* Top-aligned on phones, so the keyboard never covers the Sign in button */}
      <main className="flex flex-1 items-start justify-center px-4 pt-6 pb-16 sm:items-center sm:pt-0">
        <div className="w-full max-w-sm">
          <div className="rounded-2xl border bg-card/90 p-6 shadow-xl shadow-foreground/5 backdrop-blur sm:p-8">
            <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
            <p className="mt-1.5 text-sm text-pretty text-muted-foreground">
              Students use their roll number and the password from their teacher.
            </p>

            <form onSubmit={handleSubmit} className="mt-6 grid gap-4">
              <div className="grid gap-2">
                <Label htmlFor="username">Roll number or email</Label>
                <Input
                  id="username"
                  name="username"
                  value={login}
                  onChange={(event) => setLogin(event.target.value)}
                  autoComplete="username"
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  enterKeyHint="next"
                  autoFocus
                  required
                  aria-invalid={error ? true : undefined}
                  className="h-11 bg-background"
                />
              </div>
              <div className="grid gap-2">
                <Label htmlFor="current-password">Password</Label>
                <div className="relative">
                  <Input
                    id="current-password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    ref={passwordInput}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    autoComplete="current-password"
                    enterKeyHint="go"
                    required
                    aria-invalid={error ? true : undefined}
                    aria-describedby={error ? 'sign-in-error' : undefined}
                    className="h-11 bg-background pr-11"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((shown) => !shown)}
                    aria-label="Show password"
                    aria-pressed={showPassword}
                    className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-md text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50"
                  >
                    {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </button>
                </div>
              </div>
              {error && (
                <p id="sign-in-error" role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <Button type="submit" className="mt-1 h-11 w-full" disabled={signIn.isPending}>
                {signIn.isPending ? 'Signing in…' : 'Sign in'}
              </Button>
            </form>
          </div>
          <p className="mt-6 text-center text-sm text-pretty text-muted-foreground">
            Forgot your password? Ask your teacher to reset it.
          </p>
        </div>
      </main>
    </div>
  )
}
