#!/usr/bin/env bash
# Bootstrap the lab on WSL2 / Ubuntu 22.04.
# Usage: bash scripts/setup_wsl.sh
set -euo pipefail

sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    build-essential git curl ca-certificates \
    python3 python3-venv python3-pip \
    iverilog verilator yosys gtkwave jq

# Optional: OSS CAD Suite for SymbiYosys (`sby`) and newer Yosys.
if [[ "${WITH_OSS_CAD:-0}" == "1" ]]; then
    echo "Fetching OSS CAD Suite..."
    url="$(curl -fsSL https://api.github.com/repos/YosysHQ/oss-cad-suite-build/releases/latest \
        | jq -r '.assets[] | select(.name | test("oss-cad-suite-linux-x64-.*\\.tgz$")) | .browser_download_url' \
        | head -n1)"
    if [[ -z "${url}" ]]; then
        echo "could not find a linux-x64 asset" >&2
        exit 1
    fi
    mkdir -p "$HOME/opt"
    curl -fL "${url}" -o /tmp/oss-cad-suite.tgz
    tar -xzf /tmp/oss-cad-suite.tgz -C "$HOME/opt"
    echo "Add this to your shell profile:"
    echo "  export PATH=\"$HOME/opt/oss-cad-suite/bin:\$PATH\""
fi

python3 -m venv .venv
# shellcheck disable=SC1091
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

python scripts/check_tools.py || true
python -m pytest -q || true

echo
echo "Done. Activate with: source .venv/bin/activate"
