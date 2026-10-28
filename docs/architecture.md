# Architecture and design

How LabExam AI is built: the stack, how the parts connect, the exam flow, the rules that keep it reliable, and how each part works. The schedule and tracker are in [plan.md](plan.md).

## Tech stack

The web part uses Vite + React instead of Next.js: the app sits behind a login, needs no SEO or server rendering, and FastAPI is the only backend. Install each tool only in the week its feature is built.

| Layer | Tool | Used for |
| --- | --- | --- |
| Frontend | Vite + React + TypeScript + Tailwind, shadcn/ui | Pages and dashboard components |
| Frontend helpers | React Router, TanStack Query, react-hook-form + zod | Pages by role, API calls, validated forms |
| Code editor | @monaco-editor/react | Student coding, with integrity events logged |
| Charts and audio | Recharts, browser MediaRecorder and speechSynthesis | Results charts, recording answers, reading questions aloud |
| API types | openapi-typescript | Frontend types generated from FastAPI, so the two never drift |
| Backend | FastAPI + SQLAlchemy + Alembic + PostgreSQL | API, database, migrations, WebSockets for the live timer |
| Auth | JWT + argon2 password hashing | Teacher and student logins |
| Slow jobs | A jobs table in PostgreSQL and one worker process | Grading, variants, viva scoring, detector runs |
| Code runner | go-judge in Docker (G++, OpenJDK 21, Python 3, and GCC for C) | Hidden tests, variant checks and viva output checks. Chosen over Judge0, whose latest release needs cgroup v1 and fails on Docker Desktop and current Linux |
| AI | Ollama (Qwen2.5-Coder), faster-whisper, AI-code detector (UniXcoder, ModernBERT or Qwen2.5-Coder-1.5B, whichever wins) | Variants and viva questions, transcription, detection |
| Testing and CI | pytest, one Playwright end-to-end test, Ruff, oxlint, GitHub Actions | Checks on every pull request |
| Deploy | Docker Compose + nginx | One command to start everything on one laptop, offline |

## Architecture

```mermaid
flowchart TB
    subgraph Browsers["Browsers on any laptop"]
        T["Teacher dashboard<br/>problems, variants, results"]
        S["Student exam page<br/>Monaco editor, autosave, timer"]
        V["Viva page<br/>voice or typed answers"]
    end
    subgraph Server["Server laptop · docker compose · offline"]
        N["nginx<br/>serves the React build, forwards /api and /ws"]
        F["FastAPI backend<br/>login, exams, grading, results, WebSocket timer"]
        P[("PostgreSQL<br/>all data, states, jobs, audit log")]
        W["Background worker<br/>viva questions, Whisper, scoring, AI detector, JPlag"]
        J["Code sandbox (go-judge)<br/>no network, time and memory limits"]
        O["Ollama (Qwen2.5-Coder)<br/>variants, viva questions, answer scoring"]
    end
    T --> N
    S -- "HTTPS and WebSocket" --> N
    V --> N
    N -- "/api, /ws" --> F
    F -- writes --> P
    W -- "jobs" --> P
    F -- "hidden tests" --> J
    W -- "variant checks and viva output" --> J
    W -- prompts --> O
```

PNG copies for the report are in [diagrams/](diagrams/). Students and teachers only reach nginx and FastAPI. The background worker runs every slow AI job, and the sandbox gives each program no network, so student code cannot reach anything else.

## Exam flow

```mermaid
flowchart TB
    subgraph Before["Before the exam"]
        direction LR
        B1["Base problem<br/>teacher writes problem and solution"] --> B2["LLM variants<br/>with hidden tests"]
        B2 --> B3{"Auto-check<br/>passes own tests, similar size"}
        B3 -- "fails: regenerate" --> B2
        B3 --> B4["Teacher approves<br/>pool of 10 to 15, seats get variants"]
    end
    subgraph During["During the exam"]
        direction LR
        D1["Student codes<br/>own variant, saved every 10 s"] --> D2["Hidden tests<br/>sandbox runs them, marks saved"]
        D2 --> D3["Viva questions<br/>3 on own code, +1 if detector score high"]
        D3 --> D4["Answers scored<br/>output checked by sandbox, rest by LLM"]
    end
    subgraph After["After the exam"]
        direction LR
        A1["Copy check<br/>JPlag compares every pair"] --> A2["Teacher review<br/>flags, transcripts, integrity logs"]
        A2 --> A3["Overrides<br/>every change goes to the audit log"]
        A3 --> A4["Final marks<br/>hidden tests + viva; flags never count"]
    end
    Before --> During
    During --> After
```

