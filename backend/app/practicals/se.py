"""Software Engineering lab: a unit under test with its decision rules, test-case design
(boundary values and equivalence classes), and software metrics (cyclomatic complexity, lines of
code, function points)."""

import random

from app.practicals import Paper, Question, Version


def cases(seed: int, count: int, make) -> str:
    rng = random.Random(seed)
    return f"{count}\n" + "".join(make(rng) + "\n" for _ in range(count))


UNIT = Question(
    title="Unit under test",
    checker="close",
    tolerance=0.01,
    fallbacks=[
        (
            "Which inputs would you pick to test your function, and why those?",
            "Names boundary and invalid inputs, such as the limits, just inside and just outside, "
            "and one value from each class of output.",
        ),
        (
            "Point to each decision in your code. How many test cases cover every branch?",
            "Counts the decisions and gives at least one input for each outcome of each.",
        ),
    ],
    versions=[
        Version(
            title="Triangle classification",
            statement=(
                "Write a function classify(a, b, c) for the classic triangle problem. Each side "
                'must be from 1 to 200; otherwise the answer is "Out of range". Sides that '
                "break the triangle inequality (one side at least the sum of the other two) give "
                '"Not a triangle"; otherwise "Equilateral", "Isosceles" or "Scalene".\n\n'
                "Input: the first line has n (1 ≤ n ≤ 100); then n lines, each three whole "
                "numbers a b c.\n\n"
                "Output: one line per case with the answer."
            ),
            solution="""def classify(a, b, c):
    if not all(1 <= x <= 200 for x in (a, b, c)):
        return "Out of range"
    if a >= b + c or b >= a + c or c >= a + b:
        return "Not a triangle"
    if a == b == c:
        return "Equilateral"
    if a == b or b == c or a == c:
        return "Isosceles"
    return "Scalene"


for _ in range(int(input())):
    print(classify(*map(int, input().split())))
""",
            inputs=[
                "4\n5 5 5\n5 5 3\n3 4 5\n1 2 3\n",
                "1\n0 5 5\n",
                "3\n200 200 200\n201 1 1\n100 100 1\n",
                cases(
                    1001,
                    20,
                    lambda r: (
                        f"{r.choice([r.randint(20, 60), r.randint(-2, 205)])} {r.randint(20, 60)} {r.randint(20, 60)}"
                    ),
                ),
                cases(
                    1002,
                    40,
                    lambda r: " ".join(
                        str(r.choice([r.randint(1, 10), 1, 200, 100])) for _ in range(3)
                    ),
                ),
            ],
            viva_inputs=["2\n2 2 3\n1 1 2\n", "1\n200 1 200\n"],
        ),
        Version(
            title="Next date",
            statement=(
                "Write a function nextDate(day, month, year) for the classic NextDate problem: "
                "the date after the given one, with leap years (divisible by 4, except "
                "centuries not divisible by 400). The year must be from 1900 to 2100 and the "
                'date must exist; otherwise the answer is "Invalid date".\n\n'
                "Input: the first line has n (1 ≤ n ≤ 100); then n lines, each day month year.\n\n"
                "Output: one line per case: the next date as dd mm yyyy (two-digit day and month) "
                'or "Invalid date".'
            ),
            solution="""def leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def days_in(m, y):
    return [31, 29 if leap(y) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]


def next_date(d, m, y):
    if not (1900 <= y <= 2100 and 1 <= m <= 12 and 1 <= d <= days_in(m, y)):
        return "Invalid date"
    d += 1
    if d > days_in(m, y):
        d, m = 1, m + 1
        if m > 12:
            m, y = 1, y + 1
    if y > 2100:
        return "Invalid date"
    return f"{d:02d} {m:02d} {y}"


for _ in range(int(input())):
    print(next_date(*map(int, input().split())))
""",
            inputs=[
                "3\n15 8 2024\n28 2 2023\n31 12 1999\n",
                "1\n29 2 2023\n",
                "4\n28 2 1900\n29 2 2000\n31 12 2100\n30 4 2050\n",
                cases(
                    1011,
                    20,
                    lambda r: f"{r.randint(0, 32)} {r.randint(0, 13)} {r.randint(1899, 2101)}",
                ),
                cases(
                    1012,
                    30,
                    lambda r: (
                        f"{r.choice([28, 29, 30, 31, 1])} {r.randint(1, 12)} {r.choice([1900, 2000, 2024, 2023, 2100, 1996])}"
                    ),
                ),
            ],
            viva_inputs=["2\n31 1 2024\n29 2 2024\n", "1\n30 2 2024\n"],
        ),
        Version(
            title="Grade from marks",
            statement=(
                "Write a function grade(marks) for the university grading rules: O for 90 to "
                "100, A+ for 80 to 89, A for 70 to 79, B+ for 60 to 69, B for 50 to 59, C for 40 "
                'to 49 and F below 40. Marks outside 0 to 100 give "Invalid".\n\n'
                "Input: the first line has n (1 ≤ n ≤ 100); then n lines, each a whole number of "
                "marks.\n\n"
                "Output: one line per case with the grade."
            ),
            solution="""def grade(marks):
    if marks < 0 or marks > 100:
        return "Invalid"
    for limit, letter in ((90, "O"), (80, "A+"), (70, "A"), (60, "B+"), (50, "B"), (40, "C")):
        if marks >= limit:
            return letter
    return "F"


for _ in range(int(input())):
    print(grade(int(input())))
""",
            inputs=[
                "4\n95\n80\n39\n101\n",
                "1\n0\n",
                "7\n100\n90\n89\n40\n-1\n50\n49\n",
                cases(1021, 25, lambda r: str(r.randint(-10, 110))),
                cases(
                    1022,
                    40,
                    lambda r: str(
                        r.choice([0, 39, 40, 49, 50, 59, 60, 69, 70, 79, 80, 89, 90, 100, 101, -1])
                    ),
                ),
            ],
            viva_inputs=["2\n69\n70\n", "1\n100\n"],
        ),
        Version(
            title="Electricity bill",
            statement=(
                "Write a function bill(units) for an electricity board's slabs: the first 100 "
                "units cost 5.00 each, the next 100 cost 7.50 each, and every unit above 200 "
                "costs 10.00; a fixed charge of 50.00 is added to every bill. Negative units "
                'give "Invalid".\n\n'
                "Input: the first line has n (1 ≤ n ≤ 100); then n lines, each a whole number of "
                "units.\n\n"
                'Output: one line per case: the bill to two decimals, or "Invalid".'
            ),
            solution="""def bill(units):
    if units < 0:
        return "Invalid"
    amount = 50 + 5 * min(units, 100) + 7.5 * min(max(units - 100, 0), 100) + 10 * max(units - 200, 0)
    return f"{amount:.2f}"


for _ in range(int(input())):
    print(bill(int(input())))
""",
            inputs=[
                "4\n50\n150\n250\n-5\n",
                "1\n0\n",
                "6\n100\n101\n199\n200\n201\n1\n",
                cases(1031, 25, lambda r: str(r.randint(-20, 600))),
                cases(1032, 30, lambda r: str(r.choice([99, 100, 101, 199, 200, 201, 0, 1, 1000]))),
            ],
            viva_inputs=["2\n120\n210\n", "1\n100\n"],
        ),
        Version(
            title="Commission problem",
            statement=(
                "Write a function for the classic commission problem. A salesperson sells locks "
                "at 45, stocks at 30 and barrels at 25 each, at most 70 locks, 80 stocks and 90 "
                "barrels a month, and at least one of each. Commission is 10% of sales up to "
                "1000, 15% of the next 800 and 20% of anything above 1800. Counts outside the "
                'limits give "Invalid".\n\n'
                "Input: the first line has n (1 ≤ n ≤ 100); then n lines, each the locks, stocks "
                "and barrels sold.\n\n"
                "Output: one line per case: the sales and the commission, both to two decimals "
                'and separated by a space, or "Invalid".'
            ),
            solution="""def commission(locks, stocks, barrels):
    if not (1 <= locks <= 70 and 1 <= stocks <= 80 and 1 <= barrels <= 90):
        return "Invalid"
    sales = 45 * locks + 30 * stocks + 25 * barrels
    if sales > 1800:
        amount = 0.10 * 1000 + 0.15 * 800 + 0.20 * (sales - 1800)
    elif sales > 1000:
        amount = 0.10 * 1000 + 0.15 * (sales - 1000)
    else:
        amount = 0.10 * sales
    return f"{sales:.2f} {amount:.2f}"


for _ in range(int(input())):
    print(commission(*map(int, input().split())))
""",
            inputs=[
                "3\n10 10 10\n1 1 1\n20 20 20\n",
                "1\n0 5 5\n",
                "4\n70 80 90\n71 1 1\n1 81 1\n10 10 9\n",
                cases(
                    1041, 25, lambda r: f"{r.randint(0, 72)} {r.randint(1, 82)} {r.randint(1, 92)}"
                ),
                cases(
                    1042, 30, lambda r: f"{r.randint(1, 30)} {r.randint(1, 30)} {r.randint(1, 30)}"
                ),
            ],
            viva_inputs=["1\n5 5 5\n", "1\n18 18 18\n"],
        ),
    ],
)


