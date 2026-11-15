import '@/pages/landing.css'

/** A tick drawn in the examiner's blue pen. */
function Tick() {
  return (
    <svg className="tick" viewBox="0 0 30 22" fill="none" aria-hidden="true">
      <path d="M3 12l7 7L27 3" pathLength="1" stroke="#2563eb" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/**
 * Three question papers fanned out: the same exam with a different question on each. The art
 * on the landing page and beside the sign-in form. It needs an `.lx` ancestor for its styles.
 */
export function QuestionPapers() {
  return (
    <div className="papers" aria-hidden="true">
      <div className="sheet sheet-a">
        <div className="sheet-top"><span>Seat C3</span><span>Version 03</span></div>
        <hr />
        <h3>Largest gap between neighbours</h3>
      </div>
      <div className="sheet sheet-b">
        <div className="sheet-top"><span>Seat C5</span><span>Version 11</span></div>
        <hr />
        <h3>Count values seen exactly twice</h3>
      </div>
      <div className="sheet sheet-me">
        <div className="sheet-top"><span>DS Lab · Practical 1</span><span>Version 07</span></div>
        <hr />
        <div className="sheet-who"><span>Simran Kaur · 2323512</span><span>Seat C4</span></div>
        <div className="sheet-q">
          <h3>Second smallest distinct value</h3>
          <span>[10]</span>
        </div>
        <p>You are given n integers. Print the second smallest distinct value. If there are fewer than two, print -1.</p>
        <div className="sample">
          <div><b>INPUT</b>{'5\n4 1 3 1 2'}</div>
          <div><b>OUTPUT</b>2</div>
        </div>
        <svg className="circle" viewBox="0 0 116 42" fill="none">
          <path d="M60 4C28 2 4 10 4 21c0 12 26 18 56 17 30-1 52-8 52-19C112 8 86 2 50 6" pathLength="1" stroke="#2563eb" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <div className="sheet-note hand"><Tick /><span>no neighbour has this one</span></div>
      </div>
    </div>
  )
}
