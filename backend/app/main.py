from fastapi import FastAPI

from app.api import auth, health, problems, submissions

app = FastAPI(title="LabExam AI", version="0.1.0")

# Every route lives under /api, so nginx and the Vite dev server can forward one prefix.
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(problems.router, prefix="/api")
app.include_router(submissions.router, prefix="/api")
