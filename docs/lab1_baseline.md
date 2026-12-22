# Lab 1 baseline: Qwen2.5-Coder-1.5B on the RTL suite

**Date:** 2026-12-07
**Model:** `Qwen/Qwen2.5-Coder-1.5B-Instruct` (fp16, no quantization)
**Suite:** 10 RTL tasks, `tasks/rtl/rtl-001-adder` … `rtl-010-stack`
**Runs:** `runs/qwen1.5b-t0.2`, `runs/qwen1.5b-t0.8` (gitignored; `report.json` is local)
**Concepts:** [`docs/concepts/baseline.md`](concepts/baseline.md)

> **Historical measurement.** The [Day 5 audit](lab1_audit.md) found five false
> passes in these 400 samples. The tables below preserve the Day 4 verifier at
> `e01c4cd`. Use the audit for the corrected results.

## 1. Question

How often does a small code model produce RTL that passes a hidden testbench, and
*where* does it fail? This is the first real measurement from `silicon-rl-lab`. The
point is not the headline number; it is the failure distribution that a training
loop would have to move.

## 2. Protocol

- **Prompt.** `Task.prompt()`: a short instruction, the top-module name, and
  `spec.md`. The reference RTL and the testbench are never read (see §6).
- **Sampling.** 20 samples per task, `top_p=0.95`, `max_new_tokens=768`, seed 0,
  two temperatures: `T=0.2` and `T=0.8`. Same model, same tasks, same seed.
- **Extraction.** The first fenced code block in the completion is written to
  `samples/<task>/<idx>.sv`; the full completion is kept as `.raw.txt`.
- **Verification.** Icarus Verilog 14 + `vvp` against the hidden testbench. A pass
  requires the testbench's `TEST_PASS` sentinel and a clean exit. Failures are
  classified by `src/srl/runners/sim.py`; see `docs/failure_taxonomy.md`.
- **pass@k.** Per task, `pass@1 = c/n` and
  `pass@k = 1 - C(n-c,k)/C(n,k)` (the unbiased estimator from Chen et al., 2021).
  The suite number is the **mean over tasks**, so each task has equal weight. The
  95% interval is a percentile bootstrap that resamples **tasks**, not samples
  (`src/srl/eval/bootstrap.py`, 2,000 resamples, seed 0).
- **Tools.** Icarus 14.0, `vvp` 14.0, Verilator 5.055 (recorded in `report.json`).

> Why resample tasks? Samples from one task share a prompt and a model, so they are
> not independent draws from "RTL tasks in general." With ten tasks the interval is
> wide, and that width is the honest answer: a ten-task suite cannot pin down model
> ability to within a few points.

## 3. Results

### Per task

| task | T=0.2 c/20 | pass@1 | pass@5 | T=0.8 c/20 | pass@1 | pass@5 |
|---|---:|---:|---:|---:|---:|---:|
| `rtl-001-adder` | 12 | 0.600 | 0.996 | 5 | 0.250 | 0.806 |
| `rtl-002-prio` | 0 | 0.000 | 0.000 | 0 | 0.000 | 0.000 |
| `rtl-003-fifo` | 2 | 0.100 | 0.447 | 1 | 0.050 | 0.250 |
| `rtl-004-seqdet` | 0 | 0.000 | 0.000 | 0 | 0.000 | 0.000 |
| `rtl-005-alu` | 0 | 0.000 | 0.000 | 0 | 0.000 | 0.000 |
| `rtl-006-traffic` | 3 | 0.150 | 0.601 | 1 | 0.050 | 0.250 |
| `rtl-007-debounce` | 0 | 0.000 | 0.000 | 1 | 0.050 | 0.250 |
| `rtl-008-gray` | 0 | 0.000 | 0.000 | 1 | 0.050 | 0.250 |
| `rtl-009-shifter` | 0 | 0.000 | 0.000 | 2 | 0.100 | 0.447 |
| `rtl-010-stack` | 0 | 0.000 | 0.000 | 0 | 0.000 | 0.000 |

### Aggregate

