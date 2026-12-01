// The browser tab's title, so a teacher with Live, Results and Copy check open can tell the
// tabs apart. Every route gets a name from its path; exam pages add the exam's name when it
// has loaded (ExamHeading and ExamFrame call usePageTitle).

import { useEffect } from 'react'

const APP = 'LabExam AI'

// Most specific first: the first pattern that matches the path names the page
const ROUTES: [RegExp, string][] = [
  [/^\/$/, 'LabExam AI · Fair lab practical exams'],
  [/^\/login\/?$/, 'Sign in'],
  [/^\/design\/?$/, 'Design system'],
  [/^\/teacher\/?$/, 'Home'],
  [/^\/teacher\/exams\/new\/?$/, 'New exam'],
  [/^\/teacher\/exams\/\d+\/live/, 'Live'],
  [/^\/teacher\/exams\/\d+\/results\/\d+/, 'One student'],
  [/^\/teacher\/exams\/\d+\/results/, 'Results'],
  [/^\/teacher\/exams\/\d+\/copy/, 'Copy check'],
  [/^\/teacher\/exams\/\d+/, 'Exam setup'],
  [/^\/teacher\/exams\/?$/, 'Exams'],
  [/^\/teacher\/problems\/new\/?$/, 'New problem'],
  [/^\/teacher\/problems\/\d+\/versions/, 'Variants'],
  [/^\/teacher\/problems\/\d+/, 'Problem'],
  [/^\/teacher\/problems\/?$/, 'Problems'],
  [/^\/teacher\/students\/?$/, 'Students'],
  [/^\/student\/?$/, 'My exams'],
  [/^\/student\/marks/, 'My marks'],
  [/^\/student\/exams\/\d+/, 'Exam'],
]

/** "Results" for /teacher/exams/3/results; "Page not found" for anything unknown */
export function routeName(path: string): string {
  return ROUTES.find(([pattern]) => pattern.test(path))?.[1] ?? 'Page not found'
}

export function setTitle(name: string) {
  document.title = name.startsWith(APP) ? name : `${name} · ${APP}`
}

/** Names the tab after this page while it is shown, such as "Live · DSA Lab · Practical exam" */
export function usePageTitle(name: string | null | undefined) {
  useEffect(() => {
    if (name) setTitle(name)
  }, [name])
}
