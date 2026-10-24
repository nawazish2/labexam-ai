import { Link } from 'react-router'

import { cn } from '@/lib/utils'

/** The LabExam AI mark: a teal rounded square with a check. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={cn('size-7 shrink-0', className)}>
      <rect width="24" height="24" rx="6" className="fill-brand" />
      <path
        d="M7 12.5l3 3 7-7"
        fill="none"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="stroke-brand-foreground"
      />
    </svg>
  )
}

/** The mark and the name together, linking home. */
export function Brand({ to }: { to: string }) {
  return (
    <Link to={to} viewTransition className="flex items-center gap-2.5 rounded-md">
      <Logo />
      <span className="font-semibold tracking-tight">LabExam AI</span>
    </Link>
  )
}
