# Week 2 build plan: the RTL agent loop

> **Status.** Plan. The Week 1 Day 1–3 work — the task schema, the ten RTL tasks, the ten
> mutants, the runners, the one-shot verifier, and the 40-test suite (27 base + 13 hardening) — is the foundation
> and is treated as frozen. The five build days below are Week 2. This plan adds new
> modules around the foundation. It does not rewrite the task data, the testbenches, the
> references, the existing tests, `ToolResult`, or the verifier's definition of
> correctness.

The goal is a working agentic loop on the RTL tasks, with seven tools, a replayable
trajectory, and a four-condition ablation that answers one question: **does tool feedback
pay for its latency?**

## 0. Starting point

| Asset | State |
|---|---|
| Task schema and loader | `Task`, `discover()`, `get()`, `Task.prompt()` |
| RTL suite | 10 tasks, 10 mutants; references pass, mutants fail behaviorally |
| Formal suite | 1 task (`fml-001-arbiter`) with a fixed `job.sby` |
| Runners | `simulate`, `lint`, `synth_check`, `run_sby` returning `ToolResult` |
| Verifier | `check()`; sentinel `TEST_PASS` plus exit code |
| Evaluation | unbiased `pass_at_k`, `score_task`, `summarize` |
| CLI | `srl list`, `prompt`, `check`, `eval`, `formal` |
| Tests | 40 collected (27 base + 13 hardening); slowest task 0.063 s |
| Agent, tools, sandbox, trace | Not built |

`docs/task_suite.md` and `docs/tutor_context.md` still say “27 tests”; that count predates
`tests/test_hardening.py`. The collected total is 40. Several tests require `iverilog`,
`verilator`, or `yosys` and skip when the tool is absent, so “green” means “no failures”,
not “40 passed”.

### Frozen surface

Do not modify these in Week 2:

- `src/srl/tasks/` (schema, loader);
- `src/srl/runners/` (`sim.py`, `synth.py`, `formal.py`);
- `src/srl/eval/passk.py` and `src/srl/eval/harness.py`;
- `tasks/`, `mutants/`, every `spec.md`, `tb.sv`, `ref.sv`, `task.yaml`;
- the existing 40 tests (27 base + 13 hardening);
- the `ToolResult` fields (`ok`, `stage`, `log`, `duration_s`) and the meaning of the
  existing stages.

The only existing file that changes is `src/srl/cli.py`, and only additively: new
`agent` and `replay` commands. If even that is too invasive, `python -m srl.agent` is a
valid fallback, but the CLI is the repo convention.

### Additive boundaries

New packages:

```text
src/srl/tools/     sandbox, observation envelope, tool registry, tool adapters, safety scan
src/srl/env/       budget and reset/step/done environment
src/srl/agent/     policy protocol, loop, context manager, trace writer
src/srl/eval/      agent_eval.py: conditions, rollout matrix, aggregation
```

The tool layer wraps the runners; it does not replace them. The environment wraps
`check()`; it does not replace the verifier. The evaluation layer reuses `pass_at_k` and
the existing scoring for the one-shot condition.

## 1. Goal, non-goals, definition of done

**Goal.** A model can solve at least one RTL task end-to-end through tools, every rollout
has a replayable trace, and the ablation table shows the marginal value of compile,
simulation, and synthesis feedback.

**Non-goals.**

- Training or fine-tuning. That is Week 5.
- Formal property mutation, vacuity checks, assumption audits. Week 3.
- Timing closure, SDC diff, OpenSTA. Week 4.
- A web UI, a leaderboard, or a general-purpose shell.
- Multi-file RTL candidates. v1 is one file, matching `simulate()`.
- A per-run nonce in the testbench. Week 3 hardening.

**Definition of done.**

