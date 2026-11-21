"""Calibrates every run, tries the two-model ensemble, picks the winner on the hard test sets
and writes the results chapter's tables and charts (docs/detector-training.md#evaluation).

    python -m labdetect.evaluate --data DATA --runs runs/* --out results

Calibration, per run: one temperature fitted on the validation set (lowest log loss), then the
threshold: the lowest score at which at most 5 % of the human validation programs are flagged,
and at most 5 % of the real student programs in the calibration half of POJ-104 (half its
problems, picked by a stable hash). POJ-104 results are reported on the other half only, so
the student code a number describes was never used to set the threshold.

Writes results.md (tables), results.json (every number, and the winner's temperature and
threshold for export.py), errors.md (30 false flags and 30 misses to read and group by
cause) and charts as PNG files.
"""

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from labdetect.common import AI, BUCKETS, HUMAN, bucket, stable_fraction, write_json

MAX_FALSE_FLAGS = 0.05
HARD = ("test_gpt4o", "poj104", "aigcodeset", "semeval_c", "lab")
SET_NAMES = {
    "test": "Held-out test split (unseen problems)",
    "test_gpt4o": "Unseen generator (GPT-4o)",
    "poj104": "POJ-104 real student code, unseen half (human only)",
    "aigcodeset": "AIGCodeSet AI-fixed code",
    "semeval_c": "SemEval subtask C hybrid and adversarial",
    "lab": "Team lab set",
}
MODEL_NAMES = {
    "unixcoder": "UniXcoder",
    "modernbert": "ModernBERT",
    "qwen": "Qwen2.5-Coder-1.5B + LoRA",
    "tfidf": "TF-IDF + logistic regression",
    "winnowing": "MOSS-style winnowing",
    "ensemble": "Ensemble",
}


@dataclass
class Run:
    path: Path
    model: str
    seed: int
    baseline: bool
    logits: dict[str, np.ndarray]
    labels: dict[str, np.ndarray]
    temperature: float = 1.0
    threshold: float = 0.5
    scores: dict[str, np.ndarray] = field(default_factory=dict)
    metrics: dict[str, dict] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.path.name


def load_run(path: Path) -> Run:
    info = json.loads((path / "run.json").read_text())
    data = np.load(path / "preds.npz")
    sets = {key.split("__")[0] for key in data.files}
    return Run(
        path,
        info["model"],
        int(info.get("seed", 0)),
        bool(info.get("baseline")),
        {s: data[f"{s}__logits"] for s in sets},
        {s: data[f"{s}__labels"] for s in sets},
    )


def probability(logits: np.ndarray, temperature: float) -> np.ndarray:
    scaled = logits.astype(np.float64) / temperature
    if scaled.ndim == 1 or scaled.shape[1] == 1:
        return 1 / (1 + np.exp(-scaled.reshape(-1)))
    scaled -= scaled.max(axis=1, keepdims=True)
    exps = np.exp(scaled)
    return exps[:, AI] / exps.sum(axis=1)


def fit_temperature(logits: np.ndarray, labels: np.ndarray) -> float:
    """The temperature with the lowest log loss on validation (a fine grid; one number)."""
    best, best_loss = 1.0, math.inf
    for t in np.exp(np.linspace(math.log(0.05), math.log(20), 600)):
        p = np.clip(probability(logits, t), 1e-12, 1 - 1e-12)
        loss = -np.mean(labels * np.log(p) + (1 - labels) * np.log(1 - p))
        if loss < best_loss:
            best, best_loss = float(t), loss
    return best


def threshold_for(human_scores: np.ndarray, max_rate: float = MAX_FALSE_FLAGS) -> float:
    """The lowest threshold that flags at most max_rate of these human programs (an answer is
    flagged when its score is at or above the threshold, as in the app)."""
    ordered = np.sort(human_scores)[::-1]
    allowed = int(math.floor(max_rate * len(ordered)))
    if allowed >= len(ordered):
        return 1e-6
    value = float(np.nextafter(ordered[allowed], np.inf))
    return float(min(max(value, 1e-6), 1 - 1e-6))


