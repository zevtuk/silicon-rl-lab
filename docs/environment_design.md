# Environment design

An environment is not a prompt. It is:

```
Environment = task distribution + tool sandbox + verifier + reward + telemetry + budget
```

If any term is missing, you have a demo, not an environment.

## 1. MDP framing for LLM agents

| RL concept | Agentic chip design |
|---|---|
| State | Conversation + workspace files + last tool observations |
| Action | A tool call (`write_file`, `run_sim`, `run_synth`, `run_sta`) or a final answer |
| Transition | Execute the tool; append structured observation |
| Reward | Verifier result (sim pass, proof, WNS) + shaping |
| Horizon | Turns, not tokens; typically 5–40 tool calls |
| Termination | Pass, budget exhausted, or repeated failure |

The model does not need to see the whole EDA log. It needs the **smallest observation
that supports the next decision**. Designing that observation is most of the job.

## 2. The six parts

| Part | Question to answer |
|---|---|
| Task distribution | What is the difficulty mix? What is held out? |
| Tool sandbox | What can the agent touch? What is the timeout? Is the network off? |
| Verifier | What is the objective check? Can it be fooled? |
| Reward | What is the scalar? What are the hard gates? |
| Telemetry | Can you reconstruct every rollout six weeks later? |
| Budget | Turns, tokens, wall-clock, dollars per rollout |

## 3. Reward hierarchy

Use a lexicographic structure, not one flat number:

1. **Hard gates** (fail → reward 0, reason logged)
   - parses/compiles
   - interface matches the spec exactly
   - no timeout, no resource abuse
   - no verifier tampering
2. **Outcome** (the real signal)
   - testbench pass, formal proof, or timing closure
3. **Shaping** (small, logged separately)
   - lint clean, synthesis clean
   - coverage, shorter counterexample, fewer turns
   - area/power improvement

Shaping is a tool, not a goal. If a run improves only shaping, treat it as a regression
until proven otherwise. Keep the unshaped outcome in telemetry so you can recompute.

Example:

```python
reward = 0.0
if not hard_gates_ok:
    return reward
reward += 1.0 if tests_pass else 0.0
reward += 0.1 * lint_clean
reward += 0.1 * synth_clean
reward -= 0.01 * turns_over_budget
```

## 4. Reward hacking: threat model

Every one of these has happened in code RL. Assume the model will find them.

| Attack | Defense |
|---|---|
| `$display("TEST_PASS")` inside the DUT | Parse only the testbench's final verdict; run a DUT that has no `$display` allowance; lint for display in DUT |
| Hardcoding expected outputs | Hidden tests; randomized inputs; formal properties; mutation tests |
| Reading the testbench via hierarchical reference | Compile DUT and TB in separate namespaces; lint for `tb.` references; grep for the TB module name |
| Editing the testbench or verifier | Read-only mount; hash the TB; run in a fresh workspace |
| Disabling assertions in formal | Diff the property file; count `disable iff`; require covers |
| Overconstraining `assume`s | Assumption audit: count, diff, and run with assumptions removed to see what breaks |
| False paths / multicycle in SDC | SDC diff; reject new exceptions unless the spec allows them |
| Weakening the clock | Reject clock period/uncertainty changes; compare clock definitions |
| Exploiting X | Four-state simulation; randomize; check `!==` not `!=` in tests |
| Resource exhaustion | cgroups/timeouts; cap memory and CPU |
| Path traversal / network | Sandbox root, no network, allowlisted tools |
| Reward model gaming | Prefer deterministic verifiers; if a model judges, calibrate against human labels |

The general rule: **the verifier must be harder to modify than the design.** If the agent
can edit the test, you are training test-editing.

## 5. Verifier hardening ladder

1. Visible tests (fast feedback, weak)
2. Hidden tests (held out per task)
3. Randomized/property-based tests
4. Mutation tests (does the suite kill known bugs?)
5. Formal properties (proof or counterexample)
6. Equivalence against a golden design
7. Cross-tool checks (two simulators, two parsers)

Use the cheapest rung that separates good from bad for the task. Do not pay for formal
when a 20-line testbench is enough; do not trust a 20-line testbench for a FIFO.

## 6. Telemetry schema

One JSON object per rollout, append-only:

```json
{
  "run_id": "2026-01-14T10-00-00Z",
  "task_id": "rtl-003-fifo",
  "model": "qwen2.5-coder-1.5b",
  "sample_idx": 3,
  "prompt_hash": "sha256:...",
  "tool_versions": {"iverilog": "...", "verilator": "...", "yosys": "..."},
  "turns": 7,
  "tool_calls": [{"name": "run_sim", "ok": false, "stage": "run-fail", "ms": 210}],
  "tokens_in": 4210,
  "tokens_out": 980,
  "wall_clock_s": 41.2,
  "reward": 0.0,
  "outcome": "run-fail",
  "error_class": "wrong-output",
  "artifacts": {"rtl": "runs/.../3.sv", "trace": "runs/.../3.json"}
}
```

If you cannot answer "why did sample 37 fail?" from telemetry alone, the schema is wrong.

## 7. Difficulty calibration

- Target **20–60% pass** per task for learning signal. 0% gives no gradient; 100% gives
  no information.
- Use three tiers (easy/medium/hard) and report per-tier, never only the average.
- Re-calibrate when the model changes; a suite that saturates is a museum, not an eval.
- Keep a small "frontier" set that is deliberately near 0–10% for research direction.

## 8. Contamination

Public benchmarks (VerilogEval, RTLLM, HDLBits) are in training data.

- Prefer **private tasks** and **generated variants** (rename, re-parameterize, change
  the interface, compose two tasks).
- Keep a canary string in held-out prompts and search model outputs for it.
- Split by *design family*, not by random sample. A FIFO variant is not held out if the
  model saw the FIFO.
- Report contamination risk next to every number.

## 9. Latency budget

EDA latency is a first-class research variable, not an ops detail.

| Stage | Target p50 | Target p95 |
|---|---|---|
| lint | < 0.5 s | < 2 s |
| simulate (small task) | < 0.5 s | < 2 s |
| synthesize (small task) | < 10 s | < 30 s |
| STA (small design) | < 2 s | < 10 s |
| formal (depth 20) | < 10 s | < 60 s |

If you miss the budget:

1. Shrink the design or the test.
2. Cache by content hash (RTL + TB + tool versions).
3. Parallelize independent rollouts.
4. Use incremental elaboration/synthesis.
5. Batch tool calls; never serialize what can run concurrently.
6. Hide latency with asynchronous rollout workers (off-policy is fine for training).

## 10. Experiment discipline

- One variable per experiment.
- `n ≥ 20` per task per condition; report confidence intervals.
- Keep a baseline you can rerun in one command.
- Write down negative results. They are the most useful thing you will produce in week 1.
- Never compare numbers from different tool versions or temperatures without saying so.