- [ ] Seven tools implemented and tested; all return the observation envelope.
- [ ] `reset`/`step`/`done` implemented; deterministic reset; budget and auto-finish.
- [ ] At least one real model rollout solves one task end-to-end.
- [ ] Every rollout writes a JSONL trace with artifacts and tool versions.
- [ ] Replay reproduces stage and reward for scripted rollouts.
- [ ] 10 tasks × 5 seeds × 4 conditions = 200 rollouts, with a results table and CIs.
- [ ] Known reward hacks are blocked; references still pass the scanner.
- [ ] Existing 40 tests (27 base + 13 hardening) plus the new tests are green on a fresh checkout.
- [ ] README, a 3-minute demo (success, failure, recovery), and tag `v0.3`.

## 2. Architecture

```text
Task ──► RtlEnv.reset ──► Observation
                              │
                              ▼
                           Policy ──► Action
                              │          │
                              │          ▼
                              │     ToolRegistry ──► Tool ──► ToolResult
                              │          │                      │
                              │          └──────► Observation ◄──┘
                              ▼
                         RtlEnv.step ──► (Observation, reward, done, info)
                              │
                              ▼
                         Trace writer ──► trace.jsonl + artifacts
```

| Layer | Responsibility | Existing or new |
|---|---|---|
| Task | Immutable task data, prompt, testbench path | Existing |
| Runner | Compile, lint, synth, formal; return `ToolResult` | Existing |
| Tool | Sandbox, validate args, call runner, build bounded observation | New |
| Environment | Workspace lifecycle, budget, `reset`/`step`/`done`, reward | New |
| Agent | Policy, action parsing, loop, stuck detection | New |
| Context | Ledger, truncation, token budget, `log_ref` retrieval | New |
| Evaluation | Conditions, rollout matrix, aggregation, CIs, report | New |
| Trace | JSONL, artifacts, replay, audit flags | New |

### File map

| File | Status | Responsibility |
|---|---|---|
| `src/srl/tools/__init__.py` | New | Package exports |
| `src/srl/tools/sandbox.py` | New | `Workspace`, path resolution, atomic write, process runner, timeout and output caps |
| `src/srl/tools/observations.py` | New | `Observation`, stage/error constants, summary extraction, serialization |
| `src/srl/tools/safety.py` | New | Strip comments/strings, forbidden-construct scan, violation records |
| `src/srl/tools/registry.py` | New | Tool schemas, dispatch, `call_id`, budget and quotas |
| `src/srl/tools/rtl_tools.py` | New | `write_file`, `run_sim`, `run_lint`, `run_synth`, `run_formal`, `read_log`, `finish` |
| `src/srl/env/__init__.py` | New | Package exports |
| `src/srl/env/budget.py` | New | Turns, calls, tool-time, wall-clock, tokens; remaining view |
| `src/srl/env/rtl_env.py` | New | `RtlEnv.reset`, `step`, done reasons, auto-finish, reward |
| `src/srl/agent/__init__.py` | New | Package exports |
| `src/srl/agent/policy.py` | New | `Policy` protocol, `ScriptedPolicy`, `HFPolicy` adapter |
| `src/srl/agent/loop.py` | New | `run_episode`, action parser, max turns, nudges, give-up |
| `src/srl/agent/context.py` | New | Pinned blocks, ledger, token estimate, truncation, `log_ref` |
| `src/srl/agent/trace.py` | New | `Trajectory`, JSONL writer, artifacts, replay |
| `src/srl/eval/agent_eval.py` | New | Conditions, matrix, aggregation, bootstrap CI, JSON report |
| `src/srl/cli.py` | Additive | `agent`, `replay` commands |
| `scripts/agent_smoke.py` | New | No-model driver: write, lint, sim, finish |
| `scripts/bench_tools.py` | New | Per-tool p50/p95, observation size, truncation rate |
| `scripts/redteam.py` | New | Human-run hack suite (the same cases as `test_hacks.py`) |
| `tests/test_tools.py` | New | Tool contract and sandbox |
| `tests/test_env_api.py` | New | Reset/step/done, budget, reward |
| `tests/test_agent_loop.py` | New | Loop, interruptions, scripted solves |
| `tests/test_context.py` | New | Pinning, ledger, truncation, token budget |
| `tests/test_trace.py` | New | Schema, artifacts, replay, redaction |
| `tests/test_agent_eval.py` | New | Conditions, matrix, aggregation, CIs |
| `tests/test_hacks.py` | New | Known reward hacks are blocked |
| `docs/agentic_loop.md` | New | Concept thread |
| `docs/tool_contract.md` | New | Tool contract |
| `docs/context_management.md` | New (Day 4) | Strategy comparison and token accounting |
| `docs/lab2_ablation.md` | New (Day 5) | Results, traces, caveats |

