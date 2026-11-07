import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { Logo } from '@/components/Logo'

import './landing.css'

/** The mock exam's clock, counting down from 38:12 so the window feels live. */
function ExamClock() {
  const [left, setLeft] = useState(38 * 60 + 12)

  useEffect(() => {
    const timer = setInterval(() => setLeft((seconds) => Math.max(seconds - 1, 0)), 1000)
    return () => clearInterval(timer)
  }, [])

  const minutes = String(Math.floor(left / 60)).padStart(2, '0')
  const seconds = String(left % 60).padStart(2, '0')
  return <span className="timer">{`${minutes}:${seconds}`}</span>
}

const SEATS = [
  ['10', '11', '12', '01', '02', '03'],
  ['01', '02', '03', '04', '05', '06'],
  ['04', '05', '06', '07', '08', '09'],
  ['07', '08', '09', '10', '11', '12'],
]

/** Hover or tap a seat to see that the eight around it all have other versions. */
function SeatPlan() {
  const [seat, setSeat] = useState({ row: 2, column: 3 })

  return (
    <>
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
                aria-label={`Version ${version}`}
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
      <p className="seat-note">Version {SEATS[seat.row][seat.column]}. No seat around it has the same one.</p>
    </>
  )
}

/** The public home page, built from the design in design-source/Landing.html. */
export function LandingPage() {
  return (
    <div className="lx">
<header className="nav">
<div className="wrap" style={{ height: '64px', display: 'flex', alignItems: 'center', gap: '36px' }}>
<Link to="/" style={{ display: 'flex', alignItems: 'center', gap: '10px', textDecoration: 'none', color: 'var(--tx)' }}>
<Logo />
<span style={{ fontWeight: '600', fontSize: '18px', letterSpacing: '-.02em', whiteSpace: 'nowrap' }}>LabExam AI</span>
</Link>
<nav className="site-links"><a className="nl" href="#how">How it works</a><a className="nl" href="#fair">Fair marking</a><a className="nl" href="#teachers">For teachers</a></nav>
<div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '20px' }}><Link className="nl" to="/login" style={{ fontSize: '14px' }}>Sign in</Link><Link className="b b-dark" to="/login" >Start a practical</Link></div>
</div>
</header>

