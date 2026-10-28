import { type QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError, apiGet, apiPost, type Me, type Role } from '@/lib/api'

export const ME_KEY = ['me']

/** End the old account's requests and cache before exposing another signed-in user. */
export async function setSession(queryClient: QueryClient, user: Me | null) {
  queryClient.setQueryData(ME_KEY, null)
  // A /me query may call this while handling its own 401; don't cancel that query itself.
  await queryClient.cancelQueries(
    user ? {} : { predicate: (query) => query.queryKey[0] !== ME_KEY[0] },
  )
  queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== ME_KEY[0] })
  if (user) queryClient.setQueryData(ME_KEY, user)
}

/** Where each role lands after signing in. Every page of a role lives under its home. */
export const HOME: Record<Role, string> = { teacher: '/teacher', student: '/student' }

/** The signed-in user, or null when nobody is signed in. */
export function useMe() {
  const queryClient = useQueryClient()
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async () => {
      try {
        return await apiGet<Me>('/auth/me')
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          void setSession(queryClient, null)
          return null
        }
        throw error
      }
    },
    // Only changes when someone signs in or out, and both of those update it directly
    staleTime: Infinity,
    retry: false,
  })
}

/** The signed-in user, for pages inside <RequireRole>, which only render once there is one. */
export function useUser(): Me {
  const { data } = useMe()
  if (!data) throw new Error('useUser() needs a signed-in user; wrap the page in <RequireRole>')
  return data
}

export function useSignIn() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (details: { login: string; password: string }) =>
      apiPost<Me>('/auth/login', details),
    // The sign-in page sees the new user and moves on to their home page
    onSuccess: (user) => setSession(queryClient, user),
  })
}

export function useSignOut() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiPost<void>('/auth/logout'),
    onSuccess: () => setSession(queryClient, null),
  })
}