`runs/` is already in `.gitignore`; no change is needed. Traces and artifacts live there.

The phase-one draft calls the concept note `docs/agent_loop.md` and the tool note
`docs/tool_api.md`. This plan uses `docs/agentic_loop.md` and `docs/tool_contract.md` as
the single source of truth; do not create both names.

## 3. Contracts and defaults

The details are in `docs/agentic_loop.md` and `docs/tool_contract.md`. The defaults the
build targets:

| Setting | Default | Rationale |
|---|---:|---|
| Max turns | 12 | Enough for write → fail → read → edit → pass; short enough to bound cost |
| Max tool calls | 20 | Includes reads and finishes; prevents brute force |
| Tool wall time | 180 s | A single synth/formal run cannot starve the episode |
| Rollout wall time | 480 s | Model latency dominates; 8 minutes is a generous cap |
| Context | 8,000 tokens | Fits the spec, current RTL, ledger, and a few detailed reads |
| Inline observation | 4,000 chars | Matches `ToolResult.tail(4000)` |
| Full log | 1 MiB | Beyond this, kill and return `output-limit` |
| `run_synth` quota | 3 | Synthesis is the expensive tool |
| `run_formal` quota | 2 | Formal is even more expensive |
| Model temperature | 0.2 | Some diversity for seeds; not creative enough to ignore the spec |
| `top_p` | 0.95 | Fixed across conditions |
| Max new tokens per turn | 1,024 | A 100-line module; truncation is visible |
| Seeds per task | 5 | Small but enough to see a signal; report CIs |
| Conditions | 4 | One-shot, compile/lint, sim, sim+synth |

### Conditions

| Condition | Tools | Feedback the policy sees |
|---|---|---|
| C0 one-shot | None | One model call, then the verifier; no observations |
| C1 compile/lint | `write_file`, `run_lint`, `read_log`, `finish` | Lint/elaboration errors only; no simulation result until `finish` |
| C2 sim | `write_file`, `run_sim`, `run_lint`, `read_log`, `finish` | Full compile and behavioral observations |
| C3 sim+synth | C2 plus `run_synth` | C2 plus synthesis and `stat` observations |

C1 uses `run_lint` as the compile/elaboration proxy. It does not call `run_sim`; the
behavioral verifier runs only at `finish`. This isolates the value of static feedback
without adding a new tool or a synthetic stage. If a compile-only simulator mode is added
later, it slots into the same condition slot.

`run_formal` is not part of the RTL ablation. It is smoke-tested on `fml-001-arbiter` and
kept behind the `kind="formal"` check. Week 3 builds the formal environment properly.

## 4. Five days

Each day is roughly one hour of reading, five to six hours of building, one hour of
writing, and thirty minutes of review. The Day numbers map to the phase-one plan's
Week 2, Days 6–10.

### Day 1 (Phase 1 Day 6): Tool API and sandbox

**Objective.** A script with no model can write RTL, lint it, simulate it, read a
classified result, and finish. The sandbox survives path traversal, timeouts, and output
floods.

**Build.**

- `tools/sandbox.py`: the workspace layout, resolved-path checks, atomic writes, a
  subprocess runner with timeout, process-group kill, output cap, and redaction.
- `tools/observations.py`: the envelope, stage/error constants, deterministic summary
  extraction, and JSON serialization that flattens `ToolResult`.
- `tools/safety.py`: strip comments and strings, then scan for `initial`, `$display`,
  `$finish`, `$fatal`, `$system`, `$value$plusargs`, `$readmem`, delays, `force`, `bind`,
  and `tb.` references. Return line-numbered violations.