Only the hidden tests and the viva produce marks. The detector, copy checker and integrity logs only reach the teacher's review screen, and the teacher signs off every final mark.

## Design rules

These ten rules are what make the system behave on demo day. Build them in from the first sprint; they are hard to add at the end.

1. **The database is the only truth.** Every exam session moves through fixed states: not started, coding, submitted, viva, scored, finalised by teacher. Each state is saved in Postgres, so any page refresh or server restart resumes from the right step.
2. **The server owns the clock.** The exam end time is stored on the server. The WebSocket timer only displays it. A late submission is rejected by the server, and the last autosave is submitted automatically at the deadline.
3. **Autosave every 10 seconds.** Student code is saved to the server while they type. A crashed browser or laptop loses nothing; the student logs in again and continues.
4. **Hidden tests never leave the server.** Students see only sample tests. The API never returns hidden inputs or expected outputs to a student account.
5. **Nothing slow runs live during the exam if it can run earlier.** Variants are generated and approved days before. Ollama is warmed up before the exam starts. Viva questions are generated the moment a student submits, while hidden tests run.
6. **Slow work runs as background jobs with a status.** Each job (grading, viva questions, transcription, scoring, detection, copy check) is a row in the jobs table: pending, running, done or failed. One worker process takes jobs with `SELECT ... FOR UPDATE SKIP LOCKED` in three lanes: three threads grade, one thread runs the language-model jobs (viva questions and scores before variants), because Ollama on a laptop answers one request at a time and a long generation must never hold up grading, and one thread runs Whisper. It tries a sandbox or Ollama failure up to three times, and at start-up puts back any job a restart cut short. The page shows "scoring..." instead of freezing.
7. **Every AI part has a fallback, and no AI part can cut marks on its own.** See the table below. The detector, copy checker and integrity logs only raise flags for the teacher.
8. **The teacher can override every score, and every change is logged.** An audit table records who changed what, from what, to what, and why.
9. **The sandbox is locked down.** go-judge runs each program in its own container with no network, and with time, memory and process limits per problem. Students cannot reach the database or the AI models directly; only FastAPI can.
10. **The demo resets with one command.** `docker compose up` starts everything offline on one laptop, and a seed script creates a demo teacher, students, problems and an approved variant pool.

## When something fails

Every part can fail without stopping the exam. Test each fallback once before the team trial by switching that service off.

| What fails | What the student or teacher sees | Fallback |
| --- | --- | --- |
| Browser crash or laptop restart | Logs in again, code is still there | Autosave every 10 seconds, session state in Postgres |
| Network drops for a student | "Reconnecting..." banner, typing continues | Code kept in the browser and synced when back; deadline still enforced by the server |
| Sandbox busy | "Running tests..." for longer | Submissions queue and run in order; nothing is lost |
| Ollama slow or down | Viva starts with standard questions | Teacher writes 3 fallback questions per problem; the predict-output question still works through the sandbox |
| Microphone or Whisper fails | Answer box switches to typing | Typed answers are scored the same way |
| LLM scoring fails or looks wrong | Score shows "needs teacher review" | Teacher scores from the transcript |
| Detector fails | No hint shown | Nothing else changes, because the hint never affects marks |
| JPlag fails | Copy check shows "not run" | Teacher re-runs it after the exam from the dashboard |
| Server laptop dies | Exam pauses | Restart with `docker compose up`; every session resumes from its saved state |

## Data model

Sixteen tables cover the whole system. Each is added by an Alembic migration with the feature that needs it.

