"""Reads each public dataset into the pipeline's row format (common.COLUMNS).

The Hub datasets name their columns in different ways and some rename them between
versions, so each loader looks for the column under a few likely names and stops with the
real column list if none is there. To see what a source holds before a long run:

    python -m labdetect.sources peek
"""

import random
import sys
from collections.abc import Iterator
from pathlib import Path

from labdetect.common import AI, EXTENSIONS, HUMAN, language

SEMEVAL = "DaniilOr/SemEval-2026-Task13"
CODET = "DaniilOr/CoDET-M4"
CONTESTS = "deepmind/code_contests"
POJ104 = "google/code_x_glue_cc_clone_detection_poj104"
AIGCODESET = "basakdemirok/AIGCodeSet"

LICENCES = {
    "semeval": "Apache-2.0",
    "codet": "MIT",
    "code_contests": "CC BY 4.0",
    "own": "ours (generated with open models)",
    "poj104": "CodeXGLUE (C-UDA)",
    "aigcodeset": "CDLA-Permissive-2.0",
    "lab": "ours",
}

# code_contests numbers its languages
CONTEST_LANGUAGES = {2: "cpp", 3: "python", 4: "java"}


class SchemaError(RuntimeError):
    pass


def pick(columns, *names: str, required: bool = True) -> str | None:
    lowered = {c.lower(): c for c in columns}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    if required:
        raise SchemaError(f"None of {names} in the columns {list(columns)}")
    return None


def label_of(value) -> int | None:
    """0 or 1 from the many ways datasets write human and AI."""
    text = str(value).strip().lower()
    if text in {"0", "human", "human_written", "human-written", "false"}:
        return HUMAN
    if text in {
        "1",
        "ai",
        "machine",
        "machine_generated",
        "machine-generated",
        "llm",
        "true",
        "generated",
        "ai_generated",
        "ai-generated",
    }:
        return AI
    return None


def _load(name: str, config: str | None = None, split: str = "train", streaming: bool = False):
    from datasets import load_dataset

    return load_dataset(name, config, split=split, streaming=streaming)


def _rows(
    dataset,
    source: str,
    *,
    problem_hint: str = "",
    only_label: int | None = None,
    generator_default: str = "",
    skip=None,
) -> Iterator[dict]:
    columns = dataset.column_names
    code_col = pick(columns, "cleaned_code", "code", "content", "solution", "source_code")
    label_col = pick(columns, "label", "target", "is_ai", "labels")
    lang_col = pick(columns, "language", "lang", "programming_language", required=False)
    gen_col = pick(columns, "generator", "model", "llm", "source_model", required=False)
    prob_col = pick(
        columns, "problem_id", "task_id", "problem", "question_id", "name", required=False
    )
    for row in dataset:
        if skip and skip(row):
            continue
        label = label_of(row[label_col])
        if label is None or (only_label is not None and label != only_label):
            continue
        lang = language(row[lang_col]) if lang_col else None
        if lang is None:
            continue
        generator = (
            "human"
            if label == HUMAN
            else str(row[gen_col] if gen_col else "") or (generator_default or "unknown")
        )
        problem = str(row[prob_col]) if prob_col and row[prob_col] is not None else ""
        yield {
            "code": row[code_col] or "",
            "label": label,
            "language": lang,
            "source": source,
            "generator": generator,
            "problem": f"{problem_hint}{problem}" if problem else "",
        }


def semeval_a(splits=("train", "validation"), with_human: bool = False) -> Iterator[dict]:
    """SemEval-2026 Task 13 subtask A. Its human rows are only used when asked for, because
    their dates aren't confirmed to be before AI tools."""
    for split in splits:
        yield from _rows(
            _load(SEMEVAL, "A", split),
            "semeval",
            problem_hint="semeval:",
            only_label=None if with_human else AI,
        )


def semeval_c(split: str = "test") -> Iterator[dict]:
    """Subtask C: human (0), AI (1), human-then-AI-edited (2) and adversarial AI (3). For a
    yes/no detector everything but 0 counts as AI; `generator` keeps which kind it was."""
    dataset = _load(SEMEVAL, "C", split)
    columns = dataset.column_names
    code_col = pick(columns, "code", "content")
    label_col = pick(columns, "label", "target")
    lang_col = pick(columns, "language", "lang")
    kinds = {0: "human", 1: "ai", 2: "hybrid", 3: "adversarial"}
    for row in dataset:
        lang = language(row[lang_col])
        if lang is None:
            continue
        try:
            kind = kinds[int(row[label_col])]
        except (KeyError, ValueError, TypeError):
            continue
        yield {
            "code": row[code_col] or "",
            "label": HUMAN if kind == "human" else AI,
            "language": lang,
            "source": "semeval_c",
            "generator": kind,
            "problem": "",
        }


def codet(split: str = "train") -> Iterator[dict]:
    """CoDet-M4. Its LeetCode human rows are skipped: they have no dates."""
    dataset = _load(CODET, None, split)
    columns = dataset.column_names
    src_col = pick(columns, "source", "domain", required=False)
    label_col = pick(columns, "label", "target", "is_ai", "labels")

    def undated(row) -> bool:
        return (
            bool(src_col)
            and label_of(row[label_col]) == HUMAN
            and ("leetcode" in str(row[src_col]).lower())
        )

    yield from _rows(dataset, "codet", problem_hint="codet:", skip=undated)


