"""Fine-tunes one candidate model on the prepared data and saves its logits on validation and
on every test set, which calibrate/evaluate read later (docs/detector-training.md#training-recipe).

    python -m labdetect.train --model unixcoder --seed 42 --data DATA --out runs

Each run writes runs/<model>-s<seed>/: run.json (settings, times), preds.npz (logits per set)
and best/ (the model and tokenizer, LoRA already merged in).
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from labdetect.common import data_fingerprint, write_json

# name: (Hub id, learning rate, epochs, batch, gradient accumulation, LoRA)
MODELS = {
    "unixcoder": ("microsoft/unixcoder-base", 2e-5, 4, 32, 1, False),
    "modernbert": ("answerdotai/ModernBERT-base", 2e-5, 4, 32, 1, False),
    # One gentle epoch, as the SemEval-2026 LLM detectors did; LoRA needs a larger rate than
    # full fine-tuning
    "qwen": ("Qwen/Qwen2.5-Coder-1.5B", 1e-4, 1, 8, 4, True),
}
SETS = ("val", "test", "test_gpt4o", "poj104", "aigcodeset", "semeval_c", "lab")


def load_model(hub_id: str, lora: bool, *, attn: str | None = None):
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(hub_id)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    extra = {"attn_implementation": attn} if attn else {}
    model = AutoModelForSequenceClassification.from_pretrained(hub_id, num_labels=2, **extra)
    model.config.pad_token_id = tokenizer.pad_token_id
    if lora:
        from peft import LoraConfig, TaskType, get_peft_model

        model = get_peft_model(
            model,
            LoraConfig(
                task_type=TaskType.SEQ_CLS,
                r=16,
                lora_alpha=32,
                lora_dropout=0.05,
                target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
            ),
        )
        model.print_trainable_parameters()
    return model, tokenizer


def macro_f1(labels: np.ndarray, predicted: np.ndarray) -> float:
    from sklearn.metrics import f1_score

    return float(f1_score(labels, predicted, average="macro", zero_division=0))


def train(args) -> Path:
    import torch
    from datasets import Dataset
    from transformers import (
        DataCollatorWithPadding,
        EarlyStoppingCallback,
        Trainer,
        TrainingArguments,
        set_seed,
    )

    hub_id, rate, epochs, batch, accumulate, lora = MODELS[args.model]
    hub_id = args.hub_id or hub_id
    rate, epochs = args.lr or rate, args.epochs or epochs
    batch = args.batch or batch
    set_seed(args.seed)
    run = args.out / f"{args.model}-s{args.seed}"
    run.mkdir(parents=True, exist_ok=True)
    model, tokenizer = load_model(hub_id, lora)

    def tokenized(df: pd.DataFrame) -> Dataset:
        data = Dataset.from_pandas(df[["code", "label"]].rename(columns={"label": "labels"}))
        return data.map(
            lambda b: tokenizer(b["code"], truncation=True, max_length=args.max_length),
            batched=True,
            remove_columns=["code"],
        )

    train_df = pd.read_parquet(args.data / "train.parquet")
    if args.max_train and len(train_df) > args.max_train:
        train_df = train_df.sample(args.max_train, random_state=args.seed)
    val_df = pd.read_parquet(args.data / "val.parquet")
    train_set, val_set = tokenized(train_df), tokenized(val_df)

    steps_per_epoch = max(1, len(train_set) // (batch * accumulate))
    every = max(1, steps_per_epoch // 2)  # evaluate every half epoch
    cuda = torch.cuda.is_available()
    settings = TrainingArguments(
        output_dir=str(run / "checkpoints"),
        learning_rate=rate,
        num_train_epochs=epochs,
        per_device_train_batch_size=batch,
        per_device_eval_batch_size=batch * 2,
        gradient_accumulation_steps=accumulate,
        warmup_steps=max(1, int(0.1 * steps_per_epoch * epochs)),
        lr_scheduler_type="linear",
        weight_decay=0.01,
        fp16=cuda,
        gradient_checkpointing=lora,
        eval_strategy="steps",
        eval_steps=every,
        save_strategy="steps",
        save_steps=every,
        save_total_limit=1,
        load_best_model_at_end=True,
        metric_for_best_model="macro_f1",
        greater_is_better=True,
        logging_steps=max(1, every // 5),
        report_to="none",
        seed=args.seed,
        dataloader_num_workers=2 if cuda else 0,
        use_cpu=not cuda,
    )

    def metrics(prediction) -> dict:
        logits, labels = prediction
        return {"macro_f1": macro_f1(labels, np.argmax(logits, axis=-1))}

    trainer = Trainer(
        model=model,
        args=settings,
        train_dataset=train_set,
        eval_dataset=val_set,
        data_collator=DataCollatorWithPadding(tokenizer),
        compute_metrics=metrics,
        processing_class=tokenizer,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
    )
    started = time.time()
    trainer.train()
    trained = time.time() - started

    # Logits on every set, in file order, so evaluate.py can line them up with the rows
    preds = {}
    for name in SETS:
        path = args.data / f"{name}.parquet"
        if not path.exists():
            continue
        df = pd.read_parquet(path)
        if df.empty:
            continue
        output = trainer.predict(tokenized(df))
        preds[f"{name}__logits"] = output.predictions.astype(np.float32)
        preds[f"{name}__labels"] = df["label"].to_numpy()
    np.savez_compressed(run / "preds.npz", **preds)

    best = trainer.model
    if lora:
        # Half precision on disk: 3 GB instead of 6; export.py turns it back to float32
        best = best.merge_and_unload().to(torch.float16)
    best.save_pretrained(run / "best", safe_serialization=True)
    tokenizer.save_pretrained(run / "best")
    write_json(
        run / "run.json",
        {
            "model": args.model,
            "hub_id": hub_id,
            "seed": args.seed,
            "lora": lora,
            "learning_rate": rate,
            "epochs": epochs,
            "batch": batch * accumulate,
            "max_length": args.max_length,
            "data_md5": data_fingerprint(args.data),
            "train_rows": len(train_set),
            "val_rows": len(val_set),
            "train_seconds": round(trained),
            "best_val_macro_f1": trainer.state.best_metric,
            "gpu": torch.cuda.get_device_name(0) if cuda else "cpu",
        },
    )
    for item in (run / "checkpoints").glob("*"):
        if item.is_dir():
            import shutil

            shutil.rmtree(item)
    print(json.dumps(json.loads((run / "run.json").read_text()), indent=2))
    return run


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-length", type=int, default=512)
    parser.add_argument("--max-train", type=int, help="train on a random subset of this size")
    parser.add_argument("--hub-id", help="another checkpoint of the same family (tests use this)")
    parser.add_argument("--lr", type=float)
    parser.add_argument("--epochs", type=float)
    parser.add_argument("--batch", type=int)
    train(parser.parse_args(argv))


if __name__ == "__main__":
    main()
