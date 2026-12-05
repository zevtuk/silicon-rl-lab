#!/usr/bin/env python3
"""Report which EDA tools are available and their versions."""

from __future__ import annotations

import shutil
import subprocess
import sys

TOOLS = {
    "iverilog": ["-V"],
    "vvp": ["-V"],
    "verilator": ["--version"],
    "yosys": ["-V"],
    "sby": ["--help"],
    "sta": ["-version"],
}


def main() -> int:
    missing: list[str] = []
    for name, args in TOOLS.items():
        path = shutil.which(name)
        if not path:
            missing.append(name)
            print(f"[ ] {name:10s} not found")
            continue
        try:
            run = subprocess.run(
                [name, *args],
                capture_output=True,
                text=True,
                timeout=15,
            )
            text = ((run.stdout or "") + (run.stderr or "")).strip().splitlines()
            first = text[0] if text else ""
        except Exception as exc:  # noqa: BLE001 - version probing is best effort
            first = f"version check failed: {exc}"
        print(f"[x] {name:10s} {path}")
        if first:
            print(f"    {first}")

    if missing:
        print()
        print("Missing:", ", ".join(missing))
        print("Formal needs `sby` from OSS CAD Suite:")
        print("  https://github.com/YosysHQ/oss-cad-suite-build/releases")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