def metrics(scores: np.ndarray, labels: np.ndarray, threshold: float) -> dict:
    from sklearn.metrics import f1_score, roc_auc_score

    flagged = scores >= threshold
    both = len(set(labels.tolist())) == 2
    human, ai = labels == HUMAN, labels == AI
    return {
        "rows": int(len(labels)),
        "accuracy": float(np.mean(flagged == (labels == AI))),
        "macro_f1": float(f1_score(labels, flagged.astype(int), average="macro")) if both else None,
        "auroc": float(roc_auc_score(labels, scores)) if both else None,
        "false_flag_rate": float(np.mean(flagged[human])) if human.any() else None,
        "recall": float(np.mean(flagged[ai])) if ai.any() else None,
    }


def hard_score(run: Run) -> float:
    """What picks the winner: the mean, over the hard test sets present, of macro F1 (or
    accuracy on a set with one class)."""
    values = []
    for name in HARD:
        if name in run.metrics:
            m = run.metrics[name]
            values.append(m["macro_f1"] if m["macro_f1"] is not None else m["accuracy"])
    return float(np.mean(values)) if values else float("nan")


STUDENT_CALIB = "poj104_calib"  # the half of the real student code that sets the threshold


def student_calibration_mask(frames: dict[str, pd.DataFrame]) -> np.ndarray | None:
    """True for the POJ-104 rows whose problem falls in the calibration half."""
    if "poj104" not in frames or frames["poj104"].empty:
        return None
    df = frames["poj104"]
    keys = [
        p or "code:" + str(c) for p, c in zip(df["problem"].astype(str), df["code"], strict=True)
    ]
    # Sort the problems by a stable hash and take the first half, so the halves are even
    order = sorted(set(keys), key=lambda k: stable_fraction(k, "student-calibration"))
    calib = set(order[: len(order) // 2])
    return np.array([k in calib for k in keys])


def split_students(run: Run, mask: np.ndarray | None) -> None:
    """Moves the calibration half of POJ-104 to its own set, leaving the unseen half."""
    if mask is None or "poj104" not in run.logits:
        return
    if len(mask) != len(run.labels["poj104"]):
        raise SystemExit(f"{run.path}: poj104 predictions don't match poj104.parquet")
    for store in (run.logits, run.labels):
        everything = store.pop("poj104")
        store[STUDENT_CALIB], store["poj104"] = everything[mask], everything[~mask]


def pick_threshold(scores: dict[str, np.ndarray], labels: dict[str, np.ndarray]) -> float:
    """At most 5 % false flags on human validation code and, when present, on the
    calibration half of the real student code: whichever needs the higher threshold."""
    threshold = threshold_for(scores["val"][labels["val"] == HUMAN])
    if STUDENT_CALIB in scores and len(scores[STUDENT_CALIB]):
        threshold = max(threshold, threshold_for(scores[STUDENT_CALIB]))
    return threshold


def calibrate(run: Run) -> None:
    if "val" not in run.logits:
        raise SystemExit(f"{run.path} has no validation logits")
    run.temperature = fit_temperature(run.logits["val"], run.labels["val"])
    run.scores = {s: probability(lg, run.temperature) for s, lg in run.logits.items()}
    run.threshold = pick_threshold(run.scores, run.labels)
    run.metrics = {s: metrics(run.scores[s], run.labels[s], run.threshold) for s in run.scores}


def ensemble(first: Run, second: Run) -> Run:
    sets = set(first.scores) & set(second.scores)
    run = Run(
        Path(f"ensemble({first.name}+{second.name})"),
        "ensemble",
        0,
        False,
        {},
        {s: first.labels[s] for s in sets},
    )
    run.scores = {s: (first.scores[s] + second.scores[s]) / 2 for s in sets}
    run.threshold = pick_threshold(run.scores, run.labels)
    run.metrics = {s: metrics(run.scores[s], run.labels[s], run.threshold) for s in sets}
    return run


def fmt(value, percent: bool = False) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return f"{value * 100:.1f}" if percent else f"{value:.3f}"


def mean_std(values: list) -> str:
    values = [v for v in values if v is not None]
    if not values:
        return "–"
    if len(values) == 1:
        return f"{values[0]:.3f}"
    return f"{np.mean(values):.3f} ± {np.std(values):.3f}"


def by_model(runs: list[Run]) -> dict[str, list[Run]]:
    groups: dict[str, list[Run]] = {}
    for run in runs:
        groups.setdefault(run.model, []).append(run)
    return groups


def breakdowns(run: Run, frames: dict[str, pd.DataFrame]) -> list[str]:
    out = []
    test = frames.get("test")
    if test is not None and "test" in run.scores:
        df = test.assign(
            score=run.scores["test"],
            flagged=run.scores["test"] >= run.threshold,
            bucket=test["code"].map(bucket),
        )
        human = df[df["label"] == HUMAN]
        out += [
            "",
            "False-flag rate on human code (test split), by length and language:",
            "",
            "| Group | Human programs | Flagged (%) |",
            "| --- | ---: | ---: |",
        ]
        for name in BUCKETS:
            part = human[human["bucket"] == name]
            rate = part["flagged"].mean() if len(part) else None
            out.append(f"| {name} lines | {len(part)} | {fmt(rate, True)} |")
        for name, part in human.groupby("language"):
            out.append(f"| {name} | {len(part)} | {fmt(part['flagged'].mean(), True)} |")
        ai = pd.concat(
            [df[df["label"] == AI]]
            + (
                [frames["test_gpt4o"].assign(flagged=run.scores["test_gpt4o"] >= run.threshold)]
                if "test_gpt4o" in run.scores and "test_gpt4o" in frames
                else []
            )
        )
        out += [
            "",
            "Recall on AI code (test split and GPT-4o), by generator:",
            "",
            "| Generator | AI programs | Caught (%) |",
            "| --- | ---: | ---: |",
        ]
        for name, part in ai.groupby("generator"):
            out.append(f"| {name} | {len(part)} | {fmt(part['flagged'].mean(), True)} |")
    return out


def error_samples(run: Run, frames: dict[str, pd.DataFrame], count: int = 30) -> str:
    test = frames["test"].assign(score=run.scores["test"])
    false_flags = test[(test["label"] == HUMAN) & (test["score"] >= run.threshold)]
    misses = test[(test["label"] == AI) & (test["score"] < run.threshold)]
    out = [
        f"# Detector errors to read ({run.name})",
        "",
        "Group each one by cause (very short, standard textbook solution, heavy formatting, "
        "...) and put three examples in the report.",
        "",
    ]
    for title, part, ascending in (
        ("False flags (human code flagged)", false_flags, False),
        ("Misses (AI code not flagged)", misses, True),
    ):
        out += [
            f"## {title}: {len(part)} in the test split, the {min(count, len(part))} most "
            "confident shown",
            "",
        ]
        for _, row in part.sort_values("score", ascending=ascending).head(count).iterrows():
            out += [
                f"### score {row['score']:.3f} · {row['language']} · {row['source']} · "
                f"{row['generator']} · {row['problem'] or 'no problem id'}",
                "",
                f"```{row['language']}",
                row["code"].rstrip(),
                "```",
                "",
            ]
    return "\n".join(out)


def charts(winner: Run, others: list[Run], frames: dict, out: Path) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import confusion_matrix, roc_curve

    made = []
    plt.rcParams.update({"figure.dpi": 150, "font.size": 9})
    fig, ax = plt.subplots(figsize=(4.5, 4))
    for run in [winner, *others]:
        if "test" in run.scores:
            fpr, tpr, _ = roc_curve(run.labels["test"], run.scores["test"])
            ax.plot(
                fpr,
                tpr,
                label=f"{MODEL_NAMES.get(run.model, run.model)} "
                f"(AUROC {run.metrics['test']['auroc']:.3f})",
            )
    ax.axvline(MAX_FALSE_FLAGS, color="grey", linestyle=":", linewidth=1)
    ax.set(
        xlabel="False-flag rate on human code",
        ylabel="Recall on AI code",
        title="ROC, held-out test split",
    )
    ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "roc.png")
    made.append("roc.png")

    if "test" in winner.scores:
        matrix = confusion_matrix(winner.labels["test"], winner.scores["test"] >= winner.threshold)
        fig, ax = plt.subplots(figsize=(3.4, 3))
        ax.imshow(matrix, cmap="Blues")
        for (i, j), v in np.ndenumerate(matrix):
            ax.text(
                j,
                i,
                f"{v}",
                ha="center",
                va="center",
                color="white" if v > matrix.max() / 2 else "black",
            )
        ax.set(
            xticks=[0, 1],
            yticks=[0, 1],
            xticklabels=["human", "AI"],
            yticklabels=["human", "AI"],
            xlabel="Detector says",
            ylabel="Really",
            title="Confusion matrix, test split",
        )
        fig.tight_layout()
        fig.savefig(out / "confusion.png")
        made.append("confusion.png")

        test = frames["test"]
        human = (test["label"] == HUMAN).to_numpy()
        buckets = test["code"].map(bucket).to_numpy()
        flagged = winner.scores["test"] >= winner.threshold
        rates = [
            flagged[human & (buckets == b)].mean() * 100 if (human & (buckets == b)).any() else 0
            for b in BUCKETS
        ]
        fig, ax = plt.subplots(figsize=(4, 3))
        ax.bar([f"{b} lines" for b in BUCKETS], rates, color="#4f6bed")
        ax.axhline(MAX_FALSE_FLAGS * 100, color="grey", linestyle=":", linewidth=1)
        ax.set(ylabel="Human programs flagged (%)", title="False flags by length")
        fig.tight_layout()
        fig.savefig(out / "false_flags_by_length.png")
        made.append("false_flags_by_length.png")

    names = [n for n in ["test", *HARD] if n in winner.metrics]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    width = 0.8 / (1 + len(others))
    for k, run in enumerate([winner, *others]):
        values = [
            (run.metrics.get(n, {}).get("macro_f1") or run.metrics.get(n, {}).get("accuracy") or 0)
            for n in names
        ]
        ax.bar(
            np.arange(len(names)) + k * width,
            values,
            width,
            label=MODEL_NAMES.get(run.model, run.model),
        )
    ax.set_xticks(np.arange(len(names)) + width * len(others) / 2, names, fontsize=8)
    ax.set(ylabel="Macro F1 (accuracy if one class)", ylim=(0, 1), title="Model vs baselines")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "model_vs_baselines.png")
    made.append("model_vs_baselines.png")
    plt.close("all")
    return made


