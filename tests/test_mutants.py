import shutil
from pathlib import Path

import pytest

from srl.runners.sim import BEHAVIORAL_FAILURES, check
from srl.tasks.loader import discover

ROOT = Path(__file__).resolve().parents[1]
MUTANTS = ROOT / "mutants"


def _cases():
    cases = []
    for task in discover(ROOT / "tasks"):
        if task.kind != "rtl":
            continue
        for mutant in sorted((MUTANTS / task.id).glob("*.sv")):
            cases.append((task, mutant))
    return cases


CASES = _cases()


@pytest.mark.skipif(shutil.which("iverilog") is None, reason="iverilog not installed")
@pytest.mark.parametrize(
    "task,mutant",
    CASES,
    ids=[f"{task.id}:{mutant.stem}" for task, mutant in CASES],
)
def test_mutant_is_killed(task, mutant: Path) -> None:
    result = check(mutant, task)
    assert result.stage in BEHAVIORAL_FAILURES, (
        f"{mutant} was not killed by a behavioral failure "
        f"(stage={result.stage}) for {task.id}\n{result.log}"
    )


def test_every_rtl_task_has_a_mutant() -> None:
    rtl = [task for task in discover(ROOT / "tasks") if task.kind == "rtl"]
    missing = [task.id for task in rtl if not any((MUTANTS / task.id).glob("*.sv"))]
    assert not missing, f"missing mutants: {missing}"
