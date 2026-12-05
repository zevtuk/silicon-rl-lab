.PHONY: install test list lint check clean

install:
	python -m pip install -e ".[dev]"

test:
	python -m pytest

list:
	python -m srl.cli list

lint:
	python -m compileall -q src tests

check:
	python scripts/check_tools.py

clean:
	rm -rf .pytest_cache **/__pycache__ obj_dir runs/work