def report(runs: list[Run], frames: dict, out: Path) -> dict:
    mask = student_calibration_mask(frames)
    for run in runs:
        split_students(run, mask)
        calibrate(run)
    if mask is not None:
        frames = {**frames, "poj104": frames["poj104"][~mask].reset_index(drop=True)}
    models = {m: rs for m, rs in by_model(runs).items() if not rs[0].baseline}
    baselines = [r for r in runs if r.baseline]
    if not models:
        raise SystemExit("No model runs to evaluate (only baselines)")
    ranked = sorted(
        models, key=lambda m: np.nanmean([hard_score(r) for r in models[m]]), reverse=True
    )
    # Within a model, the seed to ship is the best on validation, not on the test sets
    best_seed = {
        m: max(rs, key=lambda r: r.metrics["val"]["macro_f1"] or 0) for m, rs in models.items()
    }
    winner = best_seed[ranked[0]]
    combined = None
    if len(ranked) >= 2:
        combined = ensemble(best_seed[ranked[0]], best_seed[ranked[1]])

    lines = [
        "# Detector results",
        "",
        f"Every number is at the calibrated threshold (at most {MAX_FALSE_FLAGS:.0%} false "
        "flags on human validation code and on the calibration half of the real student code; "
        "POJ-104 numbers are on the other, unseen half). Mean ± spread over seeds where a "
        "model has more than one. Made by `python -m labdetect.evaluate`.",
        "",
        "## Summary",
        "",
        "| Model | Seeds | Test macro F1 | Test false flags (%) | GPT-4o recall (%) | "
        "POJ-104 false flags (%) | AIGCodeSet F1 | SemEval C F1 | Lab F1 | Hard score |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    def row(label: str, group: list[Run]) -> str:
        def get(s, k, pct=False):
            values = [r.metrics.get(s, {}).get(k) for r in group]
            values = [v * (100 if pct else 1) for v in values if v is not None]
            if not values:
                return "–"
            return f"{np.mean(values):.1f}" if pct else mean_std(values)

        hard = mean_std([hard_score(r) for r in group])
        return (
            f"| {label} | {len(group)} | {get('test', 'macro_f1')} | "
            f"{get('test', 'false_flag_rate', True)} | {get('test_gpt4o', 'recall', True)} | "
            f"{get('poj104', 'false_flag_rate', True)} | {get('aigcodeset', 'macro_f1')} | "
            f"{get('semeval_c', 'macro_f1')} | {get('lab', 'macro_f1')} | {hard} |"
        )

    for m in ranked:
        lines.append(row(MODEL_NAMES.get(m, m), models[m]))
    if combined:
        lines.append(
            row(
                f"Ensemble of {MODEL_NAMES.get(ranked[0])} and {MODEL_NAMES.get(ranked[1])}",
                [combined],
            )
        )
    for b in baselines:
        lines.append(row(MODEL_NAMES.get(b.model, b.model) + " (baseline)", [b]))

    ensemble_wins = combined is not None and hard_score(combined) > max(
        hard_score(best_seed[ranked[0]]), hard_score(best_seed[ranked[1]])
    )
    lines += [
        "",
        "## Winner",
        "",
        f"**{MODEL_NAMES.get(winner.model, winner.model)}**, run `{winner.name}`: best mean "
        "hard score (the hard test sets, not the easy split, decide). Ship this run: "
        f"temperature {winner.temperature:.3f}, threshold {winner.threshold:.4f}.",
        "",
    ]
    if combined:
        lines.append(
            f"The ensemble's hard score is {hard_score(combined):.3f} against "
            f"{hard_score(best_seed[ranked[0]]):.3f} and {hard_score(best_seed[ranked[1]]):.3f}: "
            + (
                "it beats both, but the app runs one model, so the single best ships and the "
                "ensemble is reported as the upper bound."
                if ensemble_wins
                else "it doesn't beat the best single model, so the single model ships."
            )
        )
    lines += breakdowns(winner, frames)

    for title, group in (
        [(MODEL_NAMES.get(m, m), models[m]) for m in ranked]
        + ([("Ensemble", [combined])] if combined else [])
        + [(MODEL_NAMES.get(b.model, b.model), [b]) for b in baselines]
    ):
        lines += [
            "",
            f"## {title}",
            "",
            "| Test set | Rows | Accuracy | Macro F1 | AUROC | False-flag rate on human code | "
            "Recall on AI code |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for s, label in SET_NAMES.items():
            if not any(s in r.metrics for r in group):
                continue
            ms = [r.metrics[s] for r in group if s in r.metrics]
            lines.append(
                f"| {label} | {ms[0]['rows']} | "
                + " | ".join(
                    mean_std([m[k] for m in ms])
                    for k in ("accuracy", "macro_f1", "auroc", "false_flag_rate", "recall")
                )
                + " |"
            )

    out.mkdir(parents=True, exist_ok=True)
    made = charts(winner, baselines, frames, out)
    lines += ["", "## Charts", ""] + [f"![{name}]({name})" for name in made] + [""]
    (out / "results.md").write_text("\n".join(lines))
    if "test" in frames:
        (out / "errors.md").write_text(error_samples(winner, frames))

    summary = {
        "winner": {
            "run": str(winner.path),
            "model": winner.model,
            "seed": winner.seed,
            "temperature": winner.temperature,
            "threshold": winner.threshold,
            "hard_score": hard_score(winner),
        },
        "ensemble": None
        if combined is None
        else {
            "runs": [best_seed[ranked[0]].name, best_seed[ranked[1]].name],
            "threshold": combined.threshold,
            "hard_score": hard_score(combined),
            "beats_both": ensemble_wins,
        },
        "runs": {
            r.name: {
                "model": r.model,
                "seed": r.seed,
                "baseline": r.baseline,
                "temperature": r.temperature,
                "threshold": r.threshold,
                "hard_score": hard_score(r),
                "metrics": r.metrics,
            }
            for r in runs
        },
    }
    write_json(out / "results.json", summary)
    print("\n".join(lines[: 20 + len(runs)]))
    return summary


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument(
        "--runs",
        type=Path,
        nargs="+",
        required=True,
        help="run folders (each with preds.npz and run.json)",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    runs = [load_run(p) for p in args.runs if (p / "preds.npz").exists()]
    frames = {p.stem: pd.read_parquet(p) for p in args.data.glob("*.parquet")}
    report(runs, frames, args.out)


if __name__ == "__main__":
    main()