<section className="wrap" style={{ paddingTop: 'clamp(64px, 9vw, 120px)', textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
<a className="eyebrow" href="#how"><span className="eb-new">New</span>Voice viva on the student’s own code<span style={{ color: 'var(--tx3)' }}>›</span></a>
<h1 className="h-hero">Lab exams that<br /><span className="grad">can’t be copied.</span></h1>
<p style={{ marginTop: '26px', maxWidth: '660px', fontSize: 'clamp(18px, 1.7vw, 22px)', lineHeight: '1.55', color: 'var(--tx2)', letterSpacing: '-.014em' }}>Every student gets their own version of the question. Hidden tests check the code, then a short voice viva on that code shows who really understands it.</p>
<div style={{ marginTop: '36px', display: 'flex', alignItems: 'center', gap: '16px 24px', flexWrap: 'wrap', justifyContent: 'center' }}>
<Link className="b b-lg b-dark" to="/login" >Start a practical</Link>
<a className="lnk" href="#how" style={{ fontSize: '16px' }}>See how it works <span aria-hidden="true">›</span></a>
</div>
<p style={{ marginTop: '20px', fontSize: '13px', color: 'var(--tx3)' }}>C++, Java and Python · runs on the lab’s own server · no student data leaves the college</p>
</section>

<section className="wrap" style={{ marginTop: 'clamp(56px, 7vw, 88px)', position: 'relative' }}>
<div className="stage">
<div className="mesh" aria-hidden="true"></div>
<div className="win">
<div className="win-bar"><span className="tl" style={{ background: '#ff5f57' }}></span><span className="tl" style={{ background: '#febc2e' }}></span><span className="tl" style={{ background: '#28c840' }}></span>
<span style={{ margin: '0 auto', fontSize: '12px', color: 'var(--tx3)', display: 'flex', alignItems: 'center', gap: '6px' }}><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></svg>labexam.local</span><span style={{ width: '52px' }}></span></div>
<div className="app-top">
<span className="ws-title">DS Lab · Practical Exam 1</span>
<span className="sep"></span>
<span className="ws-detail" style={{ fontSize: '13px', color: 'var(--tx2)' }}>Seat C4 · Version 07</span>
<span className="ws-detail" style={{ marginLeft: 'auto', alignItems: 'center', gap: '7px', fontSize: '12px', color: 'var(--tx3)' }}><span className="d" style={{ background: '#16a34a' }}></span>Saved</span>
<ExamClock />
<span className="b b-sm b-dark" >Hand in</span>
</div>
<div className="ws-grid">
<div className="ws-q" style={{ padding: '24px 26px', borderRight: '1px solid var(--line)', display: 'flex', flexDirection: 'column', gap: '14px', textAlign: 'left' }}>
<span className="cap">Question</span>
<h3 style={{ fontSize: '20px', lineHeight: '26px', fontWeight: '600', letterSpacing: '-.02em' }}>Second smallest distinct value</h3>
<p style={{ fontSize: '14px', lineHeight: '22px', color: 'var(--tx2)' }}>You are given <span className="m">n</span> integers. Print the second smallest <b style={{ color: 'var(--tx)', fontWeight: '600' }}>distinct</b> value. If there are fewer than two distinct values, print <span className="m">-1</span>.</p>
<div className="smp"><div><span className="cap">Input</span><pre>{'5\n4 1 3 1 2'}</pre></div><div><span className="cap">Output</span><pre>{'2'}</pre></div></div>
<div className="smp"><div><span className="cap">Input</span><pre>{'3\n7 7 7'}</pre></div><div><span className="cap">Output</span><pre>{'-1'}</pre></div></div>
</div>
<div className="ws-code">
<div style={{ height: '38px', display: 'flex', alignItems: 'center', padding: '0 16px', borderBottom: '1px solid var(--line)', gap: '10px' }}><span style={{ fontSize: '13px', fontWeight: '500', padding: '5px 10px', borderRadius: '6px', background: 'var(--g1)' }}>main.cpp</span><span style={{ marginLeft: 'auto', fontSize: '12px', color: 'var(--tx3)' }}>C++ 17</span></div>
<div className="code" style={{ flexGrow: '1', padding: '14px 0' }}><span className="ln">1</span><span className="k">#include</span> <span className="s">&lt;bits/stdc++.h&gt;</span>{'\n'}<span className="ln">2</span><span className="k">using namespace</span>{' '}std;{'\n'}<span className="ln">3</span>{'\n'}<span className="ln">4</span><span className="t">int</span> <span className="f">main</span>() {'{'}{'\n'}<span className="ln">5</span>    <span className="t">int</span>{' '}n; cin &gt;&gt; n;{'\n'}<span className="ln">6</span>{'    '}vector&lt;<span className="t">long long</span>&gt; a(n);{'\n'}<span className="ln">7</span>    <span className="k">for</span>{' '}(<span className="t">auto</span>{' '}&amp;x : a) cin &gt;&gt; x;{'\n'}<span className="ln">8</span>{'\n'}<span className="ln">9</span>    <span className="c">{'// sort, then drop repeats'}</span>{'\n'}<span className="ln">10</span>    <span className="f">sort</span>(a.<span className="f">begin</span>(), a.<span className="f">end</span>());{'\n'}<span className="cl"><span className="ln">11</span>{'    '}a.<span className="f">erase</span>(<span className="f">unique</span>(a.<span className="f">begin</span>(), a.<span className="f">end</span>()), a.<span className="f">end</span>());</span><span className="ln">12</span>{'    '}cout &lt;&lt; (a.<span className="f">size</span>() &lt; <span className="n">2</span>{' '}? <span className="n">-1</span>{' '}: a[<span className="n">1</span>]);{'\n'}<span className="ln">13</span>{'}'}</div>
<div className="run-bar">
<span style={{ fontSize: '13px', fontWeight: '600' }}>Sample runs</span>
<span className="ok">✓ Sample 1 · 3 ms</span><span className="ok">✓ Sample 2 · 2 ms</span>
<span style={{ marginLeft: 'auto', fontSize: '12px', color: 'var(--tx3)' }}>Hidden tests run when you hand in</span>
</div>
</div>
</div>
</div>

<div className="float" style={{ left: '-28px', top: '470px', width: '250px' }}>
<span className="cap">Seat plan · Lab 3</span>
<div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '5px', marginTop: '10px' }}>
<i className="sq"></i><i className="sq"></i><i className="sq"></i><i className="sq"></i><i className="sq"></i>
<i className="sq"></i><i className="sq"></i><i className="sq"></i><i className="sq"></i><i className="sq"></i>
<i className="sq"></i><i className="sq"></i><i className="sq sq-me">07</i><i className="sq"></i><i className="sq"></i>
</div>
<p style={{ marginTop: '10px', fontSize: '12px', lineHeight: '17px', color: 'var(--tx2)' }}>All 8 neighbours of C4 have a different version.</p>
</div>

