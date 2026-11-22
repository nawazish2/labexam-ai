# Detector training guide

As of 5 Nov 2026. The code for every step is in `detector/labdetect/`, run from two Kaggle notebooks ([detector/README.md](../detector/README.md) says how). The detector is trained on about 40,000 balanced samples from three open datasets plus your own lab-style samples, and tested on real student code it never saw. Every step below exists to stop the model learning shortcuts, so its false-flag rate on honest students is low and measured.

## Datasets

Train on problem-matched data: human and AI code for the same kinds of problems, from several sources on each side. If all human code came from one dataset and all AI code from another, the model would learn to recognise the dataset instead of the author.

**For training** (target after cleaning: about 20,000 human and 20,000 AI samples):

| Dataset | Gives you | Languages | What to take | Licence |
| --- | --- | --- | --- | --- |
| [deepmind/code\_contests](https://huggingface.co/datasets/deepmind/code_contests) | Human code with English problem descriptions | C++, Python, Java | The `solutions` field (correct human solutions) | CC BY 4.0 |
| [SemEval-2026 Task 13, subtask A](https://huggingface.co/datasets/DaniilOr/SemEval-2026-Task13) | AI code from many generators (Qwen2.5-Coder, CodeLlama, Phi-3, StarCoder, Yi-Coder, CodeGemma, Granite and more) | C++, Python, Java | Machine-generated rows. Use its human rows only if the task paper confirms they come from before 2022 | Apache-2.0 |
| [CoDet-M4](https://huggingface.co/datasets/DaniilOr/CoDET-M4) | AI code from CodeLlama, Llama 3.1, CodeQwen 1.5, Nxcode and GPT-4o, plus human code | Python, Java, C++ | AI rows, and human rows from CodeForces and CodeSearchNet (2019). Skip its LeetCode human rows, which have no dates | MIT |
| Your own lab-style AI samples | AI code that looks like what students would paste in a lab exam | C++, Java, Python | About 3,000 samples: Qwen2.5-Coder and one other open model, prompted with code\_contests descriptions (the same problems its human solutions answer) and your lab problems, with "write like a beginner student" style prompts | Yours |

**For testing only** (never used in training):

| Dataset | Tests | What to take | Licence |
| --- | --- | --- | --- |
| [POJ-104](https://tensorflow.org/datasets/community_catalog/huggingface/code_x_glue_cc_clone_detection_poj104) (CodeXGLUE) | False flags on real student code: 52,000 C/C++ programs written by students on an online judge, long before AI tools | A random 2,000 programs | Check the CodeXGLUE card before publishing |
| [AIGCodeSet](https://huggingface.co/datasets/basakdemirok/AIGCodeSet) | Code where AI fixed a human's broken solution, the hardest case for any detector | All AI-fixed rows and their human originals (Python) | CDLA-Permissive-2.0 |
| SemEval-2026 Task 13, subtask C | Hybrid code (human-written, then AI-edited) and AI code written to fool detectors | A random 2,000 rows | Apache-2.0 |
| Team lab set | Your real exam setting | 50 programs you write by hand for your lab problems, and 50 AI programs for the same problems | Yours |

## Where to train

Use Kaggle Notebooks for everything, and keep Google Colab as the backup. Neither needs a laptop GPU.

| Step | Where | Why |
| --- | --- | --- |
| Download and clean data | Kaggle notebook | code\_contests alone is several GB; Kaggle's disk and network handle it, laptops struggle |
| Generate your own AI samples | Kaggle notebook with a T4 GPU, using vLLM or Ollama | Much faster than a laptop; run it in one or two sessions |
| Train and evaluate | Kaggle notebook with a T4 GPU | Free GPU hours every week (about 30, check the quota on your Kaggle settings page), sessions up to about 12 hours |
| Backup | Google Colab free T4 | Use it if the Kaggle quota runs out |

Setup, once:

1. Make a Kaggle account (Nawazish's) and verify the phone number to unlock GPUs and internet in notebooks.
2. Create a private Kaggle dataset `labexam-detector-data` for the cleaned files, so every notebook reads the same version.
3. The two notebooks are in the repo under `detector/`: `01_build_dataset.ipynb` (own AI samples, then the dataset) and `02_train_eval.ipynb` (training, calibration, evaluation, export). Each writes to Kaggle's output folder; notebook 1's `data` folder becomes the private dataset.
4. Save the final model, tokenizer, threshold and calibration value as a private Kaggle dataset or a private Hugging Face repo, so FastAPI can download it.

## Data pipeline

Data quality decides the result more than the model does. Run these steps in this order in `01_build_dataset.ipynb`, and print the row count after each one, because those counts go into the report.

1. **Keep only lab-like code.** C++, Java and Python only (the lab's languages), 10 to 150 lines, Python that parses, C++ and Java with balanced braces. Drop files that are mostly input/output boilerplate.
2. **Strip LLM leftovers from AI rows.** Remove markdown code fences and lines like "Here is the solution". Otherwise the model learns to spot the fences.
3. **Normalise both classes the same way.** Remove comments, turn tabs into spaces, drop trailing spaces and repeated blank lines (`backend/app/codetext.py`). The app runs the same file on every answer before scoring it, so the model never sees code shaped differently from its training data.
4. **Remove duplicates.** First exact duplicates on the normalised code, then near-duplicates with MinHash (the `datasketch` library, token 5-grams, similarity 0.8 or higher). Run it across all sources together, so the same program never lands in both train and test. Code that appears in both the human and AI sets is dropped: those are the trivial programs where nobody can tell, and they belong in the false-flag discussion, not in training.
5. **Balance.** 50% human and 50% AI within each language and each length bucket (under 30, 30 to 60, over 60 lines). Otherwise the model learns "long code is AI" or "Java is human". Cap each problem at 20 samples per class so a few problems don't dominate.
6. **Split by problem: 80% train, 10% validation, 10% test.** No problem appears in two splits.
7. **Hold out one generator.** Put every GPT-4o sample (from CoDet-M4) in the test split only, and the other solutions to GPT-4o's problems in the ordinary test split, so none of those problems is trained on. That gives you a "never-seen AI model" score.
8. **Write a data card.** One page in `docs/results/data_card.md`: sources, licences, counts after each step, class balance, split sizes. It becomes a table in the report.

## Training recipe

Train the three strongest models that fit on a free GPU, then pick the winner on the hard test sets (unseen generator, POJ-104 student code, AI-edited code), not on the easy in-distribution split. CodeBERT is left out: in [SemEval-2026 Task 13](https://arxiv.org/pdf/2606.25102) the organisers' CodeBERT baseline scored only 0.305 macro F1 on out-of-distribution code, and newer models beat it in every study below. Cite that number in the report as the reference point instead of spending GPU hours on it.

| Model | Size | Why it is a candidate |
| --- | --- | --- |
| `microsoft/unixcoder-base` | 125M | Best binary detector in the [CoDet-M4](https://arxiv.org/html/2503.13733v1) study (98.65% accuracy) and the most robust there on unseen languages |
| `answerdotai/ModernBERT-base` | 149M | Newer encoder pre-trained with code; the [DroidDetect](https://arxiv.org/html/2507.10583v3) detectors are built on it and stayed robust on code written to fool detectors |
| `Qwen/Qwen2.5-Coder-1.5B` with LoRA | 1.5B | An LLM that has seen far more code. In SemEval-2026, LLMs fine-tuned with LoRA generalised best when trained gently: one epoch (LoRA rank 16 at learning rate 1e-4, on at most 20,000 training rows to fit the T4's time). Slower to train and to run, so it must clearly win to be chosen. Supported by the scripts, but left out of the final notebook run: it failed in run 1 and doesn't fit the remaining free GPU time |

**Order of work:** one seed of each model first, then 3 seeds for the best two. If the best two are close, average their probabilities (a two-model ensemble) and keep it only if it beats both on the hard test sets. In the report, present it as "we compared three models and an ensemble, and chose the most robust".

| Setting | Value | Why |
| --- | --- | --- |
| Models | `microsoft/unixcoder-base` and answerdotai/ModernBERT-base; Qwen2.5-Coder-1.5B uses LoRA with learning rate 1e-4 and one epoch | Similar size, same notebook, change one line |
| Max length | 512 tokens, dynamic padding | Lab programs fit; padding per batch saves time |
| Learning rate | 2e-5, 10% warmup, linear decay | Standard for fine-tuning BERT-size models |
| Weight decay | 0.01 | Reduces overfitting |
| Batch size | 32 (or 16 with gradient accumulation 2) | Fits a T4 with fp16 |
| Epochs | Up to 4, evaluate every half epoch, stop after 2 evaluations without gain | Keeps the best checkpoint by validation macro-F1 |
| Precision | fp16 | About twice as fast on a T4 |
| Seeds | 3 runs per model (42, 7, 1234) | Report mean and spread; one lucky run is not a result |

On a free T4, one run on about 40,000 samples should take roughly 1 to 2 hours; that is an estimate, so time the first epoch and plan from it.

**After training, calibrate.** Fit one temperature value on the validation set so a score of 0.8 really means about 80%. Then pick the threshold where the false-flag rate is 5% or lower on human validation code and on the real student code of half the POJ-104 problems (picked by a stable hash); POJ-104 results are reported on the other half only. Run 1 showed why: tuned on validation code alone, the threshold flagged 76% of the POJ-104 student programs. The detector is only a viva hint, so it should rarely point at an honest student.

**Optional, if time remains:** the [DroidCollection](https://arxiv.org/html/2507.10583v3) authors improved results by dropping the 7% of human training samples the model was most unsure about (measured with MC Dropout), since some may be mislabelled. Try it once and keep it only if validation F1 improves.

## Evaluation

One in-distribution score is not enough; examiners trust a detector that is tested where it is likely to fail. `02_train_eval.ipynb` fills this table in `results.md` for each model (mean of 3 seeds), and it goes straight into the results chapter.

| Test set | Accuracy | Macro F1 | AUROC | False-flag rate on human code | Recall on AI code |
| --- | --- | --- | --- | --- | --- |
| Held-out test split (unseen problems) |  |  |  |  |  |
| Unseen generator (GPT-4o) |  |  |  |  |  |
| POJ-104 real student code (human only) |  |  |  |  |  |
| AIGCodeSet AI-fixed code |  |  |  |  |  |
| SemEval subtask C hybrid and adversarial |  |  |  |  |  |
| Team lab set |  |  |  |  |  |

**Baselines on the same test split:**

1. **MOSS-style similarity:** MOSS's own method (winnowing over token 5-grams, names replaced so renaming doesn't hide a match), comparing each program with every training program (the splits share no problems) and calling it AI when its closest AI match is clearly closer than its closest human match, above a threshold tuned on validation. Fingerprints found in more than 5 % of programs are ignored, as MOSS ignores shared boilerplate. It runs inside the notebook, so no MOSS account is needed.
2. **TF-IDF + logistic regression:** character 3 to 5-grams with scikit-learn. It trains in a minute and shows how much the neural model actually adds.

**Breakdowns** for the main model: false-flag rate by length bucket (under 30, 30 to 60, over 60 lines), by language, and recall by generator. Expect short programs and AI-edited code to be the weak spots; [CoDet-M4](https://arxiv.org/html/2503.13733v1) found a binary detector caught only about a third of human-edited or rewritten code. Reporting this honestly is your argument for letting the viva decide.

**Error analysis:** read 30 false flags and 30 missed AI samples, group them by cause (very short, standard textbook solution, heavy formatting), and put 3 examples in the report.

**Charts to save in `docs/results/`:** confusion matrix, ROC curve, false-flag rate by length bucket, and model vs baselines.

## Quality checklist

Tick these before calling the detector done. Dates match the tracker in [plan.md](plan.md).

- [x] Lab languages confirmed: C++, Java, Python
- [ ] Datasets downloaded (26 to 29 Oct)
- [ ] Pipeline run, counts after every step recorded in the data card (by 1 Nov)
- [ ] Own lab-style AI samples generated and passed through the same pipeline (by 1 Nov)
- [ ] No problem and no near-duplicate shared between train, validation and test
- [ ] Classes balanced per language and per length bucket
- [ ] UniXcoder, ModernBERT and Qwen2.5-Coder-1.5B trained, best two with 3 seeds, ensemble tried, winner picked on the hard test sets (by 7 Nov)
- [ ] Calibrated, threshold set at 5% or lower false flags on validation human code
- [ ] All six test sets and both baselines evaluated, charts saved (by 9 Nov)
- [ ] 30 false flags and 30 misses read and grouped
- [ ] Final model, threshold and calibration value saved where FastAPI can load them (by 9 Nov)

## Sources

- [deepmind/code\_contests](https://huggingface.co/datasets/deepmind/code_contests)
- [SemEval-2026 Task 13 dataset](https://huggingface.co/datasets/DaniilOr/SemEval-2026-Task13) and [task repository](https://github.com/mbzuai-nlp/SemEval-2026-Task13)
- [CoDet-M4 dataset](https://huggingface.co/datasets/DaniilOr/CoDET-M4) and [paper](https://arxiv.org/html/2503.13733v1)
- [AIGCodeSet dataset](https://huggingface.co/datasets/basakdemirok/AIGCodeSet) and [paper](https://arxiv.org/html/2412.16594v3)
- [DroidCollection paper](https://arxiv.org/html/2507.10583v3)
- [POJ-104 (CodeXGLUE)](https://tensorflow.org/datasets/community_catalog/huggingface/code_x_glue_cc_clone_detection_poj104)
- [Kaggle GPU usage docs](https://www.kaggle.com/docs/efficient-gpu-usage)
