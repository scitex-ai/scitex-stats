"""Run the public Sphinx Python examples in fresh namespaces."""

import os
import re
from pathlib import Path
from textwrap import dedent

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs" / "sphinx"
PYTHON_BLOCK = re.compile(r"(?m)^\.\. code-block:: python\n\n((?:   [^\n]*\n|\n)+)")


def _python_examples():
    for page in sorted(DOCS.glob("*.rst")):
        source = page.read_text(encoding="utf-8")
        for number, match in enumerate(PYTHON_BLOCK.finditer(source), 1):
            example = "\n" * source.count("\n", 0, match.start(1)) + dedent(match[1])
            yield pytest.param(example, page, id=f"{page.stem}-{number}")


@pytest.mark.parametrize(("example", "page"), list(_python_examples()))
def test_sphinx_python_example_runs_on_its_own(example, page, tmp_path):
    # Arrange
    namespace = {}
    original_dir = Path.cwd()
    # Act
    os.chdir(tmp_path)
    try:
        exec(compile(example, str(page), "exec"), namespace)  # noqa: S102
    finally:
        os.chdir(original_dir)
    # Assert
    assert namespace.keys() - {"__builtins__"}
