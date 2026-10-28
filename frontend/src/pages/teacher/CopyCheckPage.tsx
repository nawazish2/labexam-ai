import { ShieldCheck } from 'lucide-react'

import { Note, Panel } from '@/components/Surface'
import { PageTitle, PhasePill } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'
import { HOME } from '@/lib/auth'
import { useExamContext } from '@/lib/examContext'
import { ExamTabs } from '@/pages/teacher/ExamRoute'

/** Where the copy check (JPlag, pair by pair) will show once it is wired to the exam. */
export function CopyCheckPage() {
  const { exam, phase } = useExamContext()
  return (
    <TeacherShell>
      <PageTitle
        crumbs={[{ to: `${HOME.teacher}/exams`, label: 'Exams' }, { label: exam.title }]}
        title={exam.title}
        pill={<PhasePill phase={phase} />}
        sub={`${exam.sessions.length} students · ${exam.problem_title}`}
      />
      <ExamTabs />
      <Panel className="flex flex-col items-start gap-2 p-8">
        <h2 className="text-lg font-semibold tracking-tight">The copy check isn't switched on yet</h2>
        <p className="max-w-[560px] text-sm text-tx2">
          Once it is, it compares every pair of handed-in answers after the exam ends and lists the closest
          pairs side by side, with the matching lines marked. Seats next to each other get different
          versions, so a close match between neighbours stands out.
        </p>
      </Panel>
      <Note icon={<ShieldCheck />}>A copy-check match is a hint for you to look at. It never changes a mark.</Note>
    </TeacherShell>
  )
}
