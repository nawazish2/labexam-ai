import { LogOut } from 'lucide-react'
import type { ReactNode } from 'react'

import { Brand } from '@/components/Logo'
import { Button } from '@/components/ui/button'
import { HOME, useSignOut, useUser } from '@/lib/auth'

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter((part) => /\p{L}/u.test(part))
    .slice(0, 2)
    .map((part) => part.match(/\p{L}/u)![0].toUpperCase())
    .join('')
}

export function AppShell({ children }: { children: ReactNode }) {
  const user = useUser()
  const signOut = useSignOut()

  return (
    <div className="min-h-svh">
      <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4 sm:px-6">
          <Brand to={HOME[user.role]} />
          <div className="ml-auto flex items-center gap-3">
            <div className="hidden text-right leading-tight sm:block">
              <div className="text-sm font-medium">{user.name}</div>
              <div className="text-xs text-muted-foreground">
                {user.roll_no ? (
                  <>
                    Roll <span className="font-mono">{user.roll_no}</span>
                  </>
                ) : (
                  'Teacher'
                )}
              </div>
            </div>
            <span
              aria-hidden="true"
              className="flex size-9 items-center justify-center rounded-full bg-brand-soft text-sm font-semibold text-brand-soft-foreground"
            >
              {initials(user.name)}
            </span>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => signOut.mutate()}
              disabled={signOut.isPending}
              className="text-muted-foreground"
            >
              <LogOut />
              <span className="sr-only sm:not-sr-only">Sign out</span>
            </Button>
          </div>
        </div>
        {signOut.isError && (
          <p role="alert" className="pb-3 text-center text-sm text-destructive">
            Couldn't sign out: {signOut.error.message}. Try again.
          </p>
        )}
      </header>
      <main className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:px-6">{children}</main>
    </div>
  )
}

/** The page title and one line under it, at the top of every signed-in page. */
export function PageIntro({ title, text }: { title: string; text: string }) {
  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-balance sm:text-3xl">{title}</h1>
      <p className="mt-1.5 text-muted-foreground">{text}</p>
    </div>
  )
}
