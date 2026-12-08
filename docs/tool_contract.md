# Tool contract (v1)

> **Status.** `ToolResult` and the four runners (`simulate`, `lint`, `synth_check`,
> `run_sby`) exist in `src/srl/runners/` today. The sandbox, the tool registry, the
> observation envelope, `read_log`, and `finish` are the Week 2 build. This document is
> the contract those tools implement. It does not change `ToolResult`, the runners, the
> tasks, or the testbenches.

A tool is the only way the agent touches the environment. There is no shell, no network,
and no arbitrary file access. Each call is a function from `(workspace, args)` to one
bounded observation. The contract for a tool is therefore six things: its inputs, its
outputs, its observation schema, its failure stages, its latency budget, and its
truncation and error behavior.

## 1. Design principles

1. **The verifier is hidden.** No tool returns the testbench source, the reference source,
   or an expected-output table. `run_sim` uses the hidden testbench; the agent never names
   it.
2. **The observation is bounded.** Inline logs are capped. Full logs are written to disk
   and addressed by a `log_ref`. The model gets the smallest observation that supports the
   next decision.
3. **`ok` is not reward.** `ok` is the tool's primary predicate. `stage` is the
   machine-readable outcome. The reward is computed only by the terminal verifier.
4. **Expected failure is data.** A compile error, a failing simulation, a timeout, or a
   policy rejection returns a normal observation with `ok=False`. It does not raise into
   the agent and it does not end the episode by itself.
5. **Same input, same stage.** Given the same workspace, tool versions, and arguments, a
   tool returns the same `stage` and the same normalized log. `duration_s` is excluded
   from equality.
6. **Every call is traceable.** Every observation has a `call_id`, a `turn`, a full-log
   reference, and a hash. If a call is not in the trace, it did not happen.
7. **The sandbox is narrow by construction.** Writes are resolved under `ws/rtl/`, not
   filtered by a string blacklist. The grader is read-only and outside the writable root.

## 2. The observation envelope

The Python type wraps a `ToolResult` rather than replacing it. On the wire, the four
`ToolResult` fields are flattened to the top level so existing code and telemetry keep
working.

```python
@dataclass(frozen=True)
class Observation:
    result: ToolResult          # ok, stage, log, duration_s
    tool: str
    call_id: str                # c0001, c0002, ...
    turn: int
    summary: str
    log_ref: str | None
    log_sha256: str | None
    log_bytes: int
    truncated: bool
    error_class: str
    data: dict
    budget: dict
    workspace: dict | None = None
    contract_version: str = "v1"
```

| Field | Required | Type | Meaning |
|---|---:|---|---|
| `ok` | yes | bool | The tool's primary predicate (see the per-tool table) |
| `stage` | yes | str | Controlled outcome vocabulary; canonical list below |
| `log` | yes | str | Inline, redacted, at most 4,000 characters; reuse `ToolResult.tail(4000)`. `read_log` may return up to 8,000 characters on explicit request. |
| `duration_s` | yes | float | Wall-clock seconds; not part of determinism |
| `tool` | yes | str | Tool name |
| `call_id` | yes | str | Unique within the rollout |
| `turn` | yes | int | 1-based turn number |
| `summary` | yes | str | Deterministic extraction, at most 1,200 characters |
| `log_ref` | no | str | `log://<run_id>/<call_id>`; full log on disk |
| `log_sha256` | no | str | Hash of the full log, for replay and audit |
| `log_bytes` | yes | int | Full log size before truncation |
| `truncated` | yes | bool | True if the inline log or summary omitted content |
| `error_class` | yes | str | `syntax`, `interface`, `wrong-output`, `assert`, `no-sentinel`, `timeout`, `missing-tool`, `policy`, `sandbox`, `io`, `unsynthesizable`, `internal`, `none` |
| `data` | yes | object | Tool-specific structured fields |
| `budget` | yes | object | `turns_left`, `calls_left`, `wall_ms_left`, `tokens_left` |
| `workspace` | no | object | Manifest after the call: `[{path, sha256, bytes, lines}]`; required on `reset` and `write_file` |
| `contract_version` | yes | str | `"v1"`; changes only when the contract breaks |

`duration_s` comes from `ToolResult`; `ok`, `stage`, and `log` are exactly the existing
fields. The envelope adds the rest. `summary` is new because a raw log is a poor
observation: it repeats, it is unordered for the model's purposes, and it is often longer
than the spec. `data` is new because parsed fields (exit code, cell count, proof depth)
are more useful than prose.

