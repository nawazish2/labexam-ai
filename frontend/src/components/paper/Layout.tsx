import type { ComponentProps, ReactNode } from 'react'
import { Link, NavLink } from 'react-router'

import type { NavItem } from '@/components/paper/nav'
import { cn } from '@/lib/utils'

/**
 * A whole page on paper: the cream background and the centred 1440px column with 40px sides
 * (20px on a phone). Every rebuilt page starts with this.
 */
export function Page({ className, children, ...props }: ComponentProps<'div'>) {
  return (
    <div className="paper min-h-svh bg-paper font-serif text-ink antialiased">
      <div
        className={cn('mx-auto flex min-h-svh w-full max-w-[1440px] flex-col px-5 pb-10 sm:px-10', className)}
        {...props}
      >
        {children}
      </div>
    </div>
  )
}

/** "VivaBench", with Bench in italic. Links home when given somewhere to go. */
export function Wordmark({ to, size = 'default' }: { to?: string; size?: 'default' | 'phone' }) {
  const text = (
    <span
      className={cn(
        'font-semibold tracking-[-0.02em] whitespace-nowrap',
        size === 'phone' ? 'text-2xl' : 'text-[30px] leading-9',
      )}
    >
      Viva<i className="font-medium">Bench</i>
    </span>
  )
  return to ? (
    <Link to={to} className="paper-focus -my-1 inline-block py-1 text-ink no-underline hover:text-ink">
      {text}
    </Link>
  ) : (
    text
  )
}

/** Mono links; the current page is ink and underlined, the others muted. */
export function Nav({ items, label = 'Main' }: { items: NavItem[]; label?: string }) {
  return (
    // On a phone the nav takes its own line under the wordmark and Sign out
    <nav aria-label={label} className="flex flex-wrap gap-1 max-sm:order-1 max-sm:-ml-2.5 max-sm:basis-full">
      {items.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) =>
            cn(
              'paper-focus inline-flex min-h-11 items-center px-2.5 font-mono text-sm font-semibold sm:px-[18px]',
              isActive
                ? 'text-ink underline decoration-2 underline-offset-[6px]'
                : 'text-muted no-underline hover:text-ink',
            )
          }
        >
          {item.label}
        </NavLink>
      ))}
    </nav>
  )
}

/**
 * The top of every page: the wordmark and the role ("Teacher", "Student"), the nav, then the
 * right side (who is signed in, Sign out). A double rule underneath, like a printed paper.
 */
export function PageHeader({
  role,
  home,
  nav,
  children,
}: {
  role: string
  home?: string
  nav?: ReactNode
  /** The right side */
  children?: ReactNode
}) {
  return (
    <header className="flex flex-wrap items-center gap-x-3 gap-y-4 border-b-[3px] border-double border-ink pt-[22px] pb-[18px] sm:gap-x-8">
      <div className="flex items-baseline gap-3.5">
        <Wordmark to={home} />
        {/* On a phone the wordmark and Sign out share a line; the nav already says whose pages these are */}
        <span className={cn('paper-cap', children && 'max-sm:hidden')}>{role}</span>
      </div>
      {nav}
      <div className="flex-[1_1_0px] sm:flex-[1_1_40px]" />
      {children && <div className="flex max-w-full min-w-0 flex-wrap items-center gap-x-5 gap-y-3">{children}</div>}
    </header>
  )
}

/** The signed-in person's name in the header, cut short with a tooltip when it is long. */
export function HeaderUser({ name, roll }: { name: string; roll?: string | null }) {
  return (
    <span className="flex max-w-[min(22rem,100%)] min-w-0 items-baseline gap-1.5 text-lg" title={name}>
      <span className="truncate">{name}</span>
      {roll && (
        <>
          <span aria-hidden="true">·</span>
          <span className="paper-num text-[15px]">{roll}</span>
        </>
      )}
    </span>
  )
}

/**
 * The title block under the header: a small label, the serif title, an optional line under it,
 * and actions on the right.
 */
export function PageTitle({
  label,
  title,
  lede,
  actions,
}: {
  label?: ReactNode
  title: ReactNode
  lede?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div className="flex flex-wrap items-end gap-x-7 gap-y-4 pt-7 pb-6">
      <div className="flex min-w-0 flex-[1_1_480px] flex-col gap-2">
        {label && <span className="paper-cap">{label}</span>}
        <h1 className="m-0 text-[46px] leading-[1.08] font-medium tracking-[-0.025em] text-balance">
          {title}
        </h1>
        {lede && <p className="m-0 text-[19px] leading-normal text-pretty text-muted">{lede}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2.5">{actions}</div>}
    </div>
  )
}