<div className="float" style={{ right: '-28px', top: '300px', width: '300px' }}>
<div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}><span className="d" style={{ background: '#3d7a8a' }}></span><span className="cap" style={{ color: '#2d5f6b' }}>Viva · question 2 of 3</span></div>
<p style={{ marginTop: '10px', fontSize: '14px', lineHeight: '21px', fontWeight: '500', letterSpacing: '-.01em' }}>“Why do you call <span className="m">unique</span> only after sorting?”</p>
<div className="wave" aria-hidden="true"><i style={{ height: '30%' }}></i><i style={{ height: '55%' }}></i><i style={{ height: '80%' }}></i><i style={{ height: '45%' }}></i><i style={{ height: '95%' }}></i><i style={{ height: '60%' }}></i><i style={{ height: '35%' }}></i><i style={{ height: '70%' }}></i><i style={{ height: '100%' }}></i><i style={{ height: '50%' }}></i><i style={{ height: '75%' }}></i><i style={{ height: '40%' }}></i><i style={{ height: '85%' }}></i><i style={{ height: '55%' }}></i><i style={{ height: '30%' }}></i><i style={{ height: '65%' }}></i><i style={{ height: '90%' }}></i><i style={{ height: '45%' }}></i><i style={{ height: '25%' }}></i><i style={{ height: '60%' }}></i><i style={{ height: '35%' }}></i><i style={{ height: '20%' }}></i></div>
<p style={{ fontSize: '12px', color: 'var(--tx3)' }}>Listening · 0:14</p>
</div>

<div className="float" style={{ right: '96px', top: '-28px', width: '210px', padding: '14px 16px' }}>
<div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between' }}><span className="cap">Hidden tests</span><span style={{ fontWeight: '600', fontSize: '16px', letterSpacing: '-.02em' }}>9 / 10</span></div>
<div style={{ display: 'grid', gridTemplateColumns: 'repeat(10, 1fr)', gap: '3px', marginTop: '9px' }}><i className="tb"></i><i className="tb"></i><i className="tb"></i><i className="tb"></i><i className="tb"></i><i className="tb"></i><i className="tb" style={{ background: '#e8e8ed' }}></i><i className="tb"></i><i className="tb"></i><i className="tb"></i></div>
</div>
</div>
</section>

<section className="wrap" style={{ marginTop: 'var(--gap)' }}>
<div className="stats">
<div className="stat"><span className="num">12</span><span>versions of each question, one per seat group</span></div>
<div className="stat"><span className="num">8 / 8</span><span>neighbours around every seat get a different version</span></div>
<div className="stat"><span className="num">3</span><span>viva questions about the code the student wrote</span></div>
<div className="stat"><span className="num">0</span><span>marks taken away because of a hint or a guess</span></div>
</div>
</section>

<section id="how" className="wrap" style={{ marginTop: 'var(--gap)' }}>
<div style={{ maxWidth: '760px' }}>
<span className="kick">How it works</span>
<h2 className="h2">Copying stops working when nobody has the same question.</h2>
</div>
<div className="bento" style={{ marginTop: 'clamp(48px, 6vw, 72px)' }}>
<article className="card" style={{ gridColumn: 'span 7' }}>
<div className="card-t"><h3>A different question at every seat.</h3><p>The teacher writes one problem. LabExam AI makes 10 to 15 versions with their own hidden tests, checks each against a solution, and spreads them so neighbours never match.</p></div>
<div className="room">
<span className="board">Front of the lab</span>
<SeatPlan />
</div>
</article>
<article className="card" style={{ gridColumn: 'span 5' }}>
<div className="card-t"><h3>Hidden tests mark the code.</h3><p>Students only see the samples. When they hand in, the code runs against tests they never saw, in a locked sandbox.</p></div>
<div className="tests">
<div><span className="tk">✓</span>Single value<span>2 ms</span></div>
<div><span className="tk">✓</span>All equal<span>2 ms</span></div>
<div><span className="tk">✓</span>Negative numbers<span>3 ms</span></div>
<div className="miss"><span className="tk">–</span>Values near 10¹⁸<span>wrong</span></div>
<div><span className="tk">✓</span>100 000 values<span>41 ms</span></div>
</div>
</article>
<article className="card" style={{ gridColumn: 'span 5' }}>
<div className="card-t"><h3>A viva on their own code.</h3><p>Three spoken questions about the lines the student wrote. It takes about four minutes and shows real understanding.</p></div>
<div className="chat">
<div className="q">Line 11 calls <span className="m">unique</span>. What would break if you removed the sort?</div>
<div className="a">unique only removes repeats that are next to each other, so without sorting some duplicates would stay.</div>
<span style={{ fontSize: '12px', color: 'var(--tx3)', alignSelf: 'flex-end' }}>Suggested 2 / 2 · teacher decides</span>
</div>
</article>
<article className="card" style={{ gridColumn: 'span 7' }}>
<div className="card-t"><h3>The whole room, live.</h3><p>See who is coding, who has handed in and who is in their viva. Add time for one student or for everyone.</p></div>
<div className="live">
<div className="legend"><span><i style={{ background: '#dcdce1' }}></i>Coding 22</span><span><i style={{ background: '#a1a1a6' }}></i>Tests 6</span><span><i style={{ background: '#3d7a8a' }}></i>Viva 5</span><span><i style={{ background: '#1d1d1f' }}></i>Ready 1</span><span><i style={{ background: '#2563eb' }}></i>Needs you 2</span></div>
<div className="lgrid">
<i className="c"></i><i className="c"></i><i className="c"></i><i className="v"></i><i className="t"></i><i className="c"></i><i className="t"></i><i className="t"></i><i className="c"></i><i className="c"></i><i className="c"></i><i className="c"></i>
<i className="l"></i><i className="c"></i><i className="c"></i><i className="v sel"></i><i className="c"></i><i className="c"></i><i className="t"></i><i className="v"></i><i className="c"></i><i className="c"></i><i className="f"></i><i className="c"></i>
<i className="c"></i><i className="t"></i><i className="c"></i><i className="v"></i><i className="c"></i><i className="c"></i><i className="l"></i><i className="c"></i><i className="c"></i><i className="t"></i><i className="c"></i><i className="v"></i>
</div>
</div>
</article>
</div>
</section>

