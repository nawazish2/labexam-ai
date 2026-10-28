// Monaco is bundled with the app instead of loaded from a CDN: in the lab the server is on the
// local Wi-Fi and the laptops may have no internet at all. Only the editor's own worker is
// needed, since C, C++, Java, Python and SQL are highlighted without a language worker.

import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'

self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco })

// Colours from the design: GitHub light syntax on a white page, the current line in grey
monaco.editor.defineTheme('labexam', {
  base: 'vs',
  inherit: true,
  rules: [
    { token: 'keyword', foreground: 'cf222e' },
    { token: 'type', foreground: '0550ae' },
    { token: 'number', foreground: '0550ae' },
    { token: 'string', foreground: '0a3069' },
    { token: 'comment', foreground: '6e7781', fontStyle: 'italic' },
    { token: 'identifier', foreground: '24292f' },
  ],
  colors: {
    'editor.background': '#ffffff',
    'editor.lineHighlightBackground': '#f5f5f7',
    'editor.lineHighlightBorder': '#f5f5f7',
    'editorLineNumber.foreground': '#a1a1a6',
    'editorLineNumber.activeForeground': '#3a3a3c',
    'editorCursor.foreground': '#1d1d1f',
    'editor.selectionBackground': '#dbeafe',
    'editorIndentGuide.background1': '#f5f5f7',
  },
})

export { monaco }

/** Monaco's language id for each lab language */
export const MONACO_LANGUAGE = { c: 'c', cpp: 'cpp', java: 'java', python: 'python', sql: 'sql' } as const

export const EDITOR_OPTIONS: monaco.editor.IStandaloneEditorConstructionOptions = {
  fontFamily: "'JetBrains Mono Variable', ui-monospace, monospace",
  fontSize: 14,
  lineHeight: 23,
  fontLigatures: false,
  minimap: { enabled: false },
  scrollBeyondLastLine: false,
  padding: { top: 12, bottom: 12 },
  renderLineHighlight: 'line',
  tabSize: 4,
  insertSpaces: true,
  automaticLayout: true,
  // Students write the code themselves; suggestions that finish lines for them would not be fair
  quickSuggestions: false,
  suggestOnTriggerCharacters: false,
  wordBasedSuggestions: 'off',
  inlineSuggest: { enabled: false },
  parameterHints: { enabled: false },
  scrollbar: { verticalScrollbarSize: 10, horizontalScrollbarSize: 10 },
  overviewRulerLanes: 0,
  hideCursorInOverviewRuler: true,
  contextmenu: false,
}
