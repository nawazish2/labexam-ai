import { useState } from 'react'
import { Link } from 'react-router'

import { Logo } from '@/components/Logo'
import { QuestionPapers } from '@/components/QuestionPapers'

import './landing.css'

/** Versions by seat: `(3 * row + column + offset) mod 12`, as the exam assigns them. */
const SEATS = [
  ['10', '11', '12', '01', '02', '03'],
  ['01', '02', '03', '04', '05', '06'],
  ['04', '05', '06', '07', '08', '09'],
  ['07', '08', '09', '10', '11', '12'],
]

/** Hover or tap a seat to see that the seats around it all have other versions. */
function SeatPlan() {
  const [seat, setSeat] = useState({ row: 2, column: 3 })
  const name = `${'ABCD'[seat.row]}${seat.column + 1}`

  return (
    <>
      <div className="board">FRONT OF THE LAB</div>
      <div className="seats">
        {SEATS.flatMap((versions, row) =>
          versions.flatMap((version, column) => {
            const near = Math.abs(row - seat.row) <= 1 && Math.abs(column - seat.column) <= 1
            const chosen = row === seat.row && column === seat.column
            const select = () => setSeat({ row, column })
            const button = (
              <button
                key={`${row}-${column}`}
                type="button"
                className={chosen ? 'me' : near ? 'near' : undefined}
                aria-pressed={chosen}
                aria-label={`Seat ${'ABCD'[row]}${column + 1}, version ${version}`}
                onPointerEnter={select}
                onFocus={select}
                onClick={select}
              >
                {version}
              </button>
            )
            return column === 3 ? [<span key={`aisle-${row}`} />, button] : [button]
          }),
        )}
      </div>
      <p className="seat-note hand" aria-live="polite">
        Seat {name} has version {SEATS[seat.row][seat.column]}. Every seat around it has another.
      </p>
    </>
  )
}

const TESTS = [
  { name: 'Single value', result: '2 ms' },
  { name: 'All values equal', result: '2 ms' },
  { name: 'Negative numbers', result: '3 ms' },
  { name: 'Values near 10¹⁸', result: 'wrong answer', miss: true },
  { name: '100 000 values', result: '41 ms' },
]

const STEPS = [
  ['Write the problem', 'One question and your own solution.'],
  ['Approve the versions', 'Keep the 10 to 15 that pass their checks.'],
  ['Run the exam', 'Watch every seat live and add time where needed.'],
  ['Let the viva run', 'Each student answers about their own code.'],
  ['Sign off the marks', 'Change any mark with a reason, then export.'],
]

