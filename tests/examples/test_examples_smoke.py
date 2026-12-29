"""Exercise the README's notebook runner on a disposable checkout copy."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def test_runner_rejects_unexpected_arguments(tmp_path):
    # Arrange
    runner = tmp_path / "00_run_all.sh"
    shutil.copyfile(EXAMPLES / runner.name, runner)
    # Act
    result = subprocess.run(
        ["bash", str(runner), "--unexpected"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    # Assert
    assert result.returncode == 2


def test_runner_executes_every_example_notebook(tmp_path):
    # Arrange
    runner = tmp_path / "00_run_all.sh"
    shutil.copyfile(EXAMPLES / runner.name, runner)
    notebooks = sorted(EXAMPLES.glob("[0-9][0-9]_*.ipynb"))
    expected = {}
    for notebook in notebooks:
        content = json.loads(notebook.read_text(encoding="utf-8"))
        code_cells = [cell for cell in content["cells"] if cell["cell_type"] == "code"]
        for cell in code_cells:
            cell.update(execution_count=None, outputs=[])
        (tmp_path / notebook.name).write_text(json.dumps(content), encoding="utf-8")
        expected[notebook.name] = list(range(1, len(code_cells) + 1))

    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(
        [str(Path(sys.executable).parent), env.get("PATH", os.defpath)]
    )

    # Act
    subprocess.run(
        ["bash", str(runner)], env=env, check=True, timeout=180 * len(notebooks)
    )
    actual = {}
    for notebook in notebooks:
        content = json.loads((tmp_path / notebook.name).read_text(encoding="utf-8"))
        actual[notebook.name] = [
            cell["execution_count"]
            for cell in content["cells"]
            if cell["cell_type"] == "code"
        ]

    # Assert
    assert actual == expected
