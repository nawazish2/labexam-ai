// Product rules from docs/design/DESIGN.md (section 5) that can be checked by reading the code.

import { expect, test } from 'bun:test'
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const SRC = join(import.meta.dir, '..', 'src')

function filesUnder(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? filesUnder(join(dir, entry.name)) : [join(dir, entry.name)],
  )
}

// Rule 1: red pen is the teacher's. A student sees it only on My marks, once marks are out.
const MAY_USE_RED_PEN = ['YourMarksPage.tsx', 'MarksPage.tsx']

test('student pages never draw in red pen, except My marks', () => {
  const offenders = [...filesUnder(join(SRC, 'pages', 'student')), ...filesUnder(join(SRC, 'components', 'student'))]
    .filter((file) => !MAY_USE_RED_PEN.some((name) => file.endsWith(name)))
    .filter((file) => {
      const code = readFileSync(file, 'utf8')
      return (
        /\bRedPen(Oval)?\b/.test(code) ||
        /\bred-pen\b/.test(code) ||
        /audience="teacher"/.test(code) ||
        /variant="pen(-outline)?"/.test(code)
      )
    })
  expect(offenders).toEqual([])
})

test('the barrel file does not hand out the red pen', () => {
  // Pages that may use it import it from components/paper/Marks on purpose
  const barrel = readFileSync(join(SRC, 'components', 'paper', 'index.ts'), 'utf8')
  expect(barrel).not.toMatch(/\bRedPen/)
})
