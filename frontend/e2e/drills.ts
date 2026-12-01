// The two student-laptop drills of a test round (docs/test-rounds.md), in a real browser:
//
//   1. Close the tab mid-exam and open the exam again: the code and the clock are back.
//   2. Lose the network while typing: the page says it keeps the code on this laptop, and once
//      the network is back the code reaches the server by itself.
//
//   bun run e2e:drills
//
// BASE_URL is the site (default http://localhost:5173; the deployed address works the same).
// E2E_TEACHER and E2E_PASSWORD are a teacher's login (default the demo teacher). The teacher's
// part goes through the API: a new student, an A + B problem and a one-seat exam, titled
// "Drills <tag>". The student's part goes through the pages. It leaves the exam behind.

import { type BrowserContext, chromium, type Page } from 'playwright'

const BASE_URL = (process.env.BASE_URL ?? 'http://localhost:5173').replace(/\/$/, '')
const TEACHER = process.env.E2E_TEACHER ?? 'teacher@example.com'
const PASSWORD = process.env.E2E_PASSWORD ?? 'labexam-demo'
const TAG = process.env.DRILL_TAG ?? `D${new Date().toISOString().slice(5, 16).replace(/\D/g, '')}`
const STATEMENT = 'Read two integers and print their sum.'
const FIRST = 'a, b = map(int, input().split())\n'
const SECOND = 'print(a + b)\n'
// The exam page saves every few seconds, and retries once the network is back
const SAVE_WAIT = 30_000

const step = (text: string) => console.log(`  ok   ${text}`)

async function api<T>(context: BrowserContext, method: 'get' | 'post' | 'put', path: string, data?: unknown): Promise<T> {
  const response = await context.request[method](`${BASE_URL}/api${path}`, data === undefined ? {} : { data })
  if (!response.ok()) throw new Error(`${method.toUpperCase()} ${path} gave ${response.status()}: ${await response.text()}`)
  return (await response.json()) as T
}

async function until<T>(what: string, check: () => Promise<T | null | undefined | false>, ms = 60_000): Promise<T> {
  const end = Date.now() + ms
  while (Date.now() < end) {
    const value = await check()
    if (value) return value
    await new Promise((done) => setTimeout(done, 1000))
  }
  throw new Error(`Timed out waiting for ${what}`)
}

type Exam = { id: number; sessions: { id: number }[] }
type Detail = { answers: { code: string | null }[]; deadline: string | null }

/** A new student and a started one-seat exam; returns the student's login and the exam. */
async function setUp(teacher: BrowserContext) {
  const roll = `${TAG}-D1`
  const made = await api<{ added: { roll_no: string; password: string }[]; problems: unknown[] }>(teacher, 'post', '/students/import', {
    csv: `name,roll no,email\nDrill student,${roll},${roll.toLowerCase()}@round.example.com\n`,
  })
  if (made.problems.length || !made.added.length) throw new Error(`Couldn't add the drill student: ${JSON.stringify(made)}`)
  const problem = await api<{ id: number }>(teacher, 'post', '/problems', {
    title: `A + B (drills ${TAG})`,
    statement: STATEMENT,
    solution: FIRST + SECOND,
    solution_language: 'python',
    tests: [
      { input: '2 3\n', expected_output: '5\n', sample: true },
      { input: '10 20\n', expected_output: '30\n', sample: false },
    ],
  })
  await until('the problem\'s solution check', async () => {
    const saved = await api<{ variants: { check: { status: string } | null }[] }>(teacher, 'get', `/problems/${problem.id}`)
    const status = saved.variants[0].check?.status
    if (status && status !== 'checking' && status !== 'passed') throw new Error(`The solution check: ${status}`)
    return status === 'passed'
  }, 120_000)
  const exam = await api<Exam>(teacher, 'post', '/exams', {
    title: `Drills ${TAG}`,
    questions: [{ problem_id: problem.id }],
    duration_minutes: 30,
    languages: ['python'],
    rows: 1,
    cols: 1,
  })
  await api(teacher, 'put', `/exams/${exam.id}/seats`, { students: [{ roll_no: roll }] })
  const started = await api<Exam>(teacher, 'post', `/exams/${exam.id}/start`)
  return { roll, password: made.added[0].password, examId: exam.id, sessionId: started.sessions[0].id }
}

async function editorText(page: Page) {
  return (await page.locator('.monaco-editor .view-lines').first().innerText()).replace(/ /g, ' ')
}

