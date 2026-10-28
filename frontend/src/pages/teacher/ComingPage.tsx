import { Panel } from '@/components/Surface'
import { PageTitle } from '@/components/teacher/Bits'
import { TeacherShell } from '@/components/teacher/TeacherShell'

/** Problems and Students get their own pages next; until then, say what they will hold. */
export function ComingPage({ title, text }: { title: string; text: string }) {
  return (
    <TeacherShell>
      <PageTitle title={title} />
      <Panel className="flex flex-col items-start gap-2 p-8">
        <h2 className="text-lg font-semibold tracking-tight">Coming in the next update</h2>
        <p className="max-w-[560px] text-sm text-tx2">{text}</p>
      </Panel>
    </TeacherShell>
  )
}
