// Dates, times and marks the way every page shows them.

const time = new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit', hour12: false })
const day = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long' })
const weekday = new Intl.DateTimeFormat('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })

/** 10:58 */
export function clockTime(iso: string | Date): string {
  return time.format(new Date(iso))
}

/** 27 October */
export function dayMonth(iso: string | Date): string {
  return day.format(new Date(iso))
}

/** Today, or 27 October */
export function dayOrToday(iso: string | Date): string {
  const date = new Date(iso)
  return date.toDateString() === new Date().toDateString() ? 'Today' : day.format(date)
}

/** 10:58 today, or 27 October */
export function whenSaved(iso: string | Date): string {
  const date = new Date(iso)
  return date.toDateString() === new Date().toDateString() ? time.format(date) : day.format(date)
}

/** Tuesday, 27 October */
export function longDate(iso: string | Date): string {
  return weekday.format(new Date(iso))
}

/** 38:12, or 1:05:09 past an hour */
export function countdown(seconds: number): string {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = seconds % 60
  const pad = (n: number) => String(n).padStart(2, '0')
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`
}

/** 16.3, 18, 8.33: marks without trailing zeros */
export function marks(value: number): string {
  // One decimal at most: 6.67 reads like an error to a student, 6.7 doesn't
  return String(Math.round(value * 10) / 10)
}

/** "Good morning" by the hour */
export function greeting(now = new Date()): string {
  const hour = now.getHours()
  return hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
}

/** "Simran" from "Simran Kaur" */
export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name
}

/** "SK" from "Simran Kaur" */
export function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')
}

/** "1 student", "3 students" */
export function count(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`
}
