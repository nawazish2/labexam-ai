"""Exports the winning run as the three files the app loads (detector/README.md): model.onnx,
tokenizer.json and detector.json. Then checks that onnxruntime, scoring the way the app does
(backend/app/detector.py), gives the same scores as PyTorch did.

    python -m labdetect.export --results results/results.json --data DATA --out export \
        --name unixcoder-v1

Copy export/* into detector/model/ on the server laptop.
"""

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from labdetect.common import normalize, write_json


def export_onnx(run: Path, out: Path, max_length: int) -> list[str]:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(run / "best")
    try:
        model = AutoModelForSequenceClassification.from_pretrained(
            run / "best", attn_implementation="eager"
        )
    except (TypeError, ValueError):
        model = AutoModelForSequenceClassification.from_pretrained(run / "best")
    model = model.float()
    model.eval()
    model.config.use_cache = False
    names = [
        n
        for n in tokenizer.model_input_names
        if n in ("input_ids", "attention_mask", "token_type_ids")
    ]
    sample = tokenizer(
        ["int main() { return 0; }"], return_tensors="pt", truncation=True, max_length=max_length
    )
    inputs = tuple(sample[n] for n in names)

    class Logits(torch.nn.Module):
        def __init__(self, inner):
            super().__init__()
            self.inner = inner

        def forward(self, *args):
            return self.inner(**dict(zip(names, args, strict=True))).logits

    out.mkdir(parents=True, exist_ok=True)
    axes = {n: {0: "batch", 1: "length"} for n in names}
    axes["logits"] = {0: "batch"}
    with torch.no_grad():
        kwargs = dict(
            input_names=names,
            output_names=["logits"],
            dynamic_axes=axes,
            opset_version=17,
            do_constant_folding=True,
        )
        try:
            torch.onnx.export(
                Logits(model), inputs, str(out / "model.onnx"), dynamo=False, **kwargs
            )
        except TypeError:  # torch before 2.5 has no dynamo argument
            torch.onnx.export(Logits(model), inputs, str(out / "model.onnx"), **kwargs)
    extra = [p for p in out.iterdir() if p.name != "model.onnx"]
    if extra:
        # Over 2 GB (Qwen), torch writes one file per weight; gather them in model.onnx.data
        import onnx

        graph = onnx.load(str(out / "model.onnx"))
        for path in extra:
            path.unlink()
        onnx.save_model(
            graph,
            str(out / "model.onnx"),
            save_as_external_data=True,
            all_tensors_to_one_file=True,
            location="model.onnx.data",
        )
    tokenizer.save_pretrained(out / "tokenizer-files")
    shutil.copy(out / "tokenizer-files" / "tokenizer.json", out / "tokenizer.json")
    shutil.rmtree(out / "tokenizer-files")
    return names


def app_score(out: Path, codes: list[str], languages: list[str]) -> np.ndarray:
    """Scores like backend/app/detector.py: clean-up, tokenizers' tokenizer.json, one program
    at a time, logits divided by the temperature, softmax."""
    import onnxruntime
    from tokenizers import Tokenizer

    settings = json.loads((out / "detector.json").read_text())
    tokenizer = Tokenizer.from_file(str(out / "tokenizer.json"))
    tokenizer.enable_truncation(settings["max_length"])
    session = onnxruntime.InferenceSession(
        str(out / "model.onnx"), providers=["CPUExecutionProvider"]
    )
    scores = []
    for code, language in zip(codes, languages, strict=True):
        if settings.get("normalize"):
            code = normalize(code, language)
        encoding = tokenizer.encode(code)
        given = {
            "input_ids": encoding.ids,
            "attention_mask": encoding.attention_mask,
            "token_type_ids": encoding.type_ids,
        }
        feeds = {i.name: np.array([given[i.name]], dtype=np.int64) for i in session.get_inputs()}
        logits = np.asarray(session.run(None, feeds)[0], dtype=np.float64).reshape(-1)
        logits = logits / settings["temperature"]
        logits -= logits.max()
        scores.append(float(np.exp(logits)[settings["ai_label"]] / np.exp(logits).sum()))
    return np.array(scores)


def quantize(out: Path) -> None:
    from onnxruntime.quantization import QuantType, quantize_dynamic

    quantize_dynamic(
        str(out / "model.onnx"), str(out / "model-int8.onnx"), weight_type=QuantType.QInt8
    )
    (out / "model.onnx").unlink()
    for extra in out.glob("model.onnx*"):
        extra.unlink()
    (out / "model-int8.onnx").rename(out / "model.onnx")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", type=Path, required=True, help="evaluate.py's results.json")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--name", required=True, help="e.g. unixcoder-v1; shown with each score")
    parser.add_argument("--run", type=Path, help="export this run instead of the winner")
    parser.add_argument(
        "--int8",
        action="store_true",
        help="quantize weights to 8 bits: about 4x smaller and faster on CPU",
    )
    parser.add_argument("--check", type=int, default=200, help="validation programs to compare")
    args = parser.parse_args(argv)

    results = json.loads(args.results.read_text())
    run = args.run or Path(results["winner"]["run"])
    chosen = results["runs"][run.name]
    info = json.loads((run / "run.json").read_text())
    if args.out.exists():
        shutil.rmtree(args.out)
    export_onnx(run, args.out, info["max_length"])
    if args.int8:
        quantize(args.out)
    write_json(
        args.out / "detector.json",
        {
            "name": args.name,
            # Full precision: the threshold sits just above a human score on purpose
            "threshold": chosen["threshold"],
            "temperature": chosen["temperature"],
            "max_length": info["max_length"],
            "ai_label": 1,
            "normalize": True,
        },
    )

    # The same validation programs through the app's path and through the training scores
    val = pd.read_parquet(args.data / "val.parquet")
    expected = np.load(run / "preds.npz")["val__logits"]
    take = min(args.check, len(val))
    from labdetect.evaluate import probability

    want = probability(expected[:take], chosen["temperature"])
    got = app_score(args.out, val["code"][:take].tolist(), val["language"][:take].tolist())
    gap = float(np.max(np.abs(want - got)))
    shipped = json.loads((args.out / "detector.json").read_text())["threshold"]
    same_flags = float(np.mean((want >= chosen["threshold"]) == (got >= shipped)))
    report = {
        "programs": take,
        "largest_score_gap": gap,
        "same_flag": same_flags,
        "files": sorted(p.name for p in args.out.iterdir()),
        "size_mb": round(sum(p.stat().st_size for p in args.out.iterdir()) / 2**20, 1),
    }
    write_json(args.out.parent / f"{args.out.name}-check.json", report)
    print(json.dumps(report, indent=2))
    limit = 0.05 if args.int8 else 1e-3
    if gap > limit:
        raise SystemExit(
            f"The app would score differently from training (gap {gap:.4f} > "
            f"{limit}). Don't ship this export."
        )
    print(f"OK: copy {args.out}/* into detector/model/ on the server laptop.")


if __name__ == "__main__":
    main()
