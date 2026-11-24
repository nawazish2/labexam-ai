"""The demo's copier (app/demo.py): a renamed copy of every Python version still prints what
the original prints, so the copy passes the same hidden tests and only the copy check and the
viva can tell."""

import pytest

from app.demo import renamed
from app.practicals import expected_output, papers

VERSIONS = [
    version
    for paper in papers()
    for question in paper.questions
    if question.language == "python"
    for version in question.versions
]


@pytest.mark.parametrize("version", VERSIONS, ids=lambda version: version.title)
def test_a_renamed_copy_prints_the_same(version):
    copy = renamed(version.solution)
    assert copy != version.solution
    for stdin in version.inputs:
        assert expected_output("python", copy, stdin) == expected_output(
            "python", version.solution, stdin
        )


def test_names_change_but_attributes_and_keywords_do_not():
    code = "def area(w, h=1):\n    return w * h\n\nn = int(input())\nprint(area(n, h=2), n.real)\n"
    assert renamed(code) == (
        "# my solution\ndef my_area(my_w, h=1):\n    return my_w * h\n\n"
        "size = int(input())\nprint(my_area(size, h=2), size.real)\n"
    )