<section id="fair" className="wrap" style={{ marginTop: 'var(--gap)' }}>
<div className="dark">
<div style={{ display: 'flex', flexDirection: 'column', gap: '22px', maxWidth: '470px' }}>
<span className="kick" style={{ color: '#a1a1a6' }}>Fair marking</span>
<h2 className="h2" style={{ color: '#f5f5f7' }}>Hints are never marks.</h2>
<p style={{ fontSize: '18px', lineHeight: '29px', color: '#a1a1a6' }}>Pasting, leaving the window and copy-check matches are shown to the teacher in grey, as things worth a look. They never add or take away a mark. Only the hidden tests and the viva give marks, and the teacher signs off every one.</p>
</div>
<div className="mcard">
<div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}><span className="av">SK</span><div style={{ display: 'flex', flexDirection: 'column', lineHeight: '19px' }}><span style={{ fontWeight: '600' }}>Simran Kaur</span><span style={{ fontSize: '13px', color: '#86868b' }}>Seat C4 · Version 07</span></div></div>
<div className="mrow"><span>Hidden tests</span><span>9 / 10</span></div>
<div className="mrow"><span>Viva, 3 questions</span><span>8.5 / 10</span></div>
<div className="mrow" style={{ border: '0', fontWeight: '600', fontSize: '18px', color: '#f5f5f7' }}><span>Total</span><span>17.5 / 20</span></div>
<div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}><span className="hint">Pasted once</span><span className="hint">Left window 0×</span><span className="hint">Copy check 4 %</span></div>
<p style={{ fontSize: '13px', color: '#86868b' }}>Grey hints · not counted in marks</p>
<span className="b" style={{ background: '#f5f5f7', color: '#1d1d1f' }}>Sign off as Prof. R. Mehta</span>
</div>
</div>
</section>

<section id="teachers" className="wrap" style={{ marginTop: 'var(--gap)' }}>
<div style={{ maxWidth: '760px' }}><span className="kick">For teachers</span><h2 className="h2">One practical, start to finish.</h2></div>
<ol className="steps">
<li><span className="sn">1</span><h4>Write the problem</h4><p>One question and your solution.</p></li>
<li><span className="sn">2</span><h4>Approve versions</h4><p>Keep the 10 to 15 that pass checks.</p></li>
<li><span className="sn">3</span><h4>Run the exam</h4><p>Watch the room live from one screen.</p></li>
<li><span className="sn">4</span><h4>Viva runs itself</h4><p>Each student answers about their code.</p></li>
<li><span className="sn">5</span><h4>Sign off marks</h4><p>Change any mark, then export.</p></li>
</ol>
</section>

<section className="wrap cta" style={{ marginTop: 'var(--gap)', textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
<h2 className="h-cta">Run your next practical<br />on <span className="grad">LabExam AI.</span></h2>
<div style={{ marginTop: '34px', display: 'flex', gap: '16px 24px', alignItems: 'center', flexWrap: 'wrap', justifyContent: 'center' }}><Link className="b b-lg b-dark" to="/login" >Start a practical</Link><Link className="lnk" to="/login" style={{ fontSize: '16px' }}>Sign in as a student <span aria-hidden="true">›</span></Link></div>
</section>

<footer className="wrap foot">
<span className="foot-brand"><Logo className="size-6" onDark /> LabExam AI</span>
<nav className="foot-links" aria-label="Footer"><a className="nl" href="#how">How it works</a><a className="nl" href="#fair">Fair marking</a><a className="nl" href="#teachers">For teachers</a><Link className="nl" to="/login">Sign in</Link></nav>
<span className="foot-end">Hints never change marks. The teacher has the final say.</span>
<span className="foot-note">7th semester project, 2026</span>
</footer>
    </div>
  )
}
