import { useState } from 'react'
import { Link } from 'react-router'

import '@fontsource-variable/instrument-sans/wdth.css'

import { Logo } from '@/components/Logo'

import './landing.css'

const ROWS = ['A', 'B', 'C', 'D', 'E']
const COLUMNS = 12

const QUESTIONS = [
  'Longest balanced bracket run',
  'Merge two sorted lists',
  'Rotate a matrix in place',
  'First repeated word',
  'Count islands in a grid',
  'Next greater element',
  'Kth largest in a stream',
  'Smallest missing number',
  'Reverse every k nodes',
  'Valid binary search tree',
  'Shortest path in a maze',
  'Second smallest distinct value',
]

const TESTS = [
  { name: 'Single value', result: '2 ms', passed: true },
  { name: 'All equal', result: '2 ms', passed: true },
  { name: 'Negative numbers', result: '3 ms', passed: true },
  { name: 'Values near 10¹⁸', result: 'Wrong answer', passed: false },
  { name: '100,000 values', result: '41 ms', passed: true },
]

const CODE = [
  'sort(a.begin(), a.end());',
  'a.erase(unique(a.begin(), a.end()), a.end());',
  'cout << (a.size() < 2 ? -1 : a[1]);',
]

const ROOM = 'ttctccccclltccctvcccccccvcccctccvfvv'.split('')

const STATUS = [
  { key: 'c', label: 'Coding', count: 22 },
  { key: 't', label: 'Running tests', count: 6 },
  { key: 'v', label: 'In viva', count: 5 },
  { key: 'l', label: 'Needs you', count: 2 },
  { key: 'f', label: 'Ready to sign off', count: 1 },
]

const STEPS = [
  ['Write the problem', 'One question and your solution.'],
  ['Approve versions', 'Keep the 10 to 15 that pass the checks.'],
  ['Run the exam', 'Watch the whole room from one screen.'],
  ['Let the viva run', 'Each student answers questions about their own code.'],
  ['Sign off marks', 'Change any mark, then export.'],
]

/** Twelve versions laid out so that no seat matches any of the eight around it. */
function versionAt(row: number, column: number) {
  return (column + 4 * row) % QUESTIONS.length
}

function seatName(row: number, column: number) {
  return `${ROWS[row]}${column + 1}`
}

function versionName(version: number) {
  return String(version + 1).padStart(2, '0')
}

function Room() {
  const [seat, setSeat] = useState({ row: 2, column: 3 })
  const version = versionAt(seat.row, seat.column)

  return (
    <div className="room">
      <div className="room-readout" aria-live="polite">
        <p>
          Seat {seatName(seat.row, seat.column)} gets version {versionName(version)}
        </p>
        <p className="room-question">{QUESTIONS[version]}</p>
      </div>
      <p className="room-board">Front of the lab</p>
      <div className="seats">
        {ROWS.map((_, row) =>
          Array.from({ length: COLUMNS }, (_, column) => {
            const near = Math.abs(row - seat.row) <= 1 && Math.abs(column - seat.column) <= 1
            const chosen = row === seat.row && column === seat.column
            const select = () => setSeat({ row, column })
            return (
              <button
                key={seatName(row, column)}
                type="button"
                className={[
                  'seat',
                  column > 5 && 'seat-far',
                  near && 'seat-near',
                  chosen && 'seat-chosen',
                ]
                  .filter(Boolean)
                  .join(' ')}
                style={{ animationDelay: `${row * 45 + column * 14}ms` }}
                aria-pressed={chosen}
                aria-label={`Seat ${seatName(row, column)}, version ${versionName(versionAt(row, column))}`}
                onPointerEnter={select}
                onFocus={select}
                onClick={select}
              >
                {versionName(versionAt(row, column))}
              </button>
            )
          }),
        )}
      </div>
      <p className="room-note">Pick any seat. None of its neighbours share its question.</p>
    </div>
  )
}

