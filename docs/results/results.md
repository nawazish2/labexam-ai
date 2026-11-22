# Detector results

Every number is at the calibrated threshold (at most 5% false flags on human validation code and on the calibration half of the real student code; POJ-104 numbers are on the other, unseen half). Mean ± spread over seeds where a model has more than one. Made by `python -m labdetect.evaluate`.

## Summary

| Model | Seeds | Test macro F1 | Test false flags (%) | GPT-4o recall (%) | POJ-104 false flags (%) | AIGCodeSet F1 | SemEval C F1 | Lab F1 | Hard score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| UniXcoder | 3 | 0.901 ± 0.021 | 0.4 | 78.4 | 2.5 | 0.479 ± 0.012 | 0.718 ± 0.043 | – | 0.739 ± 0.033 |
| ModernBERT | 3 | 0.845 ± 0.025 | 0.0 | 49.4 | 5.9 | 0.446 ± 0.001 | 0.613 ± 0.035 | – | 0.624 ± 0.014 |
| Ensemble of UniXcoder and ModernBERT | 1 | 0.918 | 0.2 | 70.2 | 4.8 | 0.477 | 0.768 | – | 0.724 |
| MOSS-style winnowing (baseline) | 1 | 0.725 | 5.3 | 39.2 | 1.8 | 0.517 | 0.655 | – | 0.636 |
| TF-IDF + logistic regression (baseline) | 1 | 0.879 | 1.5 | 61.5 | 8.9 | 0.512 | 0.674 | – | 0.678 |

## Winner

**UniXcoder**, run `unixcoder-s42`: best mean hard score (the hard test sets, not the easy split, decide). Ship this run: temperature 2.065, threshold 0.9751.

The ensemble's hard score is 0.724 against 0.776 and 0.637: it doesn't beat the best single model, so the single model ships.

False-flag rate on human code (test split), by length and language:

| Group | Human programs | Flagged (%) |
| --- | ---: | ---: |
| <30 lines | 1215 | 0.7 |
| 30-60 lines | 654 | 0.3 |
| >60 lines | 131 | 0.8 |
| cpp | 804 | 0.2 |
| java | 657 | 0.8 |
| python | 539 | 0.7 |

Recall on AI code (test split and GPT-4o), by generator:

| Generator | AI programs | Caught (%) |
| --- | ---: | ---: |
| 01-ai/Yi-Coder-1.5B | 16 | 87.5 |
| 01-ai/Yi-Coder-1.5B-Chat | 21 | 95.2 |
| 01-ai/Yi-Coder-9B | 18 | 66.7 |
| 01-ai/Yi-Coder-9B-Chat | 32 | 90.6 |
| Qwen/Qwen2.5-Coder-1.5B | 20 | 90.0 |
| Qwen/Qwen2.5-Coder-1.5B-Instruct | 46 | 100.0 |
| Qwen/Qwen2.5-Coder-32B-Instruct | 45 | 80.0 |
| Qwen/Qwen2.5-Coder-7B | 19 | 78.9 |
| Qwen/Qwen2.5-Coder-7B-Instruct | 31 | 93.5 |
| Qwen2.5-Coder-3B-Instruct | 48 | 79.2 |
| bigcode/starcoder | 26 | 53.8 |
| bigcode/starcoder2-15b | 28 | 60.7 |
| bigcode/starcoder2-3b | 18 | 88.9 |
| bigcode/starcoder2-7b | 11 | 81.8 |
| codellama | 211 | 91.5 |
| codellama/CodeLlama-34b-Instruct-hf | 41 | 80.5 |
| codellama/CodeLlama-70b-Instruct-hf | 64 | 95.3 |
| codellama/CodeLlama-7b-hf | 5 | 60.0 |
| deepseek-ai/deepseek-coder-1.3b-base | 23 | 82.6 |
| deepseek-ai/deepseek-coder-1.3b-instruct | 11 | 81.8 |
| deepseek-ai/deepseek-coder-6.7b-base | 16 | 37.5 |
| deepseek-ai/deepseek-coder-6.7b-instruct | 13 | 100.0 |
| deepseek-coder-1.3b-instruct | 78 | 73.1 |
| google/codegemma-2b | 7 | 85.7 |
| google/codegemma-7b | 15 | 33.3 |
| gpt | 2094 | 86.6 |
| ibm-granite/granite-8b-code-base-4k | 13 | 46.2 |
| ibm-granite/granite-8b-code-instruct-4k | 9 | 88.9 |
| llama3.1 | 290 | 96.6 |
| meta-llama/Llama-3.1-8B | 13 | 84.6 |
| meta-llama/Llama-3.1-8B-Instruct | 39 | 79.5 |
| meta-llama/Llama-3.2-1B | 4 | 100.0 |
| meta-llama/Llama-3.2-3B | 18 | 50.0 |
| meta-llama/Llama-3.3-70B-Instruct | 58 | 89.7 |
| microsoft/Phi-3-medium-4k-instruct | 46 | 100.0 |
| microsoft/Phi-3-mini-4k-instruct | 24 | 95.8 |
| microsoft/Phi-3-small-8k-instruct | 29 | 100.0 |
| microsoft/Phi-3.5-mini-instruct | 38 | 97.4 |
| microsoft/phi-2 | 35 | 65.7 |
| nxcode | 241 | 85.1 |
| qwen1.5 | 280 | 84.3 |