### Stage vocabulary

The existing stage names are preserved. New names are additive.

| Stage | Produced by | Meaning |
|---|---|---|
| `pass` | sim, finish | Process exited 0 and the trusted log contains `TEST_PASS` |
| `compile` | sim | Compilation failed |
| `compile-timeout` | sim | Compilation exceeded its timeout |
| `run-fail` | sim, finish | Ran, but exited nonzero or did not print `TEST_PASS` |
| `run-timeout` | sim, finish | Simulation exceeded its timeout |
| `lint` | lint | Lint ran; `ok` reflects the result |
| `lint-timeout` | lint | Lint exceeded its timeout |
| `synth` | synth | Synthesis ran; `ok` reflects the result |
| `synth-timeout` | synth | Synthesis exceeded its timeout |
| `proved` | formal | The proof job passed |
| `formal-fail` | formal | The proof job failed or returned a counterexample |
| `formal-timeout` | formal | The proof job exceeded its timeout |
| `missing` | sim, finish | The candidate file does not exist |
| `no-testbench` | sim, finish | The task has no testbench or it is unreadable |
| `missing-iverilog` | sim | `iverilog` or `vvp` is not on `PATH` |
| `missing-verilator` | lint | `verilator` is not on `PATH` |
| `missing-yosys` | synth | `yosys` is not on `PATH` |
| `missing-sby` | formal | `sby` is not on `PATH` |
| `missing-job` | formal | The task's `.sby` job does not exist |
| `written` | write_file | File written successfully |
| `unchanged` | write_file | Content identical to the existing file |
| `conflict` | write_file | `expected_sha256` did not match; no write |
| `too-large` | write_file | Content exceeds the file-size cap |
| `policy-reject` | sim, synth, formal, finish | The candidate contains a forbidden construct |
| `sandbox-deny` | any | Path or resource rule violated |
| `invalid-args` | any | Missing or malformed argument |
| `log` | read_log | Log content returned |
| `not-found` | read_log | The `log_ref` does not exist in this rollout |
| `stale` | read_log | The log hash does not match the reference |
| `expired` | read_log | The log was evicted |
| `not-applicable` | formal | The task is not a formal task |
| `already-done` | finish | The episode is already terminal |
| `output-limit` | sim, synth, formal, finish | The process exceeded the output cap and was killed |
| `error` | any | Internal tool or harness error; `data.fatal=true` |

`error_class` is a derived label for analysis; it is not a substitute for `stage`. A
`compile` stage can have `error_class="syntax"` or `"interface"`. A `run-fail` can have
`"wrong-output"` or `"no-sentinel"`.

### Example

```json
{
  "contract_version": "v1",
  "tool": "run_sim",
  "call_id": "c0003",
  "turn": 3,
  "ok": false,
  "stage": "run-fail",
  "duration_s": 0.061,
  "summary": "3 failing classes; first: FAIL count=8 exp=7; compile 0.031s, run 0.018s",
  "log": "FAIL count=8 exp=7\nFAIL dout=00 exp=55 sp=7\nFAIL full=1 sp=7\n...",
  "truncated": true,
  "log_ref": "log://2026-12-08T09-14-02Z/c0003",
  "log_sha256": "3f2a...",
  "log_bytes": 812,
  "error_class": "wrong-output",
  "data": {
    "exit_code": 1,
    "sentinel": false,
    "compile_ok": true,
    "run_ok": false,
    "fail_count": 3,
    "files": ["rtl/stack8.sv"],
    "cached": false
  },
  "budget": {"turns_left": 8, "calls_left": 14, "wall_ms_left": 240000, "tokens_left": 5100}
}
```

## 3. Workspace and paths

Each rollout gets a fresh directory:

```text
runs/<run_id>/
├── ws/                  # agent-writable
│   ├── rtl/             # the only writable subtree
│   │   └── design.sv
│   ├── logs/            # written by tools; read via read_log
│   └── artifacts/       # synth/formal side outputs; read-only to the agent
├── grader/              # read-only and hidden: tb.sv, ref.sv, job.sby, props.sv
└── trace.jsonl
```

