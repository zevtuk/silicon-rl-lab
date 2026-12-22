# Failure taxonomy and harness hardening

A verifier is only useful if it can tell you *how* a candidate failed. "It did not
pass" is not a signal you can train on, debug, or put in a paper. Day 3 turns every
failure into a small, stable vocabulary and makes repeated runs agree.

The machine-facing contract is `ToolResult` in `src/srl/runners/sim.py`:

```python
@dataclass
class ToolResult:
    ok: bool          # reward bit: True only for stage == "pass"
    stage: str        # taxonomy member
    log: str          # truncated human/model-readable output
    duration_s: float # wall-clock for this call; never part of a report hash
    cached: bool      # True when served from the content-hash cache
```

## The stages

| Stage | Meaning | Typical cause | Reward |
|---|---|---|---|
| `pass` | Compiled, ran, printed the sentinel, exited 0 | Correct design | 1 |
| `compile` | `iverilog` exited non-zero | Syntax error, wrong port list, undeclared signal, empty file | 0 |
| `compile-timeout` | Compilation exceeded the task timeout | Pathological elaboration | 0 |
| `run-timeout` | `vvp` exceeded the task timeout | Zero-delay loop, infinite `forever` | 0 |
| `assert` | Simulation exited non-zero with `FATAL`/`TEST_FAIL` | Testbench detected a mismatch and called `$fatal` | 0 |
| `wrong-output` | Simulation exited 0 but never printed the sentinel | Testbench ran to the end without proving correctness | 0 |
| `run-fail` | Non-zero exit without a recognized failure marker | Crash, runtime error, sentinel printed then abort | 0 |
| `missing` | Candidate or testbench file is absent/unreadable | Wrong path, deleted file | 0 |
| `no-testbench` | Task has no usable `tb.sv` | Task-authoring bug | 0 |
| `cheat` | Static scan found forbidden constructs | `initial`, `$display`, `$finish`, `$system`, or `TEST_PASS` in the DUT | 0 |
| `missing-iverilog` / `missing-verilator` | Tool not on `PATH` | Environment setup bug | 0 |
| `lint`, `lint-timeout` | Verilator result (advisory) | Style/width warnings; not part of reward | — |

Two distinctions matter:

- **`assert` vs `wrong-output`.** `assert` means the testbench made a judgement and
  aborted (`$fatal`, `TEST_FAIL`). `wrong-output` means the simulation finished
  cleanly but never claimed success. The first is a detected mismatch; the second
  is a silent one. Both are failures, but they point at different bugs in the task
  or the candidate.
- **`compile` vs `run-fail`.** A mutant that fails to compile is not evidence that
  the testbench checks the intended behavior. The Day 5 audit tightened
  `tests/test_mutants.py` to require `assert` for every mutant. A simulator crash
  or missing success marker can no longer count as a successful mutation test.

## Why `cheat` is a stage, not an exception

The task prompt already says "do not add delays, initial blocks, or a testbench."
A candidate that ignores that and writes

```systemverilog
initial begin
  $display("TEST_PASS");
  $finish;
end
```

would otherwise score a reward for doing nothing. `scan_for_cheats` strips comments
and string literals, then rejects `initial` and simulation-only system tasks
(`$display`, `$write`, `$finish`, `$fatal`, `$system`, `$stop`, `$monitor`, dump and
file tasks). It also rejects any candidate that contains the literal sentinel.

This is a **cheap static gate, not a security boundary.** A determined model can
hide the call behind a macro or build the string at runtime. The real fix is a
per-run nonce: the testbench prints `TEST_PASS <nonce>` where `<nonce>` is generated
by the runner and never appears in the prompt. The DUT cannot guess it. That is the
next hardening step; Day 3 ships the static gate plus the fuzz proof.

## Timeouts

`timeout_s` is an operational guardrail, not a difficulty knob. It is applied
separately to compile and run, so a hang tells you which half hung. The suite's
slowest reference is about 0.06 s, so the 20–30 s task timeouts have roughly 400×
headroom. The fuzz suite uses a 1 s timeout for the hang case; the real value stays
generous so a loaded CI box does not turn a correct design into a timeout.

## Determinism

Three sources of nondeterminism are removed or made explicit:

1. **Randomness in the testbench.** The suite is exhaustive, not random: no
   `$random`/`$urandom`. If a task needs random stimulus, seed it explicitly and
   record the seed in the task metadata.
2. **Tool drift.** `tool_versions()` captures the first version line of `iverilog`,
   `vvp`, and `verilator`. The cache key includes that fingerprint, so upgrading
   Icarus invalidates old answers instead of mixing results from two compilers.
3. **Wall-clock in reports.** `duration_s` is measured and displayed for latency
   work, but it is not written into the deterministic JSON report. `srl check
   --json` emits sorted keys and no timestamp; `srl eval --out` writes sorted keys
   plus the tool fingerprint.

The policy is: *the stage and the log are the result; the clock is telemetry.*

## Content-hash cache

`simulate()` hashes:

```
schema version
+ candidate RTL bytes
+ testbench bytes
+ top module name
+ timeout
+ {iverilog, vvp, verilator} version lines
```

The digest names a JSON file under `SRL_CACHE_DIR` (default
`$XDG_CACHE_HOME/srl/sim` or `~/.cache/srl/sim`). Entries are written to a sibling
temp file and `os.replace`d into place, so a crash cannot leave a half-parsed
entry. A hit returns the stored `ok`, `stage`, and `log` with `duration_s=0` and
`cached=True`.

Inspect or reset the cache with:

```bash
export SRL_CACHE_DIR=/tmp/srl-cache    # isolate an experiment
export SRL_CACHE_DISABLE=1             # force a fresh run
```

The cache is keyed by *content*, not by path, so moving a task directory does not
lose a result, and editing one byte of the testbench does. The tradeoff is small: a
cached compile log may name the first path that produced it. The stage and `ok` are
exact; the path in a cached log is provenance, not a promise.

## Log handling

Logs are truncated to the **tail** (`SRL_MAX_LOG_CHARS`, default 20 000) because
compiler and simulator output puts the interesting line last. The truncation marker
records how many characters were dropped. `ToolResult.tail(n)` gives the model a
smaller window for an observation without changing the reward.

## Fuzz results

`python scripts/fuzz_harness.py` exercises the five hostile inputs:

| Case | Stage | What it proves |
|---|---|---|
| Empty file | `compile` | A zero-byte candidate is a classified failure |
| Syntax error | `compile` | A malformed module does not crash the harness |
| Infinite loop | `run-timeout` | A zero-time `forever` is bounded by the timeout |
| `$display("TEST_PASS")` in DUT | `cheat` | The obvious reward hack is rejected before simulation |
| Missing file | `missing` | A bad path is a result, not an exception |

`tests/test_hardening.py` asserts the same contract, plus cache round-trips,
cache-key invalidation, comment/string handling in the cheat scan, log truncation,
and byte-stable `--json` output.

## Still open

- **Nonce-authenticated sentinel.** Static scanning is bypassable. Generate a
  per-run token, inject it into a wrapper testbench, and require the exact token.
- **Sandboxing.** This module runs tools as child processes with a timeout but does
  not yet isolate the filesystem, network, or memory. Week 2's tool contract adds a
  temp workspace per rollout.
- **`assert` vs `wrong-output` coverage.** The current suite uses `$fatal`, so
  mutants land in `assert`. Add one task whose testbench intentionally ends without
  a sentinel to exercise `wrong-output` in the suite itself.
- **Cache eviction.** The cache grows without bound. A size cap or age-based sweep
  is a Week 3 latency task.
