// The two navs. A teacher has four places to go, a student two (DESIGN.md, section 4).

export interface NavItem {
  to: string
  label: string
  /** Only an exact match marks it current (for a home page that is a prefix of the others) */
  end?: boolean
}

export const TEACHER_NAV: NavItem[] = [
  { to: '/teacher', label: 'Home', end: true },
  { to: '/teacher/exams', label: 'Exams' },
  { to: '/teacher/problems', label: 'Problems' },
  { to: '/teacher/students', label: 'Students' },
]

export const STUDENT_NAV: NavItem[] = [
  { to: '/student', label: 'My exams', end: true },
  { to: '/student/marks', label: 'My marks' },
]
