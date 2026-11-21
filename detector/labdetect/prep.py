"""Builds the detector's dataset (docs/detector-training.md#data-pipeline): reads every source,
cleans both classes the same way, drops duplicates across all sources, splits by problem,
holds GPT-4o out, balances, and writes the data card.

    python -m labdetect.prep --out /kaggle/working/data \
        --generated /kaggle/working/generated.parquet

Writes train / val / test parquet files, the hard test sets (test_gpt4o, poj104, aigcodeset,
semeval_c and, if given, lab), counts.json and data_card.md.
"""

import argparse
import ast
import random
import re
import warnings
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path

import pandas as pd

from labdetect.common import (
    AI,
    BUCKETS,
    COLUMNS,
    HUMAN,
    bucket,
    code_hash,
    frame,
    lines,
    normalize,
    stable_fraction,
    strip_llm_leftovers,
    write_json,
)

MIN_LINES, MAX_LINES = 10, 150
PER_PROBLEM = 20  # samples per class per problem, so a few problems don't dominate
TOKEN = re.compile(r"\w+|[^\w\s]")
# CoDET-M4 names GPT-4o just "gpt" (its only GPT model); other sources say "gpt-4o"
HELD_OUT = re.compile(r"gpt-?4o|^gpt$", re.I)


class Counts:
    """Row counts after every step, for the data card."""

    def __init__(self) -> None:
        self.steps: list[tuple[str, int, int]] = []

    def add(self, step: str, rows: Iterable[dict] | pd.DataFrame) -> None:
        labels = (
            rows["label"].tolist() if isinstance(rows, pd.DataFrame) else [r["label"] for r in rows]
        )
        found = Counter(labels)
        self.steps.append((step, found[HUMAN], found[AI]))
        print(f"{step:<48} human {found[HUMAN]:>7}  AI {found[AI]:>7}", flush=True)


def lab_like(row: dict) -> bool:
    """C++, Java or Python, 10 to 150 lines, and more than input/output boilerplate."""
    code = row["code"]
    count = lines(code)
    if not MIN_LINES <= count <= MAX_LINES:
        return False
    if row["language"] == "python":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ast.parse(code)
        except (SyntaxError, ValueError, MemoryError, RecursionError):
            return False
    elif code.count("{") != code.count("}") or code.count("{") == 0:
        return False
    # Lines that do something: not braces, includes, imports or a bare main
    real = [
        line
        for line in code.split("\n")
        if line.strip()
        and not re.match(r"\s*([{}();]*|#include.*|import .*|using .*|package .*)\s*$", line)
    ]
    return len(real) >= 6


def clean(rows: Iterable[dict], counts: Counts, name: str) -> list[dict]:
    rows = list(rows)
    counts.add(f"{name}: read", rows)
    for row in rows:
        if row["label"] == AI:
            row["code"] = strip_llm_leftovers(row["code"])
        row["code"] = normalize(row["code"], row["language"])
    rows = [row for row in rows if lab_like(row)]
    counts.add(f"{name}: lab-like (lines, parses, not boilerplate)", rows)
    return rows


def capped(rows: Iterable[dict], per_group: int, seed: int) -> list[dict]:
    """Keeps at most per_group random rows of each (label, language), reading the source once."""
    rng = random.Random(seed)
    seen: Counter = Counter()
    kept: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        key = (row["label"], row["language"])
        seen[key] += 1
        if len(kept[key]) < per_group:
            kept[key].append(row)
        elif (j := rng.randrange(seen[key])) < per_group:
            kept[key][j] = row
    return [row for group in kept.values() for row in group]


def minhash(code: str, num_perm: int):
    from datasketch import MinHash

    tokens = TOKEN.findall(code)
    shingles = {" ".join(tokens[i : i + 5]).encode() for i in range(max(1, len(tokens) - 4))}
    found = MinHash(num_perm=num_perm)
    found.update_batch(list(shingles))
    return found


