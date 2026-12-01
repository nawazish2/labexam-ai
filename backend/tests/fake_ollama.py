"""A stand-in for Ollama, for the end-to-end checks where no real model can run (CI):

    python3 tests/fake_ollama.py   # listens on port 11434, like Ollama

It answers /api/chat from the request alone, so any number of runs give the same results.
Asked for variant ideas, it lists three. Asked for a variant, it first gives one whose
brute-force solution disagrees with its solution, which the checks must reject, then a
different good variant each time. Asked for viva questions, it asks about an
A + B program; asked to score a viva answer, it gives 2. Standard library only, so it runs on
the CI machine without the backend's packages.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "qwen2.5-coder:7b"


def tests(rows, answer):
    return [
        {"input": " ".join(map(str, row)), "expected_output": f"{answer(row)}\n"} for row in rows
    ]


THREES = [(1, 2, 3), (0, 0, 0), (-1, -2, -3), (5, 5, 5), (9, -9, 1), (100, 200, 300), (7, 8, 9)]
TWOS = [(1, 2), (0, 5), (-3, 4), (10, 10), (-7, -8), (1000, 1000), (6, 7), (2, -1)]
GOOD = [
    {
        "title": "Sum of three",
        "statement": "Three integers x, y and z (each between -1000 and 1000) are given on one "
        "line. Output their total.",
        "solution": "x, y, z = map(int, input().split())\nprint(x + y + z)\n",
        "check": "print(sum(int(part) for part in input().split()))\n",
        "tests": tests([*THREES, (-1000, 1000, 0)], sum),
    },
    {
        "title": "Largest of three",
        "statement": "You get three whole numbers on a single line, all in the range -1000 to "
        "1000. Print whichever one is biggest.",
        "solution": "x, y, z = map(int, input().split())\nprint(max(x, y, z))\n",
        "check": "print(sorted(int(part) for part in input().split())[-1])\n",
        "tests": tests([*THREES, (-5, -9, -7)], max),
    },
    {
        "title": "Product of two",
        "statement": "Given a and b (-1000 <= a, b <= 1000) separated by a space, write a * b.",
        "solution": "a, b = map(int, input().split())\nprint(a * b)\n",
        "check": "a, b = input().split()\nprint(int(a) * int(b))\n",
        "tests": tests(TWOS, lambda row: row[0] * row[1]),
    },
]
WRONG = json.loads(json.dumps(GOOD[0]))
WRONG["check"] = "x, y, z = map(int, input().split())\nprint(x + y)\n"
IDEAS = ["Print the sum of three numbers", "Print the largest of three", "Print a times b"]


VIVA_QUESTIONS = {
    "explain": {
        "question": "Why do you call split() on the input?",
        "answer": "Both numbers are on one line, so split() separates them.",
    },
    "modify": {
        "question": "How would you change your code to add three numbers?",
        "answer": "Read a third value from the split line and add it too.",
    },
    "predict": {"question": "What does your program print for 7 8?", "input": "7 8"},
}


def answer(prompt: str) -> dict:
    if "rejected because" not in prompt and "already exist" not in prompt:
        return WRONG
    unused = [variant for variant in GOOD if f"- {variant['title']}:" not in prompt]
    return unused[0] if unused else GOOD[0]


class Ollama(BaseHTTPRequestHandler):
    def send(self, body: dict, status: int = 200) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self.send({"models": [{"name": MODEL}]})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if body.get("model") != MODEL:
            self.send({"error": f"model '{body.get('model')}' not found"}, 404)
            return
        wanted = body["format"]["required"]
        if wanted == ["explain", "modify", "predict"]:
            reply = VIVA_QUESTIONS
        elif wanted == ["ideas"]:
            reply = {"ideas": IDEAS}
        elif wanted == ["score", "reason"]:
            reply = {"score": 2, "reason": "You explained your own code clearly and specifically."}
        else:
            reply = answer(body["messages"][-1]["content"])
        self.send({"message": {"role": "assistant", "content": json.dumps(reply)}})

    def log_message(self, format, *args) -> None:
        pass  # the health check asks every few seconds


if __name__ == "__main__":
    print(f"Fake Ollama with {MODEL} on port 11434", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 11434), Ollama).serve_forever()
