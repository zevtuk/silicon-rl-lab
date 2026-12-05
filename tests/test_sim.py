import shutil

import pytest

from srl.runners.sim import simulate
from srl.tasks.loader import get

TASKS = ["rtl-001-adder", "rtl-002-prio", "rtl-003-fifo", "rtl-004-seqdet"]


@pytest.mark.skipif(shutil.which("iverilog") is None, reason="iverilog not installed")
@pytest.mark.parametrize("task_id", TASKS)
def test_reference_passes(task_id: str) -> None:
    task = get(task_id)
    assert task.reference_path is not None
    assert task.testbench_path is not None
    result = simulate(
        task.reference_path,
        task.testbench_path,
        task.testbench_top,
        task.timeout_s,
    )
    assert result.ok, result.log
