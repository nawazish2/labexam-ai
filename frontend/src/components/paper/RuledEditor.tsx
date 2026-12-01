// The answer sheet's code editor: Monaco drawn on ruled paper. Monaco is over a MB, so pages
// load this file with React.lazy and only the exam itself pays for it.

import '@/lib/monaco'

import Editor, { type OnMount } from '@monaco-editor/react'
import { useState } from 'react'

import { EDITOR_OPTIONS, MONACO_LANGUAGE, monaco } from '@/lib/monaco'
import type { Language } from '@/lib/student'

/** One ruled line per line of code */
const LINE = 28
/** Matches AnswerSheet's ruled offset, so text sits on the lines */
const TOP = 12

// Ink on paper: the editor and its gutter are see-through so the ruled sheet shows behind them.
// Syntax colours stay quiet: ink, with keywords and strings only a shade apart.
monaco.editor.defineTheme('paper', {
  base: 'vs',
  inherit: true,
  rules: [
    { token: '', foreground: '1d1b16' },
    { token: 'keyword', foreground: '1f3a93' },
    { token: 'type', foreground: '1f3a93' },
    { token: 'number', foreground: '33302a' },
    { token: 'string', foreground: '5e584c' },
    { token: 'comment', foreground: '8a8272', fontStyle: 'italic' },
  ],
  colors: {
    'editor.background': '#00000000',
    'editorGutter.background': '#00000000',
    'editor.lineHighlightBackground': '#00000000',
    'editor.lineHighlightBorder': '#00000000',
    'editorLineNumber.foreground': '#8a8272',
    'editorLineNumber.activeForeground': '#1d1b16',
    'editorCursor.foreground': '#1d1b16',
    'editor.selectionBackground': '#f4df7a99',
    'editor.inactiveSelectionBackground': '#f4df7a66',
    'editorIndentGuide.background1': '#00000000',
    'editorIndentGuide.activeBackground1': '#00000000',
  },
})

export default function RuledEditor({
  language,
  value,
  defaultValue,
  onChange,
  onMount: onMountProp,
  label,
  readOnly = false,
  minLines = 18,
}: {
  language: Language
  /** Controlled text; or leave it out and pass defaultValue for an editor that owns its text */
  value?: string
  defaultValue?: string
  onChange?: (value: string) => void
  /** For pages that need the editor itself: paste hints, keyboard shortcuts */
  onMount?: OnMount
  label: string
  readOnly?: boolean
  /** The sheet is at least this many lines tall, and grows with the code */
  minLines?: number
}) {
  const minHeight = minLines * LINE + TOP * 2
  const [height, setHeight] = useState(minHeight)

  // The editor never scrolls inside itself: it grows with the code and the page scrolls, so the
  // ruled lines behind it always line up with the text
  const onMount: OnMount = (editor, instance) => {
    const fit = () => setHeight(Math.max(minHeight, editor.getContentHeight()))
    editor.onDidContentSizeChange(fit)
    fit()
    onMountProp?.(editor, instance)
  }

  return (
    <div className="paper-editor" style={{ height }}>
      <Editor
        language={MONACO_LANGUAGE[language]}
        value={value}
        defaultValue={defaultValue}
        onChange={(next) => onChange?.(next ?? '')}
        onMount={onMount}
        theme="paper"
        options={{
          ...EDITOR_OPTIONS,
          ariaLabel: label,
          readOnly,
          domReadOnly: readOnly,
          fontFamily: "'IBM Plex Mono', ui-monospace, monospace",
          fontSize: 15,
          lineHeight: LINE,
          padding: { top: TOP, bottom: TOP },
          lineNumbersMinChars: 4,
          lineDecorationsWidth: 16,
          renderLineHighlight: 'none',
          occurrencesHighlight: 'off',
          selectionHighlight: false,
          guides: { indentation: false },
          // Long lines wrap instead of running off the sheet's right edge unseen
          wordWrap: 'on',
          wrappingIndent: 'indent',
          scrollbar: { vertical: 'hidden', horizontal: 'auto', alwaysConsumeMouseWheel: false, horizontalScrollbarSize: 10 },
        }}
      />
    </div>
  )
}
