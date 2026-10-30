import { afterEach, beforeEach, expect, test } from 'bun:test'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Window } from 'happy-dom'
import { act, useLayoutEffect } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router'

import { startingAnswer, useAutosave } from '../src/lib/examSession'
import type { MyExam, StudentExam } from '../src/lib/student'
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
  const current = useAutosave(1, 7, initial, 'base')
  useLayoutEffect(() => { autosave = current })
  return null
}

function recover(savedAt: string, code: string) {
  return startingAnswer({
    exam_id: 1, language: 'python', languages: ['python'], saved_at: savedAt, code,
  } as StudentExam, 7, () => '')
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
  let saving!: Promise<void>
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
  let saving!: Promise<void>
  await act(async () => { autosave.change('python', 'sent'); saving = autosave.flush() })
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'saved' })); await saving })
  expect(recover('saved', 'sent').unsaved).toBe(false)
  expect(autosave.state.kind).toBe('saved')
})

test('sample-run acknowledgement preserves subsequent typing across refresh', async () => {
  let run!: Promise<{ saved_at: string }>
  let flushing!: Promise<void>
  let finish!: (value: { saved_at: string }) => void
  await act(async () => {
    run = autosave.save(() => new Promise((resolve) => { finish = resolve }))
    autosave.change('python', 'typed during run')
    flushing = autosave.flush()
  })
  expect(calls).toHaveLength(0)
  await act(async () => { finish({ saved_at: 'run-save' }); await run; await Promise.resolve() })
  expect(recover('run-save', 'original').code).toBe('typed during run')
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'flush-save' })); await flushing })
  expect(recover('flush-save', 'typed during run').code).toBe('typed during run')
  await act(async () => autosave.change('python', 'typed after run'))
  expect(recover('flush-save', 'typed during run').code).toBe('typed after run')
})

test('sample run waits for autosave and uses the latest answer', async () => {
  let saving!: Promise<void>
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
  let saving!: Promise<void>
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
  client.setQueryData(['student', 'exams', 1], { languages: ['python'], test_marks: 10, viva_marks: 0, duration_minutes: 60 })
  await act(async () => root.render(
    <QueryClientProvider client={client}><MemoryRouter><MyExamsPage /></MemoryRouter></QueryClientProvider>,
  ))
  const links = Array.from(container.querySelectorAll('a')).map((a) => a.getAttribute('href'))
  for (const id of [1, 2, 3, 4]) expect(links).toContain(`/student/exams/${id}`)
  expect(links).toContain('/student/exams/5/marks')
  expect(links).not.toContain('/student/exams/6')
})

test('refresh during an in-flight save warns before leaving', async () => {
  let saving!: Promise<void>
  await act(async () => {
    autosave.change('python', 'sent')
    saving = autosave.flush()
  })
  const leaving = new window.Event('beforeunload', { cancelable: true })
  window.dispatchEvent(leaving)
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'saved' })); await saving })
  expect(leaving.defaultPrevented).toBe(true)
})

test('deadline flush waits for an active save and persists subsequent typing', async () => {
  let first!: Promise<void>
  let deadline!: Promise<void>
  await act(async () => {
    autosave.change('python', 'old')
    first = autosave.flush()
    autosave.change('python', 'final answer')
    deadline = autosave.flush()
  })
  await act(async () => {
    calls[0].resolve(Response.json({ saved_at: 'first' }))
    await first
    await Promise.resolve()
  })
  const queuedFinal = calls.length === 2
  if (queuedFinal) {
    expect(calls[1].body.code).toBe('final answer')
    await act(async () => { calls[1].resolve(Response.json({ saved_at: 'final' })); await deadline })
  }
  expect(queuedFinal).toBe(true)
})

test('flush retries the latest answer after a pending save fails', async () => {
  let fail!: (error: Error) => void
  let saving!: Promise<unknown>
  let flushing!: Promise<void>
  await act(async () => {
    autosave.change('python', 'old')
    saving = autosave.save(() => new Promise((_resolve, reject) => { fail = reject })).catch(() => {})
    autosave.change('python', 'latest')
    flushing = autosave.flush()
  })
  await act(async () => { fail(new Error('offline')); await saving; await Promise.resolve() })
  expect(calls[0].body.code).toBe('latest')
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'retried' })); await flushing })
  expect(autosave.state.kind).toBe('saved')
})

test('flush waits without duplicating an unchanged pending save', async () => {
  let saving!: Promise<void>
  let flushing!: Promise<void>
  let finished = false
  await act(async () => {
    autosave.change('python', 'sent')
    saving = autosave.flush()
    flushing = autosave.flush().then(() => { finished = true })
  })
  expect(finished).toBe(false)
  await act(async () => { calls[0].resolve(Response.json({ saved_at: 'saved' })); await saving; await flushing })
  expect(calls).toHaveLength(1)
  expect(autosave.state.kind).toBe('saved')
})
