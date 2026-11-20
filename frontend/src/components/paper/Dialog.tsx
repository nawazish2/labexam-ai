// A sheet laid over the page, for a question that needs an answer before going on, such as
// "Hand in your answer?". Radix handles the focus trap, Escape and the screen-reader roles.

import { Dialog as Radix } from 'radix-ui'
import type { ReactNode } from 'react'

export function Dialog({
  open,
  onOpenChange,
  title,
  description,
  children,
  actions,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: ReactNode
  /** Left out for a dialog that is a form with its own buttons */
  description?: ReactNode
  children?: ReactNode
  /** The buttons along the bottom, the main one last */
  actions?: ReactNode
}) {
  return (
    <Radix.Root open={open} onOpenChange={onOpenChange}>
      <Radix.Portal>
        <Radix.Overlay className="fixed inset-0 z-40 bg-ink/30" />
        <Radix.Content
          // Without a description Radix would warn; the form's labels say what it is for
          {...(description ? {} : { 'aria-describedby': undefined })}
          className="paper fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100svh-32px)] w-[min(480px,calc(100vw-32px))] overflow-y-auto -translate-x-1/2 -translate-y-1/2 flex-col gap-4 border-[1.5px] border-ink bg-sheet p-6 font-serif text-ink shadow-sheet-lg">
          <Radix.Title className="m-0 text-[26px] leading-tight font-semibold">{title}</Radix.Title>
          {description && <Radix.Description className="m-0 text-lg leading-normal text-ink-2">{description}</Radix.Description>}
          {children}
          {actions && <div className="flex flex-wrap justify-end gap-3 border-t border-rule pt-4">{actions}</div>}
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  )
}

/** Close the dialog: wrap a Button in this. */
export const DialogClose = Radix.Close
