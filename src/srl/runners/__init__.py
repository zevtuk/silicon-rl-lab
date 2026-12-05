"""Runners: thin, deterministic wrappers around EDA tools.

Rules:
- every call has a timeout
- output is captured and returned, never printed from inside
- a missing tool is a distinct stage, not an exception
"""

from .formal import run_sby
from .sim import check, lint, simulate
from .synth import synth_check

__all__ = ["check", "lint", "simulate", "synth_check", "run_sby"]
