# Phase 1: 10 working days (40 h/week)

Two labs, one artifact each. The point is not to finish the tasks — it is to build the
muscle of **turning domain knowledge into verifiable signal**, and to have public proof
you can do it.

**Daily shape:** 1 h reading · 5–6 h building · 1 h writing · 30 min review.
Write something every day. A lab without a write-up is invisible.

**Definition of done for Phase 1**

- [x] 10 RTL tasks with self-checking testbenches, plus 20 mutants that trigger assertions
- [ ] `srl eval` produces pass@k with `n`, `k`, model, temperature, tool versions
- [ ] One agent loop with tools, traces, and a 4-condition ablation
- [ ] Two public write-ups (Lab 1 and Lab 2)
- [ ] `pytest` green on a fresh checkout in Docker

---

## Week 1 — Lab 1: the eval harness

### Day 1 — Environment and smoke test

| Time | Work |
|---|---|
| 09:00–10:30 | WSL2 + Ubuntu 22.04; `scripts/setup_wsl.sh`; verify `iverilog`, `verilator`, `yosys` |
| 10:30–12:00 | venv, `pip install -e ".[dev]"`, `srl list`, run all four reference tasks |
| 13:00–14:00 | Read VerilogEval (Liu et al., 2023): task format, pass@k, failure modes |
| 14:00–16:30 | Add two tasks of your own (e.g., saturating counter, shift register) with tb + ref |
| 16:30–17:30 | `docs/day01.md`: tool versions, per-task latency, anything surprising |
| 17:30–18:00 | Commit and tag `v0.1` |

**Done when:** `srl check rtl-003-fifo tasks/rtl/rtl-003-fifo/ref.sv` prints `TEST_PASS`
and `pytest` is green.

### Day 2 — Ten tasks and ten mutants

| Time | Work |
|---|---|
| 09:00–12:00 | Add six more tasks: ALU, traffic-light FSM, debouncer, gray counter, barrel shifter, stack |
| 13:00–15:00 | For each task, write a **mutant** (one deliberate bug) and confirm the tb fails |
| 15:00–16:30 | Add a `mutants/` convention and a `tests/test_mutants.py` that asserts each mutant fails |
| 16:30–17:30 | Measure per-task compile/run time; flag anything > 5 s |
| 17:30–18:00 | Update `docs/task_suite.md` with a difficulty/latency table |

**Done when:** 10 references pass, 10 mutants fail, and no task takes > 10 s.

**Status:** complete — 10/10 references pass, 10/10 mutants fail behaviorally, slowest
task 0.063 s. See `docs/task_suite.md`.

Why mutants matter: they are the cheapest proof that your verifier has teeth. A task
whose testbench passes a broken design is worse than no task.

### Day 3 — Harness hardening

| Time | Work |
|---|---|
| 09:00–10:30 | Failure taxonomy: `compile`, `compile-timeout`, `run-timeout`, `assert`, `wrong-output`, `missing`, `cheat` |
| 10:30–12:00 | Make every run deterministic: fixed seeds, pinned tools, no wall-clock in outputs |
| 13:00–15:00 | Add log truncation and a `--json` report; unit-test the pass@k edge cases |
| 15:00–16:30 | Add a content-hash cache for simulation results (key: rtl + tb + tool versions) |
| 16:30–17:30 | Fuzz the harness: empty file, syntax error, infinite loop, `$display("TEST_PASS")` inside the DUT |
| 17:30–18:00 | Write `docs/failure_taxonomy.md` |

**Done when:** the harness survives all five fuzz cases with a classified failure, never
a crash.

**Status:** complete — taxonomy in `src/srl/runners/sim.py`, content-hash cache,
wall-clock normalization, fuzz suite in `scripts/fuzz_harness.py` and
`tests/test_hardening.py`. See `docs/failure_taxonomy.md`.

### Day 4 — First real baseline

| Time | Work |
|---|---|
| 09:00–10:30 | Generate 20 samples × 10 tasks with a local 1.5B–7B coder model (quantized is fine) |
| 10:30–12:00 | Store `runs/<model>/<task>/<idx>.sv` + `samples.jsonl`; compute pass@1 and pass@5 |
| 13:00–15:00 | Repeat with a second model or a second temperature. Keep everything else fixed |
| 15:00–16:30 | Add 95% confidence intervals (bootstrap over tasks) |
| 16:30–17:30 | Sanity-check contamination: do the prompts leak the reference? |
| 17:30–18:00 | Write `docs/lab1_baseline.md` with the table and caveats |

**Done when:** a table with model, temperature, `n`, pass@1, pass@5, CI, and wall-clock.

Do not tune the prompt between conditions. That is the most common way to fool yourself.

