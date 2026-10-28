# detector/

The AI-code detector: training notebooks and the code the backend uses to score a submission.
Owner: Sharanjit. The full method is in [docs/detector-training.md](../docs/detector-training.md).

Planned notebooks, each run on Kaggle with a free T4 GPU:

| Notebook | Does |
| --- | --- |
| `01_build_dataset.ipynb` | Downloads, filters, normalises, deduplicates, balances and splits the data, and writes the data card |
| `02_generate_ai.ipynb` | Generates about 3,000 lab-style AI samples with open models |
| `03_train_eval.ipynb` | Trains UniXcoder, ModernBERT and Qwen2.5-Coder-1.5B, calibrates the winner and fills the results table |

The detector's score is only a hint for the viva and the teacher. It never changes marks.

## Handing the model to the app

The app runs the detector on the server laptop's CPU through onnxruntime, so it needs no
PyTorch or GPU. When the winner is calibrated, export three files and copy them into
`detector/model/` (git ignores everything there but its README; the weights stay on Kaggle):

| File | What it is |
| --- | --- |
| `model.onnx` | The fine-tuned classifier. Inputs `input_ids` and `attention_mask` (and `token_type_ids` if the model has them), int64, shape `[1, length]`; output the logits, `[1, 2]` or `[1, 1]` |
| `tokenizer.json` | The model's fast tokenizer file, as `tokenizer.save_pretrained()` writes it |
| `detector.json` | `{"name": "unixcoder-v1", "threshold": 0.83, "temperature": 1.4, "max_length": 512, "ai_label": 1}` |

In `detector.json`, `threshold` is the calibrated score at or above which an answer is
flagged (the one with 5 % or fewer false flags on human validation code), `temperature` is the
calibration value the logits are divided by, `max_length` the token limit the model was
trained with, and `ai_label` the logit index that means AI-written. Give each export its own
`name`, so the trial results say which model scored them.

Export in the last cell of `03_train_eval.ipynb`, for example with Hugging Face Optimum:

```python
from optimum.onnxruntime import ORTModelForSequenceClassification

model = ORTModelForSequenceClassification.from_pretrained("best-checkpoint", export=True)
model.save_pretrained("export")       # writes export/model.onnx
tokenizer.save_pretrained("export")   # writes export/tokenizer.json
```

A LoRA model (Qwen2.5-Coder-1.5B) needs `model.merge_and_unload()` before the export. If two
models are ensembled, ship the single best one unless the ensemble is exported as one graph.

Then, on the server laptop:

```sh
docker compose exec worker python -m app.detector check      # loads it and scores two programs
docker compose exec worker python -m app.detector backfill   # scores answers handed in earlier
```

Replacing a model that was already there needs `docker compose restart worker` first.
From then on the worker scores every answer as it is handed in, and the teacher sees the
score on the Live view, the Results table and each student's page. Without the files the
detector is simply off and nothing else changes.
