// SQL answers. The sandbox prints each row as one line with the values split by " | "
// (backend/app/sql_runner.py), so a row's cells come back by splitting on that. The runner
// prints no column names, so the student's tables have none either.

/** The rows of the printed output, each split into its values */
export function sqlRows(text: string): string[][] {
  return text
    .split('\n')
    .map((line) => line.replace(/\r$/, ''))
    .filter((line) => line.trim() !== '')
    .map((line) => line.split(' | '))
}

export interface Table {
  name: string
  columns: string[]
}

const CREATE = /create\s+table\s+(?:if\s+not\s+exists\s+)?["`[]?(\w+)["`\]]?\s*\(/gi
const NOT_A_COLUMN = /^(primary|foreign|unique|check|constraint)$/i

/** The tables a sample's setup script creates, and their columns, for a short schema list.
 * Only CREATE TABLE is read; anything it can't follow is simply left out. */
export function sqlSchema(script: string): Table[] {
  const tables: Table[] = []
  for (const match of script.matchAll(CREATE)) {
    // The column list runs to the bracket that closes the one after the table name
    let depth = 1
    let end = match.index + match[0].length
    const start = end
    while (end < script.length && depth > 0) {
      if (script[end] === '(') depth++
      if (script[end] === ')') depth--
      end++
    }
    if (depth > 0) continue
    const parts: string[] = []
    let current = ''
    let inner = 0
    for (const char of script.slice(start, end - 1)) {
      if (char === '(') inner++
      if (char === ')') inner--
      if (char === ',' && inner === 0) {
        parts.push(current)
        current = ''
      } else {
        current += char
      }
    }
    parts.push(current)
    const columns = parts
      .map((part) => part.trim().split(/\s+/)[0]?.replace(/["`[\]]/g, '') ?? '')
      .filter((word) => word && !NOT_A_COLUMN.test(word))
    tables.push({ name: match[1], columns })
  }
  return tables
}