**Status:** complete — `docs/lab1_baseline.md`, concept thread in
`docs/concepts/baseline.md`. Qwen2.5-Coder-1.5B, 10 tasks × 20
samples: T=0.2 pass@1 0.085 / pass@5 0.204; T=0.8 pass@1 0.055 / pass@5 0.225.
Failure analysis started: 66% compile (mostly invented clocks/ports), 25% behavioral
asserts. The adder is the only well-solved task (12/20 at T=0.2); seven of ten tasks
have zero solves at that temperature.

### Day 5 — Error analysis and write-up

| Time | Work |
|---|---|
| 09:00–11:00 | Read 50 failing samples. Classify: syntax, wrong interface, wrong behavior, timeout, reward hack |
| 11:00–12:00 | Identify three task-design flaws (ambiguous spec, weak tb, hidden assumption) and fix them |
| 13:00–15:00 | Re-run the baseline on the fixed suite |
| 15:00–17:00 | Write an 800-word post: *What building a Verilog eval harness taught me about model failure* |
| 17:00–18:00 | Update README, tag `v0.2`, push |

**Done when:** the post is public and the repo reproduces the headline number.

**Audit results.** The [Day 5 write-up](lab1_audit.md) links 50 reviewed
failures and the replay of all 400 samples. Five false passes were removed.
The revised suite catches all 20 mutants and passes all ten references.

---

## Week 2 — Lab 2: the agent loop

### Day 6 — Tool API and sandbox

| Time | Work |
|---|---|
| 09:00–10:00 | Read Anthropic's *Writing effective tools for agents* and the MCP quickstart |
| 10:00–12:00 | Define tools: `write_file`, `read_file`, `run_sim`, `run_lint`, `run_synth`, `read_log` |
| 13:00–15:00 | Implement the sandbox: temp workspace per rollout, timeout, output cap, no network |
| 15:00–16:30 | Make every tool return a structured observation (stage, ok, tail, duration) |
| 16:30–17:30 | Add a `tests/test_tools.py` that checks path traversal and timeout handling |
| 17:30–18:00 | Write `docs/tool_api.md` |

**Done when:** a script can write RTL, run sim, and read a classified result without a model.

### Day 7 — The loop

| Time | Work |
|---|---|
| 09:00–12:00 | Implement model → tool calls → observations → repeat; max turns, token budget, stuck detection |
| 13:00–15:00 | Emit a trace per rollout: turns, tool calls, tokens, wall-clock, final stage |
| 15:00–16:30 | Run on three tasks × five seeds; inspect two traces line by line |
| 16:30–17:30 | Add a "give up" action and a final-answer parser |
| 17:30–18:00 | Write `docs/agent_loop.md` |

**Done when:** the agent can solve at least one task end-to-end, and every failure has a trace.

### Day 8 — Ablation

| Time | Work |
|---|---|
| 09:00–12:00 | Four conditions: one-shot, compile feedback, sim feedback, sim + synth feedback |
| 13:00–15:00 | 10 tasks × 5 seeds × 4 conditions; log pass@1, turns, tokens, wall-clock |
| 15:00–16:30 | Plot pass@1 vs. feedback richness; compute cost per solve |
| 16:30–17:30 | Inspect where feedback helps and where it causes thrash |
| 17:30–18:00 | Write the results section |

**Done when:** a table that answers "does tool feedback pay for its latency?"

### Day 9 — Context and retries

| Time | Work |
|---|---|
| 09:00–11:00 | Implement two log strategies: full tail vs. error-only extraction |
| 11:00–12:00 | Add retry policy and a repetition detector (same action three times → nudge) |
| 13:00–15:00 | Compare the two strategies on the hard tier |
| 15:00–16:30 | Measure context growth; find the turn where traces exceed the budget |
| 16:30–17:30 | Write `docs/context_management.md` |
| 17:30–18:00 | Commit |

**Done when:** you can state the token cost per solve and the strategy you would ship.

### Day 10 — Release

| Time | Work |
|---|---|
| 09:00–11:00 | Clean README, add architecture diagram, reproduction commands |
| 11:00–12:30 | Record a 3-minute demo: one success, one failure, one recovery |
| 13:00–15:00 | Write the Lab 2 post: *What an agent needs to debug RTL* |
| 15:00–16:00 | Add both projects to your resume with numbers |
| 16:00–17:00 | Mock interview: explain the env design and the ablation to a nonexpert |
| 17:00–18:00 | Tag `v0.3`, push, share |

**Done when:** a stranger can reproduce your headline result from the README alone.

---

## If you fall behind

Cut task count, not the write-up. Ten tasks and one honest ablation beat forty tasks and
no analysis. The hiring signal is **judgment**, not volume.

## What Phase 2 looks like

- Weeks 3–4: formal environment (SVA, mutation kill rate, CEX classification) and the
  timing-closure environment with anti-cheat.
- Week 5: GRPO on a rented GPU + latency engineering.
- Week 6: capstone, 100+ tasks, public write-up, applications.
