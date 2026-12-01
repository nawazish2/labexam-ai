# Literature survey: reading notes

The 25 papers in [references.bib](references.bib), grouped by topic, with one line each on what the paper is about and where it touches LabExam AI. These are notes for the report's literature survey, not report text. Keys are the BibTeX keys.

## Automated assessment of programming work

| Key | What it is | Where it touches LabExam AI |
| --- | --- | --- |
| `ihantola2010review` | Review of automatic assessment systems for programming assignments (2006 to 2010): how they test, sandbox and give feedback | Hidden tests run in a sandbox: the same basic design, here for a timed lab exam |
| `paiva2022automated` | Larger, more recent review of automated assessment in CS education | Background for test-based grading; most systems grade homework, not a timed practical with a viva |

## Asking students about their own code (the viva)

| Key | What it is | Where it touches LabExam AI |
| --- | --- | --- |
| `ohmann2019oral` | Oral exams in an introductory CS course: how they were run and what students and staff thought | Supports a short spoken viva as an assessment |
| `lehtinen2021ask` | Questions about Learners' Code (QLCs): questions generated automatically from the student's own program | The closest idea to the viva; LabExam AI uses an LLM to write the questions, and checks the predict-the-output answer by running the code |
| `lehtinen2021struggle` | Many students who wrote working code couldn't answer simple questions about it | Why passing the tests isn't enough, and why the viva is there |

## Generative AI and programming education

| Key | What it is | Where it touches LabExam AI |
| --- | --- | --- |
| `finnieansley2022robots` | OpenAI Codex solved typical CS1 exam questions well | The problem: an AI can write a lab answer |
| `becker2023programming` | Position paper on what AI code generation means for teaching programming | Same problem; discusses changing assessment rather than banning tools |
| `prather2023robots` | ITiCSE working group report on generative AI in computing education | Wider view: instructors' and students' views, and how assessment needs to change |
| `sarsa2022automatic` | Codex used to write programming exercises and code explanations | The same idea as the LLM-made question versions; they also found that generated exercises need checking, as LabExam AI does in the sandbox |
| `nigam2021proctoring` | Systematic review of AI-based online proctoring | The approach LabExam AI doesn't take (camera watching); its activity hints are only hints |

## Copy detection between students

| Key | What it is | Where it touches LabExam AI |
| --- | --- | --- |
| `schleimer2003winnowing` | Winnowing, the fingerprinting algorithm behind MOSS | The "MOSS-style winnowing" baseline in the detector results |
| `prechelt2002jplag` | JPlag: token-based comparison of programs | The copy checker (JPlag 6.2) |
| `saglam2024obfuscated` | Detecting plagiarism that an AI has disguised (in modelling assignments), from the JPlag group | Copy checkers can be fooled; another reason the viva decides |

## Detecting AI-written code

| Key | What it is | Where it touches LabExam AI |
| --- | --- | --- |
| `pan2024assessing` | Tests existing AI-text detectors on AI-written code; they do poorly and are easy to evade | Why the detector is only a hint and is calibrated for few false flags |
| `hoq2024detecting` | Machine-learning models detecting ChatGPT-written code in a CS1 course | Similar detector, on real course data |
| `orel2025codet` | CoDet-M4: a large dataset and benchmark for machine-generated code, many languages and generators | Training data for the detector |
| `orel2026semeval` | SemEval-2026 Task 13 on detecting machine-generated code | Training data, and its hybrid and adversarial subtask C as a hard test set |
| `demirok2024aigcodeset` | AIGCodeSet: AI-written and AI-fixed code for problems from CodeNet | Hard test set; the detector catches only 9% of its AI-fixed code |

## Models and data used

| Key | What it is | Where it touches LabExam AI |
| --- | --- | --- |
| `guo2022unixcoder` | UniXcoder, a pre-trained model of code | The final detector, fine-tuned |
| `warner2025modernbert` | ModernBERT, a modern encoder model | Second detector candidate |
| `hui2024qwen25coder` | Qwen2.5-Coder models | The local LLM for question versions and the viva (7B, via Ollama) |
| `radford2023whisper` | Whisper speech recognition | Spoken viva answers (faster-whisper, small model) |
| `guo2017calibration` | Calibration of neural networks; temperature scaling | How the detector's scores are calibrated before the threshold is set |
| `mou2016tbcnn` | Introduces the POJ-104 dataset of real student programs | Real student code used to set the detector's threshold and to measure false flags (2.5%) |
| `puri2021codenet` | Project CodeNet dataset | The source of AIGCodeSet's problems and human code (a hard test set) |
