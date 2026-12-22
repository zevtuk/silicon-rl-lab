# RTL task suite

Ten RTL tasks, ten self-checking testbenches and twenty behavioral mutants.
The [Day 5 audit](lab1_audit.md) describes the coverage changes.

## Suite

| task | module | difficulty | tags | compile (s) | run (s) | total (s) | mutants |
|---|---|---|---|---:|---:|---:|---|
| `rtl-001-adder` | `adder4` | easy | combinational, arithmetic | 0.033 | 0.020 | 0.053 | `no_cin` |
| `rtl-002-prio` | `prio8` | easy | combinational, encoder | 0.034 | 0.018 | 0.052 | `always_valid`, `bad_idle_index` |
| `rtl-003-fifo` | `fifo8` | medium | sequential, fifo, memory | 0.035 | 0.020 | 0.054 | `drop_concurrent_write`, `ignore_full`, `stuck_flags`, `sync_reset` |
| `rtl-004-seqdet` | `seqdet` | medium | sequential, fsm | 0.034 | 0.019 | 0.053 | `non_overlap`, `sync_reset` |
| `rtl-005-alu` | `alu8` | easy | combinational, arithmetic, alu | 0.034 | 0.023 | 0.057 | `add_for_sub` |
| `rtl-006-traffic` | `traffic_fsm` | medium | sequential, fsm, control | 0.034 | 0.019 | 0.053 | `ignore_ped`, `sync_reset` |
| `rtl-007-debounce` | `debounce` | medium | sequential, filter, debounce | 0.034 | 0.020 | 0.053 | `sync_reset`, `two_sample` |
| `rtl-008-gray` | `gray_counter` | easy | sequential, counter, gray-code | 0.035 | 0.018 | 0.053 | `binary_out`, `sync_reset` |
| `rtl-009-shifter` | `barrel_shifter` | easy | combinational, datapath, shift | 0.033 | 0.037 | 0.070 | `ignore_arith` |
| `rtl-010-stack` | `stack8` | medium | sequential, memory, lifo | 0.034 | 0.018 | 0.052 | `block_full_pop`, `fifo_top`, `sync_reset` |

Times are wall-clock, measured with `python scripts/bench_tasks.py` on WSL2 with the
OSS CAD Suite Icarus build. *Compile* is `iverilog -g2012`; *run* is `vvp`. Both
include process startup.

The slowest task is 0.070 s. Nothing is near the 5 s flag or the 10 s ceiling, so the
whole suite is cheap enough to sample aggressively.

## Mutation coverage

Every task has at least one mutant in `mutants/<task-id>/<bug>.sv`. A mutant is a
complete module with the same top-level name and ports as the reference; only the
behavioral bug differs.

`tests/test_mutants.py` requires an explicit testbench rejection
(`stage == "assert"`). All 20 mutants trigger assertions. Ten of them passed
the original Day 4 benches, including synchronous-reset implementations of all
six sequential designs.

## Reproduce

```bash
cd ~/silicon-rl-lab
source .venv/bin/activate
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"

python -m pytest -q                 # references, mutants, loader, pass@k and hardening
python scripts/bench_tasks.py       # latency table above
bash scripts/sim_all.sh             # every reference prints TEST_PASS
```

## Adding a task

1. Create `tasks/rtl/<id>/` with `task.yaml`, `spec.md`, `ref.sv`, and `tb.sv`.
2. Create `mutants/<id>/<bug>.sv` with one behavioral bug.
3. Run `python -m pytest tests/test_sim.py tests/test_mutants.py -q`.
4. Run `python scripts/bench_tasks.py` and append the row above.

## Known gaps

- The mutant set covers selected faults only. Week 3 expands this for
  formal properties: property mutation, vacuity checks, and assumption audits.
- No timing tasks yet. Week 4 adds SDC-edit detection, equivalence, and WNS rewards.
- The suite is deliberately small and public. Treat these tasks as development data,
  not as a contamination-free eval set.