def ranges(seed: int, count: int, low: int = 1, high: int = 100) -> str:
    rng = random.Random(seed)
    lines = []
    for _ in range(count):
        a = rng.randint(low, high)
        lines.append(f"{a} {a + rng.randint(4, 60)}")
    return f"{count}\n" + "\n".join(lines) + "\n"


VARIABLES = (
    "Input: the first line has n, the number of input variables; then n lines, each the "
    "minimum and maximum of one variable (whole numbers, maximum − minimum ≥ 4). The nominal "
    "value of a variable is (minimum + maximum) / 2, rounded down."
)

TEST_DESIGN = Question(
    title="Test-case design",
    fallbacks=[
        (
            "Why do testers pick values at and next to the boundaries?",
            "Mistakes cluster at the edges, such as < written for <=, and these values catch them.",
        ),
        (
            "How many test cases does your method give for n variables, and why?",
            "Gives the formula (4n + 1, 6n + 1, 5^n or 7^n) and where each part comes from.",
        ),
    ],
    versions=[
        Version(
            title="Boundary value analysis",
            statement=(
                "Generate the boundary value test cases for a program with n inputs: hold every "
                "variable at its nominal value except one, which takes min, min+1, max−1 and "
                "max in turn; do this for each variable in order, then add one case with every "
                "variable nominal (4n + 1 cases).\n\n"
                + VARIABLES
                + "\n\nOutput: the number of test cases on the first line, then each case on its "
                "own line, the n values separated by spaces, in the order described."
            ),
            solution="""n = int(input())
limits = [tuple(map(int, input().split())) for _ in range(n)]
nominal = [(lo + hi) // 2 for lo, hi in limits]
tests = []
for i, (lo, hi) in enumerate(limits):
    for value in (lo, lo + 1, hi - 1, hi):
        case = nominal[:]
        case[i] = value
        tests.append(case)
tests.append(nominal)
print(len(tests))
for case in tests:
    print(*case)
""",
            inputs=[
                "2\n1 100\n1 100\n",
                "1\n0 4\n",
                "3\n1 200\n1 200\n1 200\n",
                ranges(1101, 3),
                ranges(1102, 5, -50, 50),
            ],
            viva_inputs=["1\n10 20\n", "2\n0 10\n5 9\n"],
        ),
        Version(
            title="Robustness testing",
            statement=(
                "Generate the robustness test cases for a program with n inputs: like boundary "
                "value analysis, but the varied variable takes min−1, min, min+1, max−1, max "
                "and max+1 in turn while the others stay nominal; do this for each variable in "
                "order, then add one case with every variable nominal (6n + 1 cases).\n\n"
                + VARIABLES
                + "\n\nOutput: the number of test cases on the first line, then each case on its "
                "own line, the n values separated by spaces, in the order described."
            ),
            solution="""n = int(input())
limits = [tuple(map(int, input().split())) for _ in range(n)]
nominal = [(lo + hi) // 2 for lo, hi in limits]
tests = []
for i, (lo, hi) in enumerate(limits):
    for value in (lo - 1, lo, lo + 1, hi - 1, hi, hi + 1):
        case = nominal[:]
        case[i] = value
        tests.append(case)
tests.append(nominal)
print(len(tests))
for case in tests:
    print(*case)
""",
            inputs=[
                "2\n1 100\n1 100\n",
                "1\n0 4\n",
                "3\n1 200\n1 200\n1 200\n",
                ranges(1111, 3),
                ranges(1112, 4, -50, 50),
            ],
            viva_inputs=["1\n10 20\n", "2\n0 10\n5 9\n"],
        ),
        Version(
            title="Worst-case boundary testing",
            statement=(
                "Generate the worst-case boundary test cases for a program with n inputs (n ≤ 3): "
                "every combination of the five values min, min+1, nominal, max−1 and max over "
                "all the variables (5^n cases). List them with the first variable changing "
                "slowest, each variable going through its values in that order.\n\n"
                + VARIABLES
                + "\n\nOutput: the number of test cases on the first line, then each case on its "
                "own line, the n values separated by spaces."
            ),
            solution="""from itertools import product

n = int(input())
limits = [tuple(map(int, input().split())) for _ in range(n)]
values = [(lo, lo + 1, (lo + hi) // 2, hi - 1, hi) for lo, hi in limits]
tests = list(product(*values))
print(len(tests))
for case in tests:
    print(*case)
""",
            inputs=[
                "2\n1 100\n1 100\n",
                "1\n0 4\n",
                "3\n1 12\n1 31\n1900 2025\n",
                ranges(1121, 2),
                ranges(1122, 3, -50, 50),
            ],
            viva_inputs=["1\n10 20\n", "2\n0 10\n5 9\n"],
        ),
        Version(
            title="Equivalence classes",
            statement=(
                "An input is valid from a minimum to a maximum, so it has three equivalence "
                "classes: invalid-low (below the minimum), valid, and invalid-high (above the "
                "maximum). Put each test value in its class, then say whether the tests cover "
                "all three classes (weak normal and robust coverage).\n\n"
                "Input: the first line has the minimum and maximum; the second line q (1 ≤ q ≤ "
                "100); the third line q test values.\n\n"
                'Output: one line per value, "VALUE CLASS" with the class written as '
                'invalid-low, valid or invalid-high; then "All classes covered: YES" or '
                '"All classes covered: NO".'
            ),
            solution="""lo, hi = map(int, input().split())
input()
seen = set()
for value in map(int, input().split()):
    kind = "invalid-low" if value < lo else "invalid-high" if value > hi else "valid"
    seen.add(kind)
    print(value, kind)
print("All classes covered:", "YES" if len(seen) == 3 else "NO")
""",
            inputs=[
                "1 100\n4\n0 1 100 101\n",
                "18 60\n1\n30\n",
                "0 0\n3\n-1 0 1\n",
                "1 31\n10\n"
                + " ".join(str(random.Random(1131 + i).randint(-5, 40)) for i in range(10))
                + "\n",
                "-50 50\n30\n"
                + " ".join(str(random.Random(1132 + i).randint(-49, 49)) for i in range(30))
                + "\n",
            ],
            viva_inputs=["10 20\n3\n9 15 21\n", "1 5\n2\n1 5\n"],
        ),
        Version(
            title="Robust worst-case testing",
            statement=(
                "Generate the robust worst-case test cases for a program with n inputs (n ≤ 2): "
                "every combination of the seven values min−1, min, min+1, nominal, max−1, max "
                "and max+1 over all the variables (7^n cases). List them with the first variable "
                "changing slowest, each variable going through its values in that order.\n\n"
                + VARIABLES
                + "\n\nOutput: the number of test cases on the first line, then each case on its "
                "own line, the n values separated by spaces."
            ),
            solution="""from itertools import product

n = int(input())
limits = [tuple(map(int, input().split())) for _ in range(n)]
values = [(lo - 1, lo, lo + 1, (lo + hi) // 2, hi - 1, hi, hi + 1) for lo, hi in limits]
tests = list(product(*values))
print(len(tests))
for case in tests:
    print(*case)
""",
            inputs=[
                "2\n1 100\n1 100\n",
                "1\n0 4\n",
                "2\n1 12\n1900 2025\n",
                ranges(1141, 1),
                ranges(1142, 2, -50, 50),
            ],
            viva_inputs=["1\n10 20\n", "2\n0 10\n5 9\n"],
        ),
    ],
)


