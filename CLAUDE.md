# LabExam AI: notes for Claude

B.Tech 7th-semester project (200 marks): "LabExam AI: An AI-Powered Platform for Fair and Cheat-Resistant Lab Practical Exams". Target was 15 Nov 2026; since the solo switch (7 Nov) the dates are not binding and the real submission date is not set. Nawazish wants top quality, no shortcuts.

Read these when the task touches them: [README.md](README.md) (setup and every command), [docs/plan.md](docs/plan.md) (schedule, owners, risks), [docs/architecture.md](docs/architecture.md) (stack, design rules, data model), [docs/trial-setup.md](docs/trial-setup.md) (trial day), [docs/detector-training.md](docs/detector-training.md), [docs/future-scope.md](docs/future-scope.md).

## The idea, and the rule about marks

Every student gets a unique question, their code is graded on hidden tests, then they take a short voice viva on their own code. A JPlag copy checker compares students, and an AI-code detector points the teacher at code a student may not have written.

- Marks come **only** from the hidden tests and the viva (default 10 + 10 per exam). The teacher signs off every final mark; overrides need a reason.
- The detector, copy checker and integrity hints (focus lost, paste) are hints for the teacher, **never** penalties. Flagged answers get the same viva as everyone else.
- Pitch it as "unique question + viva on your own code", never as an "online exam".

## Team

**Solo build since 7 Nov 2026:** Nawazish (leader, `nawazish2`, Mac + OrbStack) owns every task, including the dataset, detector, baselines, JPlag, viva rubric, trial and results. Sharanjit Kaur (`sharanmlait`, still a repo collaborator, Windows + WSL2) and Shreya Gupta stay on the report as team members but don't build; both must read the report and see the demo before the viva. Setup still has to work on Windows.
- Claude writes most of the code; Nawazish reviews and tests it. Lab languages: C++, Java, Python (C and SQL also work).

## Stack

- Frontend: **Bun** + Vite + React + TypeScript + Tailwind + shadcn/ui, TanStack Query, React Router, `@monaco-editor/react`. Lint is oxlint, tests are `bun test`.
- Backend: FastAPI (+ WebSockets), PostgreSQL, SQLAlchemy + Alembic, uv, ruff, pytest. A worker process runs grading, detector and copy-check jobs.
- Sandbox: **go-judge** in Docker (not Judge0, which needs cgroup v1).
- LLM: Qwen2.5-Coder 7B through Ollama on the host (`host.docker.internal:11434`) for variants and the viva. Speech: faster-whisper in the worker, on CPU; recordings are deleted after transcription.
- Copy check: JPlag 6.2. Detector: ONNX model in `detector/model/`, run with onnxruntime; off when the files are missing.

**Use Bun, never Node.js or npm** (`bun install`, `bun add`, `bunx`, Bun in Dockerfiles and CI). This is a standing rule for all of Nawazish's projects.

## Running it

