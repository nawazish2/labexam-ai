# LabExam AI

An AI-powered platform for fair and cheat-resistant lab practical exams. Every student gets a unique question, their code is graded on hidden tests, and then they take a short voice viva on their own code. A copy checker compares students, and an AI-code detector points the viva at code a student may not have written.

**How marks work:** marks come only from the hidden tests and the viva. The detector, copy checker and integrity logs are hints for the teacher, never penalties, and the teacher signs off every final mark.

B.Tech 7th-semester project by Nawazish Khan (leader), Sharanjit Kaur and Shreya Gupta.

## Docs

- [Build plan](docs/plan.md): schedule, setup steps, who owns what, risks
- [Architecture and design](docs/architecture.md): stack, diagrams, design rules, data model
- [Detector training guide](docs/detector-training.md): datasets, pipeline, training, evaluation
- [Tracker](https://github.com/nawazish2/labexam-ai/milestones): one issue per task, grouped by sprint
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

You need Git, Docker Desktop (on Windows, with the WSL2 backend), Node.js 22 or later, and [uv](https://docs.astral.sh/uv/getting-started/installation/) for Python.

```bash
git clone https://github.com/nawazish2/labexam-ai.git
cd labexam-ai
cp .env.example .env

# 1. Database, code sandbox and API (the first build takes a few minutes)
docker compose up -d
docker compose exec api python -m app.sandbox   # should print "ok" for c, cpp and python

# 2. Web app, in a second terminal
cd frontend
npm install
npm run dev
```

Open http://localhost:5173, choose **Teacher view**, and the System status card should show three green **Running** badges.

### Working on the backend

To get auto-reload while you edit Python, stop the API container and run it directly:

```bash
docker compose stop api
cd backend
uv sync
uv run alembic upgrade head
uv run fastapi dev app/main.py
```

API docs are at http://localhost:8000/docs. After changing `app/models.py`, create a migration with `uv run alembic revision --autogenerate -m "what changed"` and commit it.

### Checks

These run on every pull request in GitHub Actions, and you can run them yourself first:

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest
cd frontend && npm run lint && npm run build
```

## How we work

- `main` always runs. Work on a branch, open a pull request, and the other person reviews it before merging.
- Write `Closes #N` in the pull request description so the task's issue closes when it merges.
- Claude writes most of the code; you two review it, run it and test it.