async function secondsLeft(page: Page) {
  const text = (await page.getByRole('timer', { name: 'Time remaining' }).textContent()) ?? ''
  const parts = text.trim().split(':').map(Number)
  return parts.reduce((total, part) => total * 60 + part, 0)
}

async function typeAtEnd(page: Page, text: string) {
  await page.locator('.monaco-editor').first().click()
  await page.keyboard.press('ControlOrMeta+End')
  await page.keyboard.insertText(text)
}

async function main() {
  const browser = await chromium.launch()
  // A certificate the lab's laptops trust but this machine doesn't is fine for a drill
  const teacher = await browser.newContext({ ignoreHTTPSErrors: true })
  const student = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1440, height: 900 } })
  let page: Page | null = null
  try {
    await api(teacher, 'post', '/auth/login', { login: TEACHER, password: PASSWORD })
    const { roll, password, examId, sessionId } = await setUp(teacher)
    const detail = () => api<Detail>(teacher, 'get', `/exams/${examId}/sessions/${sessionId}`)
    console.log(`Browser drills ${TAG} on ${BASE_URL}: exam ${examId}, student ${roll}`)

    page = await student.newPage()
    await page.goto(`${BASE_URL}/login`)
    await page.getByRole('tab', { name: 'Student' }).click()
    await page.locator('input[name="username"]').fill(roll)
    await page.locator('input[name="password"]').fill(password)
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await page.waitForURL(/\/student/)
    await page.goto(`${BASE_URL}/student/exams/${examId}`)
    await page.getByText(STATEMENT).waitFor()
    // Starter code goes; the first line of the answer is typed
    await page.locator('.monaco-editor').first().click()
    await page.keyboard.press('ControlOrMeta+A')
    await page.keyboard.press('Backspace')
    await page.keyboard.insertText(FIRST)
    await until('the first line to reach the server', async () => (await detail()).answers[0]?.code?.includes('split()'), SAVE_WAIT)
    const before = await secondsLeft(page)
    const deadline = (await detail()).deadline
    step('the student signed in, opened the exam and typed; autosave reached the server')

    // Drill 1: the tab closes and the student opens the address again
    await page.close()
    const closedAt = Date.now()
    page = await student.newPage()
    await page.goto(`${BASE_URL}/student/exams/${examId}`)
    await page.getByText(STATEMENT).waitFor()
    await until('the code to show again', async () => (await editorText(page!)).includes('map(int, input().split())'), 20_000)
    const after = await secondsLeft(page)
    const elapsed = (Date.now() - closedAt) / 1000
    if (after > before || before - after > elapsed + 5) throw new Error(`The clock jumped: ${before} s left, then ${after} s`)
    if ((await detail()).deadline !== deadline) throw new Error('The deadline changed after reopening the tab')
    step(`drill 1, tab closed and opened again: code back, clock went on (${before} s, then ${after} s left)`)

    // Drill 2: the Wi-Fi goes off while the student types, then comes back
    await student.setOffline(true)
    await typeAtEnd(page, SECOND)
    await page.getByText('Lost connection to the exam server.').waitFor({ timeout: SAVE_WAIT })
    await page.getByText('kept on this laptop').waitFor({ timeout: SAVE_WAIT })
    if ((await detail()).answers[0]?.code?.includes('print(a + b)')) throw new Error('The server got the code while offline?')
    step('drill 2, network off: the page says the code is kept on this laptop')
    await student.setOffline(false)
    await until('the offline typing to reach the server', async () => (await detail()).answers[0]?.code?.includes('print(a + b)'), SAVE_WAIT)
    await page.getByText('Lost connection to the exam server.').waitFor({ state: 'hidden', timeout: SAVE_WAIT })
    step('drill 2, network back: the code typed offline reached the server by itself')

    await page.getByRole('button', { name: 'Hand in my answer' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'Hand in my answer' }).click()
    await page.getByRole('heading', { name: /^Handed in/ }).waitFor()
    step('handed in after both drills')
    console.log('Browser drills passed.')
  } catch (error) {
    await page?.screenshot({ path: 'e2e/failure.png', fullPage: true }).catch(() => {})
    console.error(`  FAIL ${error}\n  A screenshot is in frontend/e2e/failure.png`)
    process.exitCode = 1
  } finally {
    await browser.close()
  }
}

await main()