| Area | Tables | Holds |
| --- | --- | --- |
| People | users | Name, role (teacher or student), email, roll number (students sign in with it), password hash |
| Questions | problems, variants, test\_cases, variant\_attempts | Base problem and solution, variants and whether the teacher approved each, sample and hidden tests, every generated candidate and why it was kept or rejected |
| Exams | exams, exam\_sessions | Exam length, languages, seat grid and start and end times; each student's seat, variant, state, deadline and latest code |
| Coding | code\_snapshots, submissions, judge\_results, integrity\_events | Autosaves, final code, per-test results, tab switches, pastes, fullscreen exits |
| Viva | viva\_questions | Each question on the student's own code, what a good answer covers (for predict questions, what the code really printed), the answer, its score and who gave it |
| Flags | detector\_scores, similarity\_pairs | AI probability per submission, JPlag pairs above threshold |
| Trust | jobs, score\_changes | Background job status, audit log of every teacher override and sign-off, with the reason |

## How each part works

Build the simplest version that works, then improve only what the demo or results need.

**Sandbox and grading.** Compile each submission once in the sandbox, then run it on every test of its variant. Output matches when it has the same words and numbers in the same order, so spaces and blank lines never cost marks. Marks are 10 times the share of hidden tests passed; sample tests are run and shown but never count. Time and memory limits are set per problem (Java gets twice the time and 64 MB more for the JVM). Grading runs in the worker, so submitting returns at once. When a teacher saves a problem, its own solution is graded against its tests, so a wrong expected output shows up before any student sees it. The problem editor can also fill in the expected outputs by running the teacher's solution on each input (`POST /api/problems/outputs`), and saving still checks them.

**SQL for DBMS labs.** SQL is a fifth language. Each test's input is the SQL that creates and fills the tables, and the student's query runs on a fresh SQLite database in memory for every test, through Python's built-in `sqlite3` inside the sandbox (`app/sql_runner.py`), so nothing extra is installed. The rows of every statement that returns rows are printed one per line, with values split by " | " and NULL written as NULL, and compared like any program's output. Rows are sorted unless the query has an ORDER BY, so a correct query never fails because of row order. An SQL problem makes an SQL-only exam. Its versions keep the original's test databases and ask for a different result from the same tables: the model writes only the title, the statement and the query, and the expected outputs are what that query returns. A version is rejected if its query fails, returns no rows on every database, or returns exactly what the original's returns. Solution size for SQL counts words and symbols, plus one for each WHERE, JOIN, GROUP BY, HAVING, CASE WHEN, set operation or subquery.

**Python ML labs.** The sandbox image has numpy, pandas and scikit-learn, Debian's own builds, and the maths libraries run on one thread. A problem can have up to five data files, text only (a CSV dataset, say), 2 MB each and 4 MB together, stored in the database (`data_files`) and shared by every version. They are uploaded to the sandbox once per batch and sit next to the program on every run, so `pd.read_csv("marks.csv")` just works. Each problem also says how outputs are compared: exactly (the default), numbers "close" to within a tolerance either way (a loss or a fitted value), or numbers "at least" the expected ones less the tolerance (an accuracy, so a better model passes too). Words are always compared exactly. Changing the files or the comparison checks every version's solution again. Versions of a problem with data files keep the model's test inputs, but their expected outputs come from running the version's own solution, as nobody can work out a model's score by hand. pandas and scikit-learn take about 1.5 s and 100 MB just to load, so adding the first data file raises the limits to 5 s and 512 MB.

**Problem variants.** The teacher asks for a number of variants and the worker makes them one at a time. One prompt template: base problem and solution in, JSON out (title, statement, solution, 8 to 10 tests), with Ollama held to that shape by a JSON schema. A candidate is rejected if its statement is a near copy of the original or of another variant, if its solution's length or complexity differs from the base by more than about 30% (lizard's token count, which ignores formatting, and cyclomatic complexity, with a little slack for very short solutions), or if its solution fails any of its own tests in the sandbox. After a rejection the model is told the reason and tries again, up to three times per variant; every candidate is logged with its reason. Kept variants wait for the teacher, who can also edit them or add their own. Only approved variants whose solution passes go into the pool. Assign by seat grid so no two neighbours share a variant.

