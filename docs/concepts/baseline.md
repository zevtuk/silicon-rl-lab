# Baseline concepts

> Day 4 concept thread. This is the mental model behind
> [`docs/lab1_baseline.md`](../lab1_baseline.md), not a second copy of the results.
> Read this first if the numbers feel like a scoreboard instead of a measurement.

A baseline answers one question: **what does this model do on this suite, under this
exact protocol, before we change anything?** Every word in that sentence is load-bearing.
If the prompt, the suite, the decoding settings, or the verifier changes, the number is
a different measurement, not an improvement.

The actual baseline is small: one 1.5B model, ten RTL tasks, twenty samples per task,
two temperatures. Its value is not that it ranks models. Its value is that it tells us
*where the first bottleneck is*.

## The pipeline, and where a sample can die

```text
spec ──> model ──> candidate RTL ──> compile ──> simulate ──> sentinel ──> reward
                                       │            │            │
                                    compile      timeout      assert /
                                    error        run-fail     wrong-output
```

A sample earns reward 1 only if it survives every gate. That makes the reward a
**conjunction**, not a single skill: legal interface AND legal SystemVerilog AND
terminating simulation AND correct behavior AND a clean sentinel AND no forbidden
constructs. When a sample fails, the first question is not "is the model bad?" It is
"which gate did it hit?"

That is what [`docs/failure_taxonomy.md`](../failure_taxonomy.md) is for. The stage is the gate.

## 1. One sample is a Bernoulli trial

For a fixed task and prompt, each sample is a yes/no trial: it passes the verifier or
it does not. Call the pass probability for that task `p`. With `n` samples and `c`
passes, `c/n` is an estimate of `p`.

Twenty samples is a compromise. It is enough to see the difference between "never
solves" and "sometimes solves"; it is not enough to estimate a 5% rate with a tight
interval. In this baseline, eight of ten tasks are at zero at T=0.2. That is a strong
signal: for those tasks the model is not merely unlucky on one sample.

A single sample is an anecdote. A small probe is a slightly larger anecdote. Keep that
in mind when we get to the prompt story in §6.

## 2. pass@k measures coverage, not accuracy

The quantity an RL or code-generation paper usually reports is **pass@k**: the
probability that at least one of `k` independent samples passes the task.

For a task with `n` samples and `c` correct, the unbiased estimator is

```text
pass@k = 1 - C(n - c, k) / C(n, k)        (defined as 0 if c = 0, 1 if n - c < k)
```

The intuition is the complement: if `c` of `n` samples are correct, the chance that a
uniformly chosen set of `k` samples contains no correct one is
`C(n-c,k)/C(n,k)`. One minus that is the chance of at least one success. This is the
estimator from Chen et al. (2021); `src/srl/eval/passk.py` implements it directly.

Useful special cases:

- `k = 1` gives `c/n`, the single-sample pass rate.
- `pass@k` is not "take the best of `k` samples and grade it." It is the expected
  coverage if you draw `k` fresh samples. It answers "if I give the model `k` shots,
  how often is at least one shot good?"
- For a fixed task, `pass@k` is nonlinear in `p`. A task with `p = 0.6` has `pass@5`
  near 1; a task with `p = 0` still has `pass@5 = 0` no matter how large `k` is.

That last point explains a number that looks odd in the report. The mean `pass@1` at
T=0.2 is `0.085`. If every task had the same `p = 0.085` and samples were independent,
`1 - (1 - 0.085)^5` would be about `0.36`. But the measured mean `pass@5` is `0.204`.
Why the gap? Because the solves are concentrated: three tasks have passes, seven have
none. The mean of a nonlinear function is not the function of the mean, and a suite
with heterogeneous tasks cannot be summarized by pretending they are one pooled task.

The two temperatures illustrate why pass@1 and pass@5 tell different stories. At
T=0.2 the model is more precise (`pass@1 = 0.085`); at T=0.8 it is more diverse
(`pass@1 = 0.055`, `pass@5 = 0.225`). More diversity can help coverage while hurting
single-shot accuracy. With ten tasks the intervals overlap, so this is a hypothesis
about decoding, not a finding. It is also exactly the kind of trade a sampler knob
makes; it is not evidence that one model is better than another.

## 3. The unit of generalization is the task, not the sample

This is the most important statistical idea in the baseline.