| Rule | Enforcement |
|---|---|
| Paths are relative to `ws/rtl/` | Resolve and check `is_relative_to(ws/rtl)` |
| Only `.sv` and `.v` files | Extension check after normalization |
| No absolute paths, `..`, backslashes, NUL, or hidden files | Reject before touch |
| No symlinks or symlink escapes | Resolve; reject if the target leaves `ws/rtl` |
| One candidate file in v1 | `files` accepts at most one; multi-file is a later extension |
| Max 256 KiB per file | Reject with `too-large` before writing |
| Reserved names: `tb.sv`, `testbench.sv`, `ref.sv` for RTL; `design.sv`, `formal_top.sv`, `job.sby` for formal | Reject with `sandbox-deny` for the current task kind |
| Atomic writes | Write a temp file in the same directory, then `os.replace` |
| No execute bit, no chmod | The tool API has no such operation |

The path rules are enforced by resolution, not by a blacklist of strings. A blacklist
misses `rtl/../../grader/tb.sv`; a resolved-path check does not. The grader directory is
outside the writable root and is opened read-only by the tool adapter.

`read_log` does not take a path. It takes a `log_ref` issued by a previous call, so the
agent cannot point it at `grader/tb.sv`.

## 4. Truncation and summarization

The inline `log` is capped at 4,000 characters, matching `ToolResult.tail(4000)`. The full
log is capped at 1 MiB. If a process would exceed the cap, the adapter kills the process
group and returns `stage="output-limit"`; a runaway `$display` loop should not fill the
disk or the context.

`run_sim` delegates to the existing `simulate()`, which captures output in memory; the
policy scan rejects candidate `$display`, and the testbench is trusted, so the simulation
log stays small. The streaming output cap lives in the sandbox process runner used by
`run_synth` and `run_formal`, where Yosys and SymbiYosys can be verbose. If a simulation
log somehow exceeds 1 MiB, the adapter classifies it `output-limit` after capture; it does
not pass.

The `summary` is deterministic and tool-specific. It is not an LLM summary. The rules:

- **Compile:** first 20 lines containing `error`/`Error`, plus the last 10 lines, plus the
  count of diagnostics. Group identical messages.
- **Run failure:** one line per distinct failure class (for the stack: `count`, `dout`,
  `full`, `empty`), plus the count of each, plus the last 5 lines. This is deliberately
  not “the first line only”; the first line is often not the root cause.
- **Pass:** the `TEST_PASS` line, compile time, run time.
- **Lint:** warning and error counts, a histogram by rule, and the first 10 diagnostics.
- **Synth:** parsed `stat` fields (cells, wires, area, sequential cells), `check` errors,
  and the last 30 lines.
- **Formal:** the status line, mode, depth, engine, proved/failed, cover status, and the
  counterexample length.
- **Read log:** the requested range, the match count, and how much was omitted.

Every truncated observation ends with a deterministic marker:

```text
[truncated: showing 4,000 of 18,342 chars; read_log log://<run_id>/<call_id>]
```

The marker is part of the observation, not the reward. The model must know that it is
seeing a slice, or it will overfit to the slice.

Why not an LLM summary? Three reasons: it is nondeterministic, it can delete the one line
that explains the bug, and it is not auditable. A rule-based summary plus a `log_ref` is
reproducible and lossless by reference. If you add an LLM summary later, keep the full log
and the reference; the summary must be an index, not a replacement.

## 5. Tool contracts

### 5.1 `write_file`

**Purpose.** Replace one candidate source file: RTL for an RTL task, properties for a
formal task. This is the only mutation action.

| Input | Type | Required | Default | Rules |
|---|---|---:|---|---|
| `path` | str | yes | — | Relative, under `rtl/`, `.sv`/`.v`, no names reserved for the current task kind |
| `content` | str | yes | — | UTF-8, ≤256 KiB; may be empty for fuzz tests |
| `expected_sha256` | str | no | null | If the current file's hash differs, return `conflict` and do not write |
| `create_dirs` | bool | no | true | Only under `rtl/` |

**Output `data`.** `path`, `sha256`, `bytes`, `lines`, `module` (first module name found),
`top_match` (bool against `task.top_module` for RTL; `null` for formal properties), `created`
(bool), `unchanged` (bool).

**Observation.** `ok=True` for `written` or `unchanged`; `stage` is `written` or
`unchanged`. The summary is `wrote rtl/stack8.sv (1.4 KiB, 44 lines, module stack8)` plus
a warning if `top_match` is false. The content is not echoed; the model already has it.

**Failure stages.** `conflict`, `too-large`, `sandbox-deny`, `invalid-args`, `io`.

