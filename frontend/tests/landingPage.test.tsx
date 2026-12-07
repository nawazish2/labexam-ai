import { afterEach, beforeEach, expect, test } from 'bun:test'
import { Window } from 'happy-dom'
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router'

import { LandingPage } from '../src/pages/LandingPage'

const browser = new Window({ url: 'http://localhost' })
Object.assign(globalThis, {
  window: browser,
  document: browser.document,
  HTMLElement: browser.HTMLElement,
  localStorage: browser.localStorage,
  IS_REACT_ACT_ENVIRONMENT: true,
})

let root: Root
let container: HTMLDivElement

beforeEach(() => {
  container = document.createElement('div')
  document.body.append(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
})

test('landing seating plan lets a visitor inspect any seat and proves zero neighbour collisions', async () => {
  await act(async () => {
    root.render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    )
  })

  const seatButtons = Array.from(container.querySelectorAll('ul[aria-label="Lab seating plan"] button')) as HTMLButtonElement[]
  expect(seatButtons).toHaveLength(9)

  // Default selected seat is Seat 14 (middle-left of 3x3 grid -> 5 neighbours)
  const seat14 = seatButtons.find((btn) => btn.textContent?.includes('Seat 14'))
  expect(seat14?.getAttribute('aria-pressed')).toBe('true')
  expect(container.textContent).toContain('None of its 5 neighbours share it.')

  // Click center Seat 15 -> 8 neighbours
  const seat15 = seatButtons.find((btn) => btn.textContent?.includes('Seat 15'))
  expect(seat15).toBeTruthy()
  await act(async () => {
    seat15?.click()
  })
  expect(seat15?.getAttribute('aria-pressed')).toBe('true')
  expect(container.textContent).toContain('None of its 8 neighbours share it.')

  // Click corner Seat 11 -> 3 neighbours, updates caption and pressed state
  const seat11 = seatButtons.find((btn) => btn.textContent?.includes('Seat 11'))
  expect(seat11).toBeTruthy()
  await act(async () => {
    seat11?.click()
  })

  expect(seat11?.getAttribute('aria-pressed')).toBe('true')
  expect(seat15?.getAttribute('aria-pressed')).toBe('false')
  expect(container.textContent).toContain('None of its 3 neighbours share it.')

  // All 9 seats on the grid carry distinct variants
  const variants = seatButtons.map((btn) => btn.textContent?.match(/V\d{2}/)?.[0])
  expect(new Set(variants).size).toBe(9)
})

test('landing practical preview toggles cleanly between Code C++ and SQL DBMS', async () => {
  await act(async () => {
    root.render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    )
  })

  expect(container.textContent).toContain('Hidden tests')
  expect(container.textContent).toContain('4 / 5')

  const tabs = Array.from(container.querySelectorAll('[role="tablist"][aria-label="Practical format preview"] [role="tab"]')) as HTMLButtonElement[]
  const sqlTab = tabs.find((tab) => tab.textContent?.includes('SQL'))
  expect(sqlTab).toBeTruthy()

  await act(async () => {
    sqlTab?.click()
  })

  expect(sqlTab?.getAttribute('aria-selected')).toBe('true')
  expect(container.textContent).toContain('Hidden datasets')
  expect(container.textContent).toContain('5 / 5')
  expect(container.textContent).toContain('SQL viva')
  expect(container.textContent).toContain('HAVING')
})

test('landing page lists all six ready-made CSE lab papers including Operating Systems', async () => {
  await act(async () => {
    root.render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    )
  })

  expect(container.textContent).toContain('Six papers, ready to set')
  for (const label of ['Data Structures', 'Object-Oriented Programming', 'Database Systems', 'Computer Networks', 'Software Engineering', 'Operating Systems']) {
    expect(container.textContent).toContain(label)
  }
  expect(container.textContent).toContain('CPU scheduling')
  expect(container.textContent).toContain('Page replacement')
  expect(container.textContent).toContain('Deadlock and disk scheduling')
})