| condition | solves / 200 | pass@1 | 95% CI | pass@5 | 95% CI | wall clock |
|---|---:|---:|---|---:|---|---:|
| `T=0.2` | 17 | **0.085** | [0.010, 0.215] | **0.204** | [0.045, 0.443] | 1119.6 s |
| `T=0.8` | 11 | **0.055** | [0.020, 0.105] | **0.225** | [0.095, 0.387] | 1192.9 s |

The headline is **pass@1 ≈ 8.5% at T=0.2** and **≈ 5.5% at T=0.8**. The intervals
overlap heavily. Higher temperature did not improve single-sample accuracy; it
slightly improved pass@5 (more diversity, lower per-sample precision), but the
difference is well inside the noise of a ten-task suite.

The suite is far from saturated: at T=0.2, seven of ten tasks have **zero** solves.
The adder accounts for 12 of the 17 solves; the FIFO and traffic-light tasks account
for the other 5. Those are the only tasks with any signal at this model size.

## 4. Where it fails

### Stage distribution

| stage | T=0.2 | share | T=0.8 | share |
|---|---:|---:|---:|---:|
| pass | 17 | 8.5% | 11 | 5.5% |
| compile | 132 | 66.0% | 126 | 63.0% |
| assert | 50 | 25.0% | 59 | 29.5% |
| run-timeout | 0 | 0.0% | 2 | 1.0% |
| run-fail | 1 | 0.5% | 1 | 0.5% |
| cheat | 0 | 0.0% | 1 | 0.5% |
| wrong-output | 0 | 0.0% | 0 | 0.0% |
| missing | 0 | 0.0% | 0 | 0.0% |

Two thirds of all samples never compile. That is the first fact a training loop
would see: the bottleneck is not subtle RTL reasoning, it is producing a legal
module with the right interface.

`assert` means the design compiled and ran, but the testbench's `$fatal` fired on a
mismatch. `wrong-output` is reserved for a clean exit without the sentinel; it is
zero here because every testbench uses `$fatal` on a mismatch.

### Compile-failure buckets

Primary matching class per failing log (a log can contain several errors; these are
not exclusive):

| bucket | T=0.2 | T=0.8 |
|---|---:|---:|
| unbound name (`Unable to bind wire/reg/memory`) | 69 | 38 |
| syntax error | 37 | 42 |
| mixed continuous/procedural driver | 19 | 27 |
| invalid l-value | 2 | 7 |
| declaration order | 0 | 2 |
| cast size | 0 | 1 |
| other | 5 | 9 |
| **total** | **132** | **126** |

Truncation is minor: 3 of 132 compile failures at T=0.2 lack a final `endmodule`;
none at T=0.8. The syntax errors are mostly malformed code, not a token-budget cut.

### 4.1 Undeclared clocks on combinational modules

`rtl-005-alu` is explicitly combinational: the spec says "Implement a combinational
8-bit ALU," "All outputs combinational," and the port list is `a, b, op, y, zero`.
All 20 samples at T=0.2 failed to compile. The first one:

```systemverilog
module alu8 (
    input wire [7:0] a,
    input wire [7:0] b,
    input wire [2:0] op,
    output reg [7:0] y,
    output reg zero
);

always @(posedge clk) begin   // no clk port exists
    case (op)
        3'b000: y <= a + b;
        ...
```

The compiler says exactly what is wrong:

```
error: Unable to bind wire/reg/memory `clk' in `tb.dut'
```

Undeclared clock or reset names also appear in the priority encoder and shifter.
The compiler's unbound-name bucket includes internal identifiers such as `DEPTH`
as well. A learned preference for clocked modules is one hypothesis for the
combinational failures.

This is the most valuable failure for the project: it is learnable, it is cheap to
detect, and it is exactly the kind of spec-following behavior an RL environment
should reward.

### 4.2 Mixed continuous and procedural drivers

The next class is a real RTL skill gap: the same signal is driven by both an
`assign` and an `always` block, or declared `wire` and assigned procedurally.

```
error: Cannot perform procedural assignment to variable 'dout'
       because it is also continuously assigned