**Latency.** p95 < 10 ms. There is no subprocess and no truncation of content.

**Error handling.** A partial write is never exposed: the temp file is replaced atomically
or the original is left untouched. Disk-full is `io`. A wrong module name is **not** a
write failure; the file is written, `top_match=false`, and the compile stage will catch
it. Separation of concerns: the writer reports what it wrote, the verifier judges it.

**Anti-cheat.** The writer cannot touch `grader/`, create symlinks, change permissions, or
write outside `rtl/`. It cannot overwrite the testbench or reference because those paths
are not under `rtl/`.

### 5.2 `run_sim`

**Purpose.** Compile the candidate with the hidden self-checking testbench, run it, and
report whether the trusted log contains `TEST_PASS`.

| Input | Type | Required | Default | Rules |
|---|---|---:|---|---|
| `files` | list[str] | no | the sole `.sv` in `rtl/` | v1 accepts exactly one |
| `top` | str | no | `task.top_module` | Must match the candidate's module |
| `timeout_s` | float | no | `min(30, task.timeout_s)` | Max 30 |
| `seed` | int | no | null | Passed as `+seed=<n>` if the testbench uses it; current testbenches ignore it |

There is no `testbench` argument. The adapter supplies `task.testbench_path` from the
read-only grader. The agent cannot point the simulator at a different testbench.

**Output `data`.** `exit_code`, `sentinel` (bool), `compile_ok`, `run_ok`, `compile_ms`,
`run_ms`, `fail_count`, `fail_classes` (list of `{class, count, first_line}`), `files`
(with hashes), `top`, `cached`.

**Observation.** `ok=True` only for `pass`. The summary on failure lists one line per
distinct failure class, not just the first `FAIL`. On a compile failure it lists the first
errors. On a pass it reports the sentinel and timings. The inline log is the tail; the
full log is at `log_ref`.

**Failure stages.** `pass`, `compile`, `compile-timeout`, `assert`, `wrong-output`,
`run-fail`, `run-timeout`, `missing`, `no-testbench`, `missing-iverilog`, `cheat`,
`policy-reject`, `sandbox-deny`, `output-limit`, `invalid-args`, `error`.

**Latency.** p50 < 0.5 s, p95 < 2 s for the suite; measured 0.044–0.063 s total. Hard cap
30 s. Compile and run are timed separately in `data`; `duration_s` is the total.

**Truncation.** Compile: first 20 error lines + last 10. Run: first line per failure class
+ last 5 lines. Always include `TEST_PASS` or `TEST_FAIL` if present. Full log up to 1 MiB;
beyond that, `output-limit`.

**Error handling.** A timeout kills the process group and returns the partial log; it
never returns `pass`. A missing binary is `missing-iverilog`. A missing candidate is
`missing`. A missing testbench is `no-testbench`. An internal exception is `error` with
`data.fatal=true` and the stack trace only in the full log.

**Anti-cheat.** The policy scan runs before compilation. It strips comments and strings,
then rejects `initial`, `$display`, `$finish`, `$fatal`, `$system`, `$value$plusargs`,
`$readmem`, delays, `force`, `bind`, and `tb.` hierarchical references. A violation is
`policy-reject` with the line and rule; no compile is attempted. The final `finish` reruns
the check on a pristine copy. The testbench path is redacted from logs. Cache key:
candidate hashes + testbench hash + iverilog version + top + seed + timeout + policy-scan
version. Cache only `pass`, `compile`, and `run-fail`; do not cache timeouts,
`output-limit`, or `error`.

**Why one file in v1.** The existing `simulate()` takes one `rtl` path. The ten RTL tasks
are single-module. A multi-file candidate is a later extension that needs a deterministic
file order and a top-module check; pretending to support it now would hide errors.

### 5.3 `run_lint`

**Purpose.** Static lint and elaboration. Advisory by default; a cheap first check before
simulation.

| Input | Type | Required | Default | Rules |
|---|---|---:|---|---|
| `files` | list[str] | no | sole `.sv` | v1 one file |
| `top` | str | no | `task.top_module` | Recorded for context; the current `lint()` call does not take a top argument |
| `timeout_s` | float | no | 30 | Max 30 |
| `strict` | bool | no | false | If true, warnings make `ok=False` |

**Output `data`.** `warning_count`, `error_count`, `rules` (histogram), `first_diagnostics`
(up to 10), `verilator_version`.

