// The exam-paper design system (docs/design/DESIGN.md, section 4). Pages import from here.
// The code editor (RuledEditor) is not exported here: it brings Monaco, so pages lazy-load it.

export { Button, Chip, ChipGroup } from '@/components/paper/Button'
export { AnswerSheet, HighlightedCode } from '@/components/paper/Code'
export { CandidateStrip, ExamMasthead, RollBoxes } from '@/components/paper/Exam'
export { Dialog, DialogClose } from '@/components/paper/Dialog'
export { Checkbox, SelectField, TextAreaField, TextField } from '@/components/paper/Field'
export { HeaderUser, Nav, Page, PageHeader, PageTitle, Wordmark } from '@/components/paper/Layout'
export { type NavItem, STUDENT_NAV, TEACHER_NAV } from '@/components/paper/nav'
export { Cross, TestRow, type TestStatus, Tick } from '@/components/paper/Marks'
export { ErrorBanner, Skeleton, Spinner, StatePanel } from '@/components/paper/States'
export { Card, CardHeader, DefinitionRows, NumberedList, type Stat, StatRow } from '@/components/paper/Surfaces'
export { Clip, Pager, Table, Td, Th } from '@/components/paper/Table'
