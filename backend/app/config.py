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
    # Optional OpenAI-compatible API fallback (e.g. DeepSeek). Modes: local, fallback, api
    llm_mode: str = "local"
    llm_fallback_url: str = ""
    llm_fallback_model: str = "deepseek-chat"
    llm_fallback_api_key: str = ""
    # Spoken viva answers: faster-whisper's model, kept in HF_HOME after the first download.
    # "small" understands Indian English well and runs on a laptop CPU in a few seconds.
    whisper_model: str = "small"
    whisper_language: str = "en"
    # Where spoken answers wait to be transcribed; each is deleted once it has been
    audio_dir: str = "audio"
    # The copy checker, a Java program (see app/copycheck.py and backend/Dockerfile)
    jplag_jar: str = "/opt/jplag/jplag.jar"
    # The AI-code detector's model.onnx, tokenizer.json and detector.json (see app/detector.py)
    detector_dir: str = "models/detector"
    # Signs the login cookie. The default only suits development: set JWT_SECRET in .env to the
    # output of `openssl rand -hex 32` before the team trial, or anyone could forge a login.
    jwt_secret: str = DEV_JWT_SECRET
    # Long enough for a full exam day, so nobody is signed out in the middle of an exam
    session_hours: int = 12


@lru_cache
def get_settings() -> Settings:
    return Settings()
