// One whole exam in a real browser (Chromium), as a student and a teacher would click through
// it: sign in, write code in the editor, hand in, take the viva by typing, the teacher signs
// off, and the student sees the marks.
//
//   bun run e2e
//
// It needs the server running with the demo accounts (`python -m app.users demo`), and uses
// BASE_URL (default http://localhost:5173). CI runs it against nginx over https. The teacher's
// problem and exam are made through the API to keep the test short; everything the student
// does goes through the pages. It leaves its exam behind, titled "Browser test <time>".

import { type Browser, type BrowserContext, chromium, type Page } from 'playwright'

const BASE_URL = process.env.BASE_URL ?? 'http://localhost:5173'
const PASSWORD = process.env.E2E_PASSWORD ?? 'labexam-demo'
const TEACHER = process.env.E2E_TEACHER ?? 'teacher@example.com'
const STUDENT = process.env.E2E_STUDENT ?? '9990001'
const CODE = 'a, b = map(int, input().split())\nprint(a + b)\n'
// Without a model the viva waits a minute for the fallback questions
const SLOW = 150_000

const step = (text: string) => console.log(`ok  ${text}`)

async function signIn(browser: Browser, role: 'Teacher' | 'Student', login: string) {
  // The lab's certificate authority isn't installed on the machine that runs this
  const context = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1440, height: 900 } })
  const page = await context.newPage()
  await page.goto(`${BASE_URL}/login`)
  await page.getByRole('tab', { name: role }).click()
  await page.locator('input[name="username"]').fill(login)
  await page.locator('input[name="password"]').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.waitForURL(new RegExp(`/${role.toLowerCase()}`))
  return { context, page }
}

async function api<T>(context: BrowserContext, method: 'get' | 'post' | 'put', path: string, data?: unknown): Promise<T> {
  const response = await context.request[method](`${BASE_URL}/api${path}`, data === undefined ? {} : { data })
  if (!response.ok()) throw new Error(`${method.toUpperCase()} ${path} gave ${response.status()}: ${await response.text()}`)
  return (await response.json()) as T
}

/** The teacher's part before the exam: a problem whose solution passes, and a started exam. */
async function startExam(teacher: BrowserContext, title: string): Promise<number> {
  const problem = await api<{ id: number }>(teacher, 'post', '/problems', {
    title: `A + B (${title})`,
    statement: 'Read two integers and print their sum.',
    solution: CODE,
    solution_language: 'python',
    tests: [
      { input: '2 3\n', expected_output: '5\n', sample: true },
      { input: '10 20\n', expected_output: '30\n', sample: false },
      { input: '-4 4\n', expected_output: '0\n', sample: false },
    ],
    viva_inputs: ['7 8\n'],
  })
  for (let tries = 0; ; tries++) {
    const saved = await api<{ variants: { check: { status: string } | null }[] }>(teacher, 'get', `/problems/${problem.id}`)
    const status = saved.variants[0].check?.status
    if (status === 'passed') break
    if (tries > 120 || (status && status !== 'checking')) throw new Error(`The problem's solution check: ${status}. Is the worker running?`)
    await new Promise((done) => setTimeout(done, 500))
  }
  const exam = await api<{ id: number }>(teacher, 'post', '/exams', {
    title,
    questions: [{ problem_id: problem.id }],
    duration_minutes: 30,
    languages: ['python'],
    rows: 1,
    cols: 1,
  })
  await api(teacher, 'put', `/exams/${exam.id}/seats`, { students: [{ roll_no: STUDENT }] })
  await api(teacher, 'post', `/exams/${exam.id}/start`)
  return exam.id
}

async function sitExam(page: Page, examId: number) {
  await page.goto(`${BASE_URL}/student/exams/${examId}`)
  await page.getByText('Read two integers and print their sum.').waitFor()
  step('the student sees their question')

  // Typed into the editor as a student would, replacing the starter code
  const editor = page.locator('.monaco-editor').first()
  await editor.click()
  await page.keyboard.press('ControlOrMeta+A')
  await page.keyboard.press('Backspace')
  await page.keyboard.insertText(CODE)
  await page.getByRole('button', { name: 'Hand in my answer' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Hand in my answer' }).click()
  await page.getByRole('heading', { name: /^Handed in/ }).waitFor()
  // The hidden tests show as a count: a big number, then "of 2 passed"
  const count = page.getByText('of 2 passed', { exact: true })
  await count.waitFor({ timeout: 60_000 })
  const passed = (await count.locator('..').textContent())?.replace(/\s/g, '')
  if (passed !== '2of2passed') throw new Error(`The hidden tests show "${passed}", not 2 of 2 passed`)
  step('code handed in and the hidden tests passed')

  await page.getByText(/^Your questions are ready/).waitFor({ timeout: SLOW })
  await page.getByRole('button', { name: 'Start my viva' }).click()
  await page.getByRole('timer', { name: 'Time remaining' }).waitFor()
  const answers = ['split() separates the two numbers on the line before int() reads them.', 'I would read a third value and add it too.', '15']
  for (const [index, answer] of answers.entries()) {
    await page.getByText(`Question ${index + 1} of 3`).waitFor()
    // Where the browser offers the microphone the page starts on speaking; typing is then
    // remembered for the next questions
    const type = page.getByRole('button', { name: 'Type instead' })
    await type.or(page.locator('textarea[id^="answer-"]')).first().waitFor()
    if (await type.isVisible()) await type.click()
    if (index === 2) await page.getByText('7 8', { exact: true }).waitFor() // the teacher's unseen viva input
    await page.locator('textarea[id^="answer-"]').fill(answer)
    await page.getByRole('button', { name: /Next question|Finish my viva/ }).click()
  }
  await page.getByRole('heading', { name: /You’re done/ }).waitFor()
  step('viva answered: explain, modify, and predict on an input the student had not seen')
}

async function signOff(page: Page, examId: number) {
  await page.goto(`${BASE_URL}/teacher/exams/${examId}/results`)
  // The model's scores arrive a little after the viva; the page refreshes by itself
  const confirmAll = page.getByRole('button', { name: 'Confirm 1 ready' })
  await confirmAll.waitFor({ timeout: SLOW })
  await confirmAll.click()
  await page.getByRole('dialog').getByRole('button', { name: 'Confirm', exact: true }).click()
  await page.getByRole('button', { name: 'Nothing ready to confirm' }).waitFor()
  step('the teacher signed off the marks')
}

async function main() {
  const browser = await chromium.launch()
  const title = `Browser test ${new Date().toISOString().slice(0, 19).replace('T', ' ')}`
  let last: Page | null = null
  try {
    const teacher = await signIn(browser, 'Teacher', TEACHER)
    last = teacher.page
    const examId = await startExam(teacher.context, title)
    step(`teacher signed in; exam "${title}" started`)

    const student = await signIn(browser, 'Student', STUDENT)
    last = student.page
    await sitExam(student.page, examId)

    last = teacher.page
    await signOff(teacher.page, examId)

    last = student.page
    await student.page.goto(`${BASE_URL}/student/marks/${examId}`)
    await student.page.getByText('2 of 2 passed').waitFor()
    // The predict answer was checked by running the student's own code on the unseen input
    await student.page.getByText('Matches what the code printed.').waitFor()
    step('the student sees the signed-off marks')
  } catch (error) {
    await last?.screenshot({ path: 'e2e/failure.png', fullPage: true }).catch(() => {})
    console.error(`FAILED at ${last?.url()}\n${error}\nA screenshot is in frontend/e2e/failure.png`)
    process.exitCode = 1
  } finally {
    await browser.close()
  }
}

await main()
