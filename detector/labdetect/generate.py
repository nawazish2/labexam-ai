"""Generates our own lab-style AI samples: open code models answer contest problems (and, if
given, the team's lab problems) the way a student who pasted from a chatbot would hand in.
The problems are the same ones code_contests gives human solutions for, so the human and AI
sides cover the same tasks. Run on a Kaggle T4:

    python -m labdetect.generate --out /kaggle/working/generated.parquet --count 3000

About 40 to 60 minutes for 3,000 samples with the two default models.
"""

import argparse
import random
import time
from pathlib import Path

from labdetect.common import AI, frame, strip_llm_leftovers

MODELS = ("Qwen/Qwen2.5-Coder-3B-Instruct", "deepseek-ai/deepseek-coder-1.3b-instruct")
NAMES = {"cpp": "C++", "java": "Java", "python": "Python 3"}

# Lab answers are short stdin/stdout programs; vary the style so the model can't learn one
STYLES = (
    "Write a complete {lang} program that solves this problem. Read from standard input and "
    "write to standard output.",
    "I'm a beginner student in a lab exam. Write a simple {lang} program for this problem, the "
    "way a student would write it. Read input with standard input.",
    "Solve this in {lang}. Give only the code, no explanation, no comments.",
    "Write a clean, well-structured {lang} solution with helpful comments. It must read from "
    "stdin and print to stdout.",
)


def read_lab_problems(path: Path) -> list[dict]:
    """A text file with one problem per paragraph (blank line between problems)."""
    blocks = [b.strip() for b in path.read_text().split("\n\n") if b.strip()]
    return [{"problem": f"lab:{i}", "description": b} for i, b in enumerate(blocks)]


def prompts(problems: list[dict], count: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    jobs = []
    for i in range(count):
        problem = problems[i % len(problems)]
        lang = rng.choice(list(NAMES))
        style = rng.choice(STYLES).format(lang=NAMES[lang])
        jobs.append(
            {
                **problem,
                "language": lang,
                "prompt": f"{style}\n\nProblem:\n{problem['description'][:2500]}",
            }
        )
    return jobs


def run_model(model_name: str, jobs: list[dict], batch: int, max_new: int) -> list[dict]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_name, padding_side="left")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_name, torch_dtype=torch.float16, device_map="auto"
    ).eval()
    rows, started = [], time.time()
    for start in range(0, len(jobs), batch):
        chunk = jobs[start : start + batch]
        texts = [
            tokenizer.apply_chat_template(
                [{"role": "user", "content": job["prompt"]}],
                tokenize=False,
                add_generation_prompt=True,
            )
            for job in chunk
        ]
        inputs = tokenizer(texts, return_tensors="pt", padding=True).to(model.device)
        with torch.no_grad():
            output = model.generate(
                **inputs,
                max_new_tokens=max_new,
                do_sample=True,
                temperature=0.7,
                top_p=0.95,
                pad_token_id=tokenizer.pad_token_id,
            )
        answers = tokenizer.batch_decode(
            output[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True
        )
        for job, answer in zip(chunk, answers, strict=True):
            rows.append(
                {
                    "code": strip_llm_leftovers(answer),
                    "label": AI,
                    "language": job["language"],
                    "source": "own",
                    "generator": model_name.split("/")[-1],
                    "problem": job["problem"],
                }
            )
        done = start + len(chunk)
        print(f"{model_name}: {done}/{len(jobs)} in {time.time() - started:.0f} s", flush=True)
    del model
    torch.cuda.empty_cache()
    return rows


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--count", type=int, default=3000, help="samples in total")
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--lab-problems", type=Path, help="text file, one problem per paragraph")
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--max-new-tokens", type=int, default=640)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    from labdetect.sources import contest_problems

    problems = contest_problems(max_problems=max(args.count, 500), seed=args.seed)
    if args.lab_problems:
        # Lab problems are few; repeat them so they are about a fifth of the samples
        lab = read_lab_problems(args.lab_problems)
        problems = lab * max(1, len(problems) // (4 * len(lab))) + problems
    random.Random(args.seed).shuffle(problems)
    jobs = prompts(problems, args.count, args.seed)
    share = -(-len(jobs) // len(args.models))
    rows = []
    for i, model_name in enumerate(args.models):
        rows += run_model(
            model_name, jobs[i * share : (i + 1) * share], args.batch, args.max_new_tokens
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    frame(rows).to_parquet(args.out)
    print(f"Wrote {len(rows)} samples to {args.out}")


if __name__ == "__main__":
    main()
