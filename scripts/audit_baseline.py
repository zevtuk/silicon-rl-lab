#!/usr/bin/env python3
"""Replay Day 4 candidates against two suites, then replace the changed prompt.

See docs/lab1_audit.md for the archive and generation commands. Run from the
repo root so that paths in samples.jsonl resolve to the original candidates.
"""
import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srl.eval.bootstrap import bootstrap_mean_ci
from srl.eval.harness import score_task, summarize
from srl.tasks.loader import discover

FIFO = "rtl-003-fifo"
MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct"


def load_samples(run, tasks, temp, seed):
    report = json.loads((run / "report.json").read_text())
    expected = dict(model=MODEL, temperature=temp, seed=seed, n=20,
                    top_p=0.95, max_new_tokens=768)
    for key, value in expected.items():
        if report[key] != value:
            raise ValueError(f"{run}: expected {key}={value}")
    samples = {t.id: {} for t in tasks}
    hashes = {t.id: hashlib.sha256(t.prompt().encode()).hexdigest()[:16] for t in tasks}
    for line in (run / "samples.jsonl").read_text().splitlines():
        row = json.loads(line)
        name, index, path = row["task_id"], row["index"], Path(row["rtl"])
        if (row["prompt_sha256"] != hashes[name] or row["temperature"] != temp
                or row["model"] != MODEL or index in samples[name] or not path.is_file()):
            raise ValueError(f"{run}: inconsistent or missing sample {name}/{index}")
        samples[name][index] = path
    if any(set(group) != set(range(20)) for group in samples.values()):
        raise ValueError(f"{run}: expected indices 0..19 for each task")
    return {name: [group[i] for i in range(20)] for name, group in samples.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old_tasks", type=Path, help="Day 4 tasks directory")
    parser.add_argument("--runs", type=Path, default=Path("runs"))
    args = parser.parse_args()
    old = [t for t in discover(args.old_tasks) if t.kind == "rtl"]
    current = [t for t in discover(ROOT / "tasks") if t.kind == "rtl"]
    if len(old) != 10 or [t.id for t in old] != [t.id for t in current]:
        raise ValueError("Expected the same ten tasks in both suites")
    changed = [b for a, b in zip(old, current) if a.prompt() != b.prompt()]
    if [t.id for t in changed] != [FIFO] or current[2].id != FIFO:
        raise ValueError("Expected only the third prompt (FIFO) to change")

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["temperature", "task", "day4_passes", "replay_passes",
                     "revised_passes", "lost_indices", "gained_indices"])
    for temp in (0.2, 0.8):
        paths = load_samples(args.runs / f"qwen1.5b-t{temp}", old, temp, 0)
        fresh = load_samples(args.runs / "audit" / f"fifo-{temp}", changed, temp, 20000)
        original = [score_task(t, paths[t.id]) for t in old]
        replay = [score_task(t, paths[t.id]) for t in current]
        revised = [score_task(t, fresh[t.id]) if t.id in fresh else score
                   for t, score in zip(current, replay)]
        for before, after, final in zip(original, replay, revised):
            lost, gained = [], []
            for i, (a, b) in enumerate(zip(before.results, after.results)):
                if a.ok != b.ok:
                    (lost if a.ok else gained).append(f"{i:02}")
                    print(temp, before.task_id, i, a.stage, "->", b.stage, file=sys.stderr)
            writer.writerow([temp, before.task_id, before.c, after.c, final.c,
                             " ".join(lost), " ".join(gained)])
        for label, scores in (("day4", original), ("replay", replay), ("revised", revised)):
            stages = Counter(r.stage for score in scores for r in score.results)
            if any(stage.startswith("missing") or stage == "no-testbench" for stage in stages):
                raise RuntimeError(f"Missing simulation input or tool: {stages}")
            intervals = {k: bootstrap_mean_ci([s.pass_at(k) for s in scores]) for k in (1, 5)}
            print(temp, label, summarize(scores), stages, intervals, file=sys.stderr)


if __name__ == "__main__":
    main()
