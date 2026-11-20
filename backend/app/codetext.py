"""Puts code in one shape before the AI-code detector reads it, so the model judges what the
program does and how it is built, not its comments or spacing. The detector's training
(detector/labdetect) imports this same file, so the code the model learnt from and the answers
it scores later are cleaned in exactly the same way. Standard library only.

    normalize(code, language)   comments removed, tabs as 4 spaces, no trailing spaces,
                                at most one blank line in a row
"""

import io
import re
import tokenize

C_LIKE = {"c", "cpp", "c++", "java"}


def _strip_c_comments(code: str) -> str:
    """Removes // and /* */ comments, leaving strings and character literals alone."""
    out: list[str] = []
    i, n = 0, len(code)
    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            while i < n and code[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            end = code.find("*/", i + 2)
            block = code[i : (n if end == -1 else end + 2)]
            out.append("\n" * block.count("\n") or " ")
            i = n if end == -1 else end + 2
        elif ch in "\"'":
            j = i + 1
            while j < n and code[j] != ch and code[j] != "\n":
                j += 2 if code[j] == "\\" else 1
            out.append(code[i : j + 1])
            i = j + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _strip_python_comments(code: str) -> str:
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        # Not valid Python: drop a # and what follows unless it sits inside quotes
        return "\n".join(
            re.sub(r"""^((?:[^#'"]|'[^']*'|"[^"]*")*)#.*$""", r"\1", line)
            for line in code.split("\n")
        )
    lines = code.split("\n")
    for token in reversed(tokens):
        if token.type == tokenize.COMMENT:
            row, col = token.start
            lines[row - 1] = lines[row - 1][:col]
    return "\n".join(lines)


def normalize(code: str, language: str) -> str:
    code = code.replace("\r\n", "\n").replace("\r", "\n")
    language = language.lower()
    if language in C_LIKE:
        code = _strip_c_comments(code)
    elif language.startswith("python"):
        code = _strip_python_comments(code)
    kept: list[str] = []
    for line in code.split("\n"):
        line = line.replace("\t", "    ").rstrip()
        if line or (kept and kept[-1]):
            kept.append(line)
    while kept and not kept[-1]:
        kept.pop()
    return "\n".join(kept) + "\n" if kept else ""