def code_contests(max_problems: int = 6000, per_language: int = 3, seed: int = 0) -> Iterator[dict]:
    """Correct human solutions to programming-contest problems."""
    rng = random.Random(seed)
    for index, row in enumerate(_load(CONTESTS, None, "train", streaming=True)):
        if index >= max_problems:
            break
        solutions = row["solutions"]
        by_language: dict[str, list[str]] = {}
        for lang_id, code in zip(solutions["language"], solutions["solution"], strict=True):
            lang = CONTEST_LANGUAGES.get(int(lang_id))
            if lang:
                by_language.setdefault(lang, []).append(code)
        for lang, codes in by_language.items():
            for code in rng.sample(codes, min(per_language, len(codes))):
                yield {
                    "code": code,
                    "label": HUMAN,
                    "language": lang,
                    "source": "code_contests",
                    "generator": "human",
                    "problem": f"cc:{row['name']}",
                }


def contest_problems(max_problems: int = 3000, seed: int = 0) -> list[dict]:
    """Problem statements for generating our own AI samples (generate.py)."""
    found = []
    for index, row in enumerate(_load(CONTESTS, None, "train", streaming=True)):
        if index >= max_problems * 2:
            break
        description = row["description"] or ""
        if 200 <= len(description) <= 2500:
            found.append({"problem": f"cc:{row['name']}", "description": description})
    random.Random(seed).shuffle(found)
    return found[:max_problems]


def poj104(count: int = 2000, seed: int = 0) -> Iterator[dict]:
    """Programs by students on an online judge, years before AI tools: human only."""
    dataset = _load(POJ104, None, "test")
    code_col = pick(dataset.column_names, "code", "func")
    prob_col = pick(dataset.column_names, "label", "problem", required=False)
    order = list(range(len(dataset)))
    random.Random(seed).shuffle(order)
    for i in order[:count]:
        row = dataset[i]
        yield {
            "code": row[code_col],
            "label": HUMAN,
            "language": "cpp",
            "source": "poj104",
            "generator": "human",
            "problem": f"poj:{row[prob_col]}" if prob_col else "",
        }


def aigcodeset() -> Iterator[dict]:
    """Human solutions and AI code for the same problems, including AI fixes of broken human
    code, the hardest case. Python."""
    for split in ("train",):
        dataset = _load(AIGCODESET, None, split)
        columns = dataset.column_names
        lang_col = pick(columns, "language", "lang", required=False)
        if lang_col:
            yield from _rows(dataset, "aigcodeset", problem_hint="aig:", generator_default="llm")
            continue
        code_col = pick(columns, "code", "content")
        label_col = pick(columns, "label", "target", "is_ai")
        gen_col = pick(columns, "LLM", "model", "generator", required=False)
        prob_col = pick(columns, "problem_id", "problem", required=False)
        for row in dataset:
            label = label_of(row[label_col])
            if label is None:
                continue
            yield {
                "code": row[code_col] or "",
                "label": label,
                "language": "python",
                "source": "aigcodeset",
                "generator": "human"
                if label == HUMAN
                else str(row[gen_col] or "llm")
                if gen_col
                else "llm",
                "problem": f"aig:{row[prob_col]}" if prob_col else "",
            }


def lab_folder(folder: Path) -> Iterator[dict]:
    """The team's own lab set: folder/human/* and folder/ai/*, one program per file. A file
    named like `sum-of-digits_1.py` counts as problem `sum-of-digits`."""
    for label, sub in ((HUMAN, "human"), (AI, "ai")):
        for path in sorted((folder / sub).glob("**/*")):
            lang = EXTENSIONS.get(path.suffix.lower())
            if not lang or not path.is_file():
                continue
            yield {
                "code": path.read_text(errors="replace"),
                "label": label,
                "language": lang,
                "source": "lab",
                "generator": "human" if label == HUMAN else "lab-ai",
                "problem": "lab:" + path.stem.rsplit("_", 1)[0],
            }


def peek() -> None:
    for name, config, split in (
        (SEMEVAL, "A", "train"),
        (SEMEVAL, "C", "test"),
        (CODET, None, "train"),
        (POJ104, None, "test"),
        (AIGCODESET, None, "train"),
    ):
        try:
            dataset = _load(name, config, split)
            first = {k: str(v)[:60] for k, v in dataset[0].items()}
            print(f"{name} [{config or '-'}] {split}: {len(dataset)} rows\n  {first}")
        except Exception as error:  # noqa: BLE001 - show every source, whatever breaks
            print(f"{name}: {error!r}")
    row = next(iter(_load(CONTESTS, None, "train", streaming=True)))
    print(f"{CONTESTS}: columns {list(row)}")


if __name__ == "__main__":
    if sys.argv[1:] == ["peek"]:
        peek()
    else:
        print(__doc__)
