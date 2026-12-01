import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import '@fontsource-variable/caveat'
import '@fontsource-variable/newsreader/opsz.css'
import '@fontsource-variable/newsreader/opsz-italic.css'
import '@fontsource/ibm-plex-mono/400.css'
import '@fontsource/ibm-plex-mono/500.css'
import '@fontsource/ibm-plex-mono/600.css'
import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'

import './index.css'
import { RequireRole } from '@/components/RequireRole'
import { ApiError } from '@/lib/api'
import { setSession } from '@/lib/auth'
import { routeName, setTitle } from '@/lib/title'
import { LandingPage } from '@/pages/LandingPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { MyExamsPage } from '@/pages/student/MyExamsPage'
import { MarksPage, OldMarksLink } from '@/pages/student/MarksPage'

type TeacherPages = typeof import('@/pages/teacher')

/** A teacher page, from the teacher chunk */
function teacher(name: keyof TeacherPages) {
  return () => import('@/pages/teacher').then((pages) => ({ Component: pages[name] }))
}

const router = createBrowserRouter([
  { path: '/', element: <LandingPage /> },
  { path: '/login', element: <LoginPage /> },
  // The exam-paper design system on one page (docs/design/DESIGN.md, Phase 1). Only in
  // development (bun run dev); the built app that runs exams doesn't include it.
  ...(import.meta.env.DEV
    ? [{ path: '/design', lazy: () => import('@/pages/DesignPage').then((module) => ({ Component: module.DesignPage })) }]
    : []),
  {
    element: <RequireRole role="teacher" />,
    // Nothing while a lazy page's code loads on the first visit; each page draws its own loading
    hydrateFallbackElement: <></>,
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
      { path: '/teacher/problems', lazy: teacher('ProblemsPage') },
      { path: '/teacher/problems/new', lazy: teacher('NewProblemPage') },
      { path: '/teacher/problems/:problemId', lazy: teacher('ProblemPage') },
      { path: '/teacher/problems/:problemId/versions', lazy: teacher('VersionsPage') },
      { path: '/teacher/students', lazy: teacher('StudentsPage') },
    ],
  },
  {
    element: <RequireRole role="student" />,
    hydrateFallbackElement: <></>,
    children: [
      { path: '/student', element: <MyExamsPage /> },
      {
        path: '/student/exams/:examId',
        // The exam brings the code editor (over a MB), so it loads only when a student opens one
        lazy: () =>
          import('@/pages/student/ExamPage').then((module) => ({ Component: module.ExamPage })),
      },
      { path: '/student/marks', element: <MarksPage /> },
      { path: '/student/marks/:examId', element: <MarksPage /> },
      // The marks used to live under the exam; old links still work
      { path: '/student/exams/:examId/marks', element: <OldMarksLink /> },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
])

// Name the browser tab after each page; exam pages add the exam's name once it loads
setTitle(routeName(router.state.location.pathname))
router.subscribe((state) => setTitle(routeName(state.location.pathname)))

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

