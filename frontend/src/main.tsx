import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'

import './index.css'
import { LoginPage } from '@/pages/LoginPage'
import { StudentDashboard } from '@/pages/StudentDashboard'
import { TeacherDashboard } from '@/pages/TeacherDashboard'

const router = createBrowserRouter([
  { path: '/', element: <LoginPage /> },
  { path: '/teacher', element: <TeacherDashboard /> },
  { path: '/student', element: <StudentDashboard /> },
])

const queryClient = new QueryClient()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
