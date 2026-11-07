import type { ReactNode } from 'react'
import { Navigate } from 'react-router'

import { homeFor, useMe, type User } from '@/lib/auth'

export function RequireRole({ role, children }: { role: User['role']; children: ReactNode }) {
  const { data: user, isPending } = useMe()
  if (isPending) return null
  if (!user) return <Navigate to="/" replace />
  if (user.role !== role) return <Navigate to={homeFor(user)} replace />
  return children
}