## UniXcoder

| Test set | Rows | Accuracy | Macro F1 | AUROC | False-flag rate on human code | Recall on AI code |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Held-out test split (unseen problems) | 4000 | 0.902 ± 0.020 | 0.901 ± 0.021 | 0.992 ± 0.001 | 0.004 ± 0.002 | 0.809 ± 0.042 |
| Unseen generator (GPT-4o) | 2094 | 0.784 ± 0.080 | – | – | – | 0.784 ± 0.080 |
| POJ-104 real student code, unseen half (human only) | 975 | 0.975 ± 0.003 | – | – | 0.025 ± 0.003 | – |
| AIGCodeSet AI-fixed code | 4424 | 0.670 ± 0.004 | 0.479 ± 0.012 | 0.655 ± 0.005 | 0.003 ± 0.001 | 0.090 ± 0.014 |
| SemEval subtask C hybrid and adversarial | 474 | 0.743 ± 0.024 | 0.718 ± 0.043 | 0.862 ± 0.001 | 0.131 ± 0.071 | 0.570 ± 0.155 |

## ModernBERT

| Test set | Rows | Accuracy | Macro F1 | AUROC | False-flag rate on human code | Recall on AI code |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Held-out test split (unseen problems) | 4000 | 0.849 ± 0.023 | 0.845 ± 0.025 | 0.994 ± 0.000 | 0.000 ± 0.000 | 0.698 ± 0.046 |
| Unseen generator (GPT-4o) | 2094 | 0.494 ± 0.031 | – | – | – | 0.494 ± 0.031 |
| POJ-104 real student code, unseen half (human only) | 975 | 0.941 ± 0.008 | – | – | 0.059 ± 0.008 | – |
| AIGCodeSet AI-fixed code | 4424 | 0.658 ± 0.000 | 0.446 ± 0.001 | 0.663 ± 0.005 | 0.001 ± 0.001 | 0.055 ± 0.001 |
| SemEval subtask C hybrid and adversarial | 474 | 0.684 ± 0.018 | 0.613 ± 0.035 | 0.878 ± 0.004 | 0.044 ± 0.014 | 0.308 ± 0.057 |

## Ensemble

| Test set | Rows | Accuracy | Macro F1 | AUROC | False-flag rate on human code | Recall on AI code |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Held-out test split (unseen problems) | 4000 | 0.919 | 0.918 | 0.994 | 0.002 | 0.840 |
| Unseen generator (GPT-4o) | 2094 | 0.702 | – | – | – | 0.702 |
| POJ-104 real student code, unseen half (human only) | 975 | 0.952 | – | – | 0.048 | – |
| AIGCodeSet AI-fixed code | 4424 | 0.670 | 0.477 | 0.675 | 0.002 | 0.087 |
| SemEval subtask C hybrid and adversarial | 474 | 0.783 | 0.768 | 0.887 | 0.105 | 0.628 |

## MOSS-style winnowing

| Test set | Rows | Accuracy | Macro F1 | AUROC | False-flag rate on human code | Recall on AI code |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Held-out test split (unseen problems) | 4000 | 0.737 | 0.725 | 0.852 | 0.053 | 0.527 |
| Unseen generator (GPT-4o) | 2094 | 0.392 | – | – | – | 0.392 |
| POJ-104 real student code, unseen half (human only) | 975 | 0.982 | – | – | 0.018 | – |
| AIGCodeSet AI-fixed code | 4424 | 0.641 | 0.517 | 0.563 | 0.102 | 0.186 |
| SemEval subtask C hybrid and adversarial | 474 | 0.692 | 0.655 | 0.744 | 0.120 | 0.432 |

## TF-IDF + logistic regression

| Test set | Rows | Accuracy | Macro F1 | AUROC | False-flag rate on human code | Recall on AI code |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Held-out test split (unseen problems) | 4000 | 0.880 | 0.879 | 0.973 | 0.015 | 0.775 |
| Unseen generator (GPT-4o) | 2094 | 0.615 | – | – | – | 0.615 |
| POJ-104 real student code, unseen half (human only) | 975 | 0.911 | – | – | 0.089 | – |
| AIGCodeSet AI-fixed code | 4424 | 0.679 | 0.512 | 0.653 | 0.011 | 0.130 |
| SemEval subtask C hybrid and adversarial | 474 | 0.711 | 0.674 | 0.801 | 0.098 | 0.447 |

## Charts

![roc.png](roc.png)
![confusion.png](confusion.png)
![false_flags_by_length.png](false_flags_by_length.png)
![model_vs_baselines.png](model_vs_baselines.png)
