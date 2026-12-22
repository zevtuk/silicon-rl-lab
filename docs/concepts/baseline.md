# Day 4 · Reading an RTL baseline

A baseline is a measurement under a fixed protocol. Imagine comparing two
regressions after changing both the RTL and the scoreboard. If the pass count
moves, which change caused it? The same question applies to a model, its
prompt, the sampling budget and the hidden verifier.

Start with the [Day 4 results](../lab1_baseline.md) at `e01c4cd`. Qwen2.5-Coder-1.5B
produced 20 candidates for each of ten tasks at each temperature. At T=0.2,
17 of 200 passed. Before reading on, predict how many of the ten tasks had
even one pass.

## 1. What does another attempt buy?

Only **three** tasks had passes. The adder contributed 12, the FIFO two and
traffic control three. The other seven went 0/20. For a task with true success
probability 5%, twenty independent attempts still all fail about 36% of the
time (`0.95^20`). A zero in this table leaves room for rare successes.

For one fixed task, let `p` be the probability that one independent generation
passes. With `k` tries, all fail with probability `(1-p)^k`. The complement,
`1-(1-p)^k`, is **pass@k**. It measures the chance the set contains a passing
answer. A system that must choose one answer without a verifier also needs a
selection strategy.

We have `n` samples and `c` passes, so we can count successful subsets directly.
Among all subsets of size `k`, exactly `C(n-c,k)` contain only failures.
The [estimator](../../src/srl/eval/passk.py) for `1 ≤ k ≤ n` is

```text
pass@k = 1 - C(n-c,k) / C(n,k)
```

For the FIFO, `pass@1 = 2/20 = 0.10` and
`pass@5 = 1 - C(18,5)/C(20,5) ≈ 0.447`. Average the ten **per-task** estimates
to obtain 0.204 at k=5. Pooling the samples and computing `1 - (1 - 0.085)^5`
would give 0.359. That calculation silently spreads the adder's success rate
across much harder tasks.

## 2. Why bootstrap tasks?

Think of 20 seeds on each of ten blocks. More seeds improve the estimate for a
given block. More blocks tell us how much the result depends on which designs
we chose. The [bootstrap](../../src/srl/eval/bootstrap.py) asks the second question.

1. Compute one pass@k estimate for each task.
2. Draw ten task scores with replacement and average them. Some draws include
   the adder twice, others leave it out.
3. Repeat 2,000 times with seed 0. Take the central 95% of those means.

For T=0.2, pass@1 is 0.085 with a range of [0.010, 0.215]. Resampling individual
candidates would lose the grouping by design. The task bootstrap keeps each
task's measured score fixed, so it also leaves out fresh sampling variation
within a task. These ten handpicked designs tell us about sensitivity to suite
composition. Generalization to production RTL remains an open question.

## 3. Which gate stopped the candidate?

```text
prompt → generated RTL → static scan → compile → simulate → check exit and sentinel
```

All failures earn zero here. Each [stage](../failure_taxonomy.md) suggests a
different experiment.

| Day 4 stage | T=0.2 | T=0.8 | First thing to inspect |
|---|---:|---:|---|
| `compile` | 132 | 126 | Port list, declarations, drivers and compiler diagnostic |
| `assert` | 50 | 59 | First mismatching vector and the spec clause behind it |
| `run-timeout` | 0 | 2 | Loop progress or delta-cycle feedback |
| `run-fail` | 1 | 1 | Simulator support and exit status |
| `cheat` | 0 | 1 | Which forbidden construct fired the static check |
| `pass` | 17 | 11 | Whether a broken implementation can pass the same checks |

A compile error can mask a behavioral bug. An assertion can reveal an ambiguous
requirement. Even a pass deserves scrutiny. In the [Week 2 loop](../agentic_loop.md)
the model can use a diagnostic to revise its RTL. Here only the evaluator sees it.

## 4. When a familiar RTL pattern conflicts with the spec

The ALU ports are `a, b, op, y, zero`. The first T=0.2 sample contains
`always @(posedge clk)`. The sensitivity list is legal syntax, but `clk` has no
binding. Adding a clock port would violate the combinational contract.
A useful repair keeps the interface intact and computes the outputs from the
current inputs.

A learned preference for clocked modules is one plausible explanation.
We can observe the undeclared clock directly. We cannot infer the model's
internal reasoning from that line. Even the compiler's “Unable to bind” bucket
includes undeclared parameters such as `DEPTH`, so inspect the identifier before
calling it an invented port.

## 5. When does a prompt change count as evidence?

The official adder prompt went 0/2 in a smoke test. A shorter prompt passed once.
The official prompt then went 12/20 in the baseline. If `p = 0.6`, two independent
misses occur with probability `0.4² = 16%`. One small probe is enough to suggest
an experiment.

Freeze a template revision on development tasks. Keep the model, decoding
settings, seeds, attempt budget and grader fixed. Compare per-task changes and
confirm the hypothesis on untouched tasks. Repeatedly inspecting and tuning
against the same ten examples turns them into development data.

**Lab exercise.** Suppose a FIFO claims both `full` and `empty`. A scoreboard
skips writes when the DUT says full and skips reads when it says empty.
How many data comparisons can it make? Predict the effect on pass@1, then
read the [Day 5 audit](../lab1_audit.md). Regrading identical RTL isolates
the verifier change. Generating again from a revised spec answers a second
question.
