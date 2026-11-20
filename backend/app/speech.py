"""Spoken viva answers, written down by faster-whisper (Whisper on CTranslate2) on the server
laptop's CPU. Nothing leaves the laptop, and each recording is deleted as soon as it has been
transcribed, so only the text is kept.

The student's page records an answer and uploads it (app/api/viva.py). The worker's speech
lane transcribes it into the question's answer, which is then scored like a typed one. If the
recording can't be understood, the page asks the student to type the answer instead.

    python -m app.speech download        # fetch the model once, before the exam (about 480 MB)
    python -m app.speech <audio file>    # transcribe a recording, to try it
"""

import os
import sys
import time
import uuid
from datetime import timedelta
from pathlib import Path
from threading import Lock
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.jobs import JobFailed
from app.models import VivaQuestion

# A recording nobody is waiting on is deleted after this long (see clear_strays)
STRAY_AFTER = timedelta(minutes=10)
# Upload limits: a one-minute answer in Opus is well under 1 MB
MAX_BYTES = 5 * 1024 * 1024
FORMATS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "m4a",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
}
# Words Whisper often mishears in a programming viva
VOCABULARY = (
    "The student answers a question about their own program: variables, loops, arrays, "
    "functions, input, output, int, string, print, split, cout, cin, scanf, printf."
)


class TranscriptionFailed(JobFailed):
    """The recording that failed, so its failure cannot discard a newer answer."""

    def __init__(self, audio_file: str, error: str) -> None:
        super().__init__(error)
        self.audio_file = audio_file


class Transcriber(Protocol):
    def transcribe(self, path: Path, hint: str) -> str: ...


class Whisper:
    """Loads the model on first use and keeps it, since loading takes a few seconds."""

    def __init__(self, model: str | None = None, language: str | None = None) -> None:
        settings = get_settings()
        self.model_name = model or settings.whisper_model
        self.language = language or settings.whisper_language
        self._model = None
        self._lock = Lock()

    def model(self):
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel  # slow to import; only the worker needs it

                self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
            return self._model

    def transcribe(self, path: Path, hint: str) -> str:
        segments, _ = self.model().transcribe(
            str(path),
            language=self.language,
            # The question itself helps with names from the code
            initial_prompt=f"{VOCABULARY} {hint}"[:800],
            vad_filter=True,
            beam_size=5,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()


def downloaded(model: str | None = None) -> bool:
    """Whether the Whisper model is on this laptop already. Without it the first spoken answer
    waits for a 480 MB download, which fails in a lab without internet."""
    name = model or get_settings().whisper_model
    home = Path(os.environ.get("HF_HOME", "~/.cache/huggingface")).expanduser()
    snapshots = home / "hub" / f"models--Systran--faster-whisper-{name}" / "snapshots"
    return any(snapshots.glob("*/model.bin"))


def audio_dir() -> Path:
    path = Path(get_settings().audio_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def forget(question: VivaQuestion) -> None:
    """Deletes the question's recording, if it still has one."""
    if question.audio_file:
        (audio_dir() / question.audio_file).unlink(missing_ok=True)
        question.audio_file = None


def keep(question: VivaQuestion, data: bytes, content_type: str) -> None:
    """Saves a new recording for the question, replacing any earlier one."""
    forget(question)
    name = f"{question.session_id}-{question.id}-{uuid.uuid4().hex[:8]}.{FORMATS[content_type]}"
    (audio_dir() / name).write_bytes(data)
    question.audio_file = name
    question.answer = None
    question.answer_mode = "voice"
    question.transcript = "pending"


def transcribe(db: Session, question_id: int, transcriber: Transcriber) -> None:
    """The worker's job: writes down a spoken answer, then deletes the recording."""
    question = db.get(VivaQuestion, question_id)
    if question is None or question.transcript != "pending" or not question.audio_file:
        return  # typed over, or recorded again (that recording has its own job)
    name = question.audio_file
    try:
        text = transcriber.transcribe(audio_dir() / name, question.question)
        db.refresh(question, with_for_update=True)
        if question.audio_file != name:
            db.rollback()
            return  # recorded again while this one was being transcribed
        question.answer = text
        question.transcript = "done" if text else "failed"
        forget(question)
        db.commit()
    except Exception as error:
        raise TranscriptionFailed(name, str(error)) from error


def gave_up(db: Session, question_id: int, error: str, *, audio_file: str | None = None) -> None:
    """The recording couldn't be transcribed: the page asks the student to type instead."""
    question = db.get(VivaQuestion, question_id, with_for_update=True, populate_existing=True)
    if (
        question is not None
        and question.transcript == "pending"
        and (audio_file is None or question.audio_file == audio_file)
    ):
        question.transcript = "failed"
        forget(question)
        db.commit()


def clear_strays(db: Session, older_than: timedelta = STRAY_AFTER) -> int:
    """Deletes recordings no answer is waiting on: left behind if the server stopped between
    saving a file and recording it, or after its question was deleted. The worker runs this
    every minute; files younger than `older_than` may belong to an upload still being saved.
    Returns how many it deleted."""
    waiting = set(
        db.scalars(select(VivaQuestion.audio_file).where(VivaQuestion.audio_file.is_not(None)))
    )
    cutoff = time.time() - older_than.total_seconds()
    deleted = 0
    for path in audio_dir().iterdir():
        if path.is_file() and path.name not in waiting and path.stat().st_mtime < cutoff:
            path.unlink(missing_ok=True)
            deleted += 1
    return deleted


def main(args: list[str]) -> int:
    whisper = Whisper()
    if args == ["download"]:
        print(f"Fetching Whisper {whisper.model_name} (once; it is kept for next time)...")
        whisper.model()
        print("Ready.")
        return 0
    if len(args) != 1 or not Path(args[0]).is_file():
        print(__doc__)
        return 1
    started = time.monotonic()
    text = whisper.transcribe(Path(args[0]), "")
    print(f"{text or '(nothing heard)'}\n\nTranscribed in {time.monotonic() - started:.1f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
