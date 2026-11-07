import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import auth, health, problem_admin, problems, submissions
from app.grading import resume_grade_jobs


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Grade anything a restart interrupted, without delaying startup
    asyncio.get_running_loop().run_in_executor(None, resume_grade_jobs)
    yield


app = FastAPI(title="LabExam AI", version="0.1.0", lifespan=lifespan)

# Every route lives under /api, so nginx and the Vite dev server can forward one prefix.
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(problems.router, prefix="/api")
app.include_router(submissions.router, prefix="/api")
app.include_router(problem_admin.router, prefix="/api")
