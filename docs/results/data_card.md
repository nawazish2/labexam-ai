# Detector data card

Made by `python -m labdetect.prep`. Every count is after the step on its line.

## Pipeline

| Step | Human | AI |
| --- | ---: | ---: |
| semeval: read | 0 | 41,786 |
| semeval: lab-like (lines, parses, not boilerplate) | 0 | 18,923 |
| codet: read | 45,000 | 45,000 |
| codet: lab-like (lines, parses, not boilerplate) | 29,053 | 27,837 |
| code_contests: read | 43,517 | 0 |
| code_contests: lab-like (lines, parses, not boilerplate) | 35,393 | 0 |
| own: read | 0 | 3,000 |
| own: lab-like (lines, parses, not boilerplate) | 0 | 2,508 |
| all training sources together | 64,446 | 49,268 |
| exact duplicates removed (both classes: all dropped) | 64,054 | 49,128 |
| near duplicates removed (MinHash >= 0.8) | 63,146 | 48,809 |
| GPT-4o rows moved to their own test set | 63,146 | 46,715 |
| train: capped per problem, balanced | 16,001 | 16,001 |
| val: capped per problem, balanced | 1,998 | 1,998 |
| test: capped per problem, balanced | 2,000 | 2,000 |
| poj104: read | 2,000 | 0 |
| poj104: lab-like (lines, parses, not boilerplate) | 1,988 | 0 |
| poj104: no duplicates of each other or of training data | 1,988 | 0 |
| aigcodeset: read | 4,755 | 2,828 |
| aigcodeset: lab-like (lines, parses, not boilerplate) | 3,017 | 1,607 |
| aigcodeset: no duplicates of each other or of training data | 2,828 | 1,596 |
| semeval_c: read | 352 | 295 |
| semeval_c: lab-like (lines, parses, not boilerplate) | 278 | 204 |
| semeval_c: no duplicates of each other or of training data | 275 | 199 |

## Splits and test sets

| Set | Rows | Human | AI | Problems | Sources |
| --- | ---: | ---: | ---: | ---: | --- |
| train | 32,002 | 16,001 | 16,001 | 4,517 | codet 13,630, code_contests 10,342, semeval 6,941, own 1,089 |
| val | 3,996 | 1,998 | 1,998 | 586 | codet 1,687, code_contests 1,293, semeval 877, own 139 |
| test | 4,000 | 2,000 | 2,000 | 575 | codet 1,652, code_contests 1,370, semeval 852, own 126 |
| test_gpt4o | 2,094 | 0 | 2,094 | 0 | codet 2,094 |
| poj104 | 1,988 | 1,988 | 0 | 24 | poj104 1,988 |
| aigcodeset | 4,424 | 2,828 | 1,596 | 308 | aigcodeset 4,424 |
| semeval_c | 474 | 275 | 199 | 0 | semeval_c 474 |

## Training split balance

| Language or length | Human | AI |
| --- | ---: | ---: |
| python | 4,349 | 4,349 |
| cpp | 6,340 | 6,340 |
| java | 5,312 | 5,312 |
| <30 | 9,656 | 9,656 |
| 30-60 | 5,350 | 5,350 |
| >60 | 995 | 995 |

## Generators in training (AI rows)

- llama3.1: 2,336
- qwen1.5: 2,081
- codellama: 1,856
- nxcode: 1,698
- deepseek-coder-1.3b-instruct: 592
- Qwen2.5-Coder-3B-Instruct: 497
- meta-llama/Llama-3.3-70B-Instruct: 449
- Qwen/Qwen2.5-Coder-1.5B-Instruct: 447
- Qwen/Qwen2.5-Coder-32B-Instruct: 417
- microsoft/Phi-3-medium-4k-instruct: 416
- codellama/CodeLlama-70b-Instruct-hf: 407
- microsoft/Phi-3.5-mini-instruct: 394
- codellama/CodeLlama-34b-Instruct-hf: 355
- Qwen/Qwen2.5-Coder-7B-Instruct: 281
- microsoft/Phi-3-small-8k-instruct: 279
- meta-llama/Llama-3.1-8B-Instruct: 273
- microsoft/Phi-3-mini-4k-instruct: 227
- 01-ai/Yi-Coder-9B-Chat: 226
- bigcode/starcoder: 220
- Qwen/Qwen2.5-Coder-1.5B: 215
- microsoft/phi-2: 195
- 01-ai/Yi-Coder-1.5B-Chat: 176
- Qwen/Qwen2.5-Coder-7B: 161
- bigcode/starcoder2-15b: 161
- meta-llama/Llama-3.2-3B: 158
- ibm-granite/granite-8b-code-base-4k: 137
- 01-ai/Yi-Coder-9B: 136
- deepseek-ai/deepseek-coder-1.3b-base: 133
- bigcode/starcoder2-3b: 129
- 01-ai/Yi-Coder-1.5B: 128
- deepseek-ai/deepseek-coder-6.7b-base: 118
- deepseek-ai/deepseek-coder-1.3b-instruct: 108
- ibm-granite/granite-8b-code-instruct-4k: 97
- meta-llama/Llama-3.1-8B: 95
- google/codegemma-2b: 87
- google/codegemma-7b: 85
- bigcode/starcoder2-7b: 70
- deepseek-ai/deepseek-coder-6.7b-instruct: 66
- meta-llama/Llama-3.2-1B: 55
- codellama/CodeLlama-7b-hf: 40

## Licences

- semeval: Apache-2.0
- codet: MIT
- code_contests: CC BY 4.0
- own: ours (generated with open models)
- poj104: CodeXGLUE (C-UDA)
- aigcodeset: CDLA-Permissive-2.0
- lab: ours

Clean-up applied to both classes: chat text and code fences removed from AI answers, comments removed, tabs to spaces, trailing spaces and repeated blank lines removed (`backend/app/codetext.py`, which the app applies before scoring too).
