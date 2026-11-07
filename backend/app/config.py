from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables, or from the repo's .env file in local development."""

    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://labexam:labexam@localhost:5432/labexam"
    sandbox_url: str = "http://localhost:5050"
    # Signs the session cookie. Set a long random value in .env for the team trial.
    secret_key: str = "dev-only-change-me"


@lru_cache
def get_settings() -> Settings:
    return Settings()
