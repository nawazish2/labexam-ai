import { type ClassValue, clsx } from 'clsx'
import { extendTailwindMerge } from 'tailwind-merge'

// Our own type sizes (text-cap, text-13) and tracking (tracking-snug, tracking-caps), so that
// tailwind-merge doesn't mistake them for colours and drop them next to text-ink
const twMerge = extendTailwindMerge({
  extend: { theme: { text: ['cap', '13'], tracking: ['snug', 'caps'] } },
})

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
