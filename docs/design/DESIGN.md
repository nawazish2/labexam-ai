# LabExam AI — Design handoff

This file describes the frontend design for LabExam AI. Build the UI from it.

- **Live design canvas:** https://claude.ai/artifact/Bw39DJqvKj4GG8zEVgojSk
- **Screen sources:** `screens/*.dc.html`, one file per screen. They are design mockups, not production code. Read them for exact spacing, sizes and copy, then rebuild each screen as real components in this project's own stack, wired to the existing backend.

---

## 1. How to use this with Claude Code

1. Put this folder in the repo at `docs/design/` (this file plus the `screens/` folder).
2. Start Claude Code in the repo and paste the prompt in **section 10**.
3. Build in the phases in **section 9**. After each phase, run the app against the real backend and check it before moving on.

---

## 2. The look in one paragraph

It looks like an exam paper on cream paper. Headings are serif and all labels, numbers and code use a mono font. Sections are separated by thin black rules, with a double rule under every page header. Cards have a hard black offset shadow and no blur. Primary buttons are solid black with square corners. Red handwriting is used **only** for teacher flags and marks. Yellow highlighter marks only code lines. Light theme only. No gradients, no emoji and no rounded "app" cards.

---

## 3. Design tokens

```css
:root {
  /* colour */
  --paper:        #F3EEE3;  /* page background */
  --sheet:        #FBF8F1;  /* cards, tables, panels */
  --sheet-input:  #FFFDF8;  /* text inputs, canvases */
  --ink:          #1D1B16;  /* text, rules, borders, primary buttons */
  --ink-2:        #33302A;  /* secondary body text */
  --muted:        #5E584C;  /* captions, labels (passes 4.5:1 on paper) */
  --faint:        #8A8272;  /* line numbers, disabled button fill */
  --rule:         #CFC5B0;  /* thin dividers */
  --rule-soft:    #D8CFBC;  /* table row dividers */
  --ruled-line:   #E4DCCB;  /* answer-sheet ruled lines, skeleton bars */
  --margin-red:   #D98A82;  /* the vertical margin line beside line numbers */
  --red-pen:      #B3261E;  /* teacher flags/marks ONLY, and printed error text */
  --blue-ink:     #1F3A93;  /* pass ticks, focus ring */
  --highlighter:  #F4DF7A;  /* highlighted code lines ONLY */

  /* type */
  --font-serif: "Newsreader", Georgia, serif;         /* headings + body */
  --font-mono:  "IBM Plex Mono", ui-monospace, monospace; /* labels, numbers, code, buttons */
  --font-hand:  "Caveat", cursive;                    /* red pen only */

  /* shape */
  --radius: 2px;
  --border: 1.5px solid var(--ink);
  --shadow-card: 6px 6px 0 var(--ink);   /* 8px on hero cards, 5px on phone */
}
```

Google Fonts URL:
`https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400;1,6..72,500&family=IBM+Plex+Mono:wght@400;500;600&family=Caveat:wght@500;700&display=swap`

### Type scale

| Use | Font | Size / line-height | Weight |
|---|---|---|---|
| Page title (h1) | serif | 46px / 1.08, letter-spacing −0.025em | 500 |
| Hero title (landing) | serif | 68px / 1.02 | 500 |
| Section title (h2) | serif | 26px | 600 |
| Card title | serif | 21–24px | 600 |
| Body | serif | 18–19px / 1.5 | 400 |
| Caption | serif | 15–17px, `--muted` | 400 |
| Label ("cap") | mono | 12px, uppercase, letter-spacing 0.12em, `--muted` | 500 |
| Button | mono | 14px | 600 |
| Code | mono | 14–15px / 26–28px | 400 |
| Big stat number | serif | 46–54px / 1 | 500 |

### Spacing and layout

- Page container: `max-width: 1440px`, side padding 40px (20px on phone).
- Main gaps: 40–48px between columns, 20–28px between stacked blocks.
- Two-column screens are a flex row with `flex-wrap: wrap`: content `flex: 999 1 600px`, side panel `flex: 1 1 320px; max-width: 380–520px`. They stack on narrow screens.
- Grids use `repeat(auto-fit, minmax(min(200px, 100%), 1fr))`.
- Every touch target is at least 44px tall.

---

## 4. Components

Build these once and reuse them everywhere.

