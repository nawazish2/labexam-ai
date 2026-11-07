import { Navigate, Outlet, useLocation } from 'react-router'

import { Button } from '@/components/ui/button'
import type { Role } from '@/lib/api'
import { HOME, useMe } from '@/lib/auth'

/**
 * Shows the pages inside it only to a signed-in user with this role. Anyone signed out goes to
 * the sign-in page (and comes back here after signing in); the other role goes to its own home.
 * The API checks the role again on every call, so this only decides what to show.
 */
export function RequireRole({ role }: { role: Role }) {
  const me = useMe()
  const location = useLocation()

  if (me.isPending) return null
  if (me.isError) return <ServerUnreachable onRetry={() => me.refetch()} />
  if (!me.data) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (me.data.role !== role) return <Navigate to={HOME[me.data.role]} replace />
  return <Outlet />
}

function ServerUnreachable({ onRetry }: { onRetry: () => void }) {
  return (
    <main className="flex min-h-svh flex-col items-center justify-center gap-4 p-6 text-center">
      <p className="max-w-sm text-muted-foreground">
        Can't reach the LabExam AI server. Check that it is running, then try again.
      </p>
      <Button variant="outline" onClick={onRetry}>
        Try again
      </Button>
    </main>
  )
}

