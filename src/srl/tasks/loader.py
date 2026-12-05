"""Discover tasks from a directory tree of ``task.yaml`` files."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

from .schema import Task


def default_tasks_root() -> Path:
    env = os.environ.get("SRL_TASKS")
    if env:
        return Path(env).expanduser().resolve()
    # Prefer ./tasks so the CLI works from a checkout with any install mode.
    cwd_tasks = Path.cwd() / "tasks"
    if cwd_tasks.is_dir():
        return cwd_tasks.resolve()
    # repo_root/tasks when running from a checkout
    return Path(__file__).resolve().parents[3] / "tasks"


def load_task(root: Path) -> Task:
    data = yaml.safe_load((root / "task.yaml").read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{root / 'task.yaml'} must contain a mapping")
    return Task(root=root, **data)


def discover(root: Path | None = None) -> list[Task]:
    root = (root or default_tasks_root()).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"task root not found: {root}")
    tasks = [load_task(p.parent) for p in sorted(root.rglob("task.yaml"))]
    ids = [t.id for t in tasks]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate task ids: {sorted(dupes)}")
    return tasks


def get(task_id: str, root: Path | None = None) -> Task:
    for task in discover(root):
        if task.id == task_id:
            return task
    raise KeyError(f"unknown task id: {task_id}")
