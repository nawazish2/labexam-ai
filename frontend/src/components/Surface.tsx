import type { ComponentProps, ReactNode } from 'react'

import { cn } from '@/lib/utils'

/** A white card, the one surface every page is built from. */
export function Panel({ className, ...props }: ComponentProps<'section'>) {
  return <section className={cn('rounded-xl bg-white shadow-card', className)} {...props} />
}

/** A grey note with an icon, for reassurance under a card. */
export function Note({ icon, children }: { icon?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex items-start gap-2.5 rounded-lg bg-g1 px-3.5 py-3 text-13 text-tx2 [&_svg]:mt-0.5 [&_svg]:size-4 [&_svg]:shrink-0">
      {icon}
      <span>{children}</span>
    </div>
  )
}
