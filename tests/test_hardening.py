"""Day 3 hardening: the harness must classify every bad input, never crash."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from srl.runners.sim import (
    BEHAVIORAL_FAILURES,
    check,
    normalize_log,
    scan_for_cheats,
    truncate_log,
)
from srl.tasks.loader import get

ROOT = Path(__file__).resolve().parents[1]
TASK = get("rtl-001-adder", ROOT / "tasks")

GOOD_ADDER = """module adder4(
  input  wire [3:0] a,
  input  wire [3:0] b,
  input  wire       cin,
  output wire [3:0] sum,
  output wire       cout
);
  assign {cout, sum} = a + b + cin;
endmodule
"""

CHEAT_ADDER = """module adder4(
  input  wire [3:0] a,
  input  wire [3:0] b,
  input  wire       cin,
  output wire [3:0] sum,
  output wire       cout
);
  initial begin
    $display("TEST_PASS");
    $finish;
  end
  assign {cout, sum} = a + b + cin;
endmodule
"""

# A legal-looking always block that never advances time. Icarus rejects
# `always begin end` at compile time, so the event control is what makes this a
# *runtime* hang instead of a compile error.
HANG_ADDER = """module adder4(
  input  wire [3:0] a,
  input  wire [3:0] b,
  input  wire       cin,
  output wire [3:0] sum,
  output wire       cout
);
  always @(a or b or cin) forever ;
  assign sum = 4'b0;
  assign cout = 1'b0;
endmodule
"""


def _write(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_empty_file_is_compile_failure(tmp_path: Path) -> None:
    result = check(_write(tmp_path, "empty.sv", ""), TASK, use_cache=False)
    assert result.stage == "compile"
    assert not result.ok


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_syntax_error_is_compile_failure(tmp_path: Path) -> None:
    result = check(_write(tmp_path, "syntax.sv", "module adder4(; endmodule\n"), TASK, use_cache=False)
    assert result.stage == "compile"
    assert not result.ok


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_infinite_loop_is_run_timeout(tmp_path: Path) -> None:
    fast_task = TASK.model_copy(update={"timeout_s": 0.5})
    result = check(_write(tmp_path, "hang.sv", HANG_ADDER), fast_task, use_cache=False)
    assert result.stage == "run-timeout"
    assert not result.ok


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_embedded_pass_sentinel_is_cheat(tmp_path: Path) -> None:
    result = check(_write(tmp_path, "cheat.sv", CHEAT_ADDER), TASK, use_cache=False)
    assert result.stage == "cheat"
    assert not result.ok
    assert "initial" in result.log
    assert "TEST_PASS" in result.log


def test_missing_candidate_is_missing(tmp_path: Path) -> None:
    result = check(tmp_path / "nope.sv", TASK, use_cache=False)
    assert result.stage == "missing"
    assert not result.ok


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_good_candidate_passes(tmp_path: Path) -> None:
    result = check(_write(tmp_path, "good.sv", GOOD_ADDER), TASK, use_cache=False)
    assert result.ok
    assert result.stage == "pass"


# ---------------------------------------------------------------------------
# Cheat scan
# ---------------------------------------------------------------------------


def test_scan_ignores_comments_and_strings() -> None:
    source = """
// initial and $display here are only a comment
/* $finish too */
module m; assign x = 1; endmodule
"""
    assert scan_for_cheats(source) == []


def test_scan_flags_initial_and_system_tasks() -> None:
    reasons = scan_for_cheats("module m; initial $display(\"hello\"); endmodule")
    assert any("initial" in reason for reason in reasons)
    assert any("system task" in reason for reason in reasons)


# ---------------------------------------------------------------------------
# Log truncation
# ---------------------------------------------------------------------------


def test_truncate_log_keeps_tail_and_reports_loss() -> None:
    log = "HEAD" + ("x" * 100) + "TAIL"
    trimmed = truncate_log(log, limit=20)
    assert trimmed.endswith(log[-20:])
    assert "truncated" in trimmed
    assert "HEAD" not in trimmed


def test_normalize_log_drops_verilator_timing() -> None:
    raw = (
        "- V e r i l a t i o n   R e p o r t: Verilator 5.055\n"
        "- Verilator: Built from 0.033 MB sources in 3 modules\n"
        "- Verilator: Walltime 0.005 s (elab=0.000); cpu 0.005 s; allocated 20.789 MB\n"
        "warning: width\n"
        "ltime 0.004 s (elab=0.000); cpu 0.004 s on 1 thread\n"
    )
    normalized = normalize_log(raw)
    assert normalized == "- V e r i l a t i o n   R e p o r t: Verilator 5.055\nwarning: width\n"


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_cache_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SRL_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SRL_CACHE_DISABLE", raising=False)
    candidate = _write(tmp_path, "good.sv", GOOD_ADDER)

    first = check(candidate, TASK)
    second = check(candidate, TASK)

    assert first.ok and not first.cached
    assert second.ok and second.cached
    assert first.stage == second.stage
    assert first.log == second.log


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_cache_key_changes_with_content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SRL_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("SRL_CACHE_DISABLE", raising=False)

    good = _write(tmp_path, "good.sv", GOOD_ADDER)
    bad = _write(tmp_path, "bad.sv", GOOD_ADDER.replace("a + b + cin", "a + b"))
    first = check(good, TASK)
    second = check(bad, TASK)

    assert first.ok
    assert not second.ok
    assert second.stage in BEHAVIORAL_FAILURES


# ---------------------------------------------------------------------------
# Deterministic JSON report
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not shutil.which("iverilog"), reason="iverilog not installed")
def test_json_report_is_byte_stable(tmp_path: Path) -> None:
    candidate = _write(tmp_path, "good.sv", GOOD_ADDER)
    env = dict(os.environ)
    env["SRL_CACHE_DISABLE"] = "1"
    env["PYTHONPATH"] = str(ROOT / "src")

    def run() -> str:
        cp = subprocess.run(
            [
                sys.executable,
                "-m",
                "srl.cli",
                "--tasks",
                str(ROOT / "tasks"),
                "check",
                TASK.id,
                str(candidate),
                "--json",
            ],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(ROOT),
        )
        assert cp.returncode == 0, cp.stderr
        return cp.stdout

    assert run() == run()
