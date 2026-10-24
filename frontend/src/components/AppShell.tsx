import { LogOut } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { Button } from '@/components/ui/button'

export function AppShell({ role, children }: { role: string; children: ReactNode }) {
  return (
    <div className="min-h-svh bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <span className="font-semibold">LabExam AI</span>
            <span className="text-sm text-muted-foreground">{role}</span>
          </div>
          <Button variant="ghost" size="sm" asChild>
            <Link to="/">
              <LogOut />
              Sign out
            </Link>
          </Button>
        </div>
      </header>
      <main className="mx-auto grid max-w-5xl gap-6 px-4 py-8">{children}</main>
    </div>
  )
}