/** The public home page: an exam paper marked in blue pen. Designed in Paper. */
export function LandingPage() {
  return (
    <div className="lx">
      <header className="nav band">
        <Link className="brand" to="/">
          <Logo />
          LabExam AI
        </Link>
        <nav className="nav-links" aria-label="Sections">
          <a className="quiet" href="#how">How it works</a>
          <a className="quiet" href="#marks">Marks</a>
          <a className="quiet" href="#teachers">For teachers</a>
        </nav>
        <div className="nav-end">
          <Link className="quiet" to="/login">Sign in</Link>
          <Link className="btn" to="/login">Start a practical</Link>
        </div>
      </header>

      <main>
        <section className="hero band">
          <div className="hero-copy">
            <span className="kick">Lab practicals · C++ · Java · Python</span>
            <h1>
              <span>Same exam.</span>
              <span className="pen">A different question</span>
              <span>at every seat.</span>
            </h1>
            <p className="lede">
              Each student gets their own version of the problem. Hidden tests mark the code, then a short voice viva
              on that code shows who understands what they wrote.
            </p>
            <div className="actions">
              <Link className="btn btn-lg" to="/login">Start a practical</Link>
              <a className="under" href="#how">See how it works</a>
            </div>
          </div>

          <QuestionPapers />
        </section>

        <section id="marks" className="marks band grey">
          <span className="kick">Where the marks come from</span>
          <div className="sum" role="img" aria-label="10 marks for hidden tests, plus 10 for the viva, plus 0 for hints, makes 20 marks">
            <div><b>10</b><small>hidden tests on the code</small></div>
            <i>+</i>
            <div><b>10</b><small>voice viva on that code</small></div>
            <i>+</i>
            <div className="none"><b>0</b><small>hints, flags and guesses</small></div>
            <i>=</i>
            <div><b className="pen">20</b><small>marks, signed by the teacher</small></div>
          </div>
          <p>
            Pastes, leaving the window, copy-check matches and the AI-code detector are shown to the teacher as hints.{' '}
            <b>They never add or take away a mark</b>, and the teacher signs off every total.
          </p>
        </section>

        <section id="how" className="how band">
          <div className="how-head">
            <div>
              <span className="kick">How it works</span>
              <h2 className="h2">Four parts.<br />All compulsory.</h2>
            </div>
            <p>Time: one lab period<br />Maximum marks: 20</p>
          </div>

          <article className="part">
            <span className="part-n">Q.1</span>
            <div className="part-copy">
              <h3>A different question at every seat.</h3>
              <p>
                The teacher writes one problem and its solution. LabExam AI drafts 10 to 15 versions, each with its own
                hidden tests, and checks every one against a solution. The teacher approves the pool.
              </p>
            </div>
            <div className="part-art"><SeatPlan /></div>
          </article>

          <article className="part">
            <span className="part-n">Q.2</span>
            <div className="part-copy">
              <h3>Hidden tests mark the code.</h3>
              <p>
                Students see only the samples. On hand-in the code runs in a locked sandbox against tests they never
                saw, so a program that only fits the samples does not pass.
              </p>
            </div>
            <div className="part-art">
              <ul className="tests">
                {TESTS.map((test) => (
                  <li key={test.name} className={test.miss ? 'miss' : undefined}>
                    {test.miss ? (
                      <svg viewBox="0 0 22 16" fill="none" aria-label="Failed">
                        <path d="M5 2l12 12M17 2L5 14" stroke="#86868b" strokeWidth="2.2" strokeLinecap="round" />
                      </svg>
                    ) : (
                      <svg viewBox="0 0 30 22" fill="none" aria-label="Passed">
                        <path d="M3 12l7 7L27 3" stroke="#2563eb" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    )}
                    {test.name}
                    <span>{test.result}</span>
                  </li>
                ))}
              </ul>
              <div className="foot-row">5 of the 10 hidden tests shown<span className="hand">9 / 10</span></div>
            </div>
          </article>

          <article className="part">
            <span className="part-n">Q.3</span>
            <div className="part-copy">
              <h3>A viva on the code they wrote.</h3>
              <p>
                Three spoken questions about the student’s own lines, about four minutes in all. Whoever wrote the code
                can answer them. Flagged or not, everyone gets the same viva.
              </p>
            </div>
            <div className="part-art viva">
              <div className="code-line"><span>11</span>a.erase(unique(a.begin(), a.end()), a.end());</div>
              <div className="turn">
                <span>ASKED</span>
                <p className="asked">Line 11 calls unique. What would break if you removed the sort above it?</p>
              </div>
              <div className="turn">
                <span>SAID</span>
                <p className="said">
                  “unique only removes repeats that sit next to each other, so without the sort some duplicates would
                  stay in.”
                </p>
              </div>
              <div className="foot-row">
                Suggested mark for question 2 of 3. The teacher decides.<span className="hand">2 / 2</span>
              </div>
            </div>
          </article>

          <article className="part">
            <span className="part-n">Q.4</span>
            <div className="part-copy">
              <h3>The teacher signs every mark.</h3>
              <p>
                The copy checker and the AI-code detector point the teacher at answers worth a second look. They are
                grey notes beside the marks, never part of them. Any mark can be changed, with a reason.
              </p>
            </div>
            <div className="part-art sheet-marks">
              <div className="sm-head">Simran Kaur<span>SEAT C4 · VERSION 07</span></div>
              <div className="sm-row">Hidden tests<span>9 / 10</span></div>
              <div className="sm-row">Viva, 3 questions<span>8.3 / 10</span></div>
              <div className="sm-row sm-total">Total<span>17.3 / 20</span></div>
              <div className="hints">
                Hints, not marks
                <span>Pasted once</span>
                <span>Copy check 4%</span>
                <span>Detector low</span>
              </div>
              <div className="sm-sign">Signed off by the teacher<span className="hand">R. Mehta</span></div>
            </div>
          </article>
        </section>

        <section id="teachers" className="teach band grey">
          <span className="kick">For teachers</span>
          <h2 className="h2">One practical, start to finish.</h2>
          <ol className="steps">
            {STEPS.map(([title, text], index) => (
              <li key={title}>
                <span>{`0${index + 1}`}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="cta band">
          <h2>
            <span>Set one paper.</span>
            <span className="pen">Get a room of them.</span>
          </h2>
          <div className="actions">
            <Link className="btn btn-lg" to="/login">Start a practical</Link>
            <Link className="under" to="/login">Sign in as a student</Link>
          </div>
        </section>
      </main>

      <footer className="foot band">
        <span className="brand"><Logo className="size-6" /> LabExam AI</span>
        <a className="quiet" href="#how">How it works</a>
        <a className="quiet" href="#teachers">For teachers</a>
        <Link className="quiet" to="/login">Sign in</Link>
        <span className="foot-end">Hints never change marks. The teacher has the final say.</span>
      </footer>
    </div>
  )
}
