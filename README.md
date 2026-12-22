# silicon-rl-lab

A working lab for turning deep ASIC expertise into **RL environments** for agentic RTL
generation, formal verification, and timing closure.

> Thesis: chip design is an unusually good domain for RL with verifiable rewards.
> Compile, simulate, prove, synthesize, and time are objective, automatable verifiers.
> The job is to make that loop fast, hard to game, and instrumented.

This repo is the substrate: task schema, EDA runners, pass@k evaluation, and the docs
that keep the research honest. The agent loop, formal mutation harness, and timing
environment are the Week 2–4 builds.

## Lab 1 results

The [Day 4 concept thread](docs/concepts/baseline.md) explains pass@k, the
task bootstrap and failure stages. The [original baseline](docs/lab1_baseline.md)
recorded 28 passes in 400 Qwen2.5-Coder-1.5B generations.

The [Day 5 audit](docs/lab1_audit.md) found that three passing FIFOs made
zero data comparisons and two other designs missed asynchronous reset.
Replaying the same RTL with the repaired benches gave **15/200 at T=0.2**
and **8/200 at T=0.8**. The audit includes a [50-sample review](docs/audit/failure_review.md)
and reproduction commands.

## Quickstart (WSL2 / Ubuntu 22.04)

```bash
# Option A: apt + venv (needs sudo)
sudo apt-get update
sudo apt-get install -y build-essential git curl python3 python3-venv python3-pip \
    iverilog verilator yosys gtkwave

git clone <your-fork> silicon-rl-lab && cd silicon-rl-lab
python3 -m venv .venv && . .venv/bin/activate
pip install -U pip && pip install -e ".[dev]"

# Option B: no sudo (installs uv + a managed Python 3.12)
bash scripts/bootstrap_uv.sh

srl list
srl check rtl-001-adder tasks/rtl/rtl-001-adder/ref.sv
pytest -q
```

For formal (`sby`), install OSS CAD Suite and put its `bin/` on `PATH`:

```bash
bash scripts/fetch_oss.sh
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
srl formal fml-001-arbiter
```

## What is here

| Path | Purpose |
|---|---|
| `src/srl/tasks/` | Task schema and discovery (`task.yaml` + `spec.md` + `tb.sv`) |
| `src/srl/runners/` | `iverilog` simulation, `verilator` lint, `yosys` synth, `sby` formal |
| `src/srl/eval/` | Unbiased pass@k and task scoring |
| `src/srl/cli.py` | `srl list / prompt / check / eval / formal` |
| `tasks/rtl/` | RTL generation tasks with self-checking testbenches |
| `tasks/formal/` | SVA + SymbiYosys tasks |
| `mutants/` | 20 behavioral mutants checked by `tests/test_mutants.py` |
| `docs/` | 6-week plan, task suite, environment design, failure taxonomy, anti-reward-hacking |
| `scripts/` | Toolchain checks, WSL setup, latency bench, and the Day 3 fuzz harness |

## Task format

```
tasks/rtl/rtl-001-adder/
├── task.yaml      # id, top_module, difficulty, timeout
├── spec.md        # the prompt: ports, behavior, constraints
├── tb.sv          # self-checking testbench; prints TEST_PASS or $fatal
└── ref.sv         # reference implementation (must pass)
```

```yaml
id: rtl-001-adder
name: 4-bit adder with carry
kind: rtl
difficulty: easy
tags: [combinational, arithmetic]
top_module: adder4
timeout_s: 20
```

Testbench contract: drive the DUT, compare against a golden model, print `TEST_PASS`
and `$finish` on success; call `$fatal(1, ...)` on failure. No delays in DUT code.

Every task ships at least one mutant under `mutants/<task-id>/`: a complete module with the
same ports and one behavioral bug. `tests/test_mutants.py` requires each mutant to fail
with a testbench assertion. See `docs/task_suite.md` for the full suite and latency
table.

## Failure taxonomy and cache

`ToolResult.stage` is a closed vocabulary: `pass`, `compile`, `compile-timeout`,
`run-timeout`, `assert`, `wrong-output`, `run-fail`, `missing`, `cheat`, plus the
environment/tool stages. A bad candidate is always a classified result, never a
traceback. `python scripts/fuzz_harness.py` proves the five hostile cases: empty file,
syntax error, infinite loop, `$display("TEST_PASS")` inside the DUT, and a missing
file.

Simulation results are cached under `~/.cache/srl/sim` by a hash of the RTL, the
testbench, the top module, the timeout, and the exact `iverilog` / `vvp` / `verilator`
versions. `srl check ... --json` emits a sorted, wall-clock-free report. The full
design is in `docs/failure_taxonomy.md`.

## Evaluation contract

`srl eval` consumes JSONL:

```json
{"task_id": "rtl-001-adder", "rtl": "runs/model-a/rtl-001-adder/0.sv"}
{"task_id": "rtl-001-adder", "rtl": "runs/model-a/rtl-001-adder/1.sv"}
```

It reports per-task solve counts and the unbiased pass@k estimator
(Chen et al., 2021). Always report `n`, `k`, model, temperature, and tool versions.

## The plan

- `docs/phase1_day_by_day.md` — 10 days, 8 h/day, Lab 1 (eval harness) + Lab 2 (agent)
- `docs/task_suite.md` — the 10-task RTL suite, mutants, and measured latency
- `docs/hardware.md` — what a 2080 Ti can and cannot do; cloud split
- `docs/environment_design.md` — canonical env spec, reward hierarchy, telemetry
- `docs/timing_closure_env.md` — the timing-closure environment and its anti-cheat rules

## Non-goals

- A chatbot that writes Verilog.
- A leaderboard on a public benchmark everyone has memorized.
- Pretty demos without verifiers.

## License

MIT (add your own `LICENSE` before publishing).
