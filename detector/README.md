# detector/

The AI-code detector: the pipeline that builds its data, trains and compares the models,
calibrates the winner and exports it for the app. Owner: Nawazish. The method and the reasons
behind each step are in [docs/detector-training.md](../docs/detector-training.md). A beginner's
step-by-step guide to running it on Kaggle is in
[docs/detector-kaggle-guide.md](../docs/detector-kaggle-guide.md).

The detector's score is only a hint for the viva and the teacher. It never changes marks.

## What runs where

Everything heavy runs on Kaggle with a free T4 GPU, from two notebooks that only call the
scripts in `labdetect/`. Each notebook runs start to finish with **Save Version > Save & Run All
(Commit)**, so nobody has to watch it.

| Step | Notebook | Script | Time on a T4 |
| --- | --- | --- | --- |
| Our own lab-style AI samples (Qwen2.5-Coder-3B and DeepSeek-Coder-1.3B, four prompt styles), or reused from an earlier notebook 1 output | `01_build_dataset.ipynb` | `labdetect/generate.py` | about 50 min, none when reused |
| Read the datasets, clean both classes the same way, remove duplicates across sources, hold GPT-4o out, split by problem, balance, write the data card | `01_build_dataset.ipynb` | `labdetect/prep.py`, `labdetect/sources.py` | 30 to 60 min |
| Train UniXcoder and ModernBERT, three seeds each (Qwen2.5-Coder-1.5B with LoRA is supported but left out of the notebook: it didn't fit the GPU time) | `02_train_eval.ipynb` | `labdetect/train.py` | about 7.5 h (UniXcoder about 1 h, ModernBERT about 1.5 h per seed) |
| TF-IDF and MOSS-style winnowing baselines | `02_train_eval.ipynb` | `labdetect/baselines.py` | a few minutes |
| Calibrate (temperature, then the threshold for at most 5 % false flags on human validation code and on half of the POJ-104 student code; the other half is reported), try the ensemble, evaluate all six test sets, charts, error samples, pick the winner | `02_train_eval.ipynb` | `labdetect/evaluate.py` | a few minutes |
| Export the winner to ONNX and check the app scores it the same | `02_train_eval.ipynb` | `labdetect/export.py` | a few minutes |

### On Kaggle, step by step

The full beginner's version, with every click, is
[docs/detector-kaggle-guide.md](../docs/detector-kaggle-guide.md). In short:

1. The repo is private, so the notebooks read the code from a private Kaggle dataset
   **labexam-code** (a zip of `detector/` and `backend/app/codetext.py`), added as an input to
   both. Without it they fall back to downloading `main` with a **GITHUB_TOKEN** secret. A
   Hugging Face read token as the secret **HF_TOKEN** is optional.
2. **Notebook 1.** Import `detector/01_build_dataset.ipynb`, turn **Internet on** (needs a
   verified phone number), Save Version > Save & Run All. With an earlier version of notebook 1
   added as an input, its `generated.parquet` is reused and Accelerator can be **None**;
   otherwise pick **GPU T4** to make the samples. The last cell stops with an error if GPT-4o
   isn't held out or the student code is missing, and prints `DATA OK` otherwise. Optional
   inputs: a dataset with `lab_problems.txt` (one lab problem per paragraph) and the team lab set
   (`human/` and `ai/` folders, file names like `sum-of-digits_1.py`). Read `data/data_card.md`
   in its Output: every row count, and any source that failed to load.
3. **Notebook 2.** Import `detector/02_train_eval.ipynb`, same settings, Add Input > notebook 1's
   output (or a private dataset `labexam-detector-data` made from its `data` folder), Save
   Version > Save & Run All. If it stops part way, add its own output as an input and run it
   again; finished runs on the same data are skipped (each run records the md5 of the
   training data, and runs on other data are ignored).
4. Download `labexam-detector-model.zip` and `labexam-detector-results.zip` from its Output.
   Unzip the results into `docs/results/` (the report's tables and charts) and the model into
   `detector/model/` on the server laptop (below).

If a dataset changed its columns, a loader stops with the real column names; `python -m
labdetect.sources peek` (the first cell of notebook 1) prints them for every source.

### Trying it without a GPU

The tests run the whole pipeline on synthetic programs with tiny random models of the three
real architectures, on a CPU, in under a minute (CI does this on every pull request):

```sh
cd detector
uv venv -p 3.12
uv pip install --index-url https://download.pytorch.org/whl/cpu torch
uv pip install -r requirements.txt
.venv/bin/python -m pytest
```

## Handing the model to the app

The app runs the detector on the server laptop's CPU through onnxruntime, so it needs no
PyTorch or GPU. `labdetect/export.py` writes the three files it loads (git ignores everything in
`detector/model/` but its README):

| File | What it is |
| --- | --- |
| `model.onnx` | The fine-tuned classifier. Inputs `input_ids` and `attention_mask`, int64, shape `[1, length]`; output the two logits. A Qwen export also has `model.onnx.data` next to it |
| `tokenizer.json` | The model's fast tokenizer file |
| `detector.json` | `{"name": "unixcoder-v1", "threshold": 0.83, "temperature": 1.4, "max_length": 512, "ai_label": 1, "normalize": true}` |

`threshold` is the calibrated score at or above which an answer is flagged, `temperature` the
calibration value the logits are divided by, and `normalize` tells the app to clean the code the
way training did (`backend/app/codetext.py`: comments removed, spacing tidied). The same file
cleans the training data, so the two can't drift apart. The export only succeeds if
onnxruntime, scoring the way the app does, gives the same scores as training did.

Then, on the server laptop:

```sh
docker compose exec worker python -m app.detector check      # loads it and scores two programs
docker compose exec worker python -m app.detector backfill   # scores answers handed in earlier
```

Replacing a model that was already there needs `docker compose restart worker` first.
From then on the worker scores every answer as it is handed in, and the teacher sees the
score on the Live view, the Results table and each student's page. Without the files the
detector is simply off and nothing else changes.