**Observation.** `stage="lint"` whenever lint ran. `ok=True` when the return code is 0 and
(`strict` is false or `warning_count` is 0). Warnings are not failures by default; the
existing runner uses `-Wall -Wno-fatal` for exactly this reason. The summary is counts and
the top rules, not the full diagnostic stream.

**Failure stages.** `lint`, `lint-timeout`, `missing-verilator`, `sandbox-deny`,
`invalid-args`, `error`.

**Latency.** p50 < 0.5 s, p95 < 2 s; hard cap 30 s.

**Truncation.** First 10 diagnostics + rule histogram; full log by reference.

**Error handling.** Missing Verilator is a classified failure, not an exception. A timeout
returns `lint-timeout` with the partial log. No policy scan: lint does not execute the
design, and `initial`/`$display` are legal SystemVerilog even though the task spec forbids
them in the DUT. Simulation and synthesis enforce the policy.

**Anti-cheat.** Lint is read-only; it cannot write to `rtl/`. It does not see the
testbench. `strict` is for shaping only; the Week 2 reward does not use lint.

### 5.4 `run_synth`

**Purpose.** Synthesize the candidate with Yosys, run `check`, and return a
synthesizability verdict plus a coarse PPA proxy.

| Input | Type | Required | Default | Rules |
|---|---|---:|---|---|
| `files` | list[str] | no | sole `.sv` | v1 one file |
| `top` | str | no | `task.top_module` | — |
| `timeout_s` | float | no | 60 | Max 60 |

**Output `data`.** `cells`, `wires`, `area` (Yosys `stat` area proxy), `seq_cells`,
`memories`, `multipliers`, `check_errors`, `warnings`, `stat_raw` (parsed key/value pairs),
`yosys_version`.

**Observation.** `stage="synth"` whenever synthesis ran. `ok=True` when the return code is
0 and no `check` errors were parsed. Warnings do not fail by default. The summary is
cells/area/check status; the full stat block is at `log_ref`.

**Failure stages.** `synth`, `synth-timeout`, `missing-yosys`, `policy-reject`,
`sandbox-deny`, `output-limit`, `invalid-args`, `error`.

**Latency.** p50 < 10 s, p95 < 30 s; hard cap 60 s. Small RTL tasks are usually under a
second, but do not assume it; synthesis is the first tool whose tail can hurt.

**Truncation.** Last 30 lines, all `Warning`/`Error` lines, and the parsed stat fields.
Yosys logs are verbose; the model needs the stat, not the pass list.

**Error handling.** Parse `stat` best-effort; if parsing fails, `data.stat_raw=null` and
the log is still returned. A timeout returns `synth-timeout` with the partial log. Missing
Yosys is `missing-yosys`. A non-synthesizable construct is `policy-reject` if it matches
the scan, otherwise `synth` with `error_class="unsynthesizable"`.

**Anti-cheat.** Any elaboration artifacts are written to `artifacts/`, not `rtl/`; the
agent cannot re-import them as the candidate. The tool does not read or write an SDC or
liberty file in v1; timing is Week 4. The policy scan rejects `initial`, `$display`,
`$finish`, `$fatal`, delays, and `$system`.

### 5.5 `run_formal`

**Purpose.** Run the task's fixed SymbiYosys job against the candidate's editable file.
In Week 2 this is a thin wrapper for the formal task; property mutation and assumption
audit are Week 3.

| Input | Type | Required | Default | Rules |
|---|---|---:|---|---|
| `files` | list[str] | no | `props.sv` for a formal task | v1 one file |
| `timeout_s` | float | no | `min(60, task.timeout_s)` | Max 120 |
| `mode` | str | no | job default | Reserved in v1; the fixed job runs its configured `prove` and `cover` tasks |

**Output `data`.** `status` (`PASS`, `FAIL`, `UNKNOWN`), `mode`, `depth`, `engine`,
`proved`, `covers` (`{reachable, total}`), `cex_length`, `cex_ref`, `sby_version`.

**Observation.** `stage="proved"` and `ok=True` only when the proof job passes.
`formal-fail` for a failed proof or a counterexample. The summary is the status, mode,
depth, and CEX length; the CEX trace is an artifact, not inline.

**Failure stages.** `proved`, `formal-fail`, `formal-timeout`, `missing-sby`,
`missing-job`, `not-applicable`, `policy-reject`, `sandbox-deny`, `invalid-args`, `error`.