| Component | Spec |
|---|---|
| **PageHeader** | Wordmark "LabExam *AI*" (serif 30px/600, "AI" italic 500) + role label ("Student" / "Teacher" / "Practical examination · Code") + nav + right side (user name, Sign out). Bottom: `3px double var(--ink)`. Padding 22px 0 18px. |
| **TeacherNav** | Home · Exams · Problems · Students. Mono 14px/600. Active: ink, underline 2px, offset 6px. Others: `--muted`. |
| **StudentNav** | My exams · My marks. Same style. |
| **ExamMasthead** | For answer sheets. Wordmark + "Practical examination · {type}" + time remaining (mono 26px, "Time remaining" label above) + **Hand in my answer** (primary). |
| **CandidateStrip** | Under the masthead, bottom 1px ink rule. Paper · Candidate · Roll no. drawn as 7 boxed digits (26×32px, 1.5px ink border, borders overlapping by 1.5px) · Seat. |
| **Button / primary** | `background: var(--ink); color: var(--sheet); border: var(--border); radius 2px; min-height 44px; padding 0 18px;` mono 14px/600. |
| **Button / secondary** | Transparent, ink text, ink border. |
| **Button / text** | No border, underlined, offset 4px. |
| **Button / disabled** | Fill and border `--faint`, `cursor: not-allowed`. |
| **Chip (filter)** | Small secondary button (min-height 38–40px, mono 13px). Selected = primary colours. Use `aria-pressed`. Label includes the count: "Writing · 17". |
| **Card** | `background: var(--sheet); border: var(--border); box-shadow: var(--shadow-card);` Header row with a 1.5px ink bottom border. Summary cards use a double rule under the title. |
| **Table** | Wrapper: sheet background + ink border + `overflow-x: auto`. Header cells: mono 12px uppercase `--muted`, 1.5px ink bottom border. Rows 54–58px tall, 1px `--rule-soft` divider. Roll numbers, variants and scores in mono. Long names: `max-width` + ellipsis + `title` attribute. |
| **StatRow** | Grid of stats between two 1.5px ink rules, separated by 1px `--rule` vertical lines. Label above (cap), big serif number below. |
| **Field** | min-height 46–52px, ink border, radius 2px, `--sheet-input` background, serif 18–20px. Label above in mono 13px/600. Focus: 3px `--blue-ink` outline. |
| **AnswerSheet (code editor)** | Card + ruled background (`repeating-linear-gradient`: 1px `--ruled-line` line every 26–28px, matching the code line-height). Left gutter for line numbers (`--faint`, mono 12–13px) with a 1.5px `--margin-red` right border. Transparent mono textarea. Footer row with Run / Reset buttons. |
| **HighlightedCode** | Read-only code lines. Highlighted line = `--highlighter` background with a bold line number. |
| **RedPen** | Caveat 700, `--red-pen`, 22–64px, sometimes slightly rotated, optionally inside a hand-drawn oval (`border: 2px solid var(--red-pen); border-radius: 50% 44% 52% 46%`). **Teacher screens only.** |
| **TestRow** | Icon + mono test name + note. Pass = blue-ink tick. Fail = ink cross (printed red only on teacher screens). Running = small spinner. |
| **StatePanel** | Centred block, padding 120px 0: optional spinner, serif 32px title, 19px `--muted` body, one action button. Used for loading, empty and error. |
| **ErrorBanner** | Inline bordered banner above content ("Lost connection… your answer is saved on this computer") + Retry. Used when the page still works offline. |
| **Spinner** | 22px circle, 2.5px ink border with a transparent right side, rotating. |
| **Skeleton** | Grey bars (`--ruled-line`, 14px tall) in table rows while loading. |
| **Numbered list** | Items "i. ii. iii. iv." in italic serif `--muted`, each row separated by a 1px rule. |

---

## 5. Product rules the UI must enforce

1. **No red pen on student screens.** Red handwriting is only for teacher flags and marks. A student sees their teacher's red remark only on **My marks**, after marks are published.
2. **Hidden results only after hand-in.** Before hand-in, a student sees sample tests only. Hidden test results (pass/fail, never inputs) appear on **Handed in** and later.
3. **Hints, never penalties.** The copy checker, AI detector and activity log are always labelled as hints, with the reason next to each. Nothing changes a mark automatically.
4. **The teacher has the final call.** Test and viva marks are shown as "suggested". The final mark is a separate field the teacher confirms. A changed mark needs a remark.
5. **Variants.** 10–15 approved variants per problem. Seats side by side or front-to-back never share a variant. The Exam setup screen checks this and says so.
6. **One source of truth for counts.** Every count (present, handed in, flagged, filter chip counts, "Showing x–y of z") is computed from the same list, never typed in.
7. **Every screen has loading, empty and error states.** Answer sheets and the live desk keep working offline and show an error banner instead of a full-page error.
8. **No overlapping text.** Long names and titles wrap with `text-wrap: balance/pretty` or truncate with an ellipsis and a tooltip. Test with long names such as "Sai Venkata Lakshmi Narasimha Rao".
9. **Phones can't take exams.** On a phone, "Start the exam" goes to the "Please use a laptop" screen.
10. **Accessibility.** Use real `<button>`, `<a>`, `<input>` + `<label>`. Icon-only buttons get `aria-label`. Text contrast is at least 4.5:1 (the tokens above pass). Pass and fail differ by icon, not colour alone.