def flow_graph(seed: int, nodes: int, extra: int, parts: int = 1) -> str:
    """A control flow graph: a chain per part (entry to exit) plus extra branches and loops."""
    rng = random.Random(seed)
    edges, start = set(), 1
    size = nodes // parts
    for p in range(parts):
        end = nodes if p == parts - 1 else start + size - 1
        for v in range(start, end):
            edges.add((v, v + 1))
        for _ in range(extra):
            u, v = rng.randint(start, end), rng.randint(start, end)
            if u != v:
                edges.add((u, v))
        start = end + 1
    lines = [
        f"{nodes} {len(edges)}",
        *(f"{u} {v}" for u, v in sorted(edges, key=lambda _: rng.random())),
    ]
    return "\n".join(lines) + "\n"


def dag(seed: int, nodes: int, extra: int) -> str:
    """A flow graph with branches but no loops, entry 1 and exit n."""
    rng = random.Random(seed)
    edges = {(v, v + 1) for v in range(1, nodes)}
    for _ in range(extra):
        u, v = sorted(rng.sample(range(1, nodes + 1), 2))
        edges.add((u, v))
    lines = [
        f"{nodes} {len(edges)}",
        *(f"{u} {v}" for u, v in sorted(edges, key=lambda _: rng.random())),
    ]
    return "\n".join(lines) + "\n"


