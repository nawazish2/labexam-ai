// Problems and their versions for the teacher (app/api/problems.py, app/api/variants.py): the
// original with its solution and tests, the versions the model writes from it, and approving the
// ones students may get.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiDelete, apiGet, apiPatch, apiPost, apiPut } from '@/lib/api'
import type { Checker, DataFile, Language } from '@/lib/student'
import { type Check, type ProblemSummary, problemsKey } from '@/lib/teacher'

/** Versions to aim for: more make it harder to copy from further along the row */
export const POOL_TARGET = 15
/** The fewest that keep all eight neighbours of a seat apart (app/exams.py, variant_step) */
export const POOL_MIN = 5

/** The lab's languages, in the order the switch shows them */
export const SOLUTION_LANGUAGES: Language[] = ['cpp', 'java', 'python', 'c', 'sql']

/** What a new solution starts from in each language */
export const STARTERS: Record<Language, string> = {
  c: '#include <stdio.h>\n\nint main(void) {\n    \n    return 0;\n}\n',
  cpp: '#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    \n}\n',
  java: 'import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner in = new Scanner(System.in);\n        \n    }\n}\n',
  python: 'import sys\n\n\ndef main():\n    data = sys.stdin.read().split()\n    \n\n\nmain()\n',
  sql: 'SELECT \n',
}

export interface TestIn {
  input: string
  expected_output: string
  /** Shown to students; only hidden tests give marks */
  sample: boolean
}

/** The limit app/api/problems.py enforces */
export const MAX_VIVA_INPUTS = 5

export interface Fallback {
  question: string
  answer: string
}

export interface Variant {
  id: number
  /** 0 is the teacher's original */
  number: number
  title: string | null
  statement: string
  solution: string
  solution_language: Language
  approved: boolean
  tests: (TestIn & { id: number })[]
  /** Spare inputs for the viva's "what does your code print" question; students never see them before */
  viva_inputs: string[]
  check: Check | null
  /** How big the solution is, to compare a version with the original */
  size: { tokens: number; complexity: number } | null
}

export interface Problem {
  id: number
  title: string
  time_limit_ms: number
  memory_limit_mb: number
  viva_fallbacks: Fallback[]
  checker: Checker
  tolerance: number
  files: DataFile[]
  created_at: string
  updated_at: string
  variants: Variant[]
}

/** A data file to save: without content it is the saved file of that name */
export interface FileIn {
  name: string
  content?: string
}

export interface ProblemIn {
  title: string
  statement: string
  solution: string
  solution_language: Language
  time_limit_ms: number
  memory_limit_mb: number
  tests: TestIn[]
  viva_inputs: string[]
  viva_fallbacks: Fallback[]
  checker: Checker
  tolerance: number
  files: FileIn[]
}

/** The data file limits app/api/problems.py enforces */
export const MAX_FILES = 5
export const MAX_FILE = 2_000_000
export const MAX_FILES_TOTAL = 4_000_000
const PREVIEW_LINES = 6

/** A file in the problem form: saved (no content) or just picked (with content) */
export type FormFile = DataFile & { content?: string }

/** What the server would show for a file that isn't saved yet */
export function pickedFile(name: string, content: string): FormFile {
  const lines = content.split(/\r?\n/)
  if (lines.at(-1) === '') lines.pop()
  const preview = lines
    .slice(0, PREVIEW_LINES)
    .map((line) => line.slice(0, 200))
    .join('\n')
  return { name, size: new TextEncoder().encode(content).length, lines: lines.length, preview, content }
}

/** A name the server takes: letters, digits, dots, dashes and underscores */
export function fileName(name: string): string {
  const cleaned = name.replace(/[^A-Za-z0-9._-]+/g, '_').replace(/^[._-]+/, '').slice(0, 100)
  return cleaned || 'data.csv'
}

/** Only name and content go to the server */
export const filesIn = (files: FormFile[]): FileIn[] =>
  files.map(({ name, content }) => (content === undefined ? { name } : { name, content }))

export type VariantIn = Pick<
  ProblemIn,
  'statement' | 'solution' | 'solution_language' | 'tests' | 'viva_inputs'
> & {
  title: string | null
}

export interface Generation {
  queued: number
  running: number
  failed: { error: string | null; finished_at: string | null }[]
  /** Recent candidates, newest first: kept as a version, or rejected and why */
  attempts: {
    accepted: boolean
    variant_id: number | null
    reason: string | null
    tokens: number | null
    complexity: number | null
    seconds: number
    created_at: string
  }[]
}

export const problemKey = (problemId: number) => ['teacher', 'problem', problemId]
const generationKey = (problemId: number) => ['teacher', 'problem', problemId, 'generation']

/** A version students may get: approved, and its solution passes its own tests */
export const inPool = (variant: Variant) => variant.approved && variant.check?.status === 'passed'

