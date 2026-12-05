#!/usr/bin/env bash
# Download the latest OSS CAD Suite (iverilog, verilator, yosys, sby) into ~/opt.
# No root required.
set -euo pipefail

DEST="${1:-$HOME/opt}"
mkdir -p "$DEST"

url="$(curl -fsSL https://api.github.com/repos/YosysHQ/oss-cad-suite-build/releases/latest \
    | python3 -c 'import json,sys; d=json.load(sys.stdin); print(next(a["browser_download_url"] for a in d["assets"] if "linux-x64" in a["name"] and a["name"].endswith(".tgz")))')"

echo "Downloading: $url"
curl -fL "$url" -o /tmp/oss-cad-suite.tgz
tar -xzf /tmp/oss-cad-suite.tgz -C "$DEST"

echo
echo "Installed: $DEST/oss-cad-suite"
echo "Add to your shell profile:"
echo "  export PATH=\"$DEST/oss-cad-suite/bin:\$PATH\""
