import { Loader2 } from 'lucide-react'
import { Dialog } from 'radix-ui'
import { type ReactNode, useState } from 'react'

import { Button } from '@/components/ui/button'

/**
 * Asks before something that can't be taken back (starting or ending an exam, signing off).
 * With `reasonLabel`, it also asks why, and confirms only once there is a reason; every
 * change to a mark is logged with one.
 */
export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  children,
  confirm,
  cancel = 'Cancel',
  danger = false,
  pending = false,
  error,
  reasonLabel,
  reasonPlaceholder,
  onConfirm,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  children?: ReactNode
  confirm: string
  cancel?: string
  danger?: boolean
  pending?: boolean
  error?: string | null
  reasonLabel?: string
  reasonPlaceholder?: string
  onConfirm: (reason: string) => void
}) {
  const [reason, setReason] = useState('')
  const needsReason = reasonLabel !== undefined
  const ready = !needsReason || reason.trim().length >= 3
  return (
    <Dialog.Root
      open={open}
      onOpenChange={(next) => {
        if (!next) setReason('')
        onOpenChange(next)
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/25 backdrop-blur-[2px]" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex w-[min(460px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-xl bg-white p-6 shadow-hero">
          <Dialog.Title className="text-xl font-semibold tracking-tight">{title}</Dialog.Title>
          <Dialog.Description asChild>
            <div className="flex flex-col gap-2 text-sm text-tx2">{children}</div>
          </Dialog.Description>
          {needsReason && (
            <label className="flex flex-col gap-[7px]">
              <span className="text-13 font-semibold">{reasonLabel}</span>
              <textarea
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                placeholder={reasonPlaceholder}
                rows={3}
                maxLength={1000}
                className="resize-none rounded-lg px-3.5 py-3 text-sm shadow-[inset_0_0_0_1px_#d2d2d7] outline-none placeholder:text-tx3 focus-visible:shadow-[inset_0_0_0_1.5px_#1d1d1f,0_0_0_4px_rgb(0_0_0/0.07)]"
              />
            </label>
          )}
          {error && (
            <p role="alert" className="text-13 text-fail">
              {error}
            </p>
          )}
          <div className="flex justify-end gap-2.5">
            <Dialog.Close asChild>
              <Button variant="light">{cancel}</Button>
            </Dialog.Close>
            <Button
              variant={danger ? 'destructive' : 'default'}
              onClick={() => onConfirm(reason.trim())}
              disabled={pending || !ready}
            >
              {pending && <Loader2 className="animate-spin" />}
              {confirm}
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
