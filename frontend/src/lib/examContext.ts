import { useOutletContext } from 'react-router'

import type { Activity, Exam, Phase } from '@/lib/teacher'

// What the exam route (pages/teacher/ExamRoute.tsx) hands every tab of one exam.

export interface ExamContext {
  exam: Exam
  phase: Phase
  /** Server time minus this computer's time, from the live socket */
  offset: { current: number }
  connected: boolean
  activity: Activity[]
}

export function useExamContext() {
  return useOutletContext<ExamContext>()
}
