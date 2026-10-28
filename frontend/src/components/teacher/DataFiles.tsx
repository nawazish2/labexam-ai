// What a Python ML lab needs on top of a plain problem: the data files every run gets, such as a
// CSV dataset, and how outputs are compared, since a model's score is a number near the expected
// one rather than exactly it.

import { FileText, Upload, X } from 'lucide-react'
import { useRef, useState } from 'react'

import { Panel } from '@/components/Surface'
import { Field } from '@/components/teacher/ProblemParts'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { fileName, type FormFile, MAX_FILE, MAX_FILES, MAX_FILES_TOTAL, pickedFile } from '@/lib/problems'
import { type Checker, comparedBy, fileSize } from '@/lib/student'
import { cn } from '@/lib/utils'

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
    <Panel aria-label="Data files" className="flex flex-col gap-3.5 p-[22px]">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-lg font-semibold tracking-tight">Data files</h2>
        <span className="text-13 text-tx3">for ML labs: a CSV the program reads, next to it on every run</span>
        <Button
          variant="light"
          size="sm"
          className="ml-auto self-center"
          disabled={files.length >= MAX_FILES}
          onClick={() => picker.current?.click()}
        >
          <Upload />
          Add file
        </Button>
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
        <p role="alert" className="rounded-lg bg-fail-tint px-3.5 py-2.5 text-13 text-fail">
          {error}
        </p>
      )}
      {files.length === 0 ? (
        <p className="text-13 text-tx2">
          None. A program reads a file by its name, such as <span className="mono">pd.read_csv(&quot;marks.csv&quot;)</span>.
          Every version of the problem gets the same files, and students see their first lines.
        </p>
      ) : (
        files.map((file) => (
          <div key={file.name} className="overflow-hidden rounded-lg shadow-line">
            <div className="flex items-center gap-2.5 bg-g2 py-1.5 pr-1.5 pl-3">
              <FileText className="size-4 shrink-0 text-tx3" />
              <span className="mono truncate text-13 font-semibold">{file.name}</span>
              <span className="text-xs whitespace-nowrap text-tx3">
                {fileSize(file.size)} · {file.lines} {file.lines === 1 ? 'line' : 'lines'}
                {file.content !== undefined && ' · not saved'}
              </span>
              <Button
                variant="ghost"
                size="icon"
                className="ml-auto size-7"
                aria-label={`Remove ${file.name}`}
                onClick={() => onChange(files.filter((other) => other.name !== file.name), false)}
              >
                <X />
              </Button>
            </div>
            <pre className="mono max-h-36 overflow-auto border-t border-line px-3 py-2 text-xs leading-[18px] text-ink-2">
              {file.preview || '(empty)'}
              {file.lines > 6 && <span className="text-tx3">{'\n'}… {file.lines - 6} more lines</span>}
            </pre>
          </div>
        ))
      )}
    </Panel>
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
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Outputs must match">
          <span role="radiogroup" aria-label="Outputs must match" className="inline-flex self-start rounded-full bg-g1 p-[3px]">
            {CHECKERS.map((option) => (
              <button
                key={option.key}
                type="button"
                role="radio"
                aria-checked={checker === option.key}
                onClick={() => onChange({ checker: option.key })}
                className={cn(
                  'h-[30px] rounded-full px-3.5 text-13 whitespace-nowrap text-tx3',
                  checker === option.key && 'bg-white font-medium text-ink shadow-[0_1px_3px_rgb(0_0_0/0.1)]',
                )}
              >
                {option.label}
              </button>
            ))}
          </span>
        </Field>
        {checker !== 'exact' && (
          <Field label="Tolerance">
            <Input
              type="number"
              min={0}
              step={0.001}
              value={tolerance}
              onChange={(event) => onChange({ tolerance: Math.max(0, Number(event.target.value)) })}
            />
          </Field>
        )}
      </div>
      <p className="text-xs text-tx3">
        {comparedBy(checker, tolerance)}
        {checker === 'close' && ' For a model\'s loss or a fitted value.'}
        {checker === 'at_least' && ' For a model\'s accuracy or score: a better model passes too.'}
      </p>
    </div>
  )
}
