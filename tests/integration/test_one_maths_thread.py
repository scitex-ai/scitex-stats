"""The tests, and the programs they start, use one maths thread each."""

import os
import subprocess
import sys

import pytest

COUNT = (
    "import numpy, scipy.linalg; from threadpoolctl import threadpool_info; "
    "print(max(i['num_threads'] for i in threadpool_info()))"
)


@pytest.mark.skipif(
    os.environ.get("OPENBLAS_NUM_THREADS") != "1",
    reason="the caller chose another number of threads",
)
def test_a_program_started_by_a_test_uses_one_maths_thread():
    # Arrange
    pytest.importorskip("threadpoolctl")
    # Act
    result = subprocess.run(
        [sys.executable, "-c", COUNT], capture_output=True, text=True, check=True
    )
    # Assert
    assert result.stdout.strip() == "1"