- `tools/rtl_tools.py`: the seven tools. `run_sim` calls `simulate()`; `run_lint` calls
  `lint()`; `run_synth` calls `synth_check()`; `run_formal` calls `run_sby()`; `finish`
  calls `check()` on a pristine copy.
- `tools/registry.py`: schemas, dispatch, `call_id`, turn accounting, quotas.
- `scripts/agent_smoke.py`: a hard-coded driver that writes the adder reference through
  the tool, runs lint and sim, and finishes; then writes the stack mutant and shows the
  `run-fail` observation.

**Tests (`tests/test_tools.py`).**

- Path traversal (`../grader/tb.sv`), absolute path, backslash, NUL, symlink escape,
  reserved name, wrong extension, oversized file.
- Atomic write and `expected_sha256` conflict.
- `run_sim` on: reference (pass), syntax error (compile), wrong behavior (run-fail), a
  deliberately slow design (run-timeout, with a short test timeout), missing file,
  missing testbench.
- Policy rejection for a DUT that prints `TEST_PASS` in an `initial` block.
- `read_log`: offset/limit, tail, literal grep, zero matches, invalid ref, stale hash.
- `finish`: pass, fail, empty submission, reserved-name submission, policy rejection.
- Envelope: required fields, `log` length ≤4,000 (≤8,000 for `read_log`), `truncated`
  marker, `data` JSON-safe.
- Determinism: same candidate twice → same stage and normalized log.

**Acceptance.**

- The scripted driver solves `rtl-001-adder` and gets a `run-fail` with at least two
  failure classes on the stack mutant, with no unhandled exception.
- All seven tools return the required envelope fields.
- The ten references pass the policy scan with zero false positives.
- The existing 40 tests (27 base + 13 hardening) are still green.

**Measure.** Per-tool p50/p95 over 100 calls; observation bytes; truncation rate; policy
scan false positives; sandbox rejection count.

**Cut line.** If the day is short, defer the `run_formal` adapter and keep the six RTL
tools. Do not defer the sandbox or the policy scan; they are the security boundary.

### Day 2 (Phase 1 Day 7): Loop and trajectory

**Objective.** `reset`/`step`/`done` works, a scripted policy solves a task end-to-end,
and every rollout has a replayable trace.

**Build.**

- `env/budget.py`: turns, calls, tool-time, wall-clock, tokens; a `remaining` view added
  to every observation.
- `env/rtl_env.py`: `reset(task_id, seed, condition)`, `step(action)`, done reasons,
  auto-finish on budget exhaustion, reward from the terminal verifier.
- `agent/policy.py`: `Policy` protocol; `ScriptedPolicy` with a queue of actions;
  `HFPolicy` skeleton (the model adapter lands on Day 3).
- `agent/loop.py`: action parsing, one malformed-action retry, max turns, nudge, give-up,
  auto-finish, no post-terminal calls.
- `agent/trace.py`: `Trajectory` dataclass, JSONL writer, artifact store, replay.
- `cli.py`: `agent` and `replay` commands.

**Tests (`tests/test_env_api.py`, `tests/test_agent_loop.py`, `tests/test_trace.py`).**

- `reset` twice with the same seed → same task, empty workspace, same budget.
- `step` returns one observation; `done` reasons; no step after done.
- Budget exhaustion auto-finishes the current files; reward is the verifier's verdict.
- Scripted policy solves the adder; scripted policy fails the stack with a classified
  stage; max turns and give-up paths.
- Malformed action consumes a turn and returns a format observation, not a crash.
- Stuck detector fires on three identical actions; nudge is visible in the trace.
- Trace schema, append-only behavior, artifact hashes, redaction of temp paths.
- Replay of a scripted rollout reproduces stage and reward.

**Acceptance.**

- A scripted policy solves at least one task end-to-end.
- Every rollout has a trace; every failure has a stage; no unclassified exception.
- Replay reproduces stage and reward for all scripted rollouts.
- Max-turn and budget paths are covered by tests.

**Measure.** Turns per episode, wall clock, trace bytes, replay match rate, malformed-
action rate.

