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

// The browser's copy of the answer. It never compares this laptop's clock with the server's:
// `base` is the server's saved_at the copy was typed on top of, and `synced` says whether the
// server has it. Keyed by student too, since students may share a browser.
interface Draft {
  language: Language
  code: string
  base: string | null
  synced: boolean
}

const draftKey = (userId: number, examId: number) => `labexam:${userId}:exam:${examId}:draft`

function readDraft(userId: number, examId: number): Draft | null {
  try {
    const raw = localStorage.getItem(draftKey(userId, examId))
    return raw ? (JSON.parse(raw) as Draft) : null
  } catch {
    return null
  }
}

function writeDraft(userId: number, examId: number, draft: Draft) {
  try {
    localStorage.setItem(draftKey(userId, examId), JSON.stringify(draft))
  } catch {
    // A full or blocked storage only loses the local copy; the server still has the autosave
  }
}

export function forgetDraft(userId: number, examId: number) {
  try {
    localStorage.removeItem(draftKey(userId, examId))
  } catch {
    // Nothing to do
  }
}

/**
 * Where to pick up: the server's autosave, unless this browser holds typing that never reached
 * the server (the Wi-Fi dropped, then the page was refreshed) and nothing newer was saved from
 * another laptop since.
 */
export function startingAnswer(
  exam: StudentExam,
  userId: number,
  template: (language: Language) => string,
): { language: Language; code: string; unsaved: boolean } {
  const language = exam.language ?? exam.languages[0]
  const server = { language, code: exam.code ?? template(language) }
  const draft = readDraft(userId, exam.exam_id)
  if (
    draft &&
    !draft.synced &&
    draft.base === exam.saved_at &&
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
  userId: number,
  start: { language: Language; code: string; unsaved: boolean },
  savedAt: string | null,
) {
  const queryClient = useQueryClient()
  const answer = useRef({ language: start.language, code: start.code })
  const base = useRef(savedAt)
  const dirty = useRef(start.unsaved)
  const pending = useRef<Promise<unknown> | null>(null)
  const [state, setState] = useState<SaveState>(() =>
    start.unsaved ? { kind: 'unsaved' } : { kind: 'saved', at: new Date() },
  )

  const save = useCallback(
    async <T extends { saved_at: string }>(
      persist: (answer: { language: Language; code: string }) => Promise<T>,
    ): Promise<T> => {
      while (pending.current) {
        await pending.current.catch(() => {})
      }
      const sent = answer.current
      dirty.current = false
      setState({ kind: 'saving' })
      const request = persist(sent)
      pending.current = request
      try {
        const saved = await request
        base.current = saved.saved_at
        const synced = answer.current === sent
        dirty.current = !synced
        writeDraft(userId, examId, {
          ...answer.current,
          base: saved.saved_at,
          synced,
        })
        setState(synced ? { kind: 'saved', at: new Date() } : { kind: 'unsaved' })
        return saved
      } catch (error) {
        dirty.current = true
        if (error instanceof ApiError) {
          if (error.status === 409) {
            queryClient.invalidateQueries({ queryKey: examKey(examId), exact: true })
          }
          setState({ kind: 'unsaved' })
        } else {
          setState((old) => (old.kind === 'offline' ? old : { kind: 'offline', since: new Date() }))
        }
        throw error
      } finally {
        pending.current = null
      }
    },
    [examId, userId, queryClient],
  )

  const flush = useCallback(async () => {
    while (pending.current) {
      await pending.current.catch(() => {})
    }
    if (!dirty.current) return
    try {
      await save((sent) => saveCode(examId, sent))
    } catch {
      // Keep the dirty answer for the next autosave; save() updates the status.
    }
  }, [examId, save])

  const change = useCallback(
    (language: Language, code: string) => {
      answer.current = { language, code }
      dirty.current = true
      writeDraft(userId, examId, { language, code, base: base.current, synced: false })
      setState((old) => (old.kind === 'offline' ? old : { kind: 'unsaved' }))
    },
    [examId, userId],
  )

  useEffect(() => {
    const timer = setInterval(flush, AUTOSAVE_MS)
    // Typing before a refresh or closing the tab: say so, the browser asks to stay
    const warn = (event: BeforeUnloadEvent) => {
      if (dirty.current || pending.current) event.preventDefault()
    }
    window.addEventListener('beforeunload', warn)
    window.addEventListener('online', flush)
    return () => {
      clearInterval(timer)
      window.removeEventListener('beforeunload', warn)
      window.removeEventListener('online', flush)
    }
  }, [flush])

  return { state, change, flush, save }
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
