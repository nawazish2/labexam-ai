"""End-to-end check of variant generation through the real API, the worker's AI lane, Ollama
and the sandbox:

    python -m app.variant_check

A teacher saves A + B and asks for two variants. Each must come out of the checks (size, copy,
its own tests in the sandbox), wait for approval, pass its solution check and join the pool
once approved. It prints every attempt and both variants, so it is also the way to see what the
model on the server laptop makes. With the real model it takes a few minutes; CI runs it
against tests/fake_ollama.py. It deletes everything it made at the end.
"""

import os
import sys
import uuid

import httpx
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.exam_check import CheckFailed, graded, ok, sign_in, step, wait_for
from app.llm import LLMClient
from app.models import Job, JobKind, Problem, Role, Submission, User, Variant
from app.security import hash_password

API_URL = os.environ.get("API_URL", "http://localhost:8000")
COUNT = 2
# A 7B model on a laptop: up to three tries per variant, a minute or two each
TIMEOUT = float(os.environ.get("VARIANT_TIMEOUT", 900))
PROBLEM = {
    "title": "A + B (variant check)",
    "statement": "Read two integers a and b (-1000 <= a, b <= 1000) on one line and print "
    "their sum.",
    "solution": "a, b = map(int, input().split())\nprint(a + b)\n",
    "solution_language": "python",
    "tests": [
        {"input": "2 3\n", "expected_output": "5\n", "sample": True},
        {"input": "10 20\n", "expected_output": "30\n"},
        {"input": "-4 4\n", "expected_output": "0\n"},
    ],
}


def show(variant: dict) -> None:
    print(f"\n  V{variant['number']}: {variant['title']}")
    print("  " + variant["statement"].replace("\n", "\n  "))
    size = variant["size"]
    print(f"  solution ({size['tokens']} tokens, complexity {size['complexity']}):")
    print("    " + variant["solution"].strip().replace("\n", "\n    "))
    samples = sum(test["sample"] for test in variant["tests"])
    print(f"  {len(variant['tests'])} tests, {samples} shown to students\n")


def run(teacher: httpx.Client) -> None:
    problem = ok(teacher.post("/api/problems", json=PROBLEM), 201)
    path = f"/api/problems/{problem['id']}"
    wait_for(
        "the original's solution check",
        lambda: graded(ok(teacher.get(path))["variants"][0]["check"]),
    )
    ok(teacher.post(f"{path}/variants/generate", json={"count": COUNT}), 202)
    step(f"asked for {COUNT} variants of A + B")

    def finished() -> dict | None:
        progress = ok(teacher.get(f"{path}/generation"))
        return progress if progress["queued"] == progress["running"] == 0 else None

    progress = wait_for("the variants", finished, timeout=TIMEOUT)
    for number, attempt in enumerate(reversed(progress["attempts"]), start=1):
        outcome = "kept" if attempt["accepted"] else f"rejected: {attempt['reason']}"
        print(f"  attempt {number} ({attempt['seconds']:.0f} s): {outcome}")
    if progress["failed"]:
        reasons = "; ".join(job["error"] for job in progress["failed"])
        raise CheckFailed(f"Not every variant could be made: {reasons}")

    made = ok(teacher.get(path))["variants"][1:]
    if len(made) != COUNT or any(variant["approved"] for variant in made):
        raise CheckFailed(f"Expected {COUNT} variants waiting for approval: {made}")
    for variant in made:
        show(variant)
    step(f"{COUNT} variants made, both waiting for the teacher")

    def checked() -> list | None:
        variants = ok(teacher.get(path))["variants"][1:]
        return variants if all(graded(variant["check"]) for variant in variants) else None

    for variant in wait_for("the variants' solution checks", checked):
        if variant["check"]["status"] != "passed":
            raise CheckFailed(f"V{variant['number']}'s solution check failed: {variant}")
        ok(teacher.patch(f"{path}/variants/{variant['id']}", json={"approved": True}))
    [summary] = [p for p in ok(teacher.get("/api/problems")) if p["id"] == problem["id"]]
    if (summary["pool"], summary["waiting"]) != (COUNT + 1, 0):
        raise CheckFailed(
            f"After approval all {COUNT + 1} versions should be in the pool: {summary}"
        )
    step(f"both passed their solution checks; approved, the pool has {COUNT + 1} versions")


def main() -> int:
    llm = LLMClient()
    state = llm.status()
    if state != "ok":
        problem = "isn't running" if state == "down" else f"doesn't have {llm.model}"
        print(f"Ollama {problem}. Start it (or `ollama pull {llm.model}`) and try again.")
        return 1
    tag = uuid.uuid4().hex[:8]
    password = uuid.uuid4().hex
    with SessionLocal() as db:
        teacher = User(
            name="Variant check",
            email=f"variant-check-{tag}@example.com",
            role=Role.teacher,
            password_hash=hash_password(password),
        )
        db.add(teacher)
        db.commit()
        try:
            print(f"Checking variant generation with {llm.model} through {API_URL}")
            run(sign_in(teacher.email, password))
            print("Variant check passed.")
            return 0
        except (CheckFailed, httpx.HTTPError) as error:
            print(f"FAILED: {error}")
            return 1
        finally:
            problems = select(Problem.id).where(Problem.created_by == teacher.id)
            checks = select(Submission.id).join(Variant).where(Variant.problem_id.in_(problems))
            db.execute(delete(Job).where(Job.kind == JobKind.grade, Job.subject_id.in_(checks)))
            db.execute(
                delete(Job).where(
                    Job.kind == JobKind.generate_variant, Job.subject_id.in_(problems)
                )
            )
            for problem in db.scalars(select(Problem).where(Problem.created_by == teacher.id)):
                db.delete(problem)
            db.delete(teacher)
            db.commit()


if __name__ == "__main__":
    sys.exit(main())
