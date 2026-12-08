#!/usr/bin/env python3
"""Classify every candidate in a baseline run by failure stage.

Usage:
    python scripts/analyze_run.py runs/qwen1.5b-t0.2
    python scripts/analyze_run.py runs/qwen1.5b-t0.2 --examples 2
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srl.runners.sim import check  # noqa: E402
from srl.tasks.loader import get  # noqa: E402

STAGES = ("pass", "compile", "assert", "wrong-output", "run-timeout", "run-fail", "cheat", "missing")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--examples", type=int, default=0, help="show N failing logs per task")
    args = parser.parse_args()

    rows = [
        json.loads(line)
        for line in (args.run / "samples.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_task: dict[str, list[Path]] = defaultdict(list)
    for row in rows:
        by_task[row["task_id"]].append(Path(row["rtl"]))

    totals: Counter[str] = Counter()
    header = ["task".ljust(18), "n".rjust(3), *[stage.rjust(13) for stage in STAGES]]
    print(" ".join(header))

    for task_id in sorted(by_task):
        task = get(task_id, ROOT / "tasks")
        counts: Counter[str] = Counter()
        failures: list[tuple[str, str]] = []
        for path in by_task[task_id]:
            result = check(path, task)
            counts[result.stage] += 1
            if not result.ok:
                failures.append((path.name, result.log))
        totals.update(counts)
        cells = [str(counts.get(stage, 0)).rjust(13) for stage in STAGES]
        print(" ".join([task_id.ljust(18), str(sum(counts.values())).rjust(3), *cells]))
        if args.examples:
            for name, log in failures[: args.examples]:
                first = next((line for line in log.splitlines() if line.strip()), "(empty)")
                print(f"    {name}: {first[:140]}")

    cells = [str(totals.get(stage, 0)).rjust(13) for stage in STAGES]
    print(" ".join(["TOTAL".ljust(18), str(sum(totals.values())).rjust(3), *cells]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
