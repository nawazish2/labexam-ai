import { useQueryClient } from '@tanstack/react-query'
import { LogOut } from 'lucide-react'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router'

import { Button } from '@/components/ui/button'
import { apiPost } from '@/lib/api'

export function AppShell({ role, children }: { role: string; children: ReactNode }) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  async function signOut() {
    await apiPost('/auth/logout')
    queryClient.setQueryData(['me'], null)
    navigate('/')
  }

  return (
    <div className="min-h-svh bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <span className="font-semibold">LabExam AI</span>
            <span className="text-sm text-muted-foreground">{role}</span>
          </div>
          <Button variant="ghost" size="sm" onClick={signOut}>
            <LogOut />
            Sign out
          </Button>
        </div>
      </header>
      <main className="mx-auto grid max-w-5xl gap-6 px-4 py-8">{children}</main>
    </div>
  )
}
