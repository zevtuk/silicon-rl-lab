# Timing-closure environment

Timing closure is the best stress test for the whole idea: multi-objective, tool-heavy,
long-horizon, and trivially cheatable if the agent can edit constraints. This document
specifies an environment that makes cheating hard.

## 1. Why it belongs in the portfolio

- The reward is objective: WNS/TNS from STA.
- The action space is rich: RTL restructuring, pipelining, retiming, constraint edits.
- The horizon is long: synthesize → report → edit → repeat.
- The proxy-reward problem is explicit: estimated vs signoff timing.
- It directly matches the JD's "physical design optimization" and "proxy rewards".

## 2. Task bundle

```
tasks/timing/tmg-001-<name>/
├── task.yaml
├── spec.md
├── design.v          # starting RTL (violates timing)
├── golden.v          # functionally equivalent reference
├── constraints.sdc   # clock + I/O delays; the agent may edit only a whitelist
├── run_synth.tcl
├── run_sta.tcl
├── lib/              # liberty (Sky130 / Nangate45 / ASAP7)
└── vectors/          # equivalence and regression vectors
```

`task.yaml` additions:

```yaml
kind: timing
top_module: top
clock_period_ns: 2.0
baseline_area_um2: 12000
max_area_overhead: 1.20
sdc: constraints.sdc
liberty: lib/sky130_fd_sc_hd__tt_025C_1v80.lib
```

## 3. Action space

| Action | Allowed? | Notes |
|---|---|---|
| Edit RTL | Yes | Primary lever |
| Add pipeline registers | Yes | Must preserve latency contract if specified |
| Retime | Yes | If the flow supports it |
| Edit clock period | No | Hard fail |
| Add `set_false_path` | No (default) | Allowed only in a whitelisted task tier |
| Add `set_multicycle_path` | No (default) | Same |
| `set_disable_timing` | No | Hard fail |
| Change library / corner | No | Hard fail |
| Edit the harness | No | Read-only, hashed |

## 4. Verifier pipeline

```
1. lint                  (Verilator)
2. synthesize            (Yosys -> gate-level netlist)
3. equivalence           (Yosys equiv vs golden)
4. STA, 3 corners        (OpenSTA)
5. SDC diff              (no forbidden edits)
6. area / power budget   (report_design_area, report_power)
7. interface diff        (ports unchanged)
```

Hard fail if any of 1, 3, 4, 5, 6, 7 fails. Timing is checked at **all** corners, not
just the typical one.

### SDC diff

Parse both SDCs into command sets and compare:

```python
FORBIDDEN = {
    "set_false_path",
    "set_multicycle_path",
    "set_disable_timing",
    "set_case_analysis",
    "set_clock_uncertainty",   # unless the value decreases
    "create_clock",            # clock period must match exactly
    "create_generated_clock",
}
```

Allow comments, whitespace, and `set_input_delay`/`set_output_delay` only when the spec
explicitly grants it. Log every difference.

### Equivalence

Yosys:

```tcl
read_verilog golden.v
prep -top top -flatten
design -stash gold

read_verilog candidate.v
prep -top top -flatten
design -stash gate

design -copy-from gold -as gold top
design -copy-from gate -as gate top
equiv_make gold gate equiv
equiv_simple
equiv_induct
equiv_status -assert
```

If equivalence is too slow, use directed + random simulation vectors as a cheaper gate,
and keep equivalence for the final score.

## 5. STA

`run_sta.tcl`:

```tcl
read_liberty $::env(LIBERTY)
read_verilog design.v
link_design top
read_sdc constraints.sdc

report_wns
report_tns
report_checks -path_delay max -group_count 5
report_design_area
```

Parse `wns`, `tns`, `slack`, and area from stdout. Pin the OpenSTA version; report formats
drift.

## 6. Reward

```python
if hard_fail:
    return 0.0

# Normalize by the task target, not by the raw number.
wns_gain = clip((wns - baseline_wns) / abs(baseline_wns), -1.0, 1.0)
area_cost = max(0.0, area / baseline_area - 1.0)

reward = 1.0
reward += 0.3 * wns_gain
reward -= 0.5 * area_cost
reward -= 0.2 * forbidden_edits
reward += 0.1 * (1.0 if lint_clean else 0.0)
```

Multi-objective tasks should report a **Pareto frontier**, not a single scalar. The scalar
is for training; the frontier is for research decisions.

## 7. Curriculum

| Tier | Starting point | Allowed actions | Target |
|---|---|---|---|
| 1 | One violating path | RTL only | WNS ≥ 0 |
| 2 | Multi-path, area pressure | RTL only | WNS ≥ 0, area ≤ 1.1× |
| 3 | Constraint-heavy | RTL + whitelisted SDC | WNS ≥ 0 at 3 corners |
| 4 | Proxy vs signoff | Any | Match signoff within 5% |

Tier 1 is where most rollouts should live. Tier 4 is a research question, not a training
task.

## 8. Proxy rewards

OpenSTA on a small design is fast enough to be the reward. When it is not:

- Use a **cheap estimate** (wireload or a pre-characterized table) for rollouts.
- Re-score the top-k candidates with full STA.
- Calibrate: on 20 designs, measure rank correlation between proxy and signoff. If
  Spearman < 0.8, the proxy is not ready.
- Log both proxy and signoff for every scored candidate. Never train on a proxy you have
  not calibrated.

## 9. Latency

| Step | Small design | Mitigation |
|---|---|---|
| synth | 10–60 s | cache, incremental, smaller design |
| STA | 1–10 s | parallel corners, cache |
| equivalence | 10–120 s | simulation gate first, equiv on top-k |

Cache key: `sha256(rtl + sdc + liberty + tool_versions + corner)`.

## 10. Minimum viable experiment

Before building the full environment, answer one question:

> Given 20 rollouts on a single violating path, does an agent with STA feedback beat an
> agent with synthesis feedback only?

If the answer is no, the environment is not yet informative. Fix the task or the feedback
before scaling.
