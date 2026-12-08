# RTL task suite

Ten RTL tasks, each with a self-checking testbench and one behavioral mutant. This is
the Day 2 baseline for the RTL half of the environment.

## Suite

| task | module | difficulty | tags | compile (s) | run (s) | total (s) | mutant |
|---|---|---|---:|---:|---:|---|
| `rtl-001-adder` | `adder4` | easy | combinational, arithmetic | 0.031 | 0.018 | 0.049 | `no_cin` |
| `rtl-002-prio` | `prio8` | easy | combinational, encoder | 0.030 | 0.017 | 0.047 | `always_valid` |
| `rtl-003-fifo` | `fifo8` | medium | sequential, fifo, memory | 0.030 | 0.016 | 0.046 | `ignore_full` |
| `rtl-004-seqdet` | `seqdet` | medium | sequential, fsm | 0.027 | 0.017 | 0.044 | `non_overlap` |
| `rtl-005-alu` | `alu8` | easy | combinational, arithmetic, alu | 0.028 | 0.020 | 0.048 | `add_for_sub` |
| `rtl-006-traffic` | `traffic_fsm` | medium | sequential, fsm, control | 0.028 | 0.016 | 0.044 | `ignore_ped` |
| `rtl-007-debounce` | `debounce` | medium | sequential, filter, debounce | 0.028 | 0.017 | 0.045 | `two_sample` |
| `rtl-008-gray` | `gray_counter` | easy | sequential, counter, gray-code | 0.029 | 0.016 | 0.045 | `binary_out` |
| `rtl-009-shifter` | `barrel_shifter` | easy | combinational, datapath, shift | 0.028 | 0.035 | 0.063 | `ignore_arith` |
| `rtl-010-stack` | `stack8` | medium | sequential, memory, lifo | 0.028 | 0.016 | 0.044 | `fifo_top` |

Times are wall-clock, measured with `python scripts/bench_tasks.py` on WSL2 with the
OSS CAD Suite Icarus build. *Compile* is `iverilog -g2012`; *run* is `vvp`. Both
include process startup.

The slowest task is 0.063 s. Nothing is near the 5 s flag or the 10 s ceiling, so the
whole suite is cheap enough to sample aggressively.

## Mutation coverage

Every task has exactly one mutant in `mutants/<task-id>/<bug>.sv`. A mutant is a
complete module with the same top-level name and ports as the reference; only the
behavioral bug differs.

`tests/test_mutants.py` asserts that every mutant fails with `stage == "run-fail"`, not
`stage == "compile"`. A mutant that does not compile is not a valid kill, because it
does not prove the testbench checks behavior.

All ten mutants are killed behaviorally.

## Reproduce

```bash
cd ~/silicon-rl-lab
source .venv/bin/activate
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"

python -m pytest -q                 # 40 tests: refs, mutants, loader, pass@k, hardening
python scripts/bench_tasks.py       # latency table above
bash scripts/sim_all.sh             # every reference prints TEST_PASS
```

## Adding a task

1. Create `tasks/rtl/<id>/` with `task.yaml`, `spec.md`, `ref.sv`, and `tb.sv`.
2. Create `mutants/<id>/<bug>.sv` with one behavioral bug.
3. Run `python -m pytest tests/test_sim.py tests/test_mutants.py -q`.
4. Run `python scripts/bench_tasks.py` and append the row above.

## Known gaps

- One mutant per task is a smoke test, not a mutation score. Week 3 expands this for
  formal properties: property mutation, vacuity checks, and assumption audits.
- No timing tasks yet. Week 4 adds SDC-edit detection, equivalence, and WNS rewards.
- The suite is deliberately small and public. Treat these tasks as development data,
  not as a contamination-free eval set.