Everything runs in Docker, the same on the Mac and on Windows (inside the Ubuntu WSL2 filesystem, not `C:\`):

```bash
cp .env.example .env
docker compose up --build
docker compose exec api python -m app.users demo   # first time only
```

Web on http://localhost:5173, API docs on http://localhost:8000/docs. **Online** (a must, decided 22 Nov 2026): an Oracle Cloud Always Free ARM server runs the same stack plus Ollama and Caddy (Let's Encrypt https on an sslip.io name); see [docs/deploy.md](docs/deploy.md). Live checks there: `sh deploy/check.sh 5`. Checks before a PR (CI runs the same):

```bash
docker compose exec api sh -c "ruff check . && ruff format --check . && pytest"
docker compose exec web sh -c "bun run lint && bun run test && bun run build"
```

Live end-to-end checks: `python -m app.sandbox`, `app.grading`, `app.exam_check`, `app.copycheck`, `app.variant_check` (needs Ollama). The README's "Everyday commands" table has the rest (migrations, load test, drills, trial export).

## Layout

| Path | What |
| --- | --- |
| `backend/app/` | FastAPI app. `api/` routes; `models.py` tables; `grading.py`, `exams.py`, `variants.py`, `viva.py`, `speech.py`, `detector.py`, `copycheck.py`, `sql_runner.py`; `worker.py` + `jobs.py` job queue; CLI modules (`users`, `seed`, `drills`, `trial`, `*_check`) run with `python -m app.<name>` |
| `backend/tests/` | pytest; `fakes.py` and `fake_ollama.py` stand in for the sandbox and Ollama |
| `frontend/src/` | `pages/student/`, `pages/teacher/`, `components/paper/` (the exam-paper design system), `lib/` API clients |
| `frontend/nginx/` | nginx + https for the lab's Wi-Fi (`lan` profile, `LAN_HOSTS` in `.env`) |
| `sandbox/` | go-judge image with the compilers, JDK and ML libraries |
| `detector/` | detector training (`labdetect/`, Kaggle notebooks, in PR #57) and the exported model |
| `deploy/` | the online server: `compose.cloud.yml` (Ollama + Caddy), `setup.sh`, `check.sh` |
| `loadtest/` | Locust: 30 virtual students hand in at once |
| `docs/` | plan, architecture, diagrams (HTML sources, `render.sh`), results, weekly log |

## Design facts that aren't obvious from the code

- An exam has 1 to 4 questions (a problem each, own marks, default 10 each), like a real practical paper; one Hand in for the whole paper. The teacher writes a base problem and solution; the LLM makes variants with solutions and hidden tests, which are auto-checked; the teacher approves a pool. Each question has its own seat offset: variant = `(3*row + col + offset) mod pool`, so neighbours differ on every question. The viva stays 3 questions, spread over the answers. Copy check compares answers per question.
- `python -m app.practicals load` loads five ready-made papers (DSA, OOP, DBMS, CN, SE), 3 questions × 5 hand-written versions each (`backend/app/practicals/`).
- 15 s grace after the deadline; the worker sweeps every 5 s. Viva: 3 questions scored 0 to 2, scaled to the viva marks.
- SQL and code questions can mix in one exam (SQL questions are answered in SQL only). Student marks return 409 until the teacher signs off.
- UI: a light Apple/Stripe look with one token set, no dark mode. Teacher nav has 4 items; page states match the backend enums.

## Timeline and open work (as of 7 Nov 2026)

- **Feature freeze 10 Nov.** Team trial **11 Nov**: Nawazish's Mac runs the server, Nawazish acts as the students on 2 or 3 laptops or browsers, about 15 sessions (honest, planted AI code, planted copies) plus the Locust load test. Claude writes the report **12 to 14 Nov**.
- **Detector (final retrain, Nov 2026):** run 1 showed GPT-4o leaking into training and 76% false flags on POJ-104 student code. The fix: GPT-4o hold-out regex, threshold calibrated on half of POJ-104, UniXcoder + ModernBERT only (Qwen dropped for GPU time). Steps: docs/detector-kaggle-guide.md "Running it again". Submission is **3 Dec 2026**.
- **#26**: Nawazish runs the fallback drills on the Mac with real Ollama and Whisper before 10 Nov (`docker compose --profile drills run --rm drills`).
- **Test rounds** (`sh scripts/test-round.sh [URL]`, docs/test-rounds.md): 15 scripted sessions + browser drills + Locust, against localhost or the deployed site; results in `docs/results/rounds/<tag>/` feed the report's controlled evaluation.
- **#28**: backup demo video, next to build.
- Report issues: #29 results, #30 screenshots, #31 report, #32 review and rehearsal.

## Holds: don't start these unless asked

- The Python ML question pack (beyond the merged ML libraries in the sandbox): Nawazish said "stop it".
- New subjects (COA, EC) are future scope only.
- There is no lab pilot with faculty or classmates; it isn't possible. Call the 11 Nov trial a "controlled evaluation".

## Report rules

- Describe only what is actually built. The synopsis still names Next.js, CodeBERT, Judge0 and a lab pilot; **do not** explain the switches away from it, just describe what's used.
- Detector: UniXcoder vs ModernBERT vs Qwen2.5-Coder-1.5B + LoRA (CodeBERT dropped), GPT-4o held out, calibrated for at most 5% false flags; baselines are MOSS-style winnowing and TF-IDF.

## How we work

- `main` always runs. Branch from an up-to-date `main` (`git pull` first), open a PR with `Closes #N`, and Nawazish reviews before merging.
- Tracker: one GitHub issue per task in 4 sprint milestones, also on the [project board](https://github.com/users/nawazish2/projects/2).
- Keep this file short and current: update the timeline and open work when they change.