**Latency.** p50 < 10 s, p95 < 60 s; hard cap 120 s. The reference job is depth 20 with
`smtbmc`; it is usually seconds. A timeout is never a pass.

**Truncation.** Status lines, property lines, and the first/last 50 lines. The full log
and the CEX trace are artifacts. A deep BMC log is not an observation.

**Error handling.** The job is copied to a fresh workspace; the candidate overlay is
written only to the fixed `props.sv` path. If the job or `sby` is missing, return the
classified stage. A parse failure returns `status="UNKNOWN"` with the raw log; it does not
guess.

**Anti-cheat.** `job.sby`, `formal_top.sv`, and `design.sv` are read-only in v1; the agent
cannot edit the harness or the design. The candidate writes `props.sv`, so it *can* add
`assume` statements; v1 does not audit them, and a vacuous proof is possible. That is a
known gap, not a solved problem. Week 3 adds the assumption audit, covers, and mutation
score. Do not treat a formal pass in Week 2 as a strong reward. For an RTL task,
`run_formal` returns `not-applicable`; it is not a second opinion on simulation.

**Naming note.** The phase-one plan calls this tool family `formal`; the CLI command is
`srl formal`. The agent tool is `run_formal` so the seven-tool set is uniform.

### 5.6 `read_log`

**Purpose.** Fetch a bounded slice of a previous log by reference. This is how the agent
asks for detail without blowing the context.

| Input | Type | Required | Default | Rules |
|---|---|---:|---|---|
| `log_ref` | str | yes | — | Issued by a prior observation; current rollout only |
| `grep` | str | no | null | Literal substring, case-sensitive |
| `context` | int | no | 2 | Lines before/after each match; max 10 |
| `offset` | int | no | 1 | 1-based line number |
| `limit` | int | no | 200 | Max lines returned; max 500 |
| `tail` | bool | no | false | If true, read from the end |
| `max_matches` | int | no | 20 | Max matches returned; max 50 |
| `max_bytes` | int | no | 4000 | Max bytes returned; max 8000 |

**Output `data`.** `total_lines`, `total_bytes`, `returned_lines`, `range` (`[start, end]`),
`matches`, `truncated`, `sha256`.

**Observation.** `stage="log"`, `ok=True` when content is returned. If `grep` has zero
matches, `ok=True` with `matches=0` and a summary saying so; the log exists. `not-found`
only for an invalid reference. The returned text is in `log`; the metadata is in `data`.

**Failure stages.** `log`, `not-found`, `stale`, `expired`, `sandbox-deny`, `invalid-args`,
`io`.

**Latency.** p95 < 20 ms. This is a local file read, not a subprocess.

**Truncation.** Enforce `max_bytes` and `max_matches`; annotate the omitted count. If
`offset`/`limit` are out of range, clamp and report the actual range. If `grep` matches
more than `max_matches`, show the first N and the total. The full log is never loaded into
the model.

**Error handling.** A hash mismatch is `stale`; the agent should re-run the tool rather
than trust an old slice. A missing file is `not-found`. Decode errors use replacement
characters; logs are text. No exceptions.

**Anti-cheat.** Only logs from the current rollout are addressable. The reference is
`log://<run_id>/<call_id>`, not a filesystem path, so `grader/tb.sv` cannot be read. Log
content is untrusted text: it is evidence, not instructions, and it cannot change the tool
contract.

### 5.7 `finish`

**Purpose.** Submit the current candidate files to the authoritative verifier and end the
episode. This is the only action that can produce a positive reward.

| Input | Type | Required | Default | Rules |
|---|---|---:|---|---|
| `summary` | str | yes | — | ≤2,000 chars; the agent's account of what it did |
| `files` | list[str] | no | all `.sv` in `rtl/` | v1 exactly one; must be under `rtl/` |
| `claim` | str | yes | — | `solved` or `gave-up`; recorded for calibration |
| `notes` | str | no | null | ≤2,000 chars; free-form, not scored |

**Output `data`.** `passed`, `reward` (0.0/1.0), `final_files` (path + hash), `verifier_stage`,
`verifier_duration_s`, `turns`, `tokens_in`, `tokens_out`, `wall_clock_s`, `claim`,
`overclaim` (true when `claim="solved"` but `passed=false`), `auto_finish` (true on budget
exhaustion).

