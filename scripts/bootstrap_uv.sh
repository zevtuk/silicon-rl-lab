#!/usr/bin/env bash
# Bootstrap without sudo: install uv (user-local), create a Python 3.12 venv,
# install the lab, and run the tests.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv to ~/.local/bin ..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev]"

echo
echo "Installed. Activate with: source .venv/bin/activate"
echo "Formal tools: bash scripts/fetch_oss.sh"
