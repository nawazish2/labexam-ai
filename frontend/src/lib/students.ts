// The class list for the teacher (app/api/students.py): importing a CSV file, fixing a typo,
// new passwords and removing an account added by mistake.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiDelete, apiPost, apiPut } from '@/lib/api'
import { type StudentSummary, studentsKey } from '@/lib/teacher'

export interface NewLogin {
  id: number | null
  name: string
  roll_no: string
  /** Shown once, in the answer that made it; nobody can look it up again */
  password: string | null
}

export interface ImportResult {
  dry_run: boolean
  /** Nothing is added while any row has a problem */
  problems: { line: number; message: string }[]
  added: NewLogin[]
  /** Roll numbers already added with the same email, left alone */
  already_there: string[]
}

export interface StudentIn {
  name: string
  roll_no: string
  email: string
}

export function useImport() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (body: { csv: string; dry_run: boolean }) => apiPost<ImportResult>('/students/import', body),
    onSuccess: (result) => {
      if (!result.dry_run) queryClient.invalidateQueries({ queryKey: studentsKey })
    },
  })
}

/** A dry run of the import: what the file would add, and which rows need fixing first. */
export function useImportCheck(csv: string) {
  return useQuery({
    queryKey: ['import-check', csv],
    queryFn: () => apiPost<ImportResult>('/students/import', { csv, dry_run: true }),
    gcTime: 0,
    staleTime: Infinity,
    retry: false,
  })
}

export function useStudentActions() {
  const queryClient = useQueryClient()
  const refresh = () => queryClient.invalidateQueries({ queryKey: studentsKey })
  return {
    update: useMutation({
      mutationFn: ({ id, ...body }: StudentIn & { id: number }) => apiPut<StudentSummary>(`/students/${id}`, body),
      onSuccess: refresh,
    }),
    resetPassword: useMutation({
      mutationFn: (id: number) => apiPost<NewLogin>(`/students/${id}/password`),
    }),
    remove: useMutation({
      mutationFn: (id: number) => apiDelete(`/students/${id}`),
      onSuccess: refresh,
    }),
  }
}

/** One student as a CSV file the import understands, for "Add one student". */
export function oneStudentCsv(student: StudentIn): string {
  const cell = (value: string) => `"${value.replaceAll('"', '""')}"`
  return `name,roll no,email\n${[student.name, student.roll_no, student.email].map(cell).join(',')}\n`
}