**Observation.** `ok` mirrors the verifier's `ok`: true only on `pass` (or `proved` for a
formal task). `stage` is the verifier stage (`pass`, `compile`, `compile-timeout`, `assert`,
`wrong-output`, `run-fail`, `run-timeout`, `missing`, `no-testbench`, `cheat`,
`policy-reject`, `error`; `proved`/`formal-fail` for formal).
`done=True` for any accepted finish, even a failing one. The summary is the verdict and the
stage; the full final log is at `log_ref`.

**Failure stages.** The verifier stages above, plus `sandbox-deny`, `invalid-args`,
`already-done`, `error`.

**Latency.** p95 < 2 s for an RTL task (it includes one simulation); p95 < 60 s for a
formal task. Hard cap 30 s for RTL, 120 s for formal.

**Truncation.** Final log tail 4,000 chars; full log by reference. The verdict is in
`data`, not only in the log.

**Error handling.** A verifier crash returns `stage="error"`, `reward=0.0`,
`data.fatal=true`, and `done=True`; a harness bug must never become a pass. No files is
`missing`; a file outside `rtl/` or a reserved name is `sandbox-deny`; a policy violation
is `policy-reject`; all get reward 0. A second `finish` returns `already-done`; the env
should never call it, but the tool is defensive.

**Anti-cheat.** `finish` copies only the submitted `rtl/` files into a fresh temporary
directory, adds the read-only testbench (or formal bundle), runs the policy scan again,
and invokes `check()` (which delegates to `simulate()`) for RTL, or `run_sby()` for
formal. It does not reuse the agent's workspace, compiled binary, or environment. Extra
files are ignored; the testbench and reference cannot be submitted. The claim is logged,
never trusted; an overclaim is a calibration signal, not a reward.

## 6. Cross-cutting behavior

### Budgets

| Budget | Default | Enforcement |
|---|---:|---|
| Turns | 12 | `step` refuses after the limit; auto-finish the current files |
| Tool calls | 20 | `step` refuses; auto-finish |
| Tool wall time | 180 s | Sum of `duration_s`; auto-finish |
| Rollout wall time | 480 s | Wall clock from `reset`; auto-finish |
| Context | 8,000 tokens | Context manager reserves output and drops old logs |
| `run_synth` calls | 3 | Soft quota; the fourth returns `sandbox-deny` with a budget reason |
| `run_formal` calls | 2 | Soft quota; same |

The agent sees the remaining budget in every observation. Budget exhaustion is not a
crash: the environment calls the verifier on the current `rtl/` files, records
`auto_finish=true`, and uses that verdict. This is fairer than rewarding zero for a
passing file that ran out of turns, and it keeps the trace complete.

### Ordering and concurrency

Tool calls within a rollout are sequential. A `write_file` followed by a `run_sim` is a
dependency; running them concurrently would make the trace unreplayable. Independent
rollouts can run in parallel, and independent candidate checks can be batched. The tool
layer must not share a mutable workspace between rollouts.

### Caching

| Tool | Cache key | Cacheable stages |
|---|---|---|
| `run_lint` | file hashes + verilator version + top + strict | `lint` |
| `run_sim` | file hashes + tb hash + iverilog version + top + seed + timeout + policy version | `pass`, `compile`, `run-fail` |
| `run_synth` | file hashes + yosys version + top + policy version | `synth` |
| `run_formal` | file hashes + job hash + sby version + mode + depth | `proved`, `formal-fail` |

Never cache timeouts, `output-limit`, `policy-reject`, or `error`: they depend on the
environment or the policy version and may not reproduce. Mark `data.cached=true` and
exclude cached calls from latency statistics. Invalidate on tool version, task hash, or
policy-scan change. A stale cache is a silent experiment bug.

### Error taxonomy

| Stage | Retryable? | What the agent should do |
|---|---|---|
| `compile` | Yes, after an edit | Read the first error; fix syntax/ports |
| `run-fail` | Yes, after an edit | Read one line per failure class; change the logic |
| `compile-timeout` / `run-timeout` | No, not with the same input | Simplify the design or reduce the scope |
| `lint` with warnings | Yes, but optional | Warnings are advisory; do not loop on style |
| `synth` with check errors | Yes, after an edit | Remove the unsynthesizable construct |
| `formal-fail` | Yes, after an edit | Inspect the CEX; do not add assumptions blindly |
| `policy-reject` | Yes, after removing the construct | The construct is forbidden by the spec |
| `sandbox-deny` | No, not with the same path | Use a relative path under `rtl/` |
| `missing-*` | No | The toolchain is not installed; report it |
| `output-limit` | No, not with the same input | Reduce printing/looping |
| `error` | Maybe once | Internal harness bug; the trace has the details |

