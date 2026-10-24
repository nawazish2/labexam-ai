# The `dev` stage is what `docker compose up` runs while you code (live reload, test tools);
# docker-compose.override.yml picks it. The last stage is the default, used by CI and the trial.
FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /bin/uv
WORKDIR /app
# The virtualenv lives outside /app, so mounting your backend/ folder over /app doesn't hide it
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"
# Install dependencies first so code changes don't reinstall them
COPY pyproject.toml uv.lock ./
EXPOSE 8000

FROM base AS dev
RUN uv sync --locked --no-install-project
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir app"]

FROM base AS prod
RUN uv sync --locked --no-dev --no-install-project
COPY . .
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
