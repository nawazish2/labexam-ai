"""The two baselines the neural models must beat, scored on the same sets and saved in the
same format as a training run, so evaluate.py treats them alike:

- tfidf: character 3- to 5-grams and logistic regression (trains in about a minute)
- winnowing: MOSS's method, fingerprints of token 5-grams. The splits share no problems, so
  instead of the same problem's AI solutions a program is compared with every training
  program: it scores high when its closest AI match is closer than its closest human match

    python -m labdetect.baselines --data DATA --out runs
"""

import argparse
import re
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from labdetect.common import AI, data_fingerprint, write_json
from labdetect.train import SETS

TOKEN = re.compile(r"[A-Za-z_]\w*|\d+|\S")
# Words MOSS-style fingerprints keep as they are; every other name becomes "V"
KEYWORDS = set(
    """if else for while do return int long double float char bool void string auto const
    class public private static new def in and or not import from print input range len
    include using namespace std main true false True False None break continue""".split()  # noqa: SIM905
)


def to_logits(p: np.ndarray) -> np.ndarray:
    """Probabilities as two-column logits [0, log odds], the shape the models give."""
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.stack([np.zeros_like(p), np.log(p / (1 - p))], axis=1).astype(np.float32)


def sets(data: Path) -> dict[str, pd.DataFrame]:
    found = {}
    for name in SETS:
        path = data / f"{name}.parquet"
        if path.exists() and not (df := pd.read_parquet(path)).empty:
            found[name] = df
    return found


def save(
    run: Path, name: str, scores: dict[str, np.ndarray], frames: dict, fingerprint: str = ""
) -> None:
    run.mkdir(parents=True, exist_ok=True)
    preds = {}
    for set_name, p in scores.items():
        preds[f"{set_name}__logits"] = to_logits(p)
        preds[f"{set_name}__labels"] = frames[set_name]["label"].to_numpy()
    np.savez_compressed(run / "preds.npz", **preds)
    write_json(
        run / "run.json", {"model": name, "seed": 0, "baseline": True, "data_md5": fingerprint}
    )


def tfidf(train: pd.DataFrame, frames: dict) -> dict[str, np.ndarray]:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    vectorizer = TfidfVectorizer(
        analyzer="char", ngram_range=(3, 5), max_features=200_000, sublinear_tf=True, min_df=2
    )
    model = LogisticRegression(max_iter=2000, C=4.0)
    model.fit(vectorizer.fit_transform(train["code"]), train["label"])
    return {
        n: model.predict_proba(vectorizer.transform(df["code"]))[:, 1] for n, df in frames.items()
    }


def fingerprints(code: str, k: int = 5, window: int = 4) -> set[int]:
    """Winnowing (Schleimer, Wilkerson and Aiken 2003), as MOSS does it: names become one
    token, so renaming variables doesn't hide a match."""
    tokens = [
        t if t in KEYWORDS or not t[0].isalpha() and t[0] != "_" else "V"
        for t in TOKEN.findall(code)
    ]
    # crc32 rather than hash(): Python salts hash() differently in every process, which made
    # the fingerprints, and so the baseline's results, change from run to run
    grams = [
        zlib.crc32(" ".join(tokens[i : i + k]).encode())
        for i in range(max(1, len(tokens) - k + 1))
    ]
    if len(grams) <= window:
        return set(grams)
    return {min(grams[i : i + window]) for i in range(len(grams) - window + 1)}


def winnowing(train: pd.DataFrame, frames: dict) -> dict[str, np.ndarray]:
    prints = [fingerprints(code) for code in train["code"]]
    labels = train["label"].to_numpy()
    index: dict[int, list[int]] = defaultdict(list)
    for i, found in enumerate(prints):
        for value in found:
            index[value].append(i)
    # Like MOSS, ignore fingerprints that are in many programs (boilerplate everyone writes)
    common = max(5, len(prints) // 20)
    index = {k: v for k, v in index.items() if len(v) <= common}

    def score(code: str) -> float:
        mine = fingerprints(code)
        shared: Counter = Counter()
        for value in mine:
            shared.update(index.get(value, ()))
        best = [0.0, 0.0]  # closest human, closest AI
        for i, n in shared.items():
            similarity = n / max(1, len(mine) + len(prints[i]) - n)
            best[labels[i]] = max(best[labels[i]], similarity)
        return (1 + best[AI] - best[0]) / 2

    return {name: np.array([score(code) for code in df["code"]]) for name, df in frames.items()}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    train = pd.read_parquet(args.data / "train.parquet")
    frames = sets(args.data)
    for name, method in (("tfidf", tfidf), ("winnowing", winnowing)):
        save(args.out / name, name, method(train, frames), frames, data_fingerprint(args.data))
        print(f"{name}: done")


if __name__ == "__main__":
    main()
