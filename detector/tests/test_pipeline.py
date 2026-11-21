"""The whole detector pipeline end to end on synthetic programs and tiny models: prepare,
train each of the three architectures (Qwen with LoRA), the baselines, calibrate and
evaluate, then export and score the way the app does."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from labdetect import baselines, evaluate, export, prep, train
from labdetect.common import data_fingerprint, normalize, strip_llm_leftovers
from tests import tiny


@pytest.fixture(scope="module")
def work(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("detector")


@pytest.fixture(scope="module")
def data(work) -> Path:
    out = work / "data"

    def broken():
        raise RuntimeError("dataset gone")

    summary = prep.build(
        {
            "one": lambda: tiny.programs(900, 1, "one"),
            "two": lambda: tiny.programs(600, 2, "two"),
            "missing": broken,
        },
        {
            "poj104": lambda: [r for r in tiny.programs(200, 3, "poj") if r["label"] == 0],
            "semeval_c": lambda: tiny.programs(200, 4, "sc"),
        },
        out,
        target=900,
        test_sample=60,
    )
    assert summary["failed"] == {"missing": "RuntimeError('dataset gone')"}
    return out


def test_prep_splits_by_problem_and_balances(data):
    splits = {name: pd.read_parquet(data / f"{name}.parquet") for name in ("train", "val", "test")}
    problems = [set(df["problem"]) for df in splits.values()]
    assert not (problems[0] & problems[1] or problems[0] & problems[2] or problems[1] & problems[2])
    for df in splits.values():
        counts = df.groupby(["language", "label"]).size().unstack()
        assert (counts[0] == counts[1]).all()
        assert not df["generator"].isin(["gpt-4o", "gpt"]).any()
        assert not df["code"].str.contains("```|Here is", regex=True).any()
        assert not df["code"].str.contains("Only even|// Compute", regex=True).any()
    held = pd.read_parquet(data / "test_gpt4o.parquet")
    assert len(held) and held["generator"].isin(["gpt-4o", "gpt"]).all()
    assert set(held["generator"]) == {"gpt-4o", "gpt"}
    # A GPT-4o problem's other solutions are never trained or validated on
    assert not set(held["problem"]) & (problems[0] | problems[1])
    assert len(pd.read_parquet(data / "poj104.parquet")) <= 60
    card = (data / "data_card.md").read_text()
    assert "near duplicates removed" in card and "dataset gone" in card


@pytest.mark.parametrize("kind", ["unixcoder", "modernbert", "qwen"])
def test_train_each_candidate(work, data, kind):
    hub = tiny.model(kind, work / "hub" / kind)
    run = train.train(
        argparse.Namespace(
            model=kind,
            seed=42,
            data=data,
            out=work / "runs",
            max_length=128,
            max_train=None,
            hub_id=str(hub),
            lr=5e-3 if kind != "qwen" else 1e-2,
            epochs=2,
            batch=16,
        )
    )
    preds = np.load(run / "preds.npz")
    assert preds["val__logits"].shape[1] == 2
    assert "test_gpt4o__logits" in preds.files
    assert (run / "best" / "tokenizer.json").exists()
    info = json.loads((run / "run.json").read_text())
    assert info["model"] == kind
    assert info["data_md5"] == data_fingerprint(data)


def test_baselines_and_evaluation(work, data):
    baselines.main(["--data", str(data), "--out", str(work / "runs")])
    tfidf = json.loads((work / "runs" / "tfidf" / "run.json").read_text())
    assert tfidf["data_md5"] == data_fingerprint(data)
    runs = sorted((work / "runs").iterdir())
    evaluate.main(["--data", str(data), "--runs", *map(str, runs), "--out", str(work / "results")])
    results = json.loads((work / "results" / "results.json").read_text())
    assert results["winner"]["model"] in ("unixcoder", "modernbert", "qwen")
    for name, run in results["runs"].items():
        assert 0 < run["threshold"] < 1, name
        assert run["metrics"]["val"]["false_flag_rate"] <= 0.05, name
        # Half the real student code sets the threshold; the other half is only reported
        calib, unseen = run["metrics"]["poj104_calib"], run["metrics"]["poj104"]
        assert calib["false_flag_rate"] <= 0.05, name
        assert calib["rows"] > 0 and unseen["rows"] > 0, name
        assert calib["rows"] + unseen["rows"] == len(pd.read_parquet(data / "poj104.parquet"))
    # TF-IDF separates the two synthetic styles perfectly
    assert results["runs"]["tfidf"]["metrics"]["test"]["macro_f1"] > 0.95
    # Winnowing compares across problems, so it scores unseen problems too
    winnowing = np.load(work / "runs" / "winnowing" / "preds.npz")["test__logits"][:, 1]
    assert winnowing.std() > 0
    assert results["runs"]["winnowing"]["metrics"]["test"]["auroc"] > 0.5
    text = (work / "results" / "results.md").read_text()
    assert "## Winner" in text and "MOSS-style winnowing" in text
    for chart in (
        "roc.png",
        "confusion.png",
        "false_flags_by_length.png",
        "model_vs_baselines.png",
    ):
        assert (work / "results" / chart).stat().st_size > 1000


@pytest.mark.parametrize("kind", ["unixcoder", "modernbert", "qwen"])
def test_export_scores_like_training(work, data, kind):
    out = work / f"export-{kind}"
    export.main(
        [
            "--results",
            str(work / "results" / "results.json"),
            "--data",
            str(data),
            "--out",
            str(out),
            "--name",
            f"{kind}-test",
            "--run",
            str(work / "runs" / f"{kind}-s42"),
            "--check",
            "40",
        ]
    )
    assert sorted(p.name for p in out.iterdir())[:3] == [
        "detector.json",
        "model.onnx",
        "tokenizer.json",
    ]
    check = json.loads((work / f"export-{kind}-check.json").read_text())
    assert check["largest_score_gap"] < 1e-3
    settings = json.loads((out / "detector.json").read_text())
    assert settings["normalize"] is True and settings["name"] == f"{kind}-test"
    results = json.loads((work / "results" / "results.json").read_text())
    assert settings["threshold"] == results["runs"][f"{kind}-s42"]["threshold"]


def test_int8_export_stays_close(work, data):
    out = work / "export-int8"
    export.main(
        [
            "--results",
            str(work / "results" / "results.json"),
            "--data",
            str(data),
            "--out",
            str(out),
            "--name",
            "int8",
            "--run",
            str(work / "runs" / "unixcoder-s42"),
            "--int8",
            "--check",
            "40",
        ]
    )
    assert json.loads((work / "export-int8-check.json").read_text())["same_flag"] > 0.9


def test_cleanup_is_stable():
    code = (
        'int main() { // start\n\tprintf("//not a comment"); /* two\nlines */ return 0;  \n}\n\n\n'
    )
    once = normalize(code, "cpp")
    assert once == 'int main() {\n    printf("//not a comment");\n return 0;\n}\n'
    assert normalize(once, "cpp") == once
    py = "x = '#keep'  # drop\n\n\n\nprint(x)\n"
    assert normalize(py, "python") == "x = '#keep'\n\nprint(x)\n"
    assert (
        strip_llm_leftovers("Sure! Here's the code:\n```python\nprint(1)\n```\nHope it helps")
        == "print(1)\n"
    )


def test_calibration_threshold_keeps_false_flags_under_five_percent():
    rng = np.random.default_rng(0)
    human = rng.random(1000)
    t = evaluate.threshold_for(human)
    assert np.mean(human >= t) <= 0.05
    assert np.mean(human >= t - 0.01) > 0.05 - 0.02
    logits = np.stack([np.zeros(500), rng.normal(0, 6, 500)], axis=1)
    labels = (rng.random(500) < 1 / (1 + np.exp(-logits[:, 1] / 3))).astype(int)
    assert 2 < evaluate.fit_temperature(logits, labels) < 4.5
