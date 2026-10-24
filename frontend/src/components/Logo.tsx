import { cn } from '@/lib/utils'

/** The LabExam AI mark: a teal rounded square with a check. Use `onDark` on dark backgrounds. */
export function Logo({ className, onDark = false }: { className?: string; onDark?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={cn('size-7 shrink-0', className)}>
      <rect width="24" height="24" rx="6" className={onDark ? 'fill-teal-500' : 'fill-teal-700'} />
      <path
        d="M7 12.5l3 3 7-7"
        fill="none"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
        className={onDark ? 'stroke-teal-950' : 'stroke-white'}
      />
    </svg>
  )
}
