"""Task definition.

A task is the unit of training signal: a prompt, a verifier, and enough metadata to
reproduce the result. Keep tasks small, deterministic, and independent.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field


class Task(BaseModel):
    id: str
    name: str
    kind: str = "rtl"  # rtl | formal | timing
    difficulty: str = "easy"
    tags: list[str] = Field(default_factory=list)
    top_module: str
    timeout_s: float = 30.0

    spec_file: str = "spec.md"
    testbench: str | None = "tb.sv"
    testbench_top: str = "tb"
    reference: str | None = "ref.sv"

    # Formal tasks
    sby_job: str | None = None

    # Timing tasks (filled in when Lab 4 lands)
    sdc: str | None = None
    liberty: str | None = None

    root: Path

    @property
    def spec(self) -> str:
        return (self.root / self.spec_file).read_text(encoding="utf-8")

    @property
    def testbench_path(self) -> Path | None:
        return (self.root / self.testbench) if self.testbench else None

    @property
    def reference_path(self) -> Path | None:
        return (self.root / self.reference) if self.reference else None

    def prompt(self) -> str:
        """The model-facing prompt. Keep it stable across runs."""
        return (
            "Write synthesizable SystemVerilog for the module below.\n"
            "Use only the ports and behavior in the specification.\n"
            "Do not add delays, initial blocks, or a testbench.\n"
            "Return the complete module in one fenced code block.\n\n"
            f"Module: {self.top_module}\n\n{self.spec}"
        )
