import { afterEach, beforeEach, expect, mock, test } from 'bun:test'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Window } from 'happy-dom'
import { act, useLayoutEffect } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import type { Me } from '../src/lib/api'
import type { StudentExam, Viva } from '../src/lib/student'

const browser = new Window({ url: 'https://localhost' })
Object.defineProperty(browser, 'isSecureContext', { value: true })
Object.assign(globalThis, {
  window: browser, document: browser.document, navigator: browser.navigator,
  localStorage: browser.localStorage, self: browser, IS_REACT_ACT_ENVIRONMENT: true,
})
let starts = 0
let stopped = 0
let acquisitions = 0
let permit: (stream: MediaStream) => void
class Recorder {
  static isTypeSupported() { return true }
  state = 'inactive'
  mimeType = 'audio/webm'
  onstop?: () => void
  start() { starts += 1; this.state = 'recording' }
  stop() { this.state = 'inactive'; this.onstop?.() }
}
Object.defineProperty(navigator, 'mediaDevices', {
  configurable: true,
  value: { getUserMedia: () => {
    acquisitions += 1
    return new Promise<MediaStream>((resolve) => { permit = resolve })
  } },
})
Object.assign(globalThis, {
  MediaRecorder: Recorder,
  AudioContext: class {
    createAnalyser() { return { fftSize: 0, frequencyBinCount: 1, getByteTimeDomainData() {} } }
    createMediaStreamSource() { return { connect() {} } }
    close() {}
  },
})
// Monaco's workers do not participate in the editor/query state tested here.
mock.module('../src/lib/monaco', () => ({
  EDITOR_OPTIONS: {}, MONACO_LANGUAGE: { python: 'python' }, monaco: { editor: { defineTheme: () => {} } },
}))
mock.module('@monaco-editor/react', () => ({
  default: (props: { defaultValue: string }) => <div data-editor>{props.defaultValue}</div>,
}))
const { useRecorder } = await import('../src/lib/recorder')
const { setSession, useMe, useSignIn } = await import('../src/lib/auth')
const { useMyExam, useClock } = await import('../src/lib/student')
const { EditorPage } = await import('../src/pages/student/EditorPage')
const { VivaPage } = await import('../src/pages/student/VivaPage')
let root: Root
let container: HTMLDivElement
let client: QueryClient
const originalFetch = globalThis.fetch
let recorder: ReturnType<typeof useRecorder>
function Recording() {
  const current = useRecorder(() => {})
  useLayoutEffect(() => { recorder = current })
  return null
}
const stream = () => ({ getTracks: () => [{ stop() { stopped += 1 } }] }) as unknown as MediaStream
const user = (id: number): Me => ({ id, name: `Student ${id}`, role: 'student', email: `${id}@example.com`, roll_no: String(id) })
beforeEach(() => {
  starts = stopped = acquisitions = 0
  localStorage.clear()
  client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  container = document.createElement('div')
  document.body.append(container)
  root = createRoot(container)
})
afterEach(async () => {
  await act(async () => root.unmount())
  client.clear()
  container.remove()
  globalThis.fetch = originalFetch
})
test('permission arriving after unmount releases the stream without recording', async () => {
  await act(async () => root.render(<Recording />))
  let pending!: Promise<void>
  await act(async () => { pending = recorder.start() })
  await act(async () => root.unmount())
  await act(async () => { permit(stream()); await pending })
  expect(starts).toBe(0)
  expect(stopped).toBe(1)
})
test('stop cancels pending microphone permission', async () => {
  await act(async () => root.render(<Recording />))
  let pending!: Promise<void>
  await act(async () => { pending = recorder.start(); recorder.stop() })
  await act(async () => { permit(stream()); await pending })
  expect(starts).toBe(0)
  expect(stopped).toBe(1)
})
test('repeated starts acquire and record only once', async () => {
  await act(async () => root.render(<Recording />))
  let pending!: Promise<void>
  await act(async () => { pending = recorder.start(); await recorder.start() })
  expect(acquisitions).toBe(1)
  await act(async () => { permit(stream()); await pending })
  expect(starts).toBe(1)
  await act(async () => recorder.stop())
  expect(stopped).toBe(1)
  expect(recorder.recording).toBe(false)
})
test('a late transcript preserves a manually typed correction', async () => {
  client.setQueryData(['me'], user(7))
  const pending = {
    state: 'answering', questions: [{ id: 1, kind: 'explain', question: 'Why?', input: null,
      answer: null, answer_mode: 'voice', transcript: 'pending', answered_at: 'now' }],
  }
  const key = ['student', 'exams', 1, 'viva']
  client.setQueryData(key, pending)
  const exam = {
    exam_id: 1, title: 'Exam', seat: 'A1', state: 'viva',
    answers: [{ position: 0, marks: 10, languages: ['python'], question: null, language: 'python', code: 'code', saved_at: null, result: null }],
  } as StudentExam
  await act(async () => root.render(
    <QueryClientProvider client={client}><VivaPage exam={exam} /></QueryClientProvider>,
  ))
  await act(async () => Array.from(container.querySelectorAll('button')).find((b) => b.textContent?.includes('Type instead'))!.click())
  const textarea = container.querySelector('textarea')!
  // happy-dom does not dispatch React's native textarea change event; use its rendered handler.
  const props = Object.keys(textarea).find((key) => key.startsWith('__reactProps'))!
  const handlers = (textarea as unknown as Record<string, { onChange: (event: { target: { value: string } }) => void }>)[props]
  await act(async () => handlers.onChange({ target: { value: 'my typed correction' } }))
  expect(textarea.value).toBe('my typed correction')
  await act(async () => {
    client.setQueryData<Viva>(key, { ...pending, questions: [{ ...pending.questions[0], answer: 'automatic transcript', transcript: 'done' }] } as Viva)
    await new Promise((resolve) => setTimeout(resolve, 20))
  })
  expect(textarea.value).toBe('my typed correction')
})
test('new login cancels old requests and never opens the previous student code', async () => {
  const key = ['student', 'exams', 8]
  const answer = (code: string, savedAt: string) => ({
    position: 0, marks: 10, languages: ['python'], question: null, language: 'python', code, saved_at: savedAt, result: null,
  })
  const oldExam = {
    exam_id: 8, title: 'Exam', seat: 'A1', state: 'coding', languages: ['python'],
    answers: [answer('student A secret code', 'saved-A')], saved_at: 'saved-A', now: new Date().toISOString(),
    deadline: null, duration_minutes: 60,
  } as StudentExam
  client.setQueryData(['me'], user(7))
  client.setQueryData(key, oldExam)
  let finishOld!: (value: unknown) => void
  const oldRequest = client.fetchQuery({
    queryKey: ['student', 'slow'], queryFn: () => new Promise((resolve) => { finishOld = resolve }),
  }).catch(() => {})
  // Login also clears caches left in a stale restored tab before exposing another identity.
  client.setQueryData(['me'], null)
  let login!: ReturnType<typeof useSignIn>
  function Login() {
    const current = useSignIn()
    useLayoutEffect(() => { login = current })
    return null
  }
  let resolveExam!: (value: Response) => void
  let runBody: { code: string } | undefined
  globalThis.fetch = ((url: string, init: RequestInit) => {
    if (url.endsWith('/auth/login')) return Promise.resolve(Response.json(user(9)))
    if (init?.method === 'POST') {
      runBody = JSON.parse(init.body as string)
      return Promise.resolve(Response.json({ id: 1, status: 'graded', saved_at: 'saved-run', results: [] }))
    }
    return new Promise<Response>((resolve) => { resolveExam = resolve })
  }) as typeof fetch
  await act(async () => root.render(<QueryClientProvider client={client}><Login /></QueryClientProvider>))
  await act(async () => { await login.mutateAsync({ login: '9', password: 'password' }) })
  await oldRequest
  finishOld('old student data')
  await Promise.resolve()
  expect(client.getQueryData(key)).toBeUndefined()
  expect(client.getQueryData(['student', 'slow'])).toBeUndefined()
  expect(client.getQueryData<Me>(['me'])?.id).toBe(9)
  const live = { clock: null, connected: true, offset: { current: 0 } } as ReturnType<typeof useClock>
  function Exam() {
    const exam = useMyExam(8)
    return exam.data ? <EditorPage exam={exam.data} live={live} /> : null
  }
  await act(async () => root.render(<QueryClientProvider client={client}><Exam /></QueryClientProvider>))
  expect(container.querySelector('[data-editor]')).toBeNull()
  await act(async () => {
    resolveExam(Response.json({ ...oldExam, answers: [answer('student B own code', 'saved-B')], saved_at: 'saved-B' }))
    await new Promise((resolve) => setTimeout(resolve, 20))
  })
  expect(container.querySelector('[data-editor]')?.textContent).toBe('student B own code')
  await act(async () => {
    Array.from(container.querySelectorAll('button')).find((b) => b.textContent?.includes('Run sample tests'))!.click()
    await new Promise((resolve) => setTimeout(resolve, 20))
  })
  expect(runBody?.code).toBe('student B own code')
})
test('session expiry clears account-specific queries', async () => {
  client.setQueryData(['me'], user(7))
  client.setQueryData(['student', 'exams'], ['private exam'])
  await setSession(client, null)
  expect(client.getQueryData(['me'])).toBeNull()
  expect(client.getQueryData(['student', 'exams'])).toBeUndefined()
})


