"""Yosys synthesis check. Used as a quality gate and later as a PPA proxy."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from .sim import ToolResult, which


def synth_check(rtl: Path, top: str, timeout_s: float = 60.0) -> ToolResult:
    yosys = which("yosys")
    if not yosys:
        return ToolResult(False, "missing-yosys", "yosys not found", 0.0)

    script = "; ".join(
        [
            f"read_verilog -sv {json.dumps(str(rtl))}",
            f"hierarchy -top {top}",
            "proc; opt; check",
            f"synth -top {top}",
            "stat",
        ]
    )
    started = time.perf_counter()
    try:
        cp = subprocess.run(
            [yosys, "-p", script],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return ToolResult(False, "synth-timeout", "yosys timed out", time.perf_counter() - started)

    log = (cp.stdout or "") + (cp.stderr or "")
    return ToolResult(cp.returncode == 0, "synth", log, time.perf_counter() - started)