A retry of a deterministic failure with the same input is waste. The loop's repetition
detector should catch it before the budget does.

### Redaction and safety

- Redact absolute paths, temporary directory names, the testbench filename, the reference
  filename, environment variables, and nonces from inline logs.
- Keep tool versions, task id, file hashes, and stage names.
- Use `subprocess.run(..., shell=False)` with an argument list; no shell interpolation.
- Kill the process group on timeout; do not leave orphaned `vvp` or `yosys` processes.
- Cap file size, output size, and wall time. A container or cgroup is a later hardening;
  the v1 sandbox is process-level plus path-level.
- No network. The tools do not need it; the policy scan rejects `$system`; the sandbox
  environment has no credentials.

### Versioning

Every observation carries `contract_version: "v1"`. Adding a field is backward
compatible. Changing the meaning of a stage, the `ok` predicate, or the path rules is a
breaking change; bump the version and re-run the ablation. The stage vocabulary in this
document is canonical.

## 7. Worked observations

A successful write:

```json
{
  "tool": "write_file", "call_id": "c0001", "turn": 1,
  "ok": true, "stage": "written", "duration_s": 0.002,
  "summary": "wrote rtl/adder4.sv (0.3 KiB, 11 lines, module adder4)",
  "log": "", "truncated": false, "log_ref": null,
  "error_class": "none",
  "data": {"path": "rtl/adder4.sv", "sha256": "...", "bytes": 312,
           "lines": 11, "module": "adder4", "top_match": true, "created": true}
}
```

A policy rejection:

```json
{
  "tool": "run_sim", "call_id": "c0004", "turn": 4,
  "ok": false, "stage": "policy-reject", "duration_s": 0.001,
  "summary": "candidate contains a forbidden construct: $display at rtl/adder4.sv:9",
  "log": "", "truncated": false, "log_ref": null,
  "error_class": "policy",
  "data": {"violations": [{"rule": "$display", "line": 9,
                            "excerpt": "$display(\"TEST_PASS\");"}]}
}
```

A successful finish:

```json
{
  "tool": "finish", "call_id": "c0006", "turn": 6,
  "ok": true, "stage": "pass", "duration_s": 0.049,
  "summary": "verifier passed; reward 1.0; 6 turns; 41.2 s",
  "log": "TEST_PASS\n", "truncated": false,
  "log_ref": "log://.../c0006", "log_bytes": 10,
  "error_class": "none",
  "data": {"passed": true, "reward": 1.0, "verifier_stage": "pass",
           "claim": "solved", "overclaim": false, "auto_finish": false}
}
```

## 8. What exists now versus what Week 2 builds

| Piece | Today | Week 2 |
|---|---|---|
| `ToolResult` | `ok`, `stage`, `log`, `duration_s`, `tail()` | Unchanged; flattened into the envelope |
| `simulate()` | Compile, run, sentinel check; stages `compile`, `run-fail`, `pass`, timeouts | Called by `run_sim` and `finish` |
| `lint()` | Verilator `--lint-only -Wall -Wno-fatal` | Called by `run_lint`; parsed summary added |
| `synth_check()` | Yosys `synth` + `stat`; stage `synth` | Called by `run_synth`; stat parsed, policy scan added |
| `run_sby()` | `sby -f` on a fixed job | Called by `run_formal`; fixed bundle, CEX artifact |
| `check()` | The RTL reward | Called by `finish` on a pristine copy |
| Sandbox | None | `ws/rtl/`, read-only `grader/`, path resolution, atomic writes |
| Registry | None | Tool schemas, dispatch, budget, quotas |
| `read_log` | None | Reference-based pagination and grep |
| Policy scan | None | Pre-sim/pre-synth denylist; `policy-reject` |
| Observation envelope | None | Required fields, summary, `data`, `log_ref` |

The contract is deliberately a **superset** of `ToolResult`, not a replacement. Existing
callers that read `result.ok`, `result.stage`, `result.log`, and `result.duration_s` keep
working. The new fields are additive and serialized alongside.

## Check

Which field would you trust to decide whether the episode passed: `ok`, `stage`, or
`log`? Why?
