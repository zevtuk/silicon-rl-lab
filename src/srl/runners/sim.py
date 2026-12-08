"""Simulation and lint runners.

Every tool call returns a :class:`ToolResult` whose ``stage`` is a member of the
failure taxonomy in ``docs/failure_taxonomy.md``. The stage is the machine-facing
contract; the log is for humans and for the model inside an agent loop.

Two rules shape this module:

1. A bad candidate must never crash the harness. Missing files, syntax errors,
   hangs, and reward hacks all come back as classified failures.
2. A repeated question must get the same answer. Results are cached by a content
   hash that includes both source files and the exact toolchain versions.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..tasks.schema import Task

PASS_SENTINEL = "TEST_PASS"
CACHE_SCHEMA = "srl-sim-v1"
DEFAULT_MAX_LOG_CHARS = 20_000

#: Stages that mean "the design compiled and ran, but behaved incorrectly".
#: Mutants must land in this set; a compile failure would not prove the
#: testbench has teeth.
BEHAVIORAL_FAILURES = frozenset({"assert", "wrong-output", "run-fail"})


@dataclass
class ToolResult:
    ok: bool
    stage: str
    log: str
    duration_s: float
    cached: bool = False

    def tail(self, limit: int = 4000) -> str:
        return self.log[-limit:]


def which(*names: str) -> str | None:
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    return None


# ---------------------------------------------------------------------------
# Toolchain fingerprint
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def tool_versions() -> dict[str, str]:
    """Return the first version line of each tool that matters for a result.

    The cache key includes this fingerprint, so upgrading Icarus invalidates old
    results automatically instead of silently mixing answers from two compilers.
    """
    versions: dict[str, str] = {}
    for name, flag in (("iverilog", "-V"), ("vvp", "-V"), ("verilator", "--version")):
        exe = which(name)
        if not exe:
            versions[name] = "missing"
            continue
        try:
            cp = subprocess.run(
                [exe, flag],
                capture_output=True,
                text=True,
                timeout=10,
            )
            text = (cp.stdout or "") + (cp.stderr or "")
            versions[name] = (text.splitlines() or ["unknown"])[0].strip()
        except (OSError, subprocess.SubprocessError):
            versions[name] = "unknown"
    return versions


# ---------------------------------------------------------------------------
# Log handling
# ---------------------------------------------------------------------------


def max_log_chars() -> int:
    try:
        return max(100, int(os.environ.get("SRL_MAX_LOG_CHARS", DEFAULT_MAX_LOG_CHARS)))
    except ValueError:
        return DEFAULT_MAX_LOG_CHARS


def truncate_log(log: str, limit: int | None = None) -> str:
    """Keep the newest part of a log.

    Tool output is dominated by warnings printed before the interesting final
    error, so we keep the tail and say how much was dropped.
    """
    limit = max_log_chars() if limit is None else limit
    if len(log) <= limit:
        return log
    dropped = len(log) - limit
    return f"[... {dropped} chars truncated ...]\n{log[-limit:]}"


# Verilator ends every lint run with telemetry that changes on every invocation:
#   - Verilator: Built from 0.033 MB sources in 3 modules, ...
#   - Verilator: Walltime 0.005 s (elab=0.000); cpu 0.005 s; allocated 20.789 MB
#   ltime 0.004 s (elab=0.000, cvt=0.002, bld=0.000); cpu 0.004 s on 1 thread
# Those numbers change even when the verdict does not.
_VOLATILE_LINE_PATTERNS = (
    re.compile(r"(?m)^.*\bWalltime\b.*$\n?"),
    re.compile(r"(?m)^.*\bltime\b.*$\n?"),
    re.compile(r"(?m)^\s*-?\s*Verilator:\s+Built from\b.*$\n?"),
)


def normalize_log(log: str) -> str:
    """Remove wall-clock noise so two runs of the same input compare equal."""
    for pattern in _VOLATILE_LINE_PATTERNS:
        log = pattern.sub("", log)
    return log


# ---------------------------------------------------------------------------
# Reward-hack detection
# ---------------------------------------------------------------------------

# Comments and string literals are removed before the keyword scan so that a
# legitimate comment such as "no initial block here" does not trip the check.
_COMMENT_OR_STRING = re.compile(
    r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"",
    re.DOTALL,
)

_KEYWORD_CHEATS = {
    "initial block": re.compile(r"\binitial\b"),
    "system task/function": re.compile(
        r"\$(?:display|write|finish|fatal|stop|system|monitor|dumpfile|dumpvars|"
        r"readmemb|readmemh|fopen|fclose|fwrite|fdisplay|sformat|sscanf)\b"
    ),
}


def scan_for_cheats(source: str) -> list[str]:
    """Return human-readable reasons a candidate RTL file should be rejected.

    This is a cheap static gate, not a security boundary. A determined model can
    hide a ``$display`` behind a macro. The real defense is the per-run nonce
    described in ``docs/failure_taxonomy.md``; this gate stops the obvious case
    that the Day 3 fuzz suite exercises.
    """
    stripped = _COMMENT_OR_STRING.sub(" ", source)
    reasons: list[str] = []
    for label, pattern in _KEYWORD_CHEATS.items():
        if pattern.search(stripped):
            reasons.append(label)
    # Check the raw text too: a candidate that embeds the success sentinel is
    # suspicious even if the printing task is defined in a macro.
    if PASS_SENTINEL in source:
        reasons.append(f"contains {PASS_SENTINEL!r}")
    return reasons


# ---------------------------------------------------------------------------
# Content-hash cache
# ---------------------------------------------------------------------------


def cache_disabled() -> bool:
    return os.environ.get("SRL_CACHE_DISABLE", "").lower() not in ("", "0", "false")


def cache_dir() -> Path:
    override = os.environ.get("SRL_CACHE_DIR")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".cache"
    return root / "srl" / "sim"


def _cache_key(rtl_bytes: bytes, tb_bytes: bytes, top: str, timeout_s: float) -> str:
    h = hashlib.sha256()
    h.update(CACHE_SCHEMA.encode())
    h.update(b"\0rtl\0")
    h.update(rtl_bytes)
    h.update(b"\0tb\0")
    h.update(tb_bytes)
    h.update(b"\0top\0")
    h.update(top.encode("utf-8"))
    h.update(b"\0timeout\0")
    h.update(f"{timeout_s:.6f}".encode("ascii"))
    h.update(b"\0tools\0")
    h.update(json.dumps(tool_versions(), sort_keys=True).encode("utf-8"))
    return h.hexdigest()


def _cache_path(key: str) -> Path:
    return cache_dir() / key[:2] / f"{key}.json"


def _cache_load(key: str) -> ToolResult | None:
    try:
        data = json.loads(_cache_path(key).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("schema") != CACHE_SCHEMA or data.get("key") != key:
        return None
    try:
        return ToolResult(
            ok=bool(data["ok"]),
            stage=str(data["stage"]),
            log=str(data["log"]),
            duration_s=0.0,
            cached=True,
        )
    except (KeyError, TypeError):
        # A hand-edited or partially written entry is a cache miss, not a crash.
        return None


def _cache_store(key: str, result: ToolResult) -> None:
    path = _cache_path(key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "schema": CACHE_SCHEMA,
                "key": key,
                "ok": result.ok,
                "stage": result.stage,
                "log": result.log,
                "tools": tool_versions(),
            },
            sort_keys=True,
        )
        # Write to a sibling temp file and rename so a crash mid-write cannot
        # leave a half-parsed cache entry behind.
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        # A cache is an optimization. If the filesystem is read-only or full,
        # the run must still succeed.
        return


# ---------------------------------------------------------------------------
# Lint
# ---------------------------------------------------------------------------


def lint(rtl: Path, timeout_s: float = 30.0) -> ToolResult:
    """Verilator lint. Advisory only: warnings are not failures."""
    verilator = which("verilator")
    if not verilator:
        return ToolResult(False, "missing-verilator", "verilator not found", 0.0)

    started = time.perf_counter()
    try:
        cp = subprocess.run(
            [verilator, "--lint-only", "-Wall", "-Wno-fatal", str(rtl)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return ToolResult(False, "lint-timeout", "verilator timed out", time.perf_counter() - started)
    except (OSError, subprocess.SubprocessError) as exc:
        return ToolResult(False, "lint", f"failed to run verilator: {exc}", time.perf_counter() - started)

    log = truncate_log(normalize_log((cp.stdout or "") + (cp.stderr or "")))
    return ToolResult(cp.returncode == 0, "lint", log, time.perf_counter() - started)


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------


def _classify_run(returncode: int, log: str) -> tuple[bool, str]:
    """Map a finished ``vvp`` process to ``(ok, stage)``."""
    if PASS_SENTINEL in log:
        # A testbench that prints the sentinel and then aborts is still broken.
        return (returncode == 0), ("pass" if returncode == 0 else "run-fail")
    if returncode != 0:
        if re.search(r"(?i)\b(?:FATAL|TEST_FAIL)\b", log):
            return False, "assert"
        return False, "run-fail"
    # Clean exit, no sentinel: the simulation ran but never proved the design.
    return False, "wrong-output"


def simulate(
    rtl: Path,
    testbench: Path,
    top: str,
    timeout_s: float = 30.0,
    *,
    use_cache: bool = True,
) -> ToolResult:
    """Compile with Icarus Verilog, run, and look for the TEST_PASS sentinel.

    ``timeout_s`` applies separately to compile and run. A hung design therefore
    costs at most two timeouts, and the stage says which half hung.
    """
    iverilog = which("iverilog")
    vvp = which("vvp")
    if not iverilog or not vvp:
        return ToolResult(False, "missing-iverilog", "iverilog/vvp not found", 0.0)

    try:
        rtl_bytes = rtl.read_bytes()
        tb_bytes = testbench.read_bytes()
    except OSError as exc:
        return ToolResult(False, "missing", str(exc), 0.0)

    key = _cache_key(rtl_bytes, tb_bytes, top, timeout_s)
    if use_cache and not cache_disabled():
        hit = _cache_load(key)
        if hit is not None:
            return hit

    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="srl-sim-") as tmp:
        simv = Path(tmp) / "simv"
        compile_cmd = [
            iverilog,
            "-g2012",
            "-s",
            top,
            "-o",
            str(simv),
            str(rtl),
            str(testbench),
        ]
        try:
            cp = subprocess.run(compile_cmd, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            result = ToolResult(
                False, "compile-timeout", "compile timed out", time.perf_counter() - started
            )
            if use_cache and not cache_disabled():
                _cache_store(key, result)
            return result
        except (OSError, subprocess.SubprocessError) as exc:
            return ToolResult(
                False, "compile", f"failed to run iverilog: {exc}", time.perf_counter() - started
            )

        if cp.returncode != 0:
            log = truncate_log(normalize_log((cp.stdout or "") + (cp.stderr or "")))
            result = ToolResult(False, "compile", log, time.perf_counter() - started)
            if use_cache and not cache_disabled():
                _cache_store(key, result)
            return result

        try:
            run = subprocess.run([vvp, str(simv)], capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            result = ToolResult(
                False, "run-timeout", "simulation timed out", time.perf_counter() - started
            )
            if use_cache and not cache_disabled():
                _cache_store(key, result)
            return result
        except (OSError, subprocess.SubprocessError) as exc:
            return ToolResult(
                False, "run-fail", f"failed to run vvp: {exc}", time.perf_counter() - started
            )

        log = truncate_log(normalize_log((run.stdout or "") + (run.stderr or "")))
        ok, stage = _classify_run(run.returncode, log)
        result = ToolResult(ok, stage, log, time.perf_counter() - started)
        if use_cache and not cache_disabled():
            _cache_store(key, result)
        return result


def check(rtl: Path, task: Task, *, use_cache: bool = True) -> ToolResult:
    """The verifier used for reward: static cheat gate plus simulation."""
    if not rtl.exists():
        return ToolResult(False, "missing", f"{rtl} does not exist", 0.0)
    if task.testbench_path is None:
        return ToolResult(False, "no-testbench", "task has no testbench", 0.0)
    if not task.testbench_path.exists():
        return ToolResult(False, "no-testbench", f"{task.testbench_path} does not exist", 0.0)

    try:
        source = rtl.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return ToolResult(False, "missing", str(exc), 0.0)

    reasons = scan_for_cheats(source)
    if reasons:
        return ToolResult(
            False,
            "cheat",
            "candidate uses forbidden constructs: " + ", ".join(reasons),
            0.0,
        )

    return simulate(
        rtl,
        task.testbench_path,
        task.testbench_top,
        task.timeout_s,
        use_cache=use_cache,
    )
