"""Command line interface: ``srl``."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .eval.harness import score_task, summarize
from .runners.formal import run_sby
from .runners.sim import check as run_check
from .runners.sim import lint as run_lint
from .runners.sim import tool_versions
from .tasks.loader import discover, get

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Silicon RL lab")
console = Console()


@app.callback()
def main(
    tasks: Optional[Path] = typer.Option(
        None,
        "--tasks",
        help="Root directory containing task.yaml files",
        envvar="SRL_TASKS",
    ),
) -> None:
    if tasks is not None:
        os.environ["SRL_TASKS"] = str(tasks.resolve())


@app.command("list")
def list_tasks() -> None:
    """List discovered tasks."""
    table = Table("id", "kind", "difficulty", "top module", "tags")
    for task in discover():
        table.add_row(
            task.id,
            task.kind,
            task.difficulty,
            task.top_module,
            ", ".join(task.tags),
        )
    console.print(table)


@app.command("prompt")
def prompt(task_id: str) -> None:
    """Print the model-facing prompt for a task."""
    console.print(get(task_id).prompt())


@app.command("check")
def check_cmd(
    task_id: str = typer.Argument(..., help="Task id"),
    rtl: Path = typer.Argument(..., help="Candidate .sv file"),
    as_json: bool = typer.Option(False, "--json", help="Emit a deterministic JSON report"),
) -> None:
    """Lint and simulate one candidate against a task.

    A missing or broken candidate is a *classified result*, not a crash: the
    command exits 1 and reports the stage from the failure taxonomy.
    """
    task = get(task_id)
    lint_result = run_lint(rtl, task.timeout_s)
    sim_result = run_check(rtl, task)

    if as_json:
        payload = {
            "task_id": task.id,
            "lint": {
                "ok": lint_result.ok,
                "stage": lint_result.stage,
                "log": lint_result.tail(2000),
            },
            "sim": {
                "ok": sim_result.ok,
                "stage": sim_result.stage,
                "cached": sim_result.cached,
                "log": sim_result.tail(2000),
            },
        }
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
        if not sim_result.ok:
            raise typer.Exit(code=1)
        return

    cached = " (cached)" if sim_result.cached else ""
    console.print(f"lint: [bold]{lint_result.stage}[/bold] ok={lint_result.ok}")
    console.print(
        f"sim : [bold]{sim_result.stage}[/bold] ok={sim_result.ok} "
        f"({sim_result.duration_s:.2f}s){cached}"
    )
    if not sim_result.ok:
        console.print(sim_result.tail())
        raise typer.Exit(code=1)
    console.print("[green]TEST_PASS[/green]")


@app.command("eval")
def eval_cmd(
    samples: Path = typer.Argument(..., exists=True, readable=True, help="JSONL of attempts"),
    k: str = typer.Option("1,5", "--k", help="Comma-separated k values"),
    out: Optional[Path] = typer.Option(None, "--out", help="Write a JSON report"),
) -> None:
    """Evaluate a JSONL sample file.

    Each line: {"task_id": "...", "rtl": "path/to/candidate.sv"}
    """
    ks = tuple(int(part) for part in k.split(",") if part.strip())
    grouped: dict[str, list[Path]] = {}
    for line in samples.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        grouped.setdefault(row["task_id"], []).append(Path(row["rtl"]))

    scores = []
    table = Table("task", "solved", "n", *[f"pass@{x}" for x in ks])
    for task_id in sorted(grouped):
        score = score_task(get(task_id), grouped[task_id])
        scores.append(score)
        table.add_row(
            task_id,
            str(score.c),
            str(score.n),
            *[f"{score.pass_at(x):.3f}" for x in ks],
        )

    console.print(table)
    summary = summarize(scores, ks)
    console.print_json(data=summary)

    if out is not None:
        report = {
            "schema": "srl-eval-v1",
            "k": list(ks),
            "tools": tool_versions(),
            "summary": summary,
            "tasks": [
                {
                    "task_id": score.task_id,
                    "n": score.n,
                    "c": score.c,
                    **{f"pass@{x}": score.pass_at(x) for x in ks},
                }
                for score in scores
            ],
        }
        out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        console.print(f"wrote {out}")


@app.command("formal")
def formal_cmd(
    task_id: str,
    timeout: Optional[float] = typer.Option(None, help="Override task timeout (seconds)"),
) -> None:
    """Run a SymbiYosys job for a formal task."""
    task = get(task_id)
    if not task.sby_job:
        console.print(f"[red]{task.id} has no sby_job[/red]")
        raise typer.Exit(code=1)

    result = run_sby(task.root / task.sby_job, timeout or task.timeout_s)
    console.print(f"formal: [bold]{result.stage}[/bold] ok={result.ok}")
    console.print(result.tail(8000))
    if not result.ok:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
