import { useQuery } from '@tanstack/react-query'

import { ApiError, apiGet } from '@/lib/api'

export interface User {
  id: number
  name: string
  email: string
  role: 'teacher' | 'student'
}

export const homeFor = (user: User) => (user.role === 'teacher' ? '/teacher' : '/student')

// The signed-in user, or null when there is no valid session cookie
export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        return await apiGet<User>('/auth/me')
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    retry: false,
  })
}