export function LandingPage() {
  return (
    <div className="lx">
      <div className="board">
        <header className="shell nav">
          <Link to="/" className="brand">
            <Logo onDark /> LabExam AI
          </Link>
          <nav className="nav-links" aria-label="Main">
            <a href="#how">How it works</a>
            <a href="#fair">Fair marking</a>
            <a href="#teachers">For teachers</a>
          </nav>
          <Link to="/login" className="nav-signin">
            Sign in
          </Link>
        </header>

        <section className="shell hero">
          <h1>Lab exams that can’t be copied.</h1>
          <div className="hero-foot">
            <p>
              Every student gets their own version of the question. Hidden tests check the code,
              then a short spoken viva shows who really understands it.
            </p>
            <div className="hero-actions">
              <Link to="/login" className="btn btn-marker">
                Start a practical
              </Link>
              <a href="#how" className="btn-link">
                See how it works
              </a>
            </div>
          </div>
          <Room />
        </section>
      </div>

      <main>
        <section id="how" className="shell tests">
          <div className="copy">
            <h2>Hidden tests mark the code.</h2>
            <p>
              Students only see the samples. When they hand in, their code runs in a locked sandbox
              against tests they never saw. C++, Java and Python are all supported.
            </p>
          </div>
          <div className="run">
            <p className="run-head">
              <span>Second smallest distinct value</span>
              <strong>4 of 5 passed</strong>
            </p>
            <ul>
              {TESTS.map((test) => (
                <li key={test.name} className={test.passed ? undefined : 'run-failed'}>
                  <span className="run-mark" aria-hidden="true" />
                  {test.name}
                  <span className="run-result">{test.result}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="viva">
          <div className="shell viva-grid">
            <div className="copy">
              <h2>Then a viva on their own code.</h2>
              <p>
                Three spoken questions about the lines the student wrote. It takes about four
                minutes, and the teacher decides what the answers are worth.
              </p>
              <pre className="snippet" aria-label="The student's code">
                {CODE.map((line, index) => (
                  <code key={line} className={index === 1 ? 'snippet-line' : undefined}>
                    <span aria-hidden="true">{10 + index}</span>
                    {line}
                  </code>
                ))}
              </pre>
            </div>
            <div className="talk">
              <p className="talk-q">Line 11 calls unique. What would break if you removed the sort?</p>
              <p className="talk-a">
                Unique only removes repeats that are next to each other, so without sorting some
                duplicates would stay.
              </p>
              <p className="talk-note">Suggested 2 of 2. The teacher has the final say.</p>
            </div>
          </div>
        </section>

        <section className="shell live">
          <div className="copy">
            <h2>The whole room on one screen.</h2>
            <p>
              See who is coding, who has handed in and who is in their viva. Add time for one
              student or for everyone.
            </p>
            <ul className="legend">
              {STATUS.map((status) => (
                <li key={status.key}>
                  <i className={`tile-${status.key}`} />
                  {status.label}
                  <b>{status.count}</b>
                </li>
              ))}
            </ul>
          </div>
          <div className="live-grid" aria-hidden="true">
            {ROOM.map((status, index) => (
              <i key={index} className={`tile-${status}`} />
            ))}
          </div>
        </section>

        <section id="fair" className="fair">
          <div className="shell fair-grid">
            <div className="copy">
              <h2>Hints are never marks.</h2>
              <p>
                Pasting, leaving the window and copy-check matches are shown to the teacher as
                things worth a look. They never add or take away a mark. Only the hidden tests and
                the viva give marks, and the teacher signs off every one.
              </p>
            </div>
            <div className="sheet">
              <p className="sheet-name">
                Simran Kaur <span>Seat C4, version 12</span>
              </p>
              <dl>
                <div>
                  <dt>Hidden tests</dt>
                  <dd>9 / 10</dd>
                </div>
                <div>
                  <dt>Viva, 3 questions</dt>
                  <dd>8.5 / 10</dd>
                </div>
                <div className="sheet-total">
                  <dt>Total</dt>
                  <dd>17.5 / 20</dd>
                </div>
              </dl>
              <p className="sheet-hints">Not counted: pasted once, copy check 4%</p>
              <p className="sheet-sign">Signed off by Prof. R. Mehta</p>
            </div>
          </div>
        </section>

        <section id="teachers" className="shell flow">
          <h2>One practical, start to finish.</h2>
          <ol>
            {STEPS.map(([title, text]) => (
              <li key={title}>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </main>

      <footer className="close">
        <div className="shell">
          <h2>Run your next practical on LabExam AI.</h2>
          <div className="hero-actions">
            <Link to="/login" className="btn btn-marker">
              Start a practical
            </Link>
            <Link to="/login" className="btn-link">
              Sign in as a student
            </Link>
          </div>
          <p className="close-note">
            Runs on your lab’s own server, so no student data leaves the college.
          </p>
        </div>
      </footer>
    </div>
  )
}
