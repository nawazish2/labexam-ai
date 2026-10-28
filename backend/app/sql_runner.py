"""Runs a student's SQL inside the sandbox, with Python's built-in sqlite3.

The sandbox copies this file in next to main.sql (the student's query) and runs it with the
test's input on stdin: the SQL that creates the tables and fills them. Each test is its own
fresh database in memory. The rows of every statement that returns rows are printed one per
line, values separated by " | ", NULL as NULL, so they compare like any program's output.

Without an ORDER BY a database may return rows in any order, so then they are sorted: a
correct query never fails over row order. It is the same for the teacher's solution, whose
output is the expected one.

Only the standard library: this runs inside the sandbox, not in the backend."""

import re
import sqlite3
import sys

ORDER_BY = re.compile(r"\border\s+by\b", re.IGNORECASE)
# Strings and comments, removed before looking for ORDER BY
NOISE = re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|--[^\n]*|/\*[\s\S]*?\*/")
INNERMOST = re.compile(r"\([^()]*\)")


def ordered(statement: str) -> bool:
    """Whether the statement orders its own rows: an ORDER BY in a subquery or a window
    function, inside brackets, says nothing about the order of the result."""
    text = NOISE.sub(" ", statement)
    while True:  # brackets removed from the innermost out, so only the outer query is left
        text, removed = INNERMOST.subn(" ", text)
        if not removed:
            return bool(ORDER_BY.search(text))


def statements(script: str) -> list[str]:
    """The script cut into whole statements, where sqlite3 itself says one ends."""
    found, current = [], ""
    for part in script.split(";"):
        current += part + ";"
        if sqlite3.complete_statement(current):
            found.append(current.strip())
            current = ""
    if current.strip(" \t\r\n;"):
        found.append(current.strip().rstrip(";"))  # the last statement may lack its ;
    return [statement for statement in found if statement.strip(" \t\r\n;")]


def cell(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, float):
        # 2.0 prints as 2, and float noise like 0.30000000000000004 is rounded away
        return f"{value:.6f}".rstrip("0").rstrip(".") if value != int(value) else str(int(value))
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


def run(setup: str, query: str) -> list[str]:
    """The printed lines. A mistake in the query raises sqlite3.Error."""
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(setup)
    except sqlite3.Error as error:
        # The test's own database is broken: the teacher's mistake, not the student's
        raise SystemExit(f"The test's database script failed: {error}") from error
    lines = []
    for statement in statements(query):
        cursor = db.execute(statement)
        if cursor.description is None:
            continue
        rows = [" | ".join(cell(value) for value in row) for row in cursor.fetchall()]
        if not ordered(statement):
            rows.sort()
        lines += rows
    db.close()
    return lines


def main() -> int:
    with open("main.sql", encoding="utf-8") as file:
        query = file.read()
    try:
        lines = run(sys.stdin.read(), query)
    except sqlite3.Error as error:
        print(f"SQL error: {error}", file=sys.stderr)
        return 1
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
