#!/usr/bin/env python3
"""Measure per-task compile and run latency; list mutation coverage."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srl.tasks.loader import discover  # noqa: E402


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, capture_output=True, text=True, check=True)


def main() -> None:
    iverilog = shutil.which("iverilog")
    vvp = shutil.which("vvp")
    if not iverilog or not vvp:
        sys.exit("iverilog/vvp not found on PATH")

    rows = []
    for task in discover(ROOT / "tasks"):
        if task.kind != "rtl":
            continue
        if task.reference_path is None or task.testbench_path is None:
            continue
        with tempfile.TemporaryDirectory(prefix="srl-bench-") as tmp:
            simv = Path(tmp) / "simv"
            t0 = time.perf_counter()
            run(
                [
                    iverilog,
                    "-g2012",
                    "-s",
                    task.testbench_top,
                    "-o",
                    str(simv),
                    str(task.reference_path),
                    str(task.testbench_path),
                ]
            )
            t1 = time.perf_counter()
            run([vvp, str(simv)])
            t2 = time.perf_counter()
        mutants = sorted((ROOT / "mutants" / task.id).glob("*.sv"))
        rows.append((task, t1 - t0, t2 - t1, len(mutants)))

    print("| task | module | difficulty | compile (s) | run (s) | total (s) | mutants |")
    print("|---|---|---|---:|---:|---:|---:|")
    for task, compile_s, run_s, mutant_count in rows:
        total = compile_s + run_s
        flag = " **>5s**" if total > 5.0 else ""
        print(
            f"| `{task.id}` | `{task.top_module}` | {task.difficulty} "
            f"| {compile_s:.3f} | {run_s:.3f} | {total:.3f}{flag} | {mutant_count} |"
        )

    slow = [task.id for task, compile_s, run_s, _ in rows if compile_s + run_s > 5.0]
    print()
    if slow:
        print("Slow tasks (>5 s): " + ", ".join(slow))
    else:
        print("All tasks under 5 s.")


if __name__ == "__main__":
    main()
