#!/bin/bash
# File: examples/00_run_all.sh
# Re-execute every example notebook in place (refreshes outputs).

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
    cat <<EOF
Usage: $(basename "$0") [-h]

Re-execute every example notebook in place using the active Python environment.

Options:
  -h, --help    Show this help message and exit
EOF
}

case "${1:-}" in
-h | --help)
    usage
    exit 0
    ;;
esac

kernel_dir="$(mktemp -d)"
trap 'rm -rf -- "$kernel_dir"' EXIT
kernel_name=scitex-stats-examples
export JUPYTER_PATH="$kernel_dir/share/jupyter${JUPYTER_PATH:+:$JUPYTER_PATH}"
python -m ipykernel install --prefix "$kernel_dir" --name "$kernel_name" >/dev/null

echo "=== SciTeX Stats Examples ==="
echo

for nb in "$SCRIPT_DIR"/[0-9][0-9]_*.ipynb; do
    [ -f "$nb" ] || continue
    echo "--- Executing: $(basename "$nb") ---"
    python -m nbconvert --to notebook --execute --inplace \
        --ExecutePreprocessor.kernel_name="$kernel_name" \
        --ExecutePreprocessor.startup_timeout=120 "$nb"
    echo
done

echo "=== All notebooks executed ==="
