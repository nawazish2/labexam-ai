// Screenshots of every screen for the report (issue #30), on a laptop (1440 wide) and a phone
// (390 wide), saved to docs/screenshots/desktop/ and docs/screenshots/phone/.
//
//   bun run screenshots
//
// It needs the server and the worker running, the demo accounts (`python -m app.users demo`),
// the five papers (`python -m app.practicals load`) and the demo exam
// (`python -m app.demo prepare`), whose results, copy check and student pages it shows. For
// the student's screens it makes an exam of its own from the DBMS paper's three questions,
// titled "DBMS Lab · Practical exam (screenshots)", seats the demo student (9990001) alone,
// sits it and signs it off, so the demo exam and the loaded papers are left as they were.
// Run it again any time: it makes a new exam each time. BASE_URL defaults to
// http://localhost:5173.

import { mkdir } from 'node:fs/promises'
import { type Browser, type BrowserContext, chromium, type Page } from 'playwright'

const BASE_URL = process.env.BASE_URL ?? 'http://localhost:5173'
const PASSWORD = process.env.E2E_PASSWORD ?? 'labexam-demo'
const TEACHER = process.env.E2E_TEACHER ?? 'teacher@example.com'
const STUDENT = process.env.E2E_STUDENT ?? '9990001'
const DEMO_EXAM = 'DSA Lab · Practical exam (demo)'
const PAPER = ['DBMS: SQL: joins and grouping', 'DBMS: SQL: subqueries and aggregates', 'DBMS: Functional dependencies']
const OUT = new URL('../../docs/screenshots/', import.meta.url).pathname
const SLOW = 180_000

type Pair = { desktop: Page; phone: Page }
type Session = { id: number; roll_no: string; seat: string; answers: { position: number; variant_id: number }[] }
type Exam = { id: number; title: string; status: string; sessions: Session[] }
type Problem = { id: number; title: string; variants: { id: number; solution: string; solution_language: string }[] }

const failures: string[] = []
let count = 0

async function signIn(browser: Browser, role: 'Teacher' | 'Student', login: string): Promise<Pair> {
  const desktop = await browser.newContext({ viewport: { width: 1440, height: 900 }, ignoreHTTPSErrors: true })
  const page = await desktop.newPage()
  await page.goto(`${BASE_URL}/login`)
  await page.getByRole('tab', { name: role }).click()
  await page.locator('input[name="username"]').fill(login)
  await page.locator('input[name="password"]').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.waitForURL(new RegExp(`/${role.toLowerCase()}`))
  // The phone shares the laptop's login cookie
  const phone = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
    ignoreHTTPSErrors: true,
    storageState: await desktop.storageState(),
  })
  return { desktop: page, phone: await phone.newPage() }
}

async function api<T>(context: BrowserContext, method: 'get' | 'post' | 'put', path: string, data?: unknown): Promise<T> {
  const response = await context.request[method](`${BASE_URL}/api${path}`, data === undefined ? {} : { data })
  if (!response.ok()) throw new Error(`${method.toUpperCase()} ${path} gave ${response.status()}: ${await response.text()}`)
  return (await response.json()) as T
}

/** Lets the page settle: requests done, fonts loaded, the editor drawn. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle', { timeout: 15_000 }).catch(() => {})
  await page.evaluate('document.fonts.ready')
  await page.waitForTimeout(800)
}

async function save(page: Page, folder: 'desktop' | 'phone', name: string) {
  await settle(page)
  await page.screenshot({ path: `${OUT}${folder}/${name}.jpg`, fullPage: true, type: 'jpeg', quality: 88 })
  count++
}

/** One screen on the laptop and on the phone. `ready` waits for what the screen must show. */
async function shot(pair: Pair, name: string, path: string | null, ready?: (page: Page) => Promise<unknown>) {
  for (const [folder, page] of [['desktop', pair.desktop], ['phone', pair.phone]] as const) {
    try {
      if (path !== null) await page.goto(`${BASE_URL}${path}`)
      if (ready) await ready(page)
      await save(page, folder, name)
      console.log(`ok  ${folder}/${name}`)
    } catch (error) {
      failures.push(`${folder}/${name}: ${String(error).split('\n')[0]}`)
      console.log(`--  ${folder}/${name} FAILED`)
    }
  }
}

/** A screen on the laptop only (the step happens once, in one browser). */
async function desktopShot(page: Page, name: string, ready?: () => Promise<unknown>) {
  try {
    if (ready) await ready()
    await save(page, 'desktop', name)
    console.log(`ok  desktop/${name}`)
  } catch (error) {
    failures.push(`desktop/${name}: ${String(error).split('\n')[0]}`)
    console.log(`--  desktop/${name} FAILED`)
  }
}

