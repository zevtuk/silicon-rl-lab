#!/usr/bin/env bash
# Local sanity checks that do not require the Python dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m compileall -q src tests

PYTHONPATH=src python3 - <<'PY'
from srl.eval.passk import pass_at_k

assert abs(pass_at_k(4, 2, 2) - 5 / 6) < 1e-12
assert pass_at_k(10, 0, 1) == 0.0
assert pass_at_k(10, 10, 1) == 1.0
assert abs(pass_at_k(10, 3, 1) - 0.3) < 1e-12
print("passk ok")
PY

echo "syntax + pass@k ok"
