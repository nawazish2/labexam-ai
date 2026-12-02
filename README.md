# LabExam AI

An AI-powered platform for fair and cheat-resistant lab practical exams. Every student gets a unique question, their code is graded on hidden tests, and then they take a short voice viva on their own code. A copy checker compares students, and an AI-code detector points the viva at code a student may not have written.

**How marks work:** marks come only from the hidden tests and the viva. The detector, copy checker and integrity logs are hints for the teacher, never penalties, and the teacher signs off every final mark.

B.Tech 7th-semester project by Nawazish Khan (leader), Sharanjit Kaur and Shreya Gupta.

## Docs

- [Build plan](docs/plan.md): schedule, setup steps, who owns what, risks
- [Architecture and design](docs/architecture.md): stack, diagrams, design rules, data model
- [Detector training guide](docs/detector-training.md): datasets, pipeline, training, evaluation
- [LabExam AI online](docs/deploy.md): free from the Mac through a Cloudflare tunnel (`sh deploy/tunnel.sh`), or on a free Oracle Cloud server, and testing it many times
- [Team trial setup](docs/trial-setup.md): the server laptop, the lab's Wi-Fi, fallback drills
- [Future scope](docs/future-scope.md): how other branches (ECE, EE, Mech, Civil, BCA) could use it
- [Tracker](https://github.com/nawazish2/labexam-ai/milestones): one issue per task, grouped by sprint, also on the [project board](https://github.com/users/nawazish2/projects/2)
- [Weekly log](docs/weekly-log.md): three lines each, every Sunday

## Repository layout

| Folder | What lives there |
| --- | --- |
| `backend/` | FastAPI app, database models and migrations, sandbox client |
| `frontend/` | React app (Vite, TypeScript, Tailwind, shadcn/ui) |
| `sandbox/` | The code sandbox image that runs student programs |
| `detector/` | AI-code detector notebooks and model code |
| `docs/` | Plan, architecture, results, screenshots, report material |
| `data/` | Local data only; nothing here is committed |

## Run it on your laptop

Everything runs in Docker, so the app behaves the same on the Mac and on Windows, and you don't need Python or Bun installed to run it. The images are built for both Intel/AMD and Apple Silicon.

### One-time setup

**Mac (OrbStack).** Install [OrbStack](https://orbstack.dev) (a lighter, faster replacement for Docker Desktop on macOS) and Git (`xcode-select --install`), then clone the repo anywhere.

**Windows (Docker Desktop + WSL2).**

1. In PowerShell as administrator, run `wsl --install`, restart, and create your Ubuntu user when it asks.
2. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/). In Settings, check that "Use the WSL 2 based engine" is on, and under Resources > WSL integration turn on Ubuntu.
3. Open the **Ubuntu** app and clone the repo inside Linux, not on `C:\`. Docker reads files much faster there and live reload works:

   ```bash
   sudo apt update && sudo apt install -y git gh
   gh auth login                          # sign in to GitHub in the browser
   gh repo clone nawazish2/labexam-ai ~/labexam-ai
   cd ~/labexam-ai && code .              # opens VS Code connected to Ubuntu
   ```

   Run every command below in the Ubuntu terminal (or VS Code's terminal), never in PowerShell.

### Start it

```bash
cp .env.example .env
docker compose up --build
```

The first build takes 5 to 10 minutes (it downloads the compilers and the JDK); after that it starts in seconds. The first time, also create the demo accounts in a second terminal:

```bash
docker compose exec api python -m app.users demo
```

Open http://localhost:5173 and sign in as the demo teacher (`teacher@example.com`) or the demo student (`9990001`), both with the password `labexam-demo`. The System status card should show three green **Running** badges.

Edits in `backend/` and `frontend/` reload by themselves. Stop with Ctrl+C. To run it in the background instead, use `docker compose up -d` and `docker compose logs -f api worker web`.

### The language model

Problem variants and the viva use Qwen2.5-Coder through [Ollama](https://ollama.com/download), which runs on the laptop itself rather than in Docker so it can use the GPU. Without it, exams still run and the viva falls back on the teacher's own questions. Install Ollama 0.5 or newer (the macOS or Windows app; it starts by itself), then fetch the model once, about 4.7 GB:

```bash
ollama pull qwen2.5-coder:7b
```

The containers reach it at `host.docker.internal:11434`, and `/api/health` shows whether it is up. To try it, run the variant check below: it prints the variants the model makes for A + B.

Spoken viva answers are written down by Whisper inside the worker container, on the CPU, and each recording is deleted once transcribed. Fetch its model once (about 480 MB, kept in a Docker volume) so it isn't downloaded during an exam:

```bash
docker compose exec worker python -m app.speech download
```

`docker compose exec worker python -m app.speech <file>` transcribes any recording, to try it. If a recording can't be understood, the student types that answer instead.

### Everyday commands

Same commands on both laptops, from the repo folder:

| To do this | Run |
| --- | --- |
| Backend lint and tests | `docker compose exec api sh -c "ruff check . && ruff format --check . && pytest"` |
| Frontend lint and build | `docker compose exec web sh -c "bun run lint && bun run build"` |
| Check C, C++, Java and Python run in the sandbox | `docker compose exec api python -m app.sandbox` |
| Check grading end to end (A + B in every language, through the worker) | `docker compose exec api python -m app.grading` |
| Check a whole exam end to end (two students, autosave, practice run, hand-in, deadline, viva, sign-off) | `docker compose exec api python -m app.exam_check` |
| A whole exam in a real browser: sign in, code, hand in, viva, sign-off, marks (needs the demo accounts; run on your laptop with [Bun](https://bun.sh)) | `cd frontend && bun install && bunx --bun playwright install chromium`, then `bun run e2e` |
| Check variant generation end to end (needs Ollama; a few minutes) | `docker compose exec api python -m app.variant_check` |
| Load the five ready-made practical papers (DSA, OOP, DBMS, CN, SE; 3 questions × 5 versions each, every student seated, not started) | `docker compose exec api python -m app.practicals load` (`--only dbms,cn`, `--no-seats`; `remove` takes them away) |
| Get the laptop ready for a demo: a finished DSA exam with a copy case, waiting to be marked (needs the DSA paper above; script in [docs/demo.md](docs/demo.md)) | `docker compose exec api python -m app.demo prepare` (`remove` takes it away) |
| Add students | From a CSV file with the teacher API, `POST /api/students/import` (try it at http://localhost:8000/docs) |
| Add a teacher (asks for a password) | `docker compose exec api python -m app.users add-teacher --name "A. Sharma" --email a.sharma@college.edu` |
| Reset someone's password, or remove them | `docker compose exec api python -m app.users set-password <roll number or email>` (or `remove`) |
| Load test: 30 students hand in at once (results go to `docs/results/`) | `docker compose exec api python -m app.seed load`, then `LOADTEST_PASSWORD=<printed password> docker compose --profile loadtest run --rm loadtest`, then `docker compose exec api python -m app.seed remove` |
| A test round: 15 exam sessions, the browser drills and the load test, here or on the deployed site (see [docs/test-rounds.md](docs/test-rounds.md)) | `sh scripts/test-round.sh` (or `sh scripts/test-round.sh https://<site>`) |
| Fallback drills: restart, sandbox and worker off, Ollama off (about 4 minutes) | `docker compose --profile drills run --rm drills` |
| Export the team trial's results (marks, viva, detector, copy flags, hints) | `docker compose exec api python -m app.trial export`, then `docker compose cp api:/data/trial ./trial-results` |
| Make a migration after editing `app/models.py` | `docker compose exec api alembic revision --autogenerate -m "what changed"` |
| Add a Python package | `docker compose exec api uv add <package>`, then `docker compose up -d --build api` |
| Add a frontend package | `docker compose exec web bun add <package>` |
| Bring back a database backup (see Backups below) | `docker compose stop api worker`, then `gunzip -c backups/<file>.sql.gz \| docker compose exec -T db psql -q -U labexam -d labexam`, then `docker compose start api worker` |
| Start over with an empty database | `docker compose down -v`, then create the demo accounts again |

API docs are at http://localhost:8000/docs. CI runs the same checks on every pull request.

Before the team trial, follow [docs/trial-setup.md](docs/trial-setup.md): a secret `JWT_SECRET`, no demo accounts, nginx with https for the lab's Wi-Fi (so spoken viva answers work), and a drill for each fallback. Until `JWT_SECRET` is set the API logs a warning that it is using the public development key, and nginx refuses to start for the lab's Wi-Fi.

### Backups

The `backup` container copies the whole database to the `backups/` folder every 5 minutes and keeps the newest 48 copies, which is four hours (`BACKUP_EVERY` and `BACKUP_KEEP` in `.env` change that). The folder is on the laptop itself, not inside Docker, so the copies survive `docker compose down -v`, and copying the folder to a pen drive after an exam is a full backup. To go back to a copy, run the "Bring back a database backup" command above with the file you want: it replaces every table with the copy's.

### Editor (VS Code or Cursor)

Open the repo folder and accept the recommended extensions. The app runs in Docker, but the editor needs its own copy of the dependencies for autocomplete and type errors, so install them on your laptop once: `cd backend && uv sync` (needs [uv](https://docs.astral.sh/uv/getting-started/installation/)) and `cd frontend && bun install` (needs [Bun](https://bun.sh)). The frontend uses Bun, not Node.js or npm. The containers keep separate copies, so the two never clash.

### If something goes wrong

| Problem | Fix |
| --- | --- |
| "port 5432 is already allocated" | Another Postgres is running on the laptop. Set `DB_PORT=5433` in `.env` (and the port in `DATABASE_URL`). |
| Edits don't reload on Windows | The repo is on `C:\`. Move it inside Ubuntu as above, or set `WATCH_POLLING=true` in `.env`. |
| The sandbox shows "Internal Error" or won't start | Docker Desktop must use the WSL 2 engine. Restart Docker and run `docker compose up -d sandbox` again. |
| Anything else | `docker compose logs <service>` shows what failed; paste it into the chat with Claude. |

## How we work

- `main` always runs. Work on a branch, open a pull request, and the other person reviews it before merging.
- Write `Closes #N` in the pull request description so the task's issue closes when it merges.
- Claude writes most of the code; you two review it, run it and test it.
