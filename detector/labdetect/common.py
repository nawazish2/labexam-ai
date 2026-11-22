"""Shared pieces of the detector pipeline: the row format, languages, length buckets, and the
same code clean-up the app uses before scoring (backend/app/codetext.py)."""

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]

# One source of truth for clean-up: the backend's own file, loaded by path so training needs
# none of the backend's packages
_spec = importlib.util.spec_from_file_location("codetext", REPO / "backend/app/codetext.py")
codetext = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(codetext)
normalize = codetext.normalize

# Every row of every parquet file the pipeline writes
COLUMNS = ["code", "label", "language", "source", "generator", "problem"]
HUMAN, AI = 0, 1

LANGUAGES = {
    "c++": "cpp",
    "cpp": "cpp",
    "cxx": "cpp",
    "cc": "cpp",
    "cpp17": "cpp",
    "gnu c++": "cpp",
    "java": "java",
    "python": "python",
    "python3": "python",
    "py": "python",
    "python 3": "python",
}
EXTENSIONS = {".cpp": "cpp", ".cc": "cpp", ".java": "java", ".py": "python"}

BUCKETS = ("<30", "30-60", ">60")


def language(value) -> str | None:
    if value is None:
        return None
    return LANGUAGES.get(str(value).strip().lower())


def lines(code: str) -> int:
    return sum(1 for line in code.split("\n") if line.strip())


def bucket(code: str) -> str:
    count = lines(code)
    return BUCKETS[0] if count < 30 else BUCKETS[1] if count <= 60 else BUCKETS[2]


FENCE = re.compile(r"```[ \t]*[\w+#-]*[ \t]*\n(.*?)(?:```|\Z)", re.S)
CHATTER = re.compile(
    r"^\s*(here(?:'s| is)|below is|this (?:code|program|solution)|explanation:|sure[,!]|"
    r"certainly|i hope|note:|output:|example usage)",
    re.I,
)


def strip_llm_leftovers(text: str) -> str:
    """Takes the code out of a chat answer: the first fenced block if there is one, without
    lines like "Here is the solution" around it."""
    found = FENCE.search(text)
    if found:
        text = found.group(1)
    kept = [line for line in text.split("\n") if not CHATTER.match(line)]
    return "\n".join(kept).strip("\n") + "\n"


def code_hash(code: str) -> str:
    return hashlib.sha1(code.encode()).hexdigest()


def stable_fraction(key: str, salt: str = "") -> float:
    """A number in [0, 1) that depends only on the key: the same problem always lands in the
    same split, on any machine."""
    return int(hashlib.md5((salt + key).encode()).hexdigest()[:8], 16) / 2**32


def frame(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["label"] = df["label"].astype("int8")
    return df


def read(path: Path) -> pd.DataFrame:
    return pd.read_parquet(path)


def data_fingerprint(data: Path) -> str:
    """md5 of the training programs and labels. A run records it, so the notebook can tell a
    run trained on this data from one trained on an older build of it."""
    df = pd.read_parquet(data / "train.parquet", columns=["code", "label"])
    digest = hashlib.md5()
    for code, label in zip(df["code"], df["label"], strict=True):
        digest.update(f"{label}\0{code}\0".encode())
    return digest.hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, default=float) + "\n")