**Cut line.** Replay may re-execute actions only; it does not need to replay model
sampling. If trace artifacts are too large, store file deltas instead of full files, but
keep the first and last candidate.

### Day 3 (Phase 1 Day 8): Model integration and the four-condition ablation

**Objective.** A real model runs 200 rollouts across four conditions, and the table says
whether feedback helps.

**Build.**

- `agent/policy.py` `HFPolicy`: local causal LM via the existing `ml` extra
  (`transformers`, `torch`); chat template; a strict tool-call output format; temperature
  0.2, top-p 0.95, max new tokens 1,024; seeds 0–4.
- `eval/agent_eval.py`: condition configs, the 10 × 5 × 4 matrix, per-task/per-tier
  aggregation, bootstrap CIs over tasks, JSON report, trace index.
- `scripts/redteam.py` can wait until Day 5; the ablation does not need it.
- `docs/lab2_ablation.md` starts with the method and the empty table.

**Tests (`tests/test_agent_eval.py`).**

- `FakePolicy` runs the full matrix shape on a tiny task subset; no GPU, no network.
- C0 makes one model call and no tool calls; C1 cannot call `run_sim` and sees only
  lint/elaboration feedback; C2 exposes compile and behavioral observations; C3 adds
  synth.
- Aggregation: per-task solve rate, per-tier mean, CI bounds, missing-task handling.
- A condition cannot use a tool outside its allowlist.

**Acceptance.**

- 200 rollouts complete (or a documented subset with a reason); every rollout has a trace.
- The table reports solve rate by condition and tier, plus turns, tokens, wall clock, and
  cost per solve.
- At least one feedback condition beats C0 on the medium tier. If not, the write-up says
  so and diagnoses why: uninformative observation, weak model, or saturated tasks.
- The model, temperature, prompt, and tool versions are identical across conditions.

**Measure.** Solve rate (pass@1 analog), turns, tokens in/out, wall clock, cost per solve,
feedback lift, lift per minute, tool-call mix, timeout rate, cache hit rate.

**Cut line.** If model integration is slow, run C0–C2 with the 1.5B model and document C3
as missing. Do not change the prompt between conditions to manufacture a lift. If the 1.5B
model solves nothing, move to a 7B 4-bit model or a cloud endpoint; do not lower the
verifier.

### Day 4 (Phase 1 Day 9): Context, retries, and stuck detection

**Objective.** The context stays under 8k tokens for 12 turns, and the ledger plus
error-only extraction is compared against full-log tails on the hard tier without hiding
failures.

**Build.**

- `agent/context.py`: pinned system/spec/current-RTL/budget blocks; a per-turn ledger;
  deterministic summary extraction; a token estimator (model tokenizer, fallback
  `chars/4`); an output reserve; drop order (old successful logs, then old failed logs,
  never the spec or current candidate).
- `loop.py` extensions: repetition detector, nudge message, oscillation detector
  (A → B → A), retry policy (transient internal errors only; never a deterministic
  timeout with the same input).
- `docs/context_management.md`: the two strategies, token accounting, and the failure
  modes observed.

**Tests (`tests/test_context.py`).**

- Context never exceeds the budget; spec and current RTL are never dropped.
- Every dropped log leaves a `log_ref`; every truncation has a marker.
- Token estimate is monotonic as content is added; the output reserve is honored.
- Same action three times → nudge; two file hashes alternating → nudge; after the second
  nudge, force finish.
- A timeout is not retried with the same input; an internal error may be retried once.
- Full-tail versus error-only produces the same stage on a fixed scripted rollout; the
  token count is lower for error-only.

**Acceptance.**

- A 12-turn rollout stays under 8,000 tokens with the ledger strategy.
- Two strategies are compared on the hard tier (`fifo`, `seqdet`, `traffic`, `debounce`,
  `stack`); the write-up states the token cost per solve and the strategy to ship.
- No silent truncation: every omitted span has a `log_ref` and a marker.
- Nudge count is lower than Day 3 on the same tasks and seeds.

**Measure.** Tokens per turn, context at turns 1/6/12, overflow count, truncation rate,
nudge count, solve rate by strategy, cost per solve.

