"""Simulation and lint runners."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from ..tasks.schema import Task

PASS_SENTINEL = "TEST_PASS"


@dataclass
class ToolResult:
    ok: bool
    stage: str
    log: str
    duration_s: float

    def tail(self, limit: int = 4000) -> str:
        return self.log[-limit:]


def which(*names: str) -> str | None:
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    return None


def lint(rtl: Path, timeout_s: float = 30.0) -> ToolResult:
    """Verilator lint. Advisory only: warnings are not failures."""
    verilator = which("verilator")
    if not verilator:
        return ToolResult(False, "missing-verilator", "verilator not found", 0.0)

    started = time.perf_counter()
    try:
        cp = subprocess.run(
            [verilator, "--lint-only", "-Wall", "-Wno-fatal", str(rtl)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return ToolResult(False, "lint-timeout", "verilator timed out", time.perf_counter() - started)

    log = (cp.stdout or "") + (cp.stderr or "")
    return ToolResult(cp.returncode == 0, "lint", log, time.perf_counter() - started)


def simulate(
    rtl: Path,
    testbench: Path,
    top: str,
    timeout_s: float = 30.0,
) -> ToolResult:
    """Compile with Icarus Verilog, run, and look for the TEST_PASS sentinel."""
    iverilog = which("iverilog")
    vvp = which("vvp")
    if not iverilog or not vvp:
        return ToolResult(False, "missing-iverilog", "iverilog/vvp not found", 0.0)

    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="srl-sim-") as tmp:
        simv = Path(tmp) / "simv"
        compile_cmd = [
            iverilog,
            "-g2012",
            "-s",
            top,
            "-o",
            str(simv),
            str(rtl),
            str(testbench),
        ]
        try:
            cp = subprocess.run(compile_cmd, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return ToolResult(False, "compile-timeout", "compile timed out", time.perf_counter() - started)

        if cp.returncode != 0:
            log = (cp.stdout or "") + (cp.stderr or "")
            return ToolResult(False, "compile", log, time.perf_counter() - started)

        try:
            run = subprocess.run([vvp, str(simv)], capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return ToolResult(False, "run-timeout", "simulation timed out", time.perf_counter() - started)

        log = (run.stdout or "") + (run.stderr or "")
        ok = run.returncode == 0 and PASS_SENTINEL in log
        stage = "pass" if ok else "run-fail"
        return ToolResult(ok, stage, log, time.perf_counter() - started)


def check(rtl: Path, task: Task) -> ToolResult:
    """The verifier used for reward: simulation only."""
    if not rtl.exists():
        return ToolResult(False, "missing", f"{rtl} does not exist", 0.0)
    if task.testbench_path is None:
        return ToolResult(False, "no-testbench", "task has no testbench", 0.0)
    if not task.testbench_path.exists():
        return ToolResult(False, "no-testbench", f"{task.testbench_path} does not exist", 0.0)
    return simulate(rtl, task.testbench_path, task.testbench_top, task.timeout_s)