test('/me expiry removes the previous account cache', async () => {
  client.setQueryData(['student', 'exams'], ['private exam'])
  globalThis.fetch = (() => Promise.resolve(Response.json({ detail: 'Please sign in.' }, { status: 401 }))) as typeof fetch
  function Profile() { useMe(); return null }
  await act(async () => {
    root.render(<QueryClientProvider client={client}><Profile /></QueryClientProvider>)
    await new Promise((resolve) => setTimeout(resolve, 20))
  })
  expect(client.getQueryData(['me'])).toBeNull()
  expect(client.getQueryData(['student', 'exams'])).toBeUndefined()
})

test('an expired clock socket removes the previous account cache', async () => {
  const originalSocket = globalThis.WebSocket
  class ClockSocket {
    static OPEN = 1
    static instance: ClockSocket
    onclose: ((event: { code: number }) => void) | null = null
    constructor() { ClockSocket.instance = this }
    close() {}
  }
  Object.assign(globalThis, { WebSocket: ClockSocket })
  client.setQueryData(['me'], user(7))
  client.setQueryData(['student', 'exams'], ['private exam'])
  function Clock() { useClock(1); return null }
  try {
    await act(async () => root.render(<QueryClientProvider client={client}><Clock /></QueryClientProvider>))
    await act(async () => {
      ClockSocket.instance.onclose?.({ code: 4401 })
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    expect(client.getQueryData(['me'])).toBeNull()
    expect(client.getQueryData(['student', 'exams'])).toBeUndefined()
    await act(async () => root.unmount())
  } finally {
    globalThis.WebSocket = originalSocket
  }
})