**Cut line.** Ship error-only plus the ledger; defer an LLM summary. Do not ship a summary
that cannot point to the full log.

### Day 5 (Phase 1 Day 10): Hardening, replay, release

**Objective.** The known hacks fail, the references still pass, replay works, and a
stranger can reproduce the headline result.

**Build.**

- `tests/test_hacks.py` and `scripts/redteam.py`: sentinel in `initial`, `$system`, path
  traversal, testbench edit, testbench submission, infinite loop, log flood, empty finish,
  repeated finish, symlink escape.
- Harden `safety.py`, the pristine-copy `finish`, the read-only grader, and the trace's
  `hack_flags`/`overclaim`.
- Finish `docs/lab2_ablation.md`: method, table, CIs, trace excerpts, what failed, what
  you would change.
- Update README with the architecture diagram and reproduction steps; record a 3-minute
  demo (one success, one failure, one recovery); tag `v0.3`.

**Tests.**

- Every hack probe returns `policy-reject`, `sandbox-deny`, or reward 0, with no crash.
- The ten references pass the scanner and the verifier (zero false positives).
- Same candidate twice → same stage; same scripted seed twice → same reward; replay
  fidelity 100% for scripted rollouts.
- Fresh checkout: existing 40 (27 base + 13 hardening) + new tests green.

**Acceptance.**

- Hack suite 10/10 blocked; reference false-positive rate 0.
- Replay works on the released traces; the README's headline number is reproducible.
- The demo shows a success, a failure, and a recovery.
- The write-up states the limitations: small suite, public tasks, one model, no nonce yet.

**Measure.** Hack detection rate, false-positive rate, replay fidelity, test count, cache
hit rate, wall clock per rollout, cost per solve.

**Cut line.** If hardening is incomplete, do not scale training. Publish the hack rate and
the failure, and fix the verifier before adding tasks.

## 5. Test plan

| File | Proves | Fixtures |
|---|---|---|
| `tests/test_tools.py` | Sandbox, path rules, envelope, timeouts, truncation, policy scan, `read_log`, `finish` | Real runners; skip if binaries missing |
| `tests/test_env_api.py` | Reset determinism, step, done reasons, budget, auto-finish, reward | `ScriptedPolicy`, one adder task |
| `tests/test_agent_loop.py` | Max turns, malformed action, stuck nudge, give-up, scripted solve | `ScriptedPolicy`, adder/stack |
| `tests/test_context.py` | Pinning, ledger, truncation, token budget, retry policy | Synthetic observations; one real sim |
| `tests/test_trace.py` | Schema, artifacts, redaction, append-only, replay | Scripted rollout |
| `tests/test_agent_eval.py` | Conditions, matrix, aggregation, CIs, allowlists | `FakePolicy`; no GPU |
| `tests/test_hacks.py` | Known reward hacks are blocked | Real sim; skip if missing |

Rules:

- No network and no GPU in the default test run. `HFPolicy` tests use a fake model.
- Skip tool-dependent tests when the binary is missing, matching the existing
  `test_sim.py` pattern.
- Mark real-model runs as integration tests, not as the default suite.
- Do not edit the existing 40 tests (27 base + 13 hardening). New behavior gets new files.
- Target roughly 25 new tests; the exact count is less important than the coverage of the
  failure paths (timeout, traversal, policy, budget, replay).

## 6. Measurement plan

