"""Pin the test root without modifying interpreters or caller state.

Subprocess tracing is configured in pyproject.toml through coverage.py's
subprocess patch. The dev extra requires its packaged startup hook and
pytest-cov's compatible integration. Test collection must not install .pth
files or overwrite caller-owned coverage configuration.
"""

import os

# One maths thread per process, also for the demo programs the tests start.
# OpenBLAS otherwise starts one thread per core in every xdist worker: on 32
# cores that is up to 1024 threads, which takes longer and starves whatever
# else runs on the machine. A value set by the caller is kept. This has to
# happen before numpy is imported.
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")