---

## 6. Screens

The routes are suggestions; rename them to match the app. "Source" is the mockup file in `screens/`.

### Public

| # | Screen | Route | Source | What it shows | States |
|---|---|---|---|---|---|
| 1 | Landing | `/` | `Landing.dc.html` | Hero ("A lab practical where every seat gets *its own* question") + seating-plan card (9 seats, your seat highlighted) · How a practical runs (i–iv) · the 6 question types (name, how it's checked, labs) · Fair-by-design list · branches · closing call to sign in · footer. | Static, no data states. |
| 2 | Sign in | `/signin` | `SignIn.dc.html` | Student/Teacher tabs. Student: 7-digit roll no. (digits only) + password, plus "Lost it? Ask your teacher to print a new one." Teacher: college email + password + "Forgot password?". | empty (button disabled + hint), loading ("Signing in…"), error (wrong credentials, account locks after 5 tries), offline, success → redirect. |

### Student

| # | Screen | Route | Source | What it shows | States |
|---|---|---|---|---|---|
| 3 | My exams | `/student/exams` | `MyExams.dc.html` | Today card (exam, time, lab, seat, type) + "Go to the waiting room"; Coming up list; Finished list with final mark + "See marks". | loading, empty, error |
| 4 | Waiting room | `/student/exams/:id/wait` | `WaitingRoom.dc.html` | Big countdown, lab/seat/time, **Open my paper** (disabled until start), Before-you-start card (signed-in tick, microphone test), 4 rules. | loading, empty (not open yet), error (server unreachable, the paper opens on its own once it's back) |
| — | Answer sheet | `/student/exams/:id/paper` | see Answer sheets | — | — |
| 5 | Handed in | `/student/exams/:id/handed-in` | `HandedIn.dc.html` | "Handed in at 10:47." · answer locked · hidden tests running one by one, then "5 of 6 passed" (no inputs shown) · Next: spoken viva card with **Start my viva** (enabled when tests finish). | loading (locking answer), empty (not handed in), error (tests couldn't run: answer is safe, teacher told, viva still allowed) |
| — | Spoken viva | `/student/exams/:id/viva` | `Viva.dc.html` | Left: submitted code with the lines for this question highlighted. Right: question number pills, the question as a large serif quote, Hear again, Answer in Hindi, recorder (mic button, timer out of 1:30, waveform, live transcript), Next question / Record again. Ends with "All four questions answered". | loading (preparing questions), empty (viva off for this exam), error (microphone blocked) |
| 6 | Done | `/student/exams/:id/done` | `VivaDone.dc.html` | "You're done, {name}." · what happens next (i, ii) · Sign out / My exams · receipt card (receipt no., paper, roll, seat, variant, handed-in time, hidden tests, viva). | loading (saving last answer), empty (no viva), error (upload failed, retry) |
| 7 | My marks | `/student/marks` | `Marks.dc.html` | Exam list on the left. Right: final mark (big) + table: Hidden tests, Spoken viva, Suggested total, Teacher's final mark with the teacher's red-pen remark. Note that the teacher's mark is the one that counts. | loading, empty (not published yet), error |

### Answer sheets (one per question type)

All share **ExamMasthead + CandidateStrip**, a question column on the left ("1" numeral, "Your variant · NN", title, statement, extra blocks) and the workspace on the right. Before hand-in they show **sample checks only**. States: loading (opening the paper), empty (paper not handed out yet), error = ErrorBanner on top with the sheet still usable.

| # | Type | Source | Workspace |
|---|---|---|---|
| — | Code | `Main.dc.html` | AnswerSheet editor (Python/C/C++/Java), Run sample tests, Reset · Sample test results (3 TestRows) + "hidden tests run after you hand in". |
| 8 | SQL | `SheetSQL.dc.html` | Schema list in the question column · SQL editor · Run on sample data · result table + "Matches the expected output for the sample data". |
| 9 | Network | `SheetNetwork.dc.html` | Tabs `server.py` / `client.py` sharing one editor · Run sample test (starts server, then client) · test log (time, who, message) streaming line by line. |
| 10 | Notebook | `SheetNotebook.dc.html` | Dataset preview (first 5 rows, row/column count) · notebook cells with `[n]` counters and outputs · Run all cells · validation accuracy box (hidden-set score comes after hand-in). |
| 11 | Verilog | `SheetVerilog.dc.html` | Verilog editor · Run sample testbench · waveform (clk, rst, en, q bus over 12 cycles) · "12 of 12 cycles match". |
| 12 | 8085 | `Sheet8085.dc.html` | Program listing (address, instruction, comment), current line highlighted · Step / Run to HLT / Reset · Registers grid (A B C D E H L SP), PC, flags (S Z AC P CY) · Memory table (2050H–2053H). |
| 13 | Upload + rubric | `SheetRubric.dc.html` | Rubric shown in the question column (what each line is worth, but no AI suggestion) · (a) tabs "Draw here" (shape toolbar + dotted canvas) / "Upload a file" (dropzone + uploaded file row) · (b) and (c) text answers with word counts. |

### Teacher

| # | Screen | Route | Source | What it shows | States |
|---|---|---|---|---|---|
| 14 | Home | `/teacher` | `TeacherHome.dc.html` | Greeting + Branch and Lab filters. **First run:** 4-step setup (add class → write problem → approve variants → schedule). **Normal:** Live-now card (present, handed in, flagged → Open invigilator's desk) · Needs you list (copy check, rubric marking, variants) · Coming up table (filtered). | loading, empty (no exams match), error |
| 15 | Exams | `/teacher/exams` | `Exams.dc.html` | Chips All / Live / Upcoming / Past · table: date, exam, class, lab, type, students, status, action (Open desk / Edit / Fix / Mark / Results). | loading, empty, error |
| 16 | Exam setup | `/teacher/exams/new` | `ExamSetup.dc.html` | When and where (name, date, time, duration, lab) · Problem and students (picked problem + class, toggles: viva, copy checker, activity log) · Seating plan (8×5 grid of seat no. + variant, Shuffle, "no neighbouring seats share a variant") · Summary card + Schedule / Save as draft. | loading, empty (needs class + problem first), error |
| 17 | Problems | `/teacher/problems` | `Problems.dc.html` | Branch + Subject selects, Type chips · table: problem, subject, branch, type, variants, used in, Edit / Variants · "n of N problems". | loading, empty, no-match (Clear filters), error |
| 18 | Problem editor | `/teacher/problems/:id` | `ProblemEditor.dc.html` | 1 Where it belongs (branch, subject, 6 question-type cards) · 2 Base problem (title, statement, what variants may change) · 3 Solution and tests (reference solution + tests table with "shown to students") **or** Rubric lines with marks, when the type is Upload + rubric · side checks + Save and draft variants. | loading, empty (deleted), error |
| 19 | Variant review | `/teacher/problems/:id/variants` | `VariantReview.dc.html` | One row per AI-drafted variant: approve checkbox, id, what changed, auto-check result (passes 9/9, tests disagree, duplicate of another) · side: Approved n / 10–15, guidance text, **Approve n variants** (disabled outside 10–15), Draft 5 more. | loading (drafting), empty, error |
| 20 | Students | `/teacher/students` | `Students.dc.html` | Class select · searchable, paginated class table (roll, name, password status, Open / New password) · Import card (CSV dropzone, rules) · Passwords card (Print 40 password slips, printing resets them). | loading, empty (import), error |
| — | Invigilator's desk | `/teacher/exams/:id/live` | `Teacher.dc.html` | Live header (time left, End exam) · StatRow (Present 38/40, Handed in, Vivas done, Flagged in red pen) · Register: chips All/Writing/In viva/Done/Absent/Flagged with counts, search, table (seat, student, roll, variant, status, hidden tests, copy check, viva, Review pair / Open), 12 per page. | loading (skeleton), empty (no students), error (banner: live updates paused) |
| — | Similarity review | `/teacher/exams/:id/similarity/:pairId` | `Plagiarism.dc.html` | Two code sheets side by side with matching lines highlighted (toggle) · 91% in a red-pen oval · findings i–iii · "A signal, not a verdict" · Call both for a re-viva / Mark as copied / Dismiss flag → confirmation banner with Undo. | loading, empty (nothing flagged), error |
| 21 | One student | `/teacher/exams/:id/students/:roll` | `StudentDetail.dc.html` | Tabs: Work and tests (code with problem lines highlighted, all hidden tests with input/expected/got) · Viva transcript (per question: question, answer, AI score out of 2.5, reason) · Hints (copy check, AI detector, activity log, each with a reason) · side Mark card: suggested breakdown, final mark stepper (0–40), red-pen remark, Confirm. | loading, empty (not handed in), error |
| 22 | Rubric marking | `/teacher/exams/:id/rubric/:n` | `RubricMarking.dc.html` | "Answer 3 of 14" · student's diagram + text answers · rubric card: each line with AI mark + reason and your mark (± 0.5 steps, red "changed" when it differs) · total · Skip / Confirm and next. | loading, empty (all marked → results), error |
| 23 | Results | `/teacher/exams/:id/results` | `Results.dc.html` | StatRow (Confirmed n/present, Waiting for you, Absent, Class average) · chips All / Needs you / Confirmed / Absent · table (roll, name, tests /30, viva /10, suggested /40, final /40, status, Mark/Open), paginated · Export CSV · **Publish to students** (disabled while any mark is unconfirmed). | loading, empty, error |

### Phone (390 px wide)

| Screen | Source | What it shows |
|---|---|---|
| Sign in | `PhoneSignIn.dc.html` | Same form, single column, plus a note that exams need a laptop. |
| My exams | `PhoneExams.dc.html` | Today card with **Start the exam** (→ laptop screen), Coming up, Marks out. |
| Use a laptop | `PhoneLaptop.dc.html` | Laptop icon, "Please use a laptop for the exam.", why (keyboard, screen, microphone), your seat, Back. |
| Done | `PhoneDone.dc.html` | "You're done", receipt rows, Sign out. |

All phone screens have loading, empty and error states. Don't draw a fake status bar.

---

## 7. Marks model used in the design

- Code / SQL / Network / Notebook / Hardware exams: **hidden tests out of 30** (5 per hidden test × 6) + **viva out of 10** (4 questions × 2.5) = **suggested out of 40**. The teacher confirms a **final mark out of 40**.
- Upload + rubric: rubric lines add up to 10 (in the design: 3 + 3 + 3 + 1). AI suggests a mark per line in steps of 0.5, and the teacher confirms each one.
- Each problem in the design has 3 sample tests (visible) and 6 hidden tests.

Change these numbers to match the backend if it differs. Then keep them the same on every screen.

## 8. Demo data (keep consistent if you seed a demo)

- Exam: Data Structures Lab, CSE Section C, Lab 3, 19 Nov, 10:00–12:00, 12 approved variants.
- Class of 40: 38 present (17 writing, 4 in viva, 17 done), 2 absent, 2 flagged (Rohit Verma 2323538 seat 16 V05, and Karan Singh 2323529 seat 18 V03, 91% match).
- Main student: Aarav Mehta, 2323541, seat 14, variant 07, handed in 10:47, hidden tests 5/6, viva 8/10, suggested 33, final 34, receipt LX-1119-2323541.
- Teacher: Prof. Ritu Malhotra.
- Variant per seat: `((seat × 5 + 8) mod 12) + 1` (this guarantees that seats next to each other and seats 8 apart differ).

## 9. Build order

1. **Foundation.** Tokens, fonts, and every component in section 4, plus StatePanel, ErrorBanner, Spinner and Skeleton. One demo page showing them all.
2. **Public.** Sign in (with the real auth API) and the landing page.
3. **Student flow.** My exams → waiting room → code answer sheet → handed in → viva → done → My marks.
4. **Teacher, live exam.** Invigilator's desk → similarity review → one student → results.
5. **Teacher, setup.** Students → problems → problem editor → variant review → exam setup → home (first run + normal).
6. **Other answer sheets.** SQL, network, notebook, Verilog, 8085, upload + rubric, plus rubric marking. One at a time, as the backend supports each type.
7. **Phone.** Responsive checks and the 4 phone screens.

After each phase: run against the real backend, check the loading, empty and error states, and check with long names.

## 10. Prompt to paste into Claude Code

```
Read docs/design/DESIGN.md fully. It is the design spec for this app's frontend.
The mockups in docs/design/screens/*.dc.html show the exact look of each screen;
use them as visual reference for spacing, sizes and copy, but rebuild everything
as proper components in this project's existing frontend stack.

Before writing code: look at the current frontend and the backend API, then tell me
(1) the stack you'll use, (2) where the tokens and shared components will live,
(3) which existing API endpoints feed each screen in Phase 1–3, and any data the
design needs that the backend doesn't provide yet.

Then do Phase 1 only (foundation: tokens + shared components + a demo page).
Stop after it so I can check. Follow the product rules in section 5 exactly.
```
