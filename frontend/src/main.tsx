import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router'

import './index.css'
import { RequireRole } from '@/components/RequireRole'
import { ApiError } from '@/lib/api'
import { setSession } from '@/lib/auth'
import { LoginPage } from '@/pages/LoginPage'
import { MyExamsPage } from '@/pages/student/MyExamsPage'
import { YourMarksPage } from '@/pages/student/YourMarksPage'

type TeacherPages = typeof import('@/pages/teacher')

/** A teacher page, from the teacher chunk */
function teacher(name: Exclude<keyof TeacherPages, 'ComingPage'>) {
  return () => import('@/pages/teacher').then((pages) => ({ Component: pages[name] }))
}

/** Problems and Students, until their pages land */
function coming(title: string, text: string) {
  return () =>
    import('@/pages/teacher').then(({ ComingPage }) => ({
      Component: () => <ComingPage title={title} text={text} />,
    }))
}

const router = createBrowserRouter([
  { path: '/', element: <LoginPage /> },
  {
    element: <RequireRole role="teacher" />,
    children: [
      { path: '/teacher', lazy: teacher('HomePage') },
      { path: '/teacher/exams', lazy: teacher('ExamsPage') },
      { path: '/teacher/exams/new', lazy: teacher('NewExamPage') },
      {
        path: '/teacher/exams/:examId',
        lazy: teacher('ExamRoute'),
        children: [
          { index: true, lazy: teacher('ExamIndex') },
          { path: 'setup', lazy: teacher('SetupPage') },
          { path: 'live', lazy: teacher('LivePage') },
          { path: 'results', lazy: teacher('ResultsPage') },
          { path: 'results/:sessionId', lazy: teacher('StudentPage') },
          { path: 'copy', lazy: teacher('CopyCheckPage') },
        ],
      },
      {
        path: '/teacher/problems',
        lazy: coming(
          'Problems',
          "Write a problem with your solution and tests, have the model make versions of it, check that each version's solution passes its tests, and approve the ones students may get.",
        ),
      },
      {
        path: '/teacher/students',
        lazy: coming(
          'Students',
          "Import the class from a CSV file, fix a name or roll number, and reset a student's password.",
        ),
      },
    ],
  },
  {
    element: <RequireRole role="student" />,
    children: [
      { path: '/student', element: <MyExamsPage /> },
      {
        path: '/student/exams/:examId',
        // The exam brings the code editor (over a MB), so it loads only when a student opens one
        lazy: () =>
          import('@/pages/student/ExamPage').then((module) => ({ Component: module.ExamPage })),
      },
      { path: '/student/exams/:examId/marks', element: <YourMarksPage /> },
    ],
  },
  { path: '*', element: <Navigate to="/" replace /> },
])

const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error) => {
      // A session that ran out, or was ended elsewhere, sends the user back to sign in
      if (error instanceof ApiError && error.status === 401) {
        void setSession(queryClient, null)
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