async function publicScreens(browser: Browser) {
  const desktop = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, ignoreHTTPSErrors: true })).newPage()
  const phone = await (
    await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, ignoreHTTPSErrors: true })
  ).newPage()
  const pair = { desktop, phone }
  await shot(pair, '01-landing', '/')
  await shot(pair, '02-sign-in', '/login')
  await shot(pair, '03-sign-in-student', '/login', (page) => page.getByRole('tab', { name: 'Student' }).click())
}

async function teacherScreens(teacher: Pair) {
  const context = teacher.desktop.context()
  const exams = await api<Exam[]>(context, 'get', '/exams')
  const demo = exams.find((exam) => exam.title === DEMO_EXAM)
  if (!demo) throw new Error(`No "${DEMO_EXAM}" exam: run python -m app.demo prepare first`)
  const full = await api<Exam>(context, 'get', `/exams/${demo.id}`)
  const copier = full.sessions.find((session) => session.roll_no === '9990206') ?? full.sessions[0]
  const honest = full.sessions.find((session) => session.roll_no === '9990201') ?? full.sessions[0]
  const draft = exams.find((exam) => exam.status === 'draft')
  const problems = await api<Problem[]>(context, 'get', '/problems')
  const sorting = problems.find((problem) => problem.title === 'DSA: Sorting') ?? problems[0]
  const sql = problems.find((problem) => problem.title === PAPER[0]) ?? problems[0]

  await shot(teacher, '10-teacher-home', '/teacher')
  await shot(teacher, '11-teacher-exams', '/teacher/exams')
  await shot(teacher, '12-teacher-new-exam', '/teacher/exams/new')
  if (draft) await shot(teacher, '13-teacher-exam-setup', `/teacher/exams/${draft.id}/setup`)
  await shot(teacher, '14-teacher-problems', '/teacher/problems')
  await shot(teacher, '15-teacher-new-problem', '/teacher/problems/new')
  await shot(teacher, '16-teacher-problem-code', `/teacher/problems/${sorting.id}`)
  await shot(teacher, '17-teacher-problem-sql', `/teacher/problems/${sql.id}`)
  await shot(teacher, '18-teacher-versions', `/teacher/problems/${sorting.id}/versions`)
  await shot(teacher, '19-teacher-students', '/teacher/students')
  await shot(teacher, '30-teacher-results', `/teacher/exams/${demo.id}/results`)
  await shot(teacher, '31-teacher-one-student-honest', `/teacher/exams/${demo.id}/results/${honest.id}`)
  await shot(teacher, '32-teacher-one-student-copier', `/teacher/exams/${demo.id}/results/${copier.id}`)
  await shot(teacher, '33-teacher-copy-check', `/teacher/exams/${demo.id}/copy`)
  await shot(teacher, '34-teacher-live-ended', `/teacher/exams/${demo.id}/live`)
}

/** The screenshot exam: the DBMS paper's three questions, the demo student seated alone. */
async function makeExam(teacher: BrowserContext): Promise<{ examId: number; answers: Map<number, Problem['variants'][0]> }> {
  const problems = await api<Problem[]>(teacher, 'get', '/problems')
  const paper = PAPER.map((title) => {
    const problem = problems.find((candidate) => candidate.title === title)
    if (!problem) throw new Error(`No "${title}" problem: run python -m app.practicals load first`)
    return problem
  })
  const exam = await api<{ id: number }>(teacher, 'post', '/exams', {
    title: 'DBMS Lab · Practical exam (screenshots)',
    questions: paper.map((problem) => ({ problem_id: problem.id })),
    duration_minutes: 120,
    languages: ['cpp', 'java', 'python', 'sql'],
    rows: 1,
    cols: 1,
  })
  await api(teacher, 'put', `/exams/${exam.id}/seats`, { students: [{ roll_no: STUDENT }] })
  // Each question's own version for this seat, so the student can hand in a right answer
  const seated = await api<Exam>(teacher, 'get', `/exams/${exam.id}`)
  const variants = new Map<number, Problem['variants'][0]>()
  for (const answer of seated.sessions[0].answers) {
    const problem = await api<Problem>(teacher, 'get', `/problems/${paper[answer.position].id}`)
    const variant = problem.variants.find((candidate) => candidate.id === answer.variant_id)
    if (variant) variants.set(answer.position, variant)
  }
  return { examId: exam.id, answers: variants }
}

