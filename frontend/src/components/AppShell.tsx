import { LogOut } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { Logo } from '@/components/Logo'
import { Button } from '@/components/ui/button'
import { HOME, useSignOut, useUser } from '@/lib/auth'

export function AppShell({ children }: { children: ReactNode }) {
  const user = useUser()
  const signOut = useSignOut()

  return (
    <div className="min-h-svh bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between gap-4 px-4">
          <Link to={HOME[user.role]} className="flex items-center gap-2.5">
            <Logo />
            <span className="font-semibold tracking-tight">LabExam AI</span>
          </Link>
          <div className="flex items-center gap-3">
            <div className="text-right leading-tight">
              <div className="text-sm font-medium">{user.name}</div>
              <div className="text-xs text-muted-foreground">
                {user.roll_no ? `Roll ${user.roll_no}` : 'Teacher'}
              </div>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => signOut.mutate()}
              disabled={signOut.isPending}
            >
              <LogOut />
              Sign out
            </Button>
          </div>
        </div>
        {signOut.isError && (
          <p role="alert" className="pb-3 text-center text-sm text-destructive">
            Couldn't sign out: {signOut.error.message}. Try again.
          </p>
        )}
      </header>
      <main className="mx-auto grid max-w-5xl gap-6 px-4 py-8">{children}</main>
    </div>
  )
}
