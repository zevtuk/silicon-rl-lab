"""SymbiYosys runner for formal tasks."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from .sim import ToolResult, which


def run_sby(job: Path, timeout_s: float = 120.0) -> ToolResult:
    sby = which("sby")
    if not sby:
        return ToolResult(False, "missing-sby", "sby not found (install OSS CAD Suite)", 0.0)
    if not job.exists():
        return ToolResult(False, "missing-job", f"{job} does not exist", 0.0)

    started = time.perf_counter()
    try:
        cp = subprocess.run(
            [sby, "-f", job.name],
            cwd=str(job.parent),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return ToolResult(False, "formal-timeout", "sby timed out", time.perf_counter() - started)

    log = (cp.stdout or "") + (cp.stderr or "")
    ok = cp.returncode == 0
    return ToolResult(ok, "proved" if ok else "formal-fail", log, time.perf_counter() - started)