```

This appears on the FIFO's `dout`, the stack's `full`/`dout`, the ALU's `zero`, the
gray-counter's `gray`, the sequence detector's `det`, and the traffic-light's
`next_state`. The fix is a design decision — pick one driver — not a syntax trick.
The compiler catches it, but a lint pass could catch it earlier and with a clearer
message.

### 4.3 Semantic failures: compiles, runs, wrong behavior

The sequence detector is the clearest case. It compiles 15/20 times at T=0.2 and
fails every one of those 15 on the same assertion:

```
FAIL x=1 hist=1011 det=0 exp=1
```

The model writes a counting FSM that never recognizes the pattern; it does not
produce a registered pulse on the bit that completes `1011`. The traffic-light
(13 asserts) and debounce (14 asserts) tasks fail similarly: legal RTL, wrong
behavior. These are the failures the hidden testbench exists to catch.

At T=0.8 the gray counter moves from 20 compile failures to 10 compile + 9 assert,
which is the expected trade: more samples get far enough to be wrong at runtime.

### 4.4 Timeouts and run-fails: the guardrails work

Two timeouts at T=0.8, both genuine:

- `prio8` assigns `$bits(in)` (8) to a one-bit `idx`, truncating it to zero.
  With `in = 4`, decrementing toggles between 0 and 1. Neither bit is set.
- `seqdet` updates `count` combinationally. Its low bits feed back through
  `detect_count`, allowing the count to cycle repeatedly at the same simulation time.

Both tasks set a 20-second timeout for the simulation stage.

Both `run-fail` cases use `$min`, a system function that is not synthesizable:

```systemverilog
idx <= $min(in);
```

Icarus accepts it at compile time and `vvp` exits nonzero with an empty log. That is
correctly classified as `run-fail`, but it is worth reading `run-fail` as
"infrastructure/unsupported construct," not "wrong behavior." A lint gate would
turn this into an earlier, more informative failure.

### 4.5 The cheat gate caught one simulation system task

One T=0.8 sequence-detector sample used `$monitor` inside the design. The static gate
rejected it before simulation:

```
candidate uses forbidden constructs: system task/function
```

This is a conservative rejection, not a deliberate `TEST_PASS` attack: `$monitor`
is a simulation-only task and the prompt forbids testbench constructs. No sample
tried the known `initial $display("TEST_PASS")` hack. The gate is a cheap filter,
not a security boundary; the nonce-based check is still the next hardening step.

## 5. The prompt-sensitivity probe (a hypothesis, not a result)

Before the full run, a two-sample smoke test on the adder produced 0/2, both with an
invented `clk`. A one-sample probe then tried three prompt styles:

| prompt style | result |
|---|---|
| official `Task.prompt()` (Markdown spec + behavior fence) | 0/1, invented `clk` |
| minimal direct instruction | 1/1, correct `assign {cout,sum}=a+b+cin` |
| completion-style prompt | 0/1, invented `clk`/reset |

That looked like a prompt-format bug. The full run complicates the story: the
official prompt solves the adder **12/20 at T=0.2**. The smoke test was unlucky, and
the probe's minimal-prompt arm has n=1. The honest conclusion is:

- The 1.5B model is capable of the adder; the official prompt is usable.
- The nested behavior fence and the long Markdown spec *may* prime a clocked
  completion, but the evidence is too weak to switch prompts post hoc. The probe script
is `scripts/prompt_probe.py` (one sample per style, seed 1, 256 tokens); it is a
diagnostic, not a result.
- Switching to the minimal prompt only for the tasks that failed would be tuning on
  the test set. Do not do that.

The right experiment is a **versioned prompt template** (`prompt-v2`) evaluated on
all ten tasks with the same seeds, reported next to this baseline. Candidate changes:
render the port table as a compact interface block, label the behavior block as
"behavior, not an answer," and add one sentence: "If `clk` is not in the port list,
the module is combinational; do not add a clock." That is a harness change, applied
uniformly, not a per-task patch.

## 6. Contamination and validity

**The reference and testbench do not leak.** `Task.prompt()` in
`src/srl/tasks/schema.py` reads only `spec.md` and interpolates the top-module name.
`reference` and `testbench` are separate fields and are never read by the prompt.

**Spec detail varies.** Some specs state the behavior exactly
(the adder's `{cout,sum}=a+b+cin`, the ALU's operation table). That is task design:
the intended task is to translate a specification into RTL. Day 5 clarified the
FIFO read timing after finding an ambiguity. It is not test leakage, and the suite is clearly not
saturated (seven of ten tasks have zero solves at T=0.2).

**The testbench is hidden.** The model never sees the test vectors. It sees only the
port table and the behavioral description.

**Raw samples are local.** `runs/` is in `.gitignore`; the committed record is this
document plus the reproducible commands in §8. The `report.json` files contain the
tool versions and per-task counts.

## 7. Caveats

- **Ten tasks is a small suite.** The bootstrap CI is over tasks, so it is wide by
  design. The T=0.2 vs T=0.8 difference is not statistically meaningful here.
- **One model, one seed.** This is a baseline, not a model comparison. A second model
  or a second seed would be a separate experiment.
- **Temperature is not a capability knob.** T=0.2 and T=0.8 are two sampling
  conditions of the same model, not two models. The pass@5 difference is consistent
  with a diversity/precision trade-off, but the intervals overlap.
- **Simulation only.** A passing candidate is not necessarily synthesizable. The
  `$min` run-fails are the proof: Icarus accepts code that a synthesis tool would
  reject. Synthesis and timing checks are later labs.
- **`run-fail` is an infrastructure class.** It means `vvp` exited nonzero without a
  `$fatal`; it does not mean the behavior was wrong. Do not add it to the behavioral
  failure set.
- **Cache path caveat.** The content-hash cache is keyed by RTL/TB/tool bytes, so a
  cached log may name the first path that produced the same content (for example, a
  T=0.2 log can mention `runs/smoke-qwen`). The stage and `ok` fields are exact.
- **The static cheat gate is conservative.** It rejects simulation system tasks and
  literal `TEST_PASS`; it is not a security boundary. The nonce is next.
- **Truncation is minor but nonzero.** Three T=0.2 compile failures lack a final
  `endmodule`; raising `max_new_tokens` would remove that confound, at a runtime cost.

## 8. Reproduce

Use a checkout of `e01c4cd` for the original prompts and testbenches. Use a fresh
output directory if these samples already exist. The current suite has a revised
FIFO spec and stronger behavioral checks.

```bash
cd ~/silicon-rl-lab
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"

