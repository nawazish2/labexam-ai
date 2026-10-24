# data/

Nothing in this folder is committed except this file. Datasets are far too large for git.

- **Detector datasets:** the cleaned training and test files live in the private Kaggle dataset `labexam-detector-data` on the team Kaggle account. Sharanjit owns it.
- **Raw sources:** CodeNet, code_contests, SemEval-2026 Task 13, CoDet-M4, POJ-104 and AIGCodeSet are downloaded inside Kaggle notebooks, never to a laptop. Links and licences are in [docs/detector-training.md](../docs/detector-training.md#datasets).
- **Trained model:** the final model, tokenizer, threshold and calibration value are saved as a private Kaggle dataset or Hugging Face repo, and the backend downloads them at startup.

If you need a small sample locally, put it here; git will ignore it.
