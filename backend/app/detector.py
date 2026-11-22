"""The AI-code detector: a classifier Sharanjit trains (docs/detector-training.md) that gives
each handed-in answer the chance it was written by an AI. Like the other hints it never
changes marks: the teacher sees it next to the answer, and the viva decides.

The model arrives as three files in DETECTOR_DIR (/data/models/detector in Docker):

    model.onnx       the fine-tuned classifier, exported to ONNX (it runs on the laptop's CPU
                     through onnxruntime, without PyTorch)
    tokenizer.json   its Hugging Face tokenizer
    detector.json    {"name": "unixcoder-v1", "threshold": 0.83, "temperature": 1.4,
                      "max_length": 512, "ai_label": 1, "normalize": true}

`threshold` is the calibrated score at or above which an answer is flagged (chosen for at most
5 % false flags on human code), `temperature` the calibration value the logits are divided by,
`ai_label` the output index that means AI-written, and `normalize` whether the code is
cleaned up first (app/codetext.py: no comments, tidy spacing), as it was for training.
`python -m labdetect.export` writes all three (detector/README.md). Without the files the
detector is simply off: answers get no score and nothing else changes.

    python -m app.detector check       # load the model and score two small programs
    python -m app.detector backfill    # score answers handed in before the model arrived
"""

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.codetext import normalize
from app.config import get_settings
from app.jobs import JobFailed, enqueue
from app.models import DetectorScore, JobKind, Submission, SubmissionKind, utcnow

FILES = ("model.onnx", "tokenizer.json", "detector.json")


@dataclass(frozen=True)
class Settings:
    """What detector.json says about the model."""

    name: str
    threshold: float
    temperature: float = 1.0
    max_length: int = 512
    ai_label: int = 1
    normalize: bool = False


class Scorer(Protocol):
    @property
    def settings(self) -> Settings: ...

    def score(self, code: str, language: str = "") -> float: ...


def model_dir() -> Path:
    return Path(get_settings().detector_dir)


def installed(path: Path | None = None) -> bool:
    path = path or model_dir()
    return all((path / name).is_file() for name in FILES)


def read_settings(path: Path) -> Settings:
    try:
        raw = json.loads((path / "detector.json").read_text())
        settings = Settings(
            name=str(raw["name"])[:100],
            threshold=float(raw["threshold"]),
            temperature=float(raw.get("temperature", 1.0)),
            max_length=int(raw.get("max_length", 512)),
            ai_label=int(raw.get("ai_label", 1)),
            normalize=bool(raw.get("normalize", False)),
        )
    except (ValueError, KeyError, TypeError) as error:
        raise JobFailed(f"detector.json isn't right: {error!r}") from error
    if not 0 < settings.threshold < 1 or settings.temperature <= 0:
        raise JobFailed("detector.json needs a threshold between 0 and 1 and a temperature > 0.")
    return settings


def softmax(logits: list[float]) -> list[float]:
    top = max(logits)
    exps = [math.exp(value - top) for value in logits]
    return [value / sum(exps) for value in exps]


class OnnxDetector:
    """Loads the model on first use and keeps it; one answer at a time."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or model_dir()
        self._loaded = None
        self._lock = Lock()

    def _load(self):
        if self._loaded is None:
            # Slow to import; only the worker needs them
            import onnxruntime
            from tokenizers import Tokenizer

            settings = read_settings(self.path)
            tokenizer = Tokenizer.from_file(str(self.path / "tokenizer.json"))
            tokenizer.enable_truncation(settings.max_length)
            options = onnxruntime.SessionOptions()
            # Leave the laptop's other cores to grading, Whisper and the model
            options.intra_op_num_threads = 2
            session = onnxruntime.InferenceSession(
                str(self.path / "model.onnx"), options, providers=["CPUExecutionProvider"]
            )
            self._loaded = (settings, tokenizer, session)
        return self._loaded

    @property
    def settings(self) -> Settings:
        with self._lock:
            return self._load()[0]

    def score(self, code: str, language: str = "") -> float:
        import numpy as np

        with self._lock:
            settings, tokenizer, session = self._load()
            if settings.normalize:
                code = normalize(code, language)
            encoding = tokenizer.encode(code)
            given = {
                "input_ids": encoding.ids,
                "attention_mask": encoding.attention_mask,
                "token_type_ids": encoding.type_ids,
            }
            feeds = {}
            for item in session.get_inputs():
                if item.name not in given:
                    raise JobFailed(f"The model wants an input this code doesn't give: {item.name}")
                feeds[item.name] = np.array([given[item.name]], dtype=np.int64)
            logits = [float(v) for v in np.asarray(session.run(None, feeds)[0]).reshape(-1)]
        scaled = [value / settings.temperature for value in logits]
        if len(scaled) == 1:  # one logit: the AI class against the rest
            return 1 / (1 + math.exp(-scaled[0]))
        return softmax(scaled)[settings.ai_label]


_current: OnnxDetector | None = None
_current_lock = Lock()


def current() -> OnnxDetector | None:
    """The installed detector, or None. Looked for on every job, so the model can be copied in
    while the worker runs; restart the worker to swap in a retrained one."""
    global _current
    if not installed():
        return None
    with _current_lock:
        if _current is None:
            _current = OnnxDetector()
        return _current


def detect(db: Session, submission_id: int, scorer: Scorer | None) -> None:
    """The worker's job: scores a handed-in answer, if the detector is installed."""
    submission = db.get(Submission, submission_id)
    if scorer is None or submission is None or not submission.source.strip():
        return
    settings = scorer.settings
    value = scorer.score(submission.source, submission.language)
    if not 0 <= value <= 1 or math.isnan(value):
        raise JobFailed(f"The model gave a score outside 0 to 1: {value}")
    found = submission.detection or DetectorScore()
    found.score, found.threshold, found.model = round(value, 4), settings.threshold, settings.name
    found.scored_at = utcnow()
    submission.detection = found
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(Submission, submission_id) is not None:
            raise
        # The answer was deleted (with its exam) while the model scored it


def backfill(db: Session) -> int:
    """Queues every answer that has no score yet; returns how many."""
    waiting = db.scalars(
        select(Submission.id).where(
            Submission.kind == SubmissionKind.answer,
            Submission.id.not_in(select(DetectorScore.submission_id)),
        )
    ).all()
    for submission_id in waiting:
        enqueue(db, JobKind.detect, submission_id)
    db.commit()
    return len(waiting)


HUMAN = "n = int(input())\ntotal = 0\nfor i in range(n):\n    total += int(input())\nprint(total)\n"
TIDY = (
    "def main() -> None:\n"
    '    """Read n integers and print their sum."""\n'
    "    count = int(input())\n"
    "    numbers = [int(input()) for _ in range(count)]\n"
    "    print(sum(numbers))\n\n\n"
    'if __name__ == "__main__":\n    main()\n'
)


def main(args: list[str]) -> int:
    from app.db import SessionLocal

    if args == ["backfill"]:
        with SessionLocal() as db:
            print(f"Queued {backfill(db)} answer(s) for the detector.")
        return 0
    if args != ["check"]:
        print(__doc__)
        return 1
    if not installed():
        print(f"No detector in {model_dir()}: it needs {', '.join(FILES)}.")
        return 1
    detector = OnnxDetector()
    settings = detector.settings
    print(f"{settings.name}: flags at {settings.threshold:.2f} or more")
    for label, code in (("short loop", HUMAN), ("tidy function", TIDY)):
        print(f"  {label}: {detector.score(code, 'python'):.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
