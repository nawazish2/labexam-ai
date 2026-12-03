import { cva, type VariantProps } from 'class-variance-authority'
import { Slot } from 'radix-ui'
import type { ComponentProps } from 'react'

import { cn } from '@/lib/utils'

// Square-cornered buttons in mono type. Primary is solid ink, secondary is an ink outline, text
// is an underlined link. "pen" and "pen-outline" are red and belong on teacher screens only,
// for acting on a flag (Review pair, Mark as copied).
const buttonVariants = cva(
  'paper-focus inline-flex shrink-0 cursor-pointer items-center justify-center gap-2.5 whitespace-nowrap rounded-xs border-[1.5px] font-mono text-sm font-semibold no-underline transition-[background-color,color,transform,box-shadow] duration-150 ease-out enabled:active:translate-x-[1.5px] enabled:active:translate-y-[1.5px] motion-reduce:transition-none motion-reduce:active:translate-x-0 motion-reduce:active:translate-y-0 disabled:cursor-not-allowed aria-disabled:cursor-not-allowed [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*=size-])]:size-4',
  {
    variants: {
      variant: {
        primary:
          'border-ink bg-ink text-sheet shadow-[2px_2px_0_var(--color-rule)] hover:bg-ink-2 enabled:active:shadow-none disabled:border-dashed disabled:border-faint disabled:bg-transparent disabled:text-muted disabled:shadow-none',
        secondary:
          'border-ink bg-transparent text-ink hover:bg-sheet disabled:border-faint disabled:text-faint',
        text: 'border-transparent bg-transparent text-ink underline decoration-1 underline-offset-4 hover:text-muted active:translate-x-0 active:translate-y-0 disabled:text-faint',
        pen: 'border-red-pen bg-red-pen text-sheet hover:brightness-90',
        'pen-outline': 'border-red-pen bg-transparent text-red-pen hover:bg-sheet',
      },
      size: {
        default: 'min-h-11 px-[18px]',
        // 44px tap targets on phones; the compact size only where there is a mouse-sized screen
        sm: 'min-h-11 px-3.5 text-13 sm:min-h-[38px]',
        lg: 'min-h-[50px] px-[22px]',
      },
    },
    compoundVariants: [{ variant: 'text', className: 'px-1' }],
    defaultVariants: { variant: 'primary', size: 'default' },
  },
)

export type ButtonProps = ComponentProps<'button'> &
  VariantProps<typeof buttonVariants> & {
    /** Render the child (a router <Link>, an <a>) with the button's look */
    asChild?: boolean
  }

export function Button({ className, variant, size, asChild = false, type, ...props }: ButtonProps) {
  const Comp = asChild ? Slot.Root : 'button'
  return (
    <Comp
      className={cn(buttonVariants({ variant, size }), className)}
      // A button inside a form must never submit it by accident
      type={asChild ? undefined : (type ?? 'button')}
      {...props}
    />
  )
}

/**
 * A filter chip with its count, such as "Writing · 17". The count is passed in, never typed, so
 * it comes from the same list the table shows (DESIGN.md rule 6).
 */
export function Chip({
  label,
  count,
  selected,
  className,
  ...props
}: Omit<ComponentProps<'button'>, 'children'> & {
  label: string
  count?: number
  selected: boolean
}) {
  return (
    <Button
      variant={selected ? 'primary' : 'secondary'}
      size="sm"
      aria-pressed={selected}
      className={className}
      {...props}
    >
      {label}
      {count !== undefined && <span className="paper-num font-medium">· {count}</span>}
    </Button>
  )
}

/** A row of chips that filter one list. */
export function ChipGroup({ label, className, ...props }: ComponentProps<'div'> & { label: string }) {
  return <div role="group" aria-label={label} className={cn('flex flex-wrap gap-1.5', className)} {...props} />
}