GRAPH_INPUT = (
    "Input: the first line has n and e, the number of nodes (numbered 1 to n, n ≤ 30) and "
    "edges of the program's control flow graph; then e lines, each a directed edge u v."
)

METRICS = Question(
    title="Software metrics",
    checker="close",
    tolerance=0.01,
    fallbacks=[
        (
            "What does the number your program prints tell a developer or a tester?",
            "For example cyclomatic complexity is the number of independent paths, so the least "
            "number of tests for full branch coverage; size metrics feed effort estimates.",
        ),
        (
            "Walk me through how your code works the number out on a small example.",
            "Traces the input, the counting and the formula step by step.",
        ),
    ],
    versions=[
        Version(
            title="Cyclomatic complexity",
            statement=(
                "Work out McCabe's cyclomatic complexity of a program from its control flow "
                "graph in two ways: V(G) = E − N + 2, and V(G) = D + 1 where D is the number of "
                "binary decisions: a node with k > 1 outgoing edges counts as k − 1 decisions. "
                "The graph is connected and only the exit node has no outgoing edge.\n\n"
                + GRAPH_INPUT
                + '\n\nOutput: "V(G) = x" from the edges and nodes, then "Decisions: d", '
                'then "V(G) = y" from the decisions.'
            ),
            solution="""n, e = map(int, input().split())
out = [0] * (n + 1)
for _ in range(e):
    u, v = map(int, input().split())
    out[u] += 1
decisions = sum(d - 1 for d in out if d > 1)
print(f"V(G) = {e - n + 2}")
print(f"Decisions: {decisions}")
print(f"V(G) = {decisions + 1}")
""",
            inputs=[
                "6 7\n1 2\n2 3\n2 4\n3 5\n4 5\n5 6\n5 2\n",
                "2 1\n1 2\n",
                "4 4\n1 2\n1 3\n2 4\n3 4\n",
                dag(1201, 8, 3),
                dag(1202, 15, 7),
                dag(1203, 25, 12),
            ],
            viva_inputs=["3 3\n1 2\n2 3\n1 3\n", "4 5\n1 2\n2 3\n3 2\n3 4\n1 4\n"],
        ),
        Version(
            title="Complexity of several modules",
            statement=(
                "A program's control flow graph may have several separate parts (modules). Find "
                "the number of parts P (treating edges as undirected) and the cyclomatic "
                "complexity V(G) = E − N + 2P.\n\n"
                + GRAPH_INPUT
                + '\n\nOutput: "Parts: P" on the first line, "V(G) = x" on the second.'
            ),
            solution="""n, e = map(int, input().split())
parent = list(range(n + 1))


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


for _ in range(e):
    u, v = map(int, input().split())
    parent[find(u)] = find(v)
parts = len({find(v) for v in range(1, n + 1)})
print(f"Parts: {parts}")
print(f"V(G) = {e - n + 2 * parts}")
""",
            inputs=[
                "6 7\n1 2\n2 3\n2 4\n3 5\n4 5\n5 6\n5 2\n",
                "4 2\n1 2\n3 4\n",
                "1 0\n",
                flow_graph(1211, 10, 3, 2),
                flow_graph(1212, 18, 5, 3),
                flow_graph(1213, 30, 8, 4),
            ],
            viva_inputs=["5 4\n1 2\n2 3\n4 5\n5 4\n", "3 3\n1 2\n2 3\n3 1\n"],
        ),
        Version(
            title="Independent paths",
            statement=(
                "Basis path testing needs the paths of the program. List every path from the "
                "entry node 1 to the exit node n of a control flow graph without loops.\n\n"
                + GRAPH_INPUT
                + " There are no cycles and at most 200 paths.\n\nOutput: the number of paths "
                "on the first line, then each path as its nodes separated by spaces, in "
                "dictionary order of the node lists (compare node by node, as numbers)."
            ),
            solution="""import sys

sys.setrecursionlimit(10000)
n, e = map(int, input().split())
after = {v: [] for v in range(1, n + 1)}
for _ in range(e):
    u, v = map(int, input().split())
    after[u].append(v)
paths = []


def walk(v, path):
    if v == n:
        paths.append(path)
        return
    for w in sorted(after[v]):
        walk(w, path + [w])


walk(1, [1])
print(len(paths))
for path in paths:
    print(*path)
""",
            inputs=[
                "6 7\n1 2\n2 3\n2 4\n3 5\n4 5\n5 6\n1 6\n",
                "2 1\n1 2\n",
                "4 4\n1 2\n1 3\n2 4\n3 4\n",
                dag(1221, 8, 4),
                dag(1222, 12, 6),
                dag(1223, 16, 7),
            ],
            viva_inputs=["3 3\n1 2\n2 3\n1 3\n", "4 5\n1 2\n2 3\n3 4\n1 3\n2 4\n"],
        ),
        Version(
            title="Lines of code",
            statement=(
                "Measure the size of a source file: the total lines, the blank lines (empty or "
                "only spaces), the comment lines (whose first non-space characters are // or #) "
                "and the code lines (all the others).\n\n"
                "Input: the lines of the source file, then a last line END that isn't part of "
                "it.\n\n"
                'Output: four lines: "Total: t", "Blank: b", "Comment: c" and "Code: k".'
            ),
            solution="""total = blank = comment = 0
while True:
    line = input()
    if line == "END":
        break
    total += 1
    text = line.strip()
    if not text:
        blank += 1
    elif text.startswith("//") or text.startswith("#"):
        comment += 1
print(f"Total: {total}")
print(f"Blank: {blank}")
print(f"Comment: {comment}")
print(f"Code: {total - blank - comment}")
""",
            inputs=[
                "// add two numbers\nint add(int a, int b) {\n\n    return a + b;\n}\nEND\n",
                "x = 1\nEND\n",
                "END\n",
                '#include <stdio.h>\n\nint main() {\n    // read n\n    int n;\n    scanf("%d", &n);\n'
                '    \n    # not a comment in C, but counted as one here\n    printf("%d\\n", n * 2); // twice\n'
                "    return 0;\n}\n\n\nEND\n",
                "def area(r):\n    # pi times r squared\n    return 3.14159 * r * r\n\n\n"
                "class Shape:\n    pass\n    # nothing yet\n   \nprint(area(2))  # 12.57\nEND\n",
            ],
            viva_inputs=["// one\n\ncode\nEND\n", "   # indented\nreal code\nEND\n"],
        ),
        Version(
            title="Function points",
            statement=(
                "Estimate size in function points. The unadjusted function points are UFP = "
                "4·EI + 5·EO + 4·EQ + 10·ILF + 7·EIF (average weights for external inputs, "
                "outputs and inquiries, internal logical files and external interface files). "
                "The 14 general system characteristics, each rated 0 to 5, give CAF = 0.65 + 0.01 "
                "× (sum of the ratings), and FP = UFP × CAF.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); then n lines, each with the five "
                "counts EI EO EQ ILF EIF followed by the 14 ratings.\n\n"
                "Output: one line per project: UFP, CAF and FP separated by spaces, CAF and FP to "
                "two decimals."
            ),
            solution="""for _ in range(int(input())):
    values = list(map(int, input().split()))
    ei, eo, eq, ilf, eif = values[:5]
    ufp = 4 * ei + 5 * eo + 4 * eq + 10 * ilf + 7 * eif
    caf = 0.65 + 0.01 * sum(values[5:])
    print(ufp, f"{caf:.2f}", f"{ufp * caf:.2f}")
""",
            inputs=[
                "1\n24 46 8 4 2 3 3 3 3 3 3 3 3 3 3 3 3 3 3\n",
                "1\n0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n",
                "2\n1 1 1 1 1 5 5 5 5 5 5 5 5 5 5 5 5 5 5\n10 5 3 2 1 0 1 2 3 4 5 0 1 2 3 4 5 0 1\n",
                cases(
                    1241,
                    10,
                    lambda r: " ".join(
                        [str(r.randint(0, 60)) for _ in range(5)]
                        + [str(r.randint(0, 5)) for _ in range(14)]
                    ),
                ),
                cases(
                    1242,
                    25,
                    lambda r: " ".join(
                        [str(r.randint(0, 200)) for _ in range(5)]
                        + [str(r.randint(0, 5)) for _ in range(14)]
                    ),
                ),
            ],
            viva_inputs=[
                "1\n10 10 10 10 10 2 2 2 2 2 2 2 2 2 2 2 2 2 2\n",
                "1\n5 0 0 1 0 5 5 5 5 5 5 5 5 5 5 5 5 5 5\n",
            ],
        ),
    ],
)

PAPER = Paper(
    subject="SE",
    title="Software Engineering Lab · Practical exam",
    languages=["cpp", "java", "python"],
    questions=[UNIT, TEST_DESIGN, METRICS],
    duration_minutes=120,
)
