// The code editor for a teacher's solution. Monaco is over a MB, so pages load this file with
// React.lazy and the teacher's other pages stay small.

import '@/lib/monaco'

import Editor from '@monaco-editor/react'

import { EDITOR_OPTIONS, MONACO_LANGUAGE } from '@/lib/monaco'
import type { Language } from '@/lib/student'

export default function CodeEditor({
  language,
  value,
  onChange,
  label,
  readOnly = false,
}: {
  language: Language
  value: string
  onChange?: (value: string) => void
  label: string
  readOnly?: boolean
}) {
  return (
    <Editor
      language={MONACO_LANGUAGE[language]}
      value={value}
      onChange={(next) => onChange?.(next ?? '')}
      theme="labexam"
      options={{
        ...EDITOR_OPTIONS,
        ariaLabel: label,
        readOnly,
        fontSize: 13,
        lineHeight: 21,
        // A teacher writing the model answer may use the suggestions students don't get
        quickSuggestions: true,
        wordBasedSuggestions: 'currentDocument',
      }}
    />
  )
}