**Exam clock and seats.** Seats are labelled by row letter from the front and seat number (C4 is row C, seat 4). Seat (row, seat) gets variant number (3 × row + seat + offset) mod pool size, with a random offset per exam. The seat to the right is then one variant on, the seat behind three on, and the diagonals two and four on, so with five or more variants all eight neighbours differ (with exactly four, the row step becomes 2; two or three variants can only keep left, right, front and back apart). Starting the exam gives every student the same deadline on the server, which the teacher can extend for everyone or for one student. Autosaves are accepted until 15 seconds after the deadline, so the last one in flight still counts, and then the worker hands in each student's last saved code. Students see their question only once the exam starts, and only its sample tests; practice runs use the sample tests and never count. The exam page and the teacher's live view each keep a WebSocket open (`/api/student/exams/{id}/live` and `/api/exams/{id}/live`): it sends the server's time with the student's deadline and state, or the whole seat grid, at once, then whenever something changes (the start, extra time, the hand-in at the deadline, a graded answer) and at least every 15 seconds. The page counts down from the server's time, so a wrong laptop clock doesn't matter. Each socket looks at the database every 2 seconds with a short session of its own, so the database stays the only source of truth: a refresh, a dropped Wi-Fi or a restarted server loses nothing, and reconnecting is enough to resume. A socket checks that the page opening it is LabExam AI's own (its Origin), since the login cookie travels with it. Whoever puts nginx in front for the trial must forward WebSocket upgrades on /api.

**The student's exam page.** One page follows the student through the exam, and which screen it shows comes from the session's state on the server, so a refresh or another laptop lands on the same screen: the waiting room until the teacher starts, then the editor, then the hand-in and viva, then the done screen and, once the teacher signs off, the marks. The editor is Monaco, bundled with the app (no CDN, since the lab laptops may have no internet), with autocomplete and suggestions turned off. The code is saved to the server every 10 seconds while it changes, and to the browser's own storage on every change; if the Wi-Fi drops, typing carries on, the page says the code is kept on the laptop, and a refresh picks up whichever copy is newer. Pastes (with their length), leaving the window, full screen and going offline are sent as hints every 5 seconds; they never change marks. When the clock reaches zero the page saves once more (the server accepts saves for 15 seconds after the deadline) and waits for the server to hand in. The viva shows one question at a time next to the student's read-only code; answers are recorded with the microphone where the browser allows it (only on https or localhost), and typed otherwise or by choice. A spoken answer comes back written down, and the student can correct the words before moving on, which saves it as typed. The student's marks page (`GET /api/student/exams/{id}/marks`) answers only after the sign-off: the total, the hidden-test marks with how each test went (never its input or output), and each viva question with its score and the reason given for it.

**The teacher's pages.** The teacher has four places: Home (the exam running now, what is waiting on them, whether each part of the system runs), Exams, Problems and Students. An exam is a draft, live or ended on the server; the pages call an ended exam "Marking" until every student who sat it is signed off. Each exam has four tabs. Setup holds the exam's settings and the seat plan (roll numbers, optionally with a fixed seat; selecting a seat outlines its eight neighbours, which never share its version) and starts the exam. Live is the lab as a seat grid over the teacher's WebSocket: where each student is (coding, tests running, in the viva, ready to sign off, or needing the teacher because the model couldn't score an answer), pastes and window switches as grey hints, a feed of what happened since the page opened, extra time for everyone or one student, and ending the exam. Results lists every student with their marks, those needing a look first, signs off everyone ready at once, and exports a CSV. One student's page shows their code, each hidden test, the viva with what a good answer covers, the activity log and every mark change; the teacher scores an answer 0, 1 or 2 with a reason, can replace the hidden-test marks with a reason, ends an unfinished viva, signs off, and can reopen a sign-off with a reason. The teacher's pages load as their own chunk, so students never download them.

