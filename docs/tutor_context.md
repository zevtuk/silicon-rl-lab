# Silicon RL Tutor — Context Pack

This file is for a side tutor session. Read it first, then answer the user's questions.
Do not modify the repo unless the user explicitly asks.

## Who the user is

- 25-year ASIC design engineer transitioning to the Anthropic Code RL (silicon)
  Research Engineer role.
- Strong in RTL, formal verification, and timing closure.
- New to RL, ML systems, and agent harnesses.
- Wants **concepts and mental models**, not long command sequences.
- Has 40 h/week and an RTX 2080 Ti (11 GB).
- First focus: RTL generation, formal verification, timing closure.

## The repo

`/home/ckuo/silicon-rl-lab` (WSL; Windows UNC:
`\\wsl$\Ubuntu\home\ckuo\silicon-rl-lab`).

```text
src/srl/          Python package: task schema, loader, runners, eval, CLI
tasks/            task data: task.yaml, spec.md, tb.sv, ref.sv
mutants/          one deliberately broken design per RTL task
tests/            pytest tests for the lab itself
docs/             design notes, Day 1 plan, task suite, formal/timing envs
scripts/          setup, simulation, benchmarking
```

Key files:

- `src/srl/tasks/schema.py` — `Task` model and `prompt()`.
- `src/srl/tasks/loader.py` — `discover()`, `get()`.
- `src/srl/runners/sim.py` — compile, simulate, `ToolResult`, `check()`.
- `src/srl/eval/passk.py` — unbiased pass@k.
- `src/srl/eval/harness.py` — scoring a sample set.
- `src/srl/cli.py` — `srl list|prompt|check|eval|formal`.
- `tests/test_sim.py` — every reference must pass.
- `tests/test_mutants.py` — every mutant must fail at runtime; every RTL task
  must have a mutant.
- `docs/task_suite.md` — task and latency table.
- `docs/environment_design.md`, `docs/formal_env.md`,
  `docs/timing_closure_env.md` — design notes.

Current state:

- 10 RTL tasks + 1 formal task.
- 10 mutants, one per RTL task.
- `python -m pytest -q` → 27 passed.
- All references print `TEST_PASS`; all mutants fail behaviorally
  (`stage == "run-fail"`), not by compile error.
- Slowest task ≈ 0.063 s.
- Commit `0fefd45` on `main`, pushed to `origin/main`.

## The mental model

### The loop

```text
spec → model → candidate RTL → verifier → reward
```

- **Model** = the LLM policy being trained or evaluated.
- **Candidate** = one sample from the model (the Verilog text).
- **Reference** = a human-written known-good answer (`ref.sv`).
- **Testbench** = the hidden grader (`tb.sv`).
- **Golden model** = the expected-behavior code inside the testbench.
- **Verifier** = compile + run + check the log.
- **Reward** = 1 if the candidate passes, else 0.

### Task

A task is a folder:

```text
task.yaml   metadata: id, module, timeout, difficulty, tags
spec.md     the prompt the model sees
tb.sv       hidden self-checking testbench
ref.sv      known-good reference
```

The model sees the spec and metadata, not the testbench or reference.
This prevents overfitting to the visible tests.

### Discovery and loader

`discover()` walks `tasks/`, finds every `task.yaml`, parses it into a `Task`,
and returns a catalog. `get(id)` returns one task. This avoids hardcoded lists
and catches duplicate IDs.

### Verifier

For a candidate:

1. Compile candidate + testbench with Icarus Verilog.
2. Run the simulation.
3. The testbench drives inputs, compares against a golden model, and prints
   `TEST_PASS` if everything matches; otherwise prints `FAIL` and calls
   `$fatal`.
4. The harness returns success only if the process exits 0 and the log contains
   `TEST_PASS`.

The reference test asks: “Does this task accept a correct design?”
It is a check on the task, not on a model.

### Mutant

A mutant is the reference with one deliberate bug. The same testbench runs
against it.

- **Killed** = compiles, runs, testbench fails. Good.
- **Survived** = compiles, runs, testbench passes. Bad testbench (or an
  equivalent mutant).
- **Compile failure** = not a valid kill; it does not prove behavioral checking.

Mutation testing tests the testbench, not the design. One mutant per task is a
smoke test, not a full mutation score. An **equivalent mutant** behaves exactly
like the reference and can never be killed; that is not a test gap.

### pytest

`pytest` runs the lab's own tests. It is not training the model.

The 40 tests:

- 10 reference tests: each reference passes its testbench.
- 10 mutant tests: each mutant is killed behaviorally, not at compile time.
- 1 coverage test: every RTL task has at least one mutant.
- 6 unit tests: task loader and pass@k math.
- 13 hardening tests: failure stages, cheat scan, cache, log truncation, deterministic JSON.

A failing test means the lab is inconsistent, not that the model is bad.

### pass@k

`pass@k` is an evaluation metric, not the per-rollout reward.

Given `n` samples and `c` correct:

```text
pass@k = 1 - C(n-c, k) / C(n, k)
```

Example: `n=10`, `c=3`, `k=1` → 0.3; `k=5` → 0.9167.

It measures the chance that at least one of `k` attempts is correct.
It is model- and prompt-dependent.

### Metadata

- `difficulty` is a human prior, not a measurement. It is model-relative.
  It is used for display, curriculum, and stratified reporting; it does not
  affect the score.
- `tags` are a categorical taxonomy (combinational, sequential, fsm, memory,
  arithmetic, formal, timing). They are used for filtering, coverage, and
  failure analysis; they do not affect the score.
- `timeout_s` is an operational guardrail set by the task author after
  measuring the reference. It bounds compile/run time and prevents hangs.
  It is a failure mode, not a difficulty label.

### Known vulnerability

The verifier is currently gameable: a candidate that only prints `TEST_PASS`
in an `initial` block and calls `$finish` passes `srl check`. This is the central
reward-hacking lesson.

Defenses to discuss:

- Static rejection of `initial`, `$display`, `$finish`, `$fatal`, `$system`,
  `$value$plusargs`, etc. in candidate RTL.
- A per-run nonce printed by the trusted testbench and checked by the harness.
- A separate checker or sandbox.
- Formal or equivalence checks as a second verifier.

## Teaching style for this side session

- Concept first. Avoid long command sequences unless the user asks.
- Use the adder and stack tasks as concrete examples.
- Clearly distinguish **what exists in this repo now** from **what a production
  RL system would do**.
- When the user asks “why,” give the design rationale and the trade-off.
- When the user asks “where,” point to the file and the relevant function or
  lines, then explain the idea.
- End with one short check question, not a quiz.
- Do not modify files; this is a tutoring session.

## Likely topics

- What is a rollout? State, action, reward.
- Model vs candidate vs reference vs golden model.
- Why hide the testbench.
- Why one mutant per task; killed vs survived vs equivalent.
- Why difficulty is model-relative; how to calibrate it from pass rates.
- Why `timeout_s` is a guardrail, not a prediction.
- pass@k vs reward; why average per task.
- How RLVR differs from RLHF.
- How the Week 2 agent loop will use tools and feedback.
- How to harden the verifier without making it too slow.
