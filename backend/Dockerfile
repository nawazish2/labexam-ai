# syntax=docker/dockerfile:1.7
# The `dev` stage is what `docker compose up` runs while you code (live reload, test tools);
# docker-compose.override.yml picks it. The last stage is the default, used by CI and the trial.
FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /bin/uv
# The copy checker: JPlag, a Java program (app/copycheck.py). JPlag 6.3 needs Java 25, which
# Debian doesn't ship yet, so 6.2 on Java 21. The JDK rather than the JRE: JPlag reads Java
# answers with javac's parser, and without it every Java answer is silently skipped.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-21-jdk-headless \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:f2d2b98ce57018d074be023583ce5d1801240e67dd37344ef7834e63ba7e521f \
    https://github.com/jplag/JPlag/releases/download/v6.2.0/jplag-6.2.0-jar-with-dependencies.jar \
    /opt/jplag/jplag.jar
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