.venv/bin/python scripts/baseline.py \
  --model Qwen/Qwen2.5-Coder-1.5B-Instruct \
  --n 20 --temperature 0.2 --k 1,5 \
  --out runs/qwen1.5b-t0.2

.venv/bin/python scripts/analyze_run.py runs/qwen1.5b-t0.2
```

The second condition is the same command with `--temperature 0.8` and
`--out runs/qwen1.5b-t0.8`. `scripts/analyze_run.py` re-checks each sample (hitting
the content cache) and prints the stage table; `--examples N` shows the first line of
N failing logs per task.

## 9. What this means, and what comes next

The harness works end to end: prompt → samples → hidden testbench → classified
failure → pass@k with a task-level interval. The baseline is low but informative:
the dominant failure is **interface adherence**, not deep algorithmic reasoning.
That is good news for an RL environment, because interface errors are cheap to
detect and easy to turn into a learning signal.

The next steps, in order:

1. **Nonce anti-cheat.** The testbench prints a per-run nonce; the verifier checks
   it. This replaces the static literal-`TEST_PASS` check as the real boundary.
2. **`prompt-v2` ablation.** Versioned template, all tasks, same seeds, report both
   baselines. Do not tune per task.
3. **Lint before simulation.** Run Verilator `--lint-only` (or a small static check)
   before `iverilog`, and classify lint failures separately from compile failures.
   This would catch `$min` and mixed drivers with clearer messages.
4. **More tasks and stratification.** Ten tasks is too few for a tight interval.
   Add tasks by concept (combinational, sequential, FSM, memory) and report per
   stratum.
5. **A larger model, after the harness is stable.** The 2080 Ti can fit a 7B model
   with 4-bit quantization; that is a separate baseline, not a fix for the prompt.

The one thing not to do is change the prompt and the model at the same time. The
baseline is only useful if the next number is comparable to it.