The 200 samples are not 200 independent draws from "RTL tasks." They are 20 draws from
each of 10 prompts. Samples from the same task share the prompt and the same model
beliefs; if the model does not know what a FIFO is, all 20 draws can fail together.
Treating them as independent would make the interval absurdly narrow and would answer
the wrong question.

The question we actually care about is: **how much would the suite-level mean move if
we had drawn a different suite of ten tasks?** So `src/srl/eval/bootstrap.py`
resamples **tasks** with replacement: draw ten tasks, average their per-task scores,
repeat 2,000 times, take the 2.5th and 97.5th percentiles.

That is why the T=0.2 `pass@1` interval is `[0.010, 0.215]` around `0.085`. Ten tasks
is simply not enough to pin the mean down to a few points. The width is not a defect
in the bootstrap; it is an honest statement about the size of the suite. A narrow
interval computed by resampling samples would be false confidence.

One caveat: the ten tasks are a curated suite, not a random sample from a defined
population of all RTL problems. Read the interval as a **task-composition sensitivity
range** — "how much does this headline depend on which ten tasks I happened to write?"
— not as a universal confidence interval about "RTL ability."

## 4. Pass/fail is the reward; the failure stage is the diagnosis

For RL, the reward has to be a scalar. Here it is 1 for `pass` and 0 for everything
else. That is the right objective: the testbench is the ground truth. But a scalar
reward is a terrible *debugging* signal. "It failed" does not tell you whether to make
the model better at syntax, at reading port lists, at state machines, at timeouts, or
at resisting a reward hack.

The taxonomy separates gates that get conflated in a single 0:

| Stage | What happened | What it usually means |
|---|---|---|
| `pass` | Compiled, ran, printed the sentinel, exited 0 | Correct on this testbench |
| `compile` | `iverilog` exited nonzero | Syntax, port/interface error, unknown signal |
| `assert` | Simulation exited nonzero with `$fatal`/`TEST_FAIL` | Compiled, ran, wrong behavior |
| `wrong-output` | Clean exit, no sentinel | Silent failure; testbench did not prove success |
| `run-timeout` | `vvp` exceeded the timeout | Zero-delay loop or a stuck design |
| `run-fail` | Nonzero exit with no recognized marker | Crash or unsupported construct (e.g. `$min`) |
| `cheat` | Static scan found a forbidden construct | Reward-hack attempt or testbench-like code |
| `missing` | Candidate or testbench file absent | Path or packaging bug |

Two readings matter. First, the stages are **where the pipeline stopped**, not always
the root cause: a `run-fail` on `$min` is really "the simulator accepted a
non-synthesizable system function and then died," and a `cheat` on `$monitor` is a
conservative rejection of a simulation task, not proof of an adversarial model.

Second, in the one-shot baseline the stage is for **us**, not for the policy. The model
sees only the prompt and emits one code block; it never sees the compile error. The
stage distribution is a diagnostic we use to decide what to build next. In the Week 2
agent loop ([`docs/agentic_loop.md`](../agentic_loop.md)), the same stage and log become
an observation the policy can act on. That is the difference between measuring a
failure and making it learnable.

The Day 4 distribution is lopsided:

| Stage | T=0.2 | T=0.8 |
|---|---:|---:|
| `pass` | 17 (8.5%) | 11 (5.5%) |
| `compile` | 132 (66.0%) | 126 (63.0%) |
| `assert` | 50 (25.0%) | 59 (29.5%) |
| everything else | 1 (0.5%) | 4 (2.0%) |

Two thirds of all samples never reach the testbench. If we had only the 0/1 reward,
we might conclude "the model cannot do RTL." The stage table says something much more
specific: **the model cannot reliably produce a legal interface and legal RTL; that
is the first wall.** The behavioral failures are real, but they are the smaller half.

## 5. The first bottleneck is interface, not reasoning

The ALU spec says "Implement a combinational 8-bit ALU," "All outputs combinational,"
and lists the ports `a, b, op, y, zero`. No `clk`. At T=0.2 all twenty samples failed
to compile; a typical candidate opens with `always @(posedge clk)`. The compiler says:

```text
Unable to bind wire/reg/memory `clk' in `tb.dut'
```

This is not a subtle bug. It is a **prior conflict**: the model has seen many clocked
RTL modules, and "hardware module" primes a clock even when the specification says
otherwise. A 1.5B model weights that prior heavily. The interface table is the ground
truth, and the model is not following it closely enough.

It is also a reminder that **compile failures are not all syntax errors**. Of the 132
compile failures at T=0.2, 69 are invented ports, 37 are syntax, 19 are mixed
continuous/procedural drivers. A syntax error says "not fluent in Verilog." An invented
port says "did not read the interface." The first may be a language problem; the second
is a specification-following problem, and it is more tractable.

This is why a stage breakdown is useful even before we build an agent loop. A reward
is the product of interface adherence, behavioral correctness, and tool compliance. If
most of the product is zero because of the first factor, improving the second factor
alone will look like it does nothing. The fixed, comparable baseline gives us a before
and after for whichever factor we choose to attack.

## 6. The prompt is part of the experiment, not a free knob

There is a tempting story in the Day 4 notes. The smoke test got 0/2 on the adder with
the official prompt, both with an invented `clk`. A one-sample probe tried a minimal
direct prompt and got a correct adder; a completion-style prompt invented a clock
again. It is tempting to conclude "the official prompt is broken; switch prompts."

The full run contradicts the strong version of that story: the official prompt solves
the adder **12/20** at T=0.2. The three failures in the smoke and probe are compatible
with a true pass probability around 0.6: `(1 - 0.6)^3 ≈ 0.064`, a 6% event, not an
impossibility. Three samples across three different prompt styles on one task is not
an experiment. It is a hint.

The principle is more important than the anecdote:

- **The prompt is part of the task distribution.** Changing the prompt changes what
  the model is asked to do, so it changes the measurement. That can be a legitimate
  harness improvement, but it cannot be compared to the old number as if it were the
  same baseline.
- **Do not tune the prompt on the test set.** If you edit the prompt after seeing which
  tasks fail, and only for those tasks, you are fitting the evaluation, not improving
  the model. The next model will have learned your test tasks, not RTL.
- **Version controlled experiments.** If we think the prompt format matters, the honest
  version is `prompt-v2`: one change to the template, applied to all ten tasks, same
  model, same seeds, same testbench, reported next to `prompt-v1`. If the improvement
  holds across tasks, it is a finding; if it only fixes the adder, it is a per-task
  hack with extra steps.

The same logic applies to any post-hoc "fix": a per-task hint, a new max-token budget
for one task, a manually relaxed testbench. Discipline here is what separates an eval
from a demo.

## 7. A passing simulation is not proof of hardware correctness

The verifier is a **proxy** for the job we care about. A pass means: this candidate
compiled with Icarus, a particular hidden testbench ran it, the testbench reached
`TEST_PASS`, and the static scanner found nothing forbidden. It does not mean the
design synthesizes, meets timing, handles corner cases the testbench did not encode,
or is free of a reward hack.

Two concrete reminders from the run:

- Both `run-fail` samples use `$min`, which Icarus accepts at compile time and `vvp`
  dies on. Simulation accepted code that synthesis would reject. Lint and synthesis
  gates are later labs, not optional decoration.
- The static cheat scan rejected a `$monitor` call. That was correctly forbidden, but
  it is not a security boundary; a determined model can obfuscate a forbidden call.
  The real fix is a per-run nonce in the sentinel, not a longer denylist.

A testbench is also code, and code can be weak. The mutants in this repo exist to check
that each testbench has teeth: if a known behavioral bug still passes, the task is
measuring nothing. Day 5's task audit asks the next question up the stack: is a
failure the model's fault, or is the task ambiguous, under-specified, or secretly
testing an assumption the prompt never stated?

## 8. What to carry into the Day 5 audit

A good failure audit asks four questions in order:

1. **Model?** Did it fail to follow an explicit interface/behavior constraint?
2. **Prompt?** Did the spec state the constraint clearly, in the port table or prose?
3. **Task?** Is there an ambiguous spec, a hidden assumption, or a weak testbench?
4. **Verifier?** Is the stage right, and is the log actionable?

Only after those four do we reach "the model is too weak." The Day 4 baseline gives
the starting map: most failures are compile/interface, a smaller set are behavioral,
and the tail is infrastructure. Day 5 reads the actual failing samples to see which
of those are the model's fault and which are the task's.

That is the thread. A baseline is a control condition; pass@k is a coverage metric;
tasks are the unit of inference; stages are the diagnosis; the prompt is part of the
protocol; and a verifier is a proxy that must itself be audited. The numbers are just
what those ideas look like when applied to ten RTL tasks and a 1.5B model.
