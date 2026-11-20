# Building the exam-paper design

How [DESIGN.md](DESIGN.md) maps onto this codebase. The mockups are in [screens/](screens/)
(copied from the Claude Design canvas); they are visual reference only.

## Stack

The existing frontend, unchanged: Bun, Vite, React 19, TypeScript, Tailwind 4, TanStack Query,
React Router, Monaco for code. No new libraries apart from two bundled fonts
(`@fontsource-variable/newsreader`, `@fontsource/ibm-plex-mono`). Fonts are bundled, not loaded
from Google, because lab laptops may have no internet. Caveat (the red pen) was already bundled.

## Where things live

| What | Where |
| --- | --- |
| Tokens (colours, shadows, serif font) | `frontend/src/styles/paper.css`, as Tailwind theme values (`bg-paper`, `text-red-pen`, `shadow-sheet`, `font-serif`) |
| Shared components | `frontend/src/components/paper/`, imported from `@/components/paper` |
| Code editor on ruled paper | `components/paper/RuledEditor.tsx`, lazy-loaded (it brings Monaco) |
| Red pen | `components/paper/Marks.tsx`, imported directly, never from the barrel |
| Demo of everything | `/design` (`frontend/src/pages/DesignPage.tsx`) |
| Rule checks | `frontend/tests/paperRules.test.ts` (no red pen on student pages) |

Pages not rebuilt yet keep the old look until their phase; each rebuilt page wraps itself in
`<Page>`, which sets the paper background.

## Marks: the backend's numbers win

DESIGN.md section 7 says to use the backend's numbers. The backend has hidden tests out of
`exam.test_marks` (default 10) and a viva out of `exam.viva_marks` (default 10), from 3 viva
questions scored 0 to 2. Every screen reads these from the API instead of the design's 30 + 10
and 4 questions.

## Phase 1 to 3: screens and the endpoints behind them

| Screen | Endpoints (all under `/api`) |
| --- | --- |
| Sign in | `POST /auth/login` (roll number or email), `GET /auth/me`, `POST /auth/logout` |
| Landing | none |
| My exams | `GET /student/exams` |
| Waiting room | `GET /student/exams/{id}`, WebSocket `/student/exams/{id}/live` (exam start), `POST /student/exams/{id}/start` |
| Code answer sheet | `GET /student/exams/{id}`, `PUT .../code` (autosave), `POST .../runs` + `GET .../runs/{run}` (sample tests only), `POST .../events` (activity hints), `POST .../submit` |
| Handed in | `GET /student/exams/{id}` (`result.passed` / `result.total`), live socket |
| Spoken viva | `GET /student/exams/{id}/viva`, `PUT .../viva/{q}` (typed), `POST .../viva/{q}/audio`, `POST .../viva/finish` |
| Done | `GET /student/exams/{id}` |
| My marks | `GET /student/exams` (list), `GET /student/exams/{id}/marks` (409 until signed off) |

## What the design needs that the backend doesn't give yet

None of these block Phase 1. Each is small; I'd add them in the phase that needs them.

1. **Exam date, time and lab.** Exams start when the teacher presses Start, so there is no
   planned start time or lab name. My exams' "Coming up" and the waiting room's countdown need
   `scheduled_at` and `lab` on the exam. Without them the waiting room says "waiting for your
   teacher to start" with no countdown.
2. **Hidden test results per test on Handed in.** The student API gives only "5 of 6 passed".
   The design shows each hidden test's tick or cross (never the input). Needs the verdict list
   after hand-in, as My marks already has.
3. **Which lines a viva question is about.** The viva highlights "lines 15 to 16"; viva questions
   don't store line numbers. Needs a `lines` field filled when the question is made.
4. **The teacher's remark on My marks.** The remark is saved (the "final" score change's reason)
   but the student marks endpoint doesn't return it.
5. **Variant number on the answer sheet** ("Your variant · 07"). Not in the student API. Optional;
   could be left out.
6. **Answer in Hindi.** Whisper is not told the language. Needs a language hint on the audio upload.

Done in the browser, with no backend change: Hear again (speech synthesis), the microphone test,
the receipt number (`LX-MMDD-roll`), "use a laptop" on phones.

## Phases

1. Foundation: tokens, fonts, components, `/design`. **This PR.**
2. Sign in and landing.
3. Student flow.
4. Teacher, live exam: desk, similarity review, one student, results.
5. Teacher, setup: students, problems, problem editor, variants, exam setup, home.
6. Other answer sheets: SQL and upload + rubric fully; network, notebook, Verilog and 8085 as
   design only (future scope), unless the backend supports them.
7. Phone screens.
