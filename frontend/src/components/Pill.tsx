import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

// The state colours from the design tokens. Orange is only ever a flag on top of a state, and
// red only an error.
const TONES = {
  grey: 'bg-line text-ink-2',
  dark: 'bg-ink text-white',
  blue: 'bg-coding-tint text-[#1d4ed8]',
  amber: 'bg-running-tint text-[#b45309]',
  teal: 'bg-viva-tint text-[#2d5f6b]',
  orange: 'bg-flag-tint text-[#c2410c]',
  green: 'bg-pass-tint text-[#15803d]',
  red: 'bg-fail-tint text-fail',
  ready: 'bg-white text-ink shadow-[inset_0_0_0_1px_#1d1d1f]',
} as const

const DOTS: Partial<Record<keyof typeof TONES, string>> = {
  blue: 'bg-coding',
  amber: 'bg-running',
  teal: 'bg-viva',
  orange: 'bg-flag',
  green: 'bg-pass',
  red: 'bg-fail',
}

export type Tone = keyof typeof TONES

export function Pill({
  tone = 'grey',
  dot = false,
  live = false,
  className,
  children,
}: {
  tone?: Tone
  /** A coloured dot in front; `live` makes it breathe, for something happening right now */
  dot?: boolean
  live?: boolean
  className?: string
  children: ReactNode
}) {
  return (
    <span
      className={cn(
        'inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full px-2.5 text-xs font-medium whitespace-nowrap',
        TONES[tone],
        className,
      )}
    >
      {(dot || live) && (
        <span
          className={cn('size-1.5 rounded-full', DOTS[tone] ?? 'bg-current', live && 'animate-breathe')}
        />
      )}
      {children}
    </span>
  )
}
