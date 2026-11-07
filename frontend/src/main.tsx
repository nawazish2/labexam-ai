import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'

import './index.css'
import { RequireRole } from '@/components/RequireRole'
import { ApiError } from '@/lib/api'
import { LoginPage } from '@/pages/LoginPage'
import { ProblemEditor } from '@/pages/ProblemEditor'
import { StudentDashboard } from '@/pages/StudentDashboard'
import { TeacherDashboard } from '@/pages/TeacherDashboard'

const router = createBrowserRouter([
  { path: '/', element: <LoginPage /> },
  {
    path: '/teacher',
    element: (
      <RequireRole role="teacher">
        <TeacherDashboard />
      </RequireRole>
    ),
  },
  {
    path: '/teacher/problems/:id',
    element: (
      <RequireRole role="teacher">
        <ProblemEditor />
      </RequireRole>
    ),
  },
  {
    path: '/student',
    element: (
      <RequireRole role="student">
        <StudentDashboard />
      </RequireRole>
    ),
  },
])

// An expired session makes any call return 401; clearing the user sends RequireRole to sign-in
function signOutOnUnauthorized(error: Error) {
  if (error instanceof ApiError && error.status === 401) queryClient.setQueryData(['me'], null)
}

const queryClient: QueryClient = new QueryClient({
  queryCache: new QueryCache({ onError: signOutOnUnauthorized }),
  mutationCache: new MutationCache({ onError: signOutOnUnauthorized }),
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
