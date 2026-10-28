import { cva, type VariantProps } from 'class-variance-authority'
import { Slot } from 'radix-ui'
import type * as React from 'react'

import { cn } from '@/lib/utils'

// Pill buttons from the design tokens: dark, light and soft; small 32, regular 36, large 44
const buttonVariants = cva(
  "inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 whitespace-nowrap rounded-full font-medium tracking-snug transition-all outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default:
          'bg-ink text-white shadow-[0_1px_2px_rgb(0_0_0/0.2),inset_0_1px_0_rgb(255_255_255/0.12)] hover:bg-ink-2',
        light: 'bg-white text-ink shadow-[0_0_0_1px_#d2d2d7,0_1px_2px_rgb(0_0_0/0.05)] hover:bg-g2',
        soft: 'bg-g1 text-ink hover:bg-line',
        destructive: 'bg-fail text-white hover:bg-fail/90',
        ghost: 'text-tx2 hover:bg-g1 hover:text-ink',
        link: 'text-link underline-offset-4 hover:underline',
        // The shadcn name, kept so older pages still read the same
        outline: 'bg-white text-ink shadow-[0_0_0_1px_#d2d2d7,0_1px_2px_rgb(0_0_0/0.05)] hover:bg-g2',
      },
      size: {
        default: 'h-9 px-4 text-sm',
        sm: 'h-8 gap-1.5 px-3 text-13',
        lg: 'h-11 gap-2 px-[22px] text-base',
        icon: 'size-9',
      },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  },
)

function Button({
  className,
  variant,
  size,
  asChild = false,
  ...props
}: React.ComponentProps<'button'> &
  VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : 'button'
  return (
    <Comp
      data-slot="button"
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

export { Button }
