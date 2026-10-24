import '@fontsource-variable/inter/opsz.css'
import '@fontsource-variable/jetbrains-mono'
import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router'

import './index.css'
import { RequireRole } from '@/components/RequireRole'
import { ApiError } from '@/lib/api'
import { ME_KEY } from '@/lib/auth'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { StudentDashboard } from '@/pages/StudentDashboard'
import { TeacherDashboard } from '@/pages/TeacherDashboard'

const router = createBrowserRouter([
  { path: '/', element: <LandingPage /> },
  { path: '/login', element: <LoginPage /> },
  {
    element: <RequireRole role="teacher" />,
    children: [{ path: '/teacher', element: <TeacherDashboard /> }],
  },
  {
    element: <RequireRole role="student" />,
    children: [{ path: '/student', element: <StudentDashboard /> }],
  },
  { path: '*', element: <Navigate to="/" replace /> },
])

const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error) => {
      // A session that ran out, or was ended elsewhere, sends the user back to sign in
      if (error instanceof ApiError && error.status === 401) {
        queryClient.setQueryData(ME_KEY, null)
      }
    },
  }),
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
