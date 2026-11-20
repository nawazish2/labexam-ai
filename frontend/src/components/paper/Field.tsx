import { type ComponentProps, type ReactNode, useId } from 'react'

import { cn } from '@/lib/utils'

const control =
  'paper-focus box-border w-full min-h-[46px] rounded-xs border-[1.5px] border-ink bg-sheet-input px-3.5 font-serif text-lg text-ink placeholder:text-faint disabled:cursor-not-allowed disabled:border-faint disabled:text-muted aria-invalid:border-red-pen'

/** The label, the control, then a hint or an error under it. */
function FieldShell({
  id,
  label,
  hint,
  error,
  className,
  children,
}: {
  id: string
  label: ReactNode
  hint?: ReactNode
  error?: ReactNode
  className?: string
  children: ReactNode
}) {
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label htmlFor={id} className="font-mono text-13 font-semibold tracking-[0.04em]">
        {label}
      </label>
      {children}
      {error ? (
        // Printed error text may be red; a teacher's pen is not involved
        <p id={`${id}-msg`} className="m-0 text-base text-red-pen" role="alert">
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-msg`} className="m-0 text-base text-muted">
            {hint}
          </p>
        )
      )}
    </div>
  )
}

type Common = { label: ReactNode; hint?: ReactNode; error?: ReactNode; wrapperClassName?: string }

export function TextField({ label, hint, error, wrapperClassName, className, id, ...props }: ComponentProps<'input'> & Common) {
  const autoId = useId()
  const fieldId = id ?? autoId
  return (
    <FieldShell id={fieldId} label={label} hint={hint} error={error} className={wrapperClassName}>
      <input
        id={fieldId}
        className={cn(control, className)}
        aria-invalid={error ? true : undefined}
        aria-describedby={hint || error ? `${fieldId}-msg` : undefined}
        {...props}
      />
    </FieldShell>
  )
}

export function SelectField({ label, hint, error, wrapperClassName, className, id, ...props }: ComponentProps<'select'> & Common) {
  const autoId = useId()
  const fieldId = id ?? autoId
  return (
    <FieldShell id={fieldId} label={label} hint={hint} error={error} className={wrapperClassName}>
      <select
        id={fieldId}
        className={cn(control, 'cursor-pointer', className)}
        aria-invalid={error ? true : undefined}
        aria-describedby={hint || error ? `${fieldId}-msg` : undefined}
        {...props}
      />
    </FieldShell>
  )
}

export function TextAreaField({ label, hint, error, wrapperClassName, className, id, ...props }: ComponentProps<'textarea'> & Common) {
  const autoId = useId()
  const fieldId = id ?? autoId
  return (
    <FieldShell id={fieldId} label={label} hint={hint} error={error} className={wrapperClassName}>
      <textarea
        id={fieldId}
        className={cn(control, 'py-2.5 leading-normal', className)}
        aria-invalid={error ? true : undefined}
        aria-describedby={hint || error ? `${fieldId}-msg` : undefined}
        {...props}
      />
    </FieldShell>
  )
}

/** A checkbox with its label beside it, 44px tall to tap. */
export function Checkbox({ label, className, ...props }: Omit<ComponentProps<'input'>, 'type'> & { label: ReactNode }) {
  return (
    <label className={cn('inline-flex min-h-11 cursor-pointer items-center gap-2.5 text-lg', className)}>
      <input type="checkbox" className="paper-focus m-0 size-5 accent-ink" {...props} />
      {label}
    </label>
  )
}
