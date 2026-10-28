// What the exam page does in the background while the student codes: the 10 second autosave
// (with a copy in this browser, so nothing typed is lost to a dropped Wi-Fi or a refresh) and
// the integrity hints (pastes, leaving the window), which the teacher sees and which never
// change marks.

import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'

import { ApiError, apiPost } from '@/lib/api'
import { examKey, type Language, saveCode, type StudentExam } from '@/lib/student'

export const AUTOSAVE_MS = 10_000

export type SaveState =
  | { kind: 'saved'; at: Date }
  | { kind: 'saving' }
  | { kind: 'unsaved' }
  | { kind: 'offline'; since: Date }

interface Draft {
  language: Language
  code: string
  at: number
}

const draftKey = (examId: number) => `labexam:exam:${examId}:draft`

function readDraft(examId: number): Draft | null {
  try {
    const raw = localStorage.getItem(draftKey(examId))
    return raw ? (JSON.parse(raw) as Draft) : null
  } catch {
    return null
  }
}

function writeDraft(examId: number, draft: Draft) {
  try {
    localStorage.setItem(draftKey(examId), JSON.stringify(draft))
  } catch {
    // A full or blocked storage only loses the local copy; the server still has the autosave
  }
}

export function forgetDraft(examId: number) {
  try {
    localStorage.removeItem(draftKey(examId))
  } catch {
    // Nothing to do
  }
}

/**
 * Where to pick up: the server's autosave, unless this browser holds newer typing that never
 * reached the server (the Wi-Fi dropped, then the page was refreshed).
 */
export function startingAnswer(
  exam: StudentExam,
  template: (language: Language) => string,
): { language: Language; code: string; unsaved: boolean } {
  const language = exam.language ?? exam.languages[0]
  const server = { language, code: exam.code ?? template(language) }
  const draft = readDraft(exam.exam_id)
  const savedAt = exam.saved_at ? new Date(exam.saved_at).getTime() : 0
  if (
    draft &&
    draft.at > savedAt &&
    exam.languages.includes(draft.language) &&
    (draft.code !== server.code || draft.language !== server.language)
  ) {
    return { language: draft.language, code: draft.code, unsaved: true }
  }
  return { ...server, unsaved: false }
}

/** Saves the answer every 10 seconds while it changes, and once more on `flush()`. */
export function useAutosave(
  examId: number,
  start: { language: Language; code: string; unsaved: boolean },
) {
  const queryClient = useQueryClient()
  const answer = useRef({ language: start.language, code: start.code })
  const dirty = useRef(start.unsaved)
  const busy = useRef(false)
  const [state, setState] = useState<SaveState>(() =>
    start.unsaved ? { kind: 'unsaved' } : { kind: 'saved', at: new Date() },
  )

  const flush = useCallback(async () => {
    if (!dirty.current || busy.current) return
    busy.current = true
    dirty.current = false
    setState({ kind: 'saving' })
    try {
      await saveCode(examId, answer.current)
      setState(dirty.current ? { kind: 'unsaved' } : { kind: 'saved', at: new Date() })
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        // Time is up or it was handed in elsewhere: the exam page moves on
        queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true })
        return
      }
      // Can't reach the server: keep it for the next try, and in the browser meanwhile
      dirty.current = true
      setState((old) => (old.kind === 'offline' ? old : { kind: 'offline', since: new Date() }))
    } finally {
      busy.current = false
    }
  }, [examId, queryClient])

  const change = useCallback(
    (language: Language, code: string) => {
      answer.current = { language, code }
      dirty.current = true
      writeDraft(examId, { language, code, at: Date.now() })
      setState((old) => (old.kind === 'offline' ? old : { kind: 'unsaved' }))
    },
    [examId],
  )

  useEffect(() => {
    const timer = setInterval(flush, AUTOSAVE_MS)
    // Typing before a refresh or closing the tab: say so, the browser asks to stay
    const warn = (event: BeforeUnloadEvent) => {
      if (dirty.current) event.preventDefault()
    }
    window.addEventListener('beforeunload', warn)
    window.addEventListener('online', flush)
    return () => {
      clearInterval(timer)
      window.removeEventListener('beforeunload', warn)
      window.removeEventListener('online', flush)
    }
  }, [flush])

  return { state, change, flush }
}

type EventKind =
  | 'focus_lost'
  | 'focus_back'
  | 'paste'
  | 'fullscreen_exit'
  | 'fullscreen_enter'
  | 'offline'
  | 'online'

interface HintEvent {
  kind: EventKind
  at: string
  chars?: number
}

/** Notes pastes and leaving the window, and sends them to the server every few seconds. */
export function useHints(examId: number) {
  const queue = useRef<HintEvent[]>([])
  const away = useRef(false)

  const note = useCallback((kind: EventKind, chars?: number) => {
    // A long exam offline can't grow the queue without end; the oldest hints go first
    queue.current = [...queue.current, { kind, at: new Date().toISOString(), chars }].slice(-200)
  }, [])

  useEffect(() => {
    async function send() {
      if (queue.current.length === 0) return
      const events = queue.current
      queue.current = []
      try {
        await apiPost(`/student/exams/${examId}/events`, { events })
      } catch (error) {
        // Handed in already: these hints no longer matter. Otherwise try again later.
        if (!(error instanceof ApiError && error.status === 409)) {
          queue.current = [...events, ...queue.current].slice(-200)
        }
      }
    }
    const left = () => {
      if (!away.current) {
        away.current = true
        note('focus_lost')
      }
    }
    const back = () => {
      if (away.current) {
        away.current = false
        note('focus_back')
      }
    }
    const visibility = () => (document.hidden ? left() : back())
    const offline = () => note('offline')
    const online = () => {
      note('online')
      send()
    }
    const fullscreen = () => note(document.fullscreenElement ? 'fullscreen_enter' : 'fullscreen_exit')

    window.addEventListener('blur', left)
    window.addEventListener('focus', back)
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('offline', offline)
    window.addEventListener('online', online)
    document.addEventListener('fullscreenchange', fullscreen)
    const timer = setInterval(send, 5000)
    return () => {
      window.removeEventListener('blur', left)
      window.removeEventListener('focus', back)
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', online)
      document.removeEventListener('fullscreenchange', fullscreen)
      clearInterval(timer)
      send()
    }
  }, [examId, note])

  return { notePaste: (chars: number) => note('paste', chars) }
}
