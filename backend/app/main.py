from fastapi import FastAPI

from app.api import health

app = FastAPI(title="LabExam AI", version="0.1.0")

# Every route lives under /api, so nginx and the Vite dev server can forward one prefix.
app.include_router(health.router, prefix="/api")