**Accounts.** Teachers sign in with their email and students with their roll number. The teacher adds a whole class from a CSV file with name, roll no and email columns (the header can be spelled a few ways; Excel's byte order mark and semicolons are fine). The whole file is checked first and nothing is added while any row has a problem, so a fixed file can simply be imported again; students already there are skipped. Each new student gets a password the server makes (like k7mq-x4tr-9bze, with no easily confused characters), shown to the teacher only once so it can be printed on a slip; only its argon2 hash is stored, and a lost one is replaced, never looked up. A student who has sat an exam can't be removed, because their code, viva and marks belong to that exam.

**Detector.** Fine-tune UniXcoder, ModernBERT and Qwen2.5-Coder-1.5B to tell human-written from AI-written code, and keep the one that does best on unseen code. The full method is in [detector-training.md](detector-training.md). In the app, the winner runs on the server laptop's CPU as an ONNX model through onnxruntime (no PyTorch): when an answer is handed in, the worker's detector lane scores it and keeps the calibrated score, the model's threshold and its name in detector\_scores. The teacher sees the score on the Live view, the Results table (and its CSV) and the student's page, flagged when it reaches the threshold. Without the model files (detector/README.md) the detector is off and nothing else changes.

**Viva.** When a student hands in code, the worker asks the LLM for three questions on that code: explain a part of it, say how they would change it, and predict what it prints for a new input. The sandbox runs the student's code on that input, so the predict answer is checked against the real output, not by the LLM. If the LLM fails, or the questions aren't ready within a minute, the student gets the teacher's fallback questions for the problem (or general ones) plus a predict question on a sample input, which still goes through the sandbox. Answers are spoken or typed. A spoken answer is written down by faster-whisper (the small model, on the CPU, in its own worker lane) and the recording deleted straight after; if nothing can be made out, the student types it. The LLM scores the explain and modify answers on a 0 to 2 rubric; one it can't score is marked for the teacher. The teacher sees every answer with what a good one covers, can change any score or the test marks with a reason (each change goes to score\_changes), and signs off the final marks. Each exam sets what the tests and the viva are worth (10 and 10 by default); a student who hands in no code has no viva. A high detector score will add one extra question and never changes marks.

**Copy checker.** JPlag 6.2 (in the backend image, on Java 21) compares the structure of the answers, so renamed variables and reformatting don't hide a copy. Once an exam is over and nobody is still coding, the worker's sweep queues one check per exam; a lane of its own runs JPlag on the answers of each language separately (C, C++, Java and Python with their own parsers, SQL word by word, lower-cased). JPlag's default minimum match (9 to 12 tokens) is meant for long assignments and scores two identical short Python answers 0, so the check uses 8 tokens for C, C++ and Java, 6 for Python and 4 for SQL. Pairs from 30 % are kept in similarity\_pairs with their matching line ranges; answers too short to compare are listed. The Copy check tab shows pairs from 50 % by default (30 to 70 % to choose from), both answers side by side with the matching sections marked, whether the two got the same version or sat next to each other, and both viva marks. The teacher can run it again. It never changes marks.

**Team trial.** Nawazish's laptop runs the server on shared Wi-Fi, and the two of you act as students, each running 7 or 8 sessions back to back on your own laptop or a spare one (separate browsers or incognito windows count as extra students). Run about 15 sessions of three kinds: 5 honest (write your own solution, then take the viva), 5 planted (submit AI-written code a teammate prepared that you have not studied, then try to pass the viva), and 5 copy (submit a teammate's code with small edits). A Locust script (`loadtest/locustfile.py`) adds 30 virtual students: each signs in, autosaves every 10 seconds, makes one practice run, and then all of them hand in at the same moment while the teacher's live view refreshes; it reports how long each student waits for the graded result. `python -m app.seed load` sets up its exam with throwaway accounts and `remove` takes them away again. Record marks, viva scores, detector scores, copy-checker flags and integrity events for every session. In the report, call it a controlled evaluation and state the limitation: the testers knew the system.

**What to measure.** These five results carry the report:

1. Viva catch rate on the planted cases vs the detector's false-flag rate on honest sessions
2. Detector F1 vs MOSS and TF-IDF baselines on the held-out test set
3. Variant fairness: pass rate and median time per variant
4. Load test: response time with 30 simultaneous submissions
5. Copy checker: copy sessions caught vs honest pairs wrongly flagged
