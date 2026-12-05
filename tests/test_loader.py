from srl.tasks.loader import discover


def test_ids_are_unique() -> None:
    tasks = discover()
    assert tasks, "no tasks discovered"
    assert len({task.id for task in tasks}) == len(tasks)


def test_rtl_tasks_are_complete() -> None:
    for task in discover():
        if task.kind != "rtl":
            continue
        assert task.testbench_path is not None
        assert task.testbench_path.exists(), task.id
        assert task.reference_path is not None
        assert task.reference_path.exists(), task.id