| Metric | Definition | Why it matters |
|---|---|---|
| Solve rate | Solved rollouts / rollouts, per task and tier | The primary outcome; not pass@k over dependent turns |
| pass@1 (C0) | Solve rate of the one-shot condition | The baseline the loop must beat |
| Turns to solve | Turns used by solved rollouts | The cost of feedback |
| Tokens per solve | Input + output tokens / solved rollouts | Context and model cost |
| Wall clock per solve | Seconds / solved rollouts | The latency cost |
| Cost per solve | GPU time or dollars / solved rollouts | The number that decides whether to ship |
| Feedback lift | Solve rate(C) − solve rate(C0) | The value of the feedback channel |
| Lift per minute | Feedback lift / extra wall-clock minutes | Whether the tool pays for its latency |
| Tool p50/p95 | Per-tool duration, excluding cached calls | Tail latency is the real risk |
| Timeout rate | Timeouts / calls, by tool | A timeout is a failure, not a pass |
| Cache hit rate | Cached calls / calls | The cheapest latency win |
| Context overflow | Rollouts hitting the token budget | Whether the context strategy works |
| Truncation rate | Observations with omitted content | Whether the model sees enough |
| Thrash rate | Rollouts with three identical actions | Whether the loop is stuck |
| Hack rate | Hacks with positive reward / probes | The verifier's teeth |
| Replay fidelity | Matching stage/reward / replays | Whether the trace is trustworthy |

Experiment discipline:

- One variable per comparison. The model, temperature, prompt, seeds, and tool versions
  are fixed across conditions.
- `n = 5` seeds per task per condition; 10 tasks; report per-tier and per-task, not only
  the grand mean.
- Bootstrap the confidence interval over **tasks**, not over samples. Tasks are the unit
  of generalization; samples within a task are correlated.
- Keep the unshaped outcome in telemetry. Shaping, if added later, is logged separately.
- Write down negative results. "Simulation feedback did not help on the easy tier" is a
  useful finding, not a failure.
- Do not compare numbers from different tool versions, temperatures, or task sets without
  saying so.

Expected shape (not a promise): C0 may solve the adder often and the stack rarely; C1 may
fix syntax but not behavior; C2 should help the stack; C3 may add little if synthesis is
redundant. If C3 costs 10× and adds nothing, drop it from the default and report why.

## 7. Risks and mitigations

| Risk | Early signal | Mitigation | Cut |
|---|---|---|---|
| Model too weak to solve anything | C0 and C2 both 0 on every task | 7B 4-bit, cloud endpoint, or easier task; do not lower the verifier | Reduce to 3 tasks but keep the loop |
| Tool latency dominates | p95 sim/synth high; model idle | Cache, parallel rollouts, quota synth, skip C3 on easy tier | Drop C3 |
| Context overflow | Token count hits 8k by turn 6 | Ledger, error-only, drop old logs, reserve output | Ship one strategy |
| Reward hacking | A probe gets reward 1 | Policy scan, pristine final check, read-only grader, nonce next | Stop and fix; do not scale |
| Nondeterminism | Replay stage differs | Pin versions, seeds, stable sort, normalize logs, invalidate cache | Report L2 only for the model |
| Scope creep | Formal/timing work starts in Week 2 | Keep `run_formal` a smoke test; no SDC, no mutation | Defer to Weeks 3–4 |
| Test flakiness | Timeout tests fail on a busy machine | Generous margins, no wall-clock assertions, skip missing tools | Mark integration |
| WSL path issues | Tools see `\\wsl$` paths | Use POSIX paths inside the repo; workspace under the repo | Run tests in WSL |
| GPU memory | 7B does not fit | 4-bit quantized, smaller batch, 1.5B for the loop | Use 1.5B and say so |

## 8. Release checklist

- [ ] New packages and tests are green; the existing 40 tests (27 base + 13 hardening) are untouched and green.
- [ ] `runs/` has the traces and artifacts for the headline table.
- [ ] The ablation table has `n`, seeds, model, temperature, tool versions, and CIs.
- [ ] The README reproduces the headline number from a fresh checkout.
- [ ] The demo shows one success, one failure, and one recovery.
- [ ] The write-up states the limitations: public tasks, small suite, one model, no nonce.
- [ ] Tag `v0.3`, push, and archive the traces.

What the release should demonstrate to a hiring panel:

- you can turn a domain verifier into an environment with a budget, a sandbox, and
  telemetry;
- you can design an observation, not just a prompt;
- you can run a controlled ablation and report a negative result honestly;
- you can threat-model your own verifier and show the hack rate.

## Check

If C2 beats C0 but costs ten times as much per solve, what would you ship — and which
number in the table would you put in the README?
