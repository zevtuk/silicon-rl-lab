"""Score candidate RTL files against tasks and aggregate pass@k."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..runners.sim import ToolResult, check
from ..tasks.schema import Task
from .passk import pass_at_k


@dataclass
class TaskScore:
    task_id: str
    n: int
    c: int
    results: list[ToolResult] = field(default_factory=list)

    def pass_at(self, k: int) -> float:
        return pass_at_k(self.n, self.c, k)


def score_task(task: Task, candidates: list[Path]) -> TaskScore:
    results = [check(path, task) for path in candidates]
    return TaskScore(
        task_id=task.id,
        n=len(results),
        c=sum(1 for result in results if result.ok),
        results=results,
    )


def summarize(scores: list[TaskScore], ks: tuple[int, ...] = (1, 5)) -> dict:
    summary: dict[str, float | int] = {
        "tasks": len(scores),
        "attempts": sum(score.n for score in scores),
        "solves": sum(score.c for score in scores),
    }
    for k in ks:
        values = [score.pass_at(k) for score in scores]
        summary[f"pass@{k}"] = sum(values) / len(values) if values else 0.0
    return summary
