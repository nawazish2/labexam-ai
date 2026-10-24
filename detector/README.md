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
