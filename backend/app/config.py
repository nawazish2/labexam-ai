from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-secret-set-JWT_SECRET-before-the-trial"


class Settings(BaseSettings):
    """Read from environment variables, or from the repo's .env file in local development."""

    # Empty values count as unset, so compose can pass JWT_SECRET through even when .env lacks it
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), extra="ignore", env_ignore_empty=True
    )

    database_url: str = "postgresql+psycopg://labexam:labexam@localhost:5432/labexam"
    sandbox_url: str = "http://localhost:5050"
    # Ollama runs on the laptop itself rather than in Docker, so on a Mac it can use the GPU
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:7b"
    # Signs the login cookie. The default only suits development: set JWT_SECRET in .env to the
    # output of `openssl rand -hex 32` before the team trial, or anyone could forge a login.
    jwt_secret: str = DEV_JWT_SECRET
    # Long enough for a full exam day, so nobody is signed out in the middle of an exam
    session_hours: int = 12


@lru_cache
def get_settings() -> Settings:
    return Settings()
