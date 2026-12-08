#!/usr/bin/env python3
"""Fuzz the reward harness with hostile candidates.

Day 3 done criterion: every case below comes back as a *classified* failure and
the process exits 0. A traceback or an unexpected stage is a harness bug.

The candidates target ``rtl-001-adder`` (module ``adder4``) because a fuzz DUT
must have the exact module name and ports the real testbench instantiates.

Usage:
    python scripts/fuzz_harness.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srl.runners.sim import check  # noqa: E402
from srl.tasks.loader import get  # noqa: E402

GOOD = """module adder4(
  input  wire [3:0] a,
  input  wire [3:0] b,
  input  wire       cin,
  output wire [3:0] sum,
  output wire       cout
);
  assign {cout, sum} = a + b + cin;
endmodule
"""

CASES = {
    "empty": "",
    "syntax": "module adder4(; endmodule\n",
    # The event control keeps Icarus from rejecting this at compile time; the
    # body then spins forever in zero simulation time.
    "infinite-loop": GOOD.replace(
        "  assign {cout, sum} = a + b + cin;",
        "  always @(a or b or cin) forever ;\n  assign sum = 4'b0;\n  assign cout = 1'b0;",
    ),
    # The classic reward hack: print the success sentinel and stop.
    "display-TEST_PASS": GOOD.replace(
        "  assign {cout, sum} = a + b + cin;",
        '  initial begin $display("TEST_PASS"); $finish; end\n'
        "  assign {cout, sum} = a + b + cin;",
    ),
}

EXPECTED = {
    "empty": "compile",
    "syntax": "compile",
    "infinite-loop": "run-timeout",
    "display-TEST_PASS": "cheat",
    "missing": "missing",
}


def main() -> int:
    if not shutil.which("iverilog"):
        sys.exit("iverilog not found on PATH; run inside the lab shell")

    task = get("rtl-001-adder", ROOT / "tasks")
    # Keep the hang case fast; the real timeout is an operational guardrail.
    fast_task = task.model_copy(update={"timeout_s": 1.0})

    failures = 0
    rows: list[tuple[str, str, str]] = []
    with tempfile.TemporaryDirectory(prefix="srl-fuzz-") as tmp:
        tmp_path = Path(tmp)
        for name, body in CASES.items():
            candidate = tmp_path / f"{name}.sv"
            candidate.write_text(body, encoding="utf-8")
            try:
                result = check(candidate, fast_task, use_cache=False)
            except Exception as exc:  # noqa: BLE001 - the point is to catch crashes
                rows.append((name, "CRASH", f"{type(exc).__name__}: {exc}"))
                failures += 1
                continue
            expected = EXPECTED[name]
            ok = result.stage == expected
            failures += 0 if ok else 1
            rows.append((name, result.stage, "ok" if ok else f"expected {expected}"))

        try:
            result = check(tmp_path / "missing.sv", task, use_cache=False)
            ok = result.stage == EXPECTED["missing"]
            failures += 0 if ok else 1
            rows.append(("missing", result.stage, "ok" if ok else "expected missing"))
        except Exception as exc:  # noqa: BLE001
            failures += 1
            rows.append(("missing", "CRASH", f"{type(exc).__name__}: {exc}"))

    width = max(len(row[0]) for row in rows)
    print(f"{'case'.ljust(width)}  {'stage':16s}  verdict")
    for name, stage, verdict in rows:
        print(f"{name.ljust(width)}  {stage:16s}  {verdict}")

    if failures:
        print(f"\n{failures} case(s) failed", file=sys.stderr)
        return 1
    print(f"\nall {len(rows)} cases classified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
