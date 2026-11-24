import { afterEach, beforeEach, expect, test } from 'bun:test'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Window } from 'happy-dom'
import { act, useLayoutEffect } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router'

import { startingAnswer, useAutosave } from '../src/lib/examSession'
import type { MyAnswer, MyExam } from '../src/lib/student'
import { MyExamsPage } from '../src/pages/student/MyExamsPage'

const browser = new Window({ url: 'http://localhost' })
Object.assign(globalThis, {
  window: browser, document: browser.document, localStorage: browser.localStorage,
  IS_REACT_ACT_ENVIRONMENT: true,
})
const initial = { language: 'python' as const, code: 'original', unsaved: false }
let autosave: ReturnType<typeof useAutosave>
let root: Root
let container: HTMLDivElement
let client: QueryClient
const originalFetch = globalThis.fetch
const calls: { body: { code: string }; resolve: (response: Response) => void }[] = []

function Harness() {
  const current = useAutosave(1, 0, 7, initial, 'base')
  useLayoutEffect(() => { autosave = current })
  return null
}

function recover(savedAt: string, code: string) {
  const answer: MyAnswer = {
    position: 0, marks: 10, languages: ['python'], question: null, language: 'python', code, saved_at: savedAt, result: null,
  }
  return startingAnswer(1, answer, 7, () => '')
}

beforeEach(async () => {
  localStorage.clear()
  calls.length = 0
  globalThis.fetch = ((_url: unknown, init: RequestInit) => new Promise<Response>((resolve) => {
    calls.push({ body: JSON.parse(init.body as string), resolve })
  })) as typeof fetch
  client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  container = document.createElement('div')
  document.body.append(container)
  root = createRoot(container)
  await act(async () => {
    root.render(<QueryClientProvider client={client}><Harness /></QueryClientProvider>)
  })
})

afterEach(async () => {
  await act(async () => root.unmount())
  client.clear()
  container.remove()
  globalThis.fetch = originalFetch
})

test('refresh recovers typing made during an autosave', async () => {
  let saving!: Promise<unknown>
  await act(async () => {
    autosave.change('python', 'sent')
    saving = autosave.flush()
    autosave.change('python', 'new typing')
  })
  await act(async () => {
    calls[0].resolve(Response.json({ saved_at: 'saved' }))
    await saving
  })
  expect(recover('saved', 'sent')).toEqual({ language: 'python', code: 'new typing', unsaved: true })
  expect(autosave.state.kind).toBe('unsaved')
})

test('a successful save without newer typing marks the local copy synced', async () => {
  let saving!: Promise<unknown>
  await act(async () => { autosave.change('python', 'sent'); saving = autosave.flush() })
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'saved' })); await saving })
  expect(recover('saved', 'sent').unsaved).toBe(false)
  expect(autosave.state.kind).toBe('saved')
})

test('sample-run acknowledgement preserves subsequent typing across refresh', async () => {
  let run!: Promise<{ saved_at: string }>
  let finish!: (value: { saved_at: string }) => void
  await act(async () => {
    run = autosave.save(() => new Promise((resolve) => { finish = resolve }))
    autosave.change('python', 'typed during run')
    await autosave.flush()
  })
  expect(calls).toHaveLength(0)
  await act(async () => { finish({ saved_at: 'run-save' }); await run })
  expect(recover('run-save', 'original').code).toBe('typed during run')
  await act(async () => autosave.change('python', 'typed after run'))
  expect(recover('run-save', 'original').code).toBe('typed after run')
})

test('sample run waits for autosave and uses the latest answer', async () => {
  let saving!: Promise<unknown>
  let run!: Promise<{ saved_at: string }>
  let sent: string | undefined
  await act(async () => {
    autosave.change('python', 'autosave')
    saving = autosave.flush()
    run = autosave.save(async (answer) => { sent = answer.code; return { saved_at: 'run-save' } })
    autosave.change('python', 'latest')
  })
  expect(sent).toBeUndefined()
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'autosave' })); await saving; await run })
  expect(sent).toBe('latest')
  expect(autosave.state.kind).toBe('saved')
  await act(async () => autosave.change('python', 'after'))
  expect(recover('run-save', 'latest').code).toBe('after')
})

test('a failed run leaves the answer available for a later autosave', async () => {
  await act(async () => {
    autosave.change('python', 'unsaved')
    await autosave.save(async () => { throw new Error('offline') }).catch(() => {})
  })
  expect(recover('base', 'original').code).toBe('unsaved')
  let saving!: Promise<unknown>
  await act(async () => { saving = autosave.flush() })
  expect(calls[0].body.code).toBe('unsaved')
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'retried' })); await saving })
  expect(autosave.state.kind).toBe('saved')
})

test('My exams links every unfinished exam and keeps the released marks link', async () => {
  const exam = (id: number, state: MyExam['state'], exam_status: MyExam['exam_status'] = 'running'): MyExam => ({
    exam_id: id, title: `Exam ${id}`, state, exam_status, seat: 'A1', deadline: null,
    started_at: null, final_marks: state === 'finalised' ? 9 : null, out_of: 10,
  })
  const exams = [exam(1, 'coding'), exam(2, 'coding'), exam(3, 'viva'), exam(4, 'not_started', 'draft'), exam(5, 'finalised', 'ended'), exam(6, 'not_started', 'ended')]
  client.setQueryData(['me'], { id: 7, name: 'Student', role: 'student' })
  client.setQueryData(['student', 'exams'], exams)
  client.setQueryData(['student', 'exams', 1], {
    languages: ['python', 'sql'], test_marks: 30, viva_marks: 0, duration_minutes: 60,
    answers: [{ languages: ['sql'] }, { languages: ['sql'] }, { languages: ['python'] }],
  })
  await act(async () => root.render(
    <QueryClientProvider client={client}><MemoryRouter><MyExamsPage /></MemoryRouter></QueryClientProvider>,
  ))
  const links = Array.from(container.querySelectorAll('a')).map((a) => a.getAttribute('href'))
  for (const id of [1, 2, 3, 4]) expect(links).toContain(`/student/exams/${id}`)
  expect(links).toContain('/student/marks/5')
  expect(links).not.toContain('/student/exams/6')
  // A three-question paper reads as one, with what each part is answered in
  expect(container.textContent).toContain('3 questions · SQL and Python')
})