/** Where a problem stands on the list: versions to approve, not usable yet, or fine */
export type ProblemState = 'ready' | 'review' | 'not_ready'

export function problemState(problem: ProblemSummary): ProblemState {
  if (problem.check?.status !== 'passed') return 'not_ready'
  return problem.waiting > 0 ? 'review' : 'ready'
}

export function useProblem(problemId: number | null) {
  return useQuery({
    queryKey: problemKey(problemId ?? 0),
    queryFn: () => apiGet<Problem>(`/problems/${problemId}`),
    enabled: problemId !== null,
    // A solution check runs in the sandbox for a few seconds after every save
    refetchInterval: (query) =>
      query.state.data?.variants.some((variant) => variant.check?.status === 'checking') ? 1500 : false,
  })
}

export function useGeneration(problemId: number) {
  const queryClient = useQueryClient()
  return useQuery({
    queryKey: generationKey(problemId),
    queryFn: async () => {
      const generation = await apiGet<Generation>(`/problems/${problemId}/generation`)
      const before = queryClient.getQueryData<Generation>(generationKey(problemId))
      // A new candidate came in: it may be a new version waiting for review
      if (before && before.attempts[0]?.created_at !== generation.attempts[0]?.created_at) {
        queryClient.invalidateQueries({ queryKey: problemKey(problemId), exact: true })
        queryClient.invalidateQueries({ queryKey: problemsKey })
      }
      return generation
    },
    refetchInterval: (query) => (query.state.data && query.state.data.queued + query.state.data.running ? 3000 : false),
  })
}

export interface Outputs {
  compile_error: string | null
  /** One per input; status is the sandbox's, "Accepted" when the run was clean */
  outputs: { status: string; output: string; stderr: string }[]
}

export type SolutionRun = Pick<ProblemIn, 'solution' | 'solution_language' | 'time_limit_ms' | 'memory_limit_mb'> & {
  /** The data files as they are in the form; those without content are this problem's saved ones */
  problem_id?: number | null
  files?: FileIn[]
}

/** Runs a solution that isn't saved yet on each test's input, to fill in the expected outputs. */
export function useSolutionOutputs() {
  return useMutation({
    mutationFn: (body: SolutionRun & { inputs: string[] }) => apiPost<Outputs>('/problems/outputs', body),
  })
}

/** Saving and deleting problems, and everything done to their versions. */
export function useProblemActions(problemId: number | null) {
  const queryClient = useQueryClient()
  const saved = (problem: Problem) => {
    queryClient.setQueryData(problemKey(problem.id), problem)
    queryClient.invalidateQueries({ queryKey: problemsKey })
  }
  const base = `/problems/${problemId}`
  return {
    create: useMutation({ mutationFn: (body: ProblemIn) => apiPost<Problem>('/problems', body), onSuccess: saved }),
    update: useMutation({ mutationFn: (body: ProblemIn) => apiPut<Problem>(base, body), onSuccess: saved }),
    remove: useMutation({
      mutationFn: () => apiDelete(base),
      onSuccess: () => {
        queryClient.removeQueries({ queryKey: problemKey(problemId ?? 0) })
        queryClient.invalidateQueries({ queryKey: problemsKey })
      },
    }),
    generate: useMutation({
      mutationFn: (count: number) => apiPost<Generation>(`${base}/variants/generate`, { count }),
      onSuccess: (generation) => queryClient.setQueryData(generationKey(problemId ?? 0), generation),
    }),
    addVariant: useMutation({
      mutationFn: (body: VariantIn) => apiPost<Problem>(`${base}/variants`, body),
      onSuccess: saved,
    }),
    updateVariant: useMutation({
      mutationFn: ({ id, ...body }: VariantIn & { id: number }) => apiPut<Problem>(`${base}/variants/${id}`, body),
      onSuccess: saved,
    }),
    approve: useMutation({
      mutationFn: ({ id, approved }: { id: number; approved: boolean }) =>
        apiPatch<Problem>(`${base}/variants/${id}`, { approved }),
      onSuccess: saved,
    }),
    removeVariant: useMutation({
      mutationFn: (id: number) => apiDelete(`${base}/variants/${id}`),
      onSuccess: () => {
        queryClient.invalidateQueries({ queryKey: problemKey(problemId ?? 0), exact: true })
        queryClient.invalidateQueries({ queryKey: problemsKey })
      },
    }),
  }
}

/** Solution length or branching of a version against the original's, as the design words it. */
export function sizeChange(version: number, original: number): string {
  if (!original) return '–'
  const change = Math.round(((version - original) / original) * 100)
  if (Math.abs(change) < 3) return 'Same'
  return `${change > 0 ? '+' : '−'}${Math.abs(change)} %`
}
