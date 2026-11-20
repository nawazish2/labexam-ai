// What a Python ML lab needs on top of a plain problem: the data files every run gets, such as a
// CSV dataset, and how outputs are compared, since a model's score is a number near the expected
// one rather than exactly it.

import { useRef, useState } from 'react'

import { Button, TextField } from '@/components/paper'
import { Segmented } from '@/components/teacher/ProblemParts'
import { fileName, type FormFile, MAX_FILE, MAX_FILES, MAX_FILES_TOTAL, pickedFile } from '@/lib/problems'
import { type Checker, comparedBy, fileSize } from '@/lib/student'

const CHECKERS: { key: Checker; label: string }[] = [
  { key: 'exact', label: 'Exactly' },
  { key: 'close', label: 'Close numbers' },
  { key: 'at_least', label: 'At least' },
]

/** The data files: picked from the computer, listed with their first lines, removable. */
export function DataFilesPanel({
  files,
  onChange,
}: {
  files: FormFile[]
  /** `added` is true when the change adds files, so the caller can raise the limits */
  onChange: (files: FormFile[], added: boolean) => void
}) {
  const picker = useRef<HTMLInputElement>(null)
  const [error, setError] = useState<string | null>(null)

  const add = async (list: FileList | null) => {
    setError(null)
    const picked: FormFile[] = []
    for (const file of Array.from(list ?? [])) {
      if (file.size > MAX_FILE) return setError(`${file.name} is over ${MAX_FILE / 1_000_000} MB.`)
      const content = await file.text()
      if (content.includes('\0')) return setError(`${file.name} isn't a text file. Save it as CSV first.`)
      picked.push(pickedFile(fileName(file.name), content))
    }
    // A file picked again under the same name replaces the one in the list
    const names = new Set(picked.map((file) => file.name))
    const next = [...files.filter((file) => !names.has(file.name)), ...picked]
    if (next.length > MAX_FILES) return setError(`A problem can have up to ${MAX_FILES} data files.`)
    if (next.reduce((sum, file) => sum + file.size, 0) > MAX_FILES_TOTAL) {
      return setError(`The data files can come to ${MAX_FILES_TOTAL / 1_000_000} MB together.`)
    }
    if (picked.length) onChange(next, true)
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h3 className="m-0 text-lg font-semibold">Data files</h3>
        <span className="paper-cap">for ML labs · next to the program on every run</span>
        <input
          ref={picker}
          type="file"
          multiple
          accept=".csv,.tsv,.txt,.json,.data"
          aria-label="Choose data files"
          className="hidden"
          onChange={(event) => {
            void add(event.target.files)
            event.target.value = '' // the same file can be picked again
          }}
        />
      </div>
      {error && (
        <p role="alert" className="m-0 text-base text-red-pen">
          {error}
        </p>
      )}
      {files.length === 0 ? (
        <p className="m-0 text-base text-muted">
          None. A program reads a file by its name, such as <span className="font-mono text-sm">pd.read_csv(&quot;marks.csv&quot;)</span>.
          Every variant gets the same files, and students see their first lines.
        </p>
      ) : (
        files.map((file) => (
          <div key={file.name} className="border-[1.5px] border-ink bg-sheet">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-rule py-1.5 pr-1.5 pl-3">
              <span className="truncate font-mono text-13 font-semibold">{file.name}</span>
              <span className="paper-cap">
                {fileSize(file.size)} · {file.lines} {file.lines === 1 ? 'line' : 'lines'}
                {file.content !== undefined && ' · not saved'}
              </span>
              <div className="flex-1" />
              <Button variant="text" size="sm" aria-label={`Remove ${file.name}`} onClick={() => onChange(files.filter((other) => other.name !== file.name), false)}>
                Remove
              </Button>
            </div>
            <pre className="m-0 max-h-36 overflow-auto px-3 py-2 font-mono text-xs leading-[18px] text-ink-2">
              {file.preview || '(empty)'}
              {file.lines > 6 && <span className="text-muted">{'\n'}… {file.lines - 6} more lines</span>}
            </pre>
          </div>
        ))
      )}
      <Button variant="secondary" size="sm" className="self-start" disabled={files.length >= MAX_FILES} onClick={() => picker.current?.click()}>
        Add a data file
      </Button>
    </div>
  )
}

/** How outputs are compared: exactly, numbers within a tolerance, or numbers at least as high. */
export function CheckerFields({
  checker,
  tolerance,
  onChange,
}: {
  checker: Checker
  tolerance: number
  onChange: (change: { checker?: Checker; tolerance?: number }) => void
}) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="flex flex-col gap-1.5">
          <span className="font-mono text-13 font-semibold tracking-[0.04em]">Outputs must match</span>
          <Segmented label="Outputs must match" value={checker} options={CHECKERS} onChange={(key) => onChange({ checker: key })} />
        </div>
        {checker !== 'exact' && (
          <TextField
            label="Tolerance"
            type="number"
            min={0}
            step={0.001}
            value={tolerance}
            onChange={(event) => onChange({ tolerance: Math.max(0, Number(event.target.value)) })}
            wrapperClassName="w-[160px]"
          />
        )}
      </div>
      <p className="m-0 text-base text-muted">
        {comparedBy(checker, tolerance)}
        {checker === 'close' && ' For a model’s loss or a fitted value.'}
        {checker === 'at_least' && ' For a model’s accuracy or score: a better model passes too.'}
      </p>
    </div>
  )
}