def dedupe(rows: list[dict], counts: Counts, num_perm: int = 64, threshold: float = 0.8):
    """Exact, then near duplicates (MinHash, 5-gram tokens, Jaccard >= threshold) across all
    sources. A group with both human and AI code goes entirely: nobody can tell those apart.
    Returns the kept rows and the LSH index, to clean the test sets against later."""
    from datasketch import MinHashLSH

    by_hash: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_hash[code_hash(row["code"])].append(row)
    rows = [g[0] for g in by_hash.values() if len({r["label"] for r in g}) == 1]
    counts.add("exact duplicates removed (both classes: all dropped)", rows)

    lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
    parent = list(range(len(rows)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    hashes = []
    for i, row in enumerate(rows):
        found = minhash(row["code"], num_perm)
        hashes.append(found)
        for j in lsh.query(found):
            parent[root(int(j))] = root(i)
        lsh.insert(str(i), found)
    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(len(rows)):
        groups[root(i)].append(i)
    kept = []
    for members in groups.values():
        if len({rows[i]["label"] for i in members}) == 1:
            kept.append(members[0])
    final = MinHashLSH(threshold=threshold, num_perm=num_perm)
    for i in kept:
        final.insert(str(i), hashes[i])
    rows = [rows[i] for i in kept]
    counts.add(f"near duplicates removed (MinHash >= {threshold})", rows)
    return rows, final


def split_of(row: dict) -> str:
    """80 / 10 / 10 by problem, so no problem is in two splits. Rows without a problem id
    are their own problem (their near duplicates are already gone)."""
    fraction = stable_fraction(row["problem"] or "code:" + code_hash(row["code"]))
    return "train" if fraction < 0.8 else "val" if fraction < 0.9 else "test"


def balance(df: pd.DataFrame, limit: int | None, seed: int) -> pd.DataFrame:
    """At most PER_PROBLEM per class per problem, then 50/50 human and AI within every
    language and length bucket, then down to `limit` rows keeping those proportions."""
    df = df.assign(bucket=df["code"].map(bucket)).sample(frac=1, random_state=seed)
    named = df["problem"] != ""
    df = pd.concat([df[named].groupby(["problem", "label"]).head(PER_PROBLEM), df[~named]])
    parts = []
    for _, group in df.groupby(["language", "bucket"]):
        n = group["label"].value_counts().reindex([HUMAN, AI], fill_value=0).min()
        parts += [group[group["label"] == label].head(n) for label in (HUMAN, AI)]
    df = pd.concat(parts)
    if limit and len(df) > limit:
        df = df.groupby(["language", "bucket", "label"]).sample(
            frac=limit / len(df), random_state=seed
        )
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)


def prepare_test_set(
    name: str,
    rows: Iterable[dict],
    lsh,
    counts: Counts,
    *,
    sample: int | None,
    seed: int,
    num_perm: int = 64,
) -> pd.DataFrame:
    rows = clean(rows, counts, name)
    seen, unique = set(), []
    for row in rows:
        key = code_hash(row["code"])
        if key not in seen and not lsh.query(minhash(row["code"], num_perm)):
            seen.add(key)
            unique.append(row)
    counts.add(f"{name}: no duplicates of each other or of training data", unique)
    if sample and len(unique) > sample:
        unique = random.Random(seed).sample(unique, sample)
        counts.add(f"{name}: random sample", unique)
    return frame(unique)


def build(
    sources: dict[str, Callable[[], Iterable[dict]]],
    tests: dict[str, Callable[[], Iterable[dict]]],
    out: Path,
    *,
    target: int = 40000,
    per_group: int = 15000,
    test_sample: int = 2000,
    seed: int = 0,
) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    counts = Counts()
    rows, failed = [], {}
    for name, read in sources.items():
        try:
            rows += clean(capped(read(), per_group, seed), counts, name)
        except Exception as error:  # noqa: BLE001 - one broken source shouldn't end the run
            failed[name] = repr(error)
            print(f"!! {name} skipped: {error!r}")
    counts.add("all training sources together", rows)
    rows, lsh = dedupe(rows, counts)

    held = [r for r in rows if r["label"] == AI and HELD_OUT.search(r["generator"])]
    rows = [r for r in rows if not (r["label"] == AI and HELD_OUT.search(r["generator"]))]
    counts.add("GPT-4o rows moved to their own test set", rows)

    # The GPT-4o problems' other solutions may only be tested on, never trained on
    held_problems = {r["problem"] for r in held if r["problem"]}
    df = frame(rows)
    df["split"] = ["test" if r["problem"] in held_problems else split_of(r) for r in rows]
    sizes = {"train": round(target * 0.8), "val": round(target * 0.1), "test": round(target * 0.1)}
    splits = {}
    for split, limit in sizes.items():
        part = balance(df[df["split"] == split].drop(columns="split"), limit, seed)
        part[COLUMNS].to_parquet(out / f"{split}.parquet")
        counts.add(f"{split}: capped per problem, balanced", part)
        splits[split] = part
    test_sets = {"test_gpt4o": frame(held)}
    frame(held).to_parquet(out / "test_gpt4o.parquet")
    for name, read in tests.items():
        try:
            sample = None if name in ("aigcodeset", "lab") else test_sample
            test_sets[name] = prepare_test_set(name, read(), lsh, counts, sample=sample, seed=seed)
            test_sets[name].to_parquet(out / f"{name}.parquet")
        except Exception as error:  # noqa: BLE001
            failed[name] = repr(error)
            print(f"!! test set {name} skipped: {error!r}")

    summary = {"steps": counts.steps, "failed": failed, "splits": {}, "tests": {}}
    for name, part in {**splits, **test_sets}.items():
        key = "splits" if name in splits else "tests"
        summary[key][name] = describe(part)
    write_json(out / "counts.json", summary)
    (out / "data_card.md").write_text(data_card(summary))
    return summary


def describe(df: pd.DataFrame) -> dict:
    if df.empty:
        return {"rows": 0}
    df = df.assign(bucket=df["code"].map(bucket))
    return {
        "rows": len(df),
        "by_label": {str(k): int(v) for k, v in df["label"].value_counts().items()},
        "by_language": {
            f"{lang}/{'AI' if label else 'human'}": int(n)
            for (lang, label), n in df.groupby(["language", "label"]).size().items()
        },
        "by_bucket": {
            f"{b}/{'AI' if label else 'human'}": int(n)
            for (b, label), n in df.groupby(["bucket", "label"]).size().items()
        },
        "by_source": {str(k): int(v) for k, v in df["source"].value_counts().items()},
        "by_generator": {str(k): int(v) for k, v in df["generator"].value_counts().items()},
        "problems": int(df["problem"].replace("", pd.NA).nunique()),
    }


def data_card(summary: dict) -> str:
    from labdetect.sources import LICENCES

    out = [
        "# Detector data card",
        "",
        "Made by `python -m labdetect.prep`. Every count is after the step on its line.",
        "",
        "## Pipeline",
        "",
        "| Step | Human | AI |",
        "| --- | ---: | ---: |",
    ]
    out += [f"| {step} | {h:,} | {a:,} |" for step, h, a in summary["steps"]]
    if summary["failed"]:
        out += ["", "**Sources that failed to load** (rerun after fixing):", ""]
        out += [f"- `{name}`: {error}" for name, error in summary["failed"].items()]
    out += [
        "",
        "## Splits and test sets",
        "",
        "| Set | Rows | Human | AI | Problems | Sources |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for group in ("splits", "tests"):
        for name, d in summary[group].items():
            if not d["rows"]:
                out.append(f"| {name} | 0 | | | | |")
                continue
            sources = ", ".join(f"{k} {v:,}" for k, v in d["by_source"].items())
            out.append(
                f"| {name} | {d['rows']:,} | {d['by_label'].get('0', 0):,} | "
                f"{d['by_label'].get('1', 0):,} | {d['problems']:,} | {sources} |"
            )
    train = summary["splits"].get("train", {})
    if train.get("rows"):
        out += [
            "",
            "## Training split balance",
            "",
            "| Language or length | Human | AI |",
            "| --- | ---: | ---: |",
        ]
        for key in ("by_language", "by_bucket"):
            names = sorted(
                {k.split("/")[0] for k in train[key]},
                key=lambda n: BUCKETS.index(n) if n in BUCKETS else -1,
            )
            for n in names:
                out.append(
                    f"| {n} | {train[key].get(n + '/human', 0):,} | "
                    f"{train[key].get(n + '/AI', 0):,} |"
                )
        out += ["", "## Generators in training (AI rows)", ""]
        out += [f"- {k}: {v:,}" for k, v in train["by_generator"].items() if k != "human"]
    out += ["", "## Licences", ""]
    out += [f"- {k}: {v}" for k, v in LICENCES.items()]
    out += [
        "",
        "Clean-up applied to both classes: chat text and code fences removed from AI "
        "answers, comments removed, tabs to spaces, trailing spaces and repeated blank lines "
        "removed (`backend/app/codetext.py`, which the app applies before scoring too).",
        "",
    ]
    return "\n".join(out)


def main(argv=None) -> None:
    from labdetect import sources as s

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--generated", type=Path, help="generate.py's parquet file")
    parser.add_argument("--lab", type=Path, help="folder with human/ and ai/ lab programs")
    parser.add_argument("--target", type=int, default=40000, help="rows in all three splits")
    parser.add_argument(
        "--per-group",
        type=int,
        default=15000,
        help="rows read per source, class and language before cleaning",
    )
    parser.add_argument("--contest-problems", type=int, default=8000)
    parser.add_argument(
        "--semeval-human",
        action="store_true",
        help="also train on SemEval's human rows (dates unconfirmed)",
    )
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    sources = {
        "semeval": lambda: s.semeval_a(with_human=args.semeval_human),
        "codet": s.codet,
        "code_contests": lambda: s.code_contests(max_problems=args.contest_problems),
    }
    if args.generated:
        sources["own"] = lambda: pd.read_parquet(args.generated).to_dict("records")
    tests = {"poj104": s.poj104, "aigcodeset": s.aigcodeset, "semeval_c": s.semeval_c}
    if args.lab:
        tests["lab"] = lambda: s.lab_folder(args.lab)
    build(sources, tests, args.out, target=args.target, per_group=args.per_group, seed=args.seed)
    print(f"Done. The data card is {args.out / 'data_card.md'}")


if __name__ == "__main__":
    main()
