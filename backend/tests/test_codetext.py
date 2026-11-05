import pytest

from app.codetext import normalize


@pytest.mark.parametrize(
    ("language", "code", "expected"),
    [
        ("cpp", "int a; // count\nint b; /* two */ int c;\n", "int a;\nint b;   int c;\n"),
        (
            "java",
            'String s = "// kept"; char c = \'"\'; // gone\n',
            'String s = "// kept"; char c = \'"\';\n',
        ),
        ("c", "/* header\n   comment */\nint main() {}\n", "int main() {}\n"),
        ("python", "x = '# kept'  # gone\n# whole line\ny = 1\n", "x = '# kept'\n\ny = 1\n"),
        ("python", "def f(:\n    return 1  # broken code\n", "def f(:\n    return 1\n"),
        (
            "python",
            "\tif x:\r\n\t\ty = 2   \r\n\n\n\nprint(y)\n\n",
            "    if x:\n        y = 2\n\nprint(y)\n",
        ),
        ("sql", "SELECT 1;  \n\n\n-- stays\n", "SELECT 1;\n\n-- stays\n"),
    ],
)
def test_normalize(language, code, expected):
    assert normalize(code, language) == expected
    assert normalize(expected, language) == expected  # cleaning twice changes nothing


def test_an_unclosed_comment_ends_the_code():
    assert normalize("int x; /* never closed\nint y;", "cpp") == "int x;\n"
