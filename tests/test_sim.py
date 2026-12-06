import shutil
from pathlib import Path

import pytest

from srl.runners.sim import simulate
from srl.tasks.loader import discover

ROOT = Path(__file__).resolve().parents[1]
RTL_TASKS = [task for task in discover(ROOT / "tasks") if task.kind == "rtl"]


@pytest.mark.skipif(shutil.which("iverilog") is None, reason="iverilog not installed")
@pytest.mark.parametrize("task", RTL_TASKS, ids=[task.id for task in RTL_TASKS])
def test_reference_passes(task) -> None:
    assert task.reference_path is not None
    assert task.testbench_path is not None
    result = simulate(
        task.reference_path,
        task.testbench_path,
        task.testbench_top,
        task.timeout_s,
    )
    assert result.ok, result.log
