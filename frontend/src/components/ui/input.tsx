import type * as React from 'react'

import { cn } from '@/lib/utils'

function Input({ className, type, ...props }: React.ComponentProps<'input'>) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        'h-[42px] w-full min-w-0 rounded-lg bg-white px-3.5 text-sm text-ink shadow-[inset_0_0_0_1px_#d2d2d7] transition-shadow outline-none placeholder:text-tx3 disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50',
        'focus-visible:shadow-[inset_0_0_0_1.5px_#1d1d1f,0_0_0_4px_rgb(0_0_0/0.07)]',
        'aria-invalid:shadow-[inset_0_0_0_1.5px_#b91c1c]',
        className,
      )}
      {...props}
    />
  )
}

export { Input }