async function studentScreens(teacher: Pair, student: Pair) {
  const context = teacher.desktop.context()
  const { examId, answers } = await makeExam(context)
  const exam = `/student/exams/${examId}`

  await shot(student, '20-student-my-exams', '/student')
  await shot(student, '21-student-waiting-room', exam)
  await api(context, 'post', `/exams/${examId}/start`)
  await shot(teacher, '22-teacher-live-room', `/teacher/exams/${examId}/live`)

  // The student's answers go in through the API, as the editor's autosave would send them, so
  // every editor below shows real code
  const studentApi = student.desktop.context()
  await student.desktop.goto(`${BASE_URL}${exam}`)
  await student.desktop.locator('.monaco-editor').first().waitFor({ timeout: 30_000 })
  for (const [position, variant] of answers) {
    await api(studentApi, 'put', `/student/exams/${examId}/code`, {
      question: position,
      language: variant.solution_language,
      code: variant.solution,
    })
  }
  await shot(student, '23-student-editor-q1-sql', exam, (page) => page.locator('.monaco-editor').first().waitFor())
  const editor = student.desktop
  await desktopShot(editor, '24-student-editor-q1-sample-run', async () => {
    await editor.getByRole('button', { name: /Run on sample data|Run sample tests/ }).click()
    await editor.getByText(/Running…/).waitFor({ state: 'detached', timeout: 60_000 })
  })
  for (const [index, label] of [[1, 'q2'], [2, 'q3']] as const) {
    await desktopShot(editor, `25-student-editor-${label}`, async () => {
      await editor.getByRole('tablist', { name: 'Questions' }).getByRole('tab').nth(index).click()
      await editor.locator(`#question-${index} .monaco-editor`).first().waitFor()
    })
  }
  await shot(teacher, '26-teacher-live-coding', `/teacher/exams/${examId}/live`)

  await editor.getByRole('button', { name: /Hand in my (paper|answer)/ }).click()
  await desktopShot(editor, '27-student-hand-in-confirm', () => editor.getByRole('dialog').waitFor())
  await editor.getByRole('dialog').getByRole('button', { name: /Hand in my (paper|answer)/ }).click()
  await editor.getByRole('heading', { name: /^Handed in/ }).waitFor()
  await desktopShot(editor, '28-student-handed-in', () => editor.getByText(/passed/).first().waitFor({ timeout: 60_000 }))
  await editor.getByText(/^Your questions are ready/).waitFor({ timeout: SLOW })
  await desktopShot(editor, '29-student-viva-ready')
  await editor.getByRole('button', { name: 'Start my viva' }).click()
  const replies = [
    'The query joins the two tables on their key, groups the rows, and keeps the groups the question asks for.',
    'I would add a WHERE clause before the GROUP BY so only those rows are counted.',
    'It prints the rows I worked out from the sample data.',
  ]
  for (const [index, reply] of replies.entries()) {
    await editor.getByText(`Question ${index + 1} of 3`).waitFor({ timeout: SLOW })
    const type = editor.getByRole('button', { name: 'Type instead' })
    await type.or(editor.locator('textarea[id^="answer-"]')).first().waitFor()
    if (index === 0) await desktopShot(editor, '40-student-viva-speak')
    if (await type.isVisible()) await type.click()
    await editor.locator('textarea[id^="answer-"]').fill(reply)
    await desktopShot(editor, `4${index + 1}-student-viva-q${index + 1}`)
    await editor.getByRole('button', { name: /Next question|Finish my viva/ }).click()
  }
  await editor.getByRole('heading', { name: /You’re done/ }).waitFor({ timeout: SLOW })
  await shot(student, '44-student-done', exam)

  // The teacher signs off; then the student sees the marks
  const results = teacher.desktop
  await results.goto(`${BASE_URL}/teacher/exams/${examId}/results`)
  const confirm = results.getByRole('button', { name: 'Confirm 1 ready' })
  await confirm.waitFor({ timeout: SLOW })
  const session = (await api<Exam>(context, 'get', `/exams/${examId}`)).sessions[0]
  await shot(teacher, '45-teacher-one-student-dbms', `/teacher/exams/${examId}/results/${session.id}`)
  await results.goto(`${BASE_URL}/teacher/exams/${examId}/results`)
  await confirm.click()
  await results.getByRole('dialog').getByRole('button', { name: 'Confirm', exact: true }).click()
  await results.getByRole('button', { name: 'Nothing ready to confirm' }).waitFor()
  await shot(student, '46-student-marks', `/student/marks/${examId}`, (page) => page.getByText(/passed/).first().waitFor())
  await shot(student, '47-student-marks-list', '/student/marks')
}

async function main() {
  await mkdir(`${OUT}desktop`, { recursive: true })
  await mkdir(`${OUT}phone`, { recursive: true })
  const browser = await chromium.launch()
  try {
    await publicScreens(browser)
    const teacher = await signIn(browser, 'Teacher', TEACHER)
    await teacherScreens(teacher)
    const student = await signIn(browser, 'Student', STUDENT)
    await studentScreens(teacher, student)
  } catch (error) {
    failures.push(String(error))
  } finally {
    await browser.close()
  }
  console.log(`\n${count} screenshots in docs/screenshots/`)
  if (failures.length) {
    console.log(`Not taken:\n  ${failures.join('\n  ')}`)
    process.exitCode = 1
  }
}

await main()
