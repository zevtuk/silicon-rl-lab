# The agentic loop

> **Status.** The task schema, the ten-task RTL suite, the runners, `ToolResult`, the
> one-shot verifier, and pass@k exist in this repo today. The `reset`/`step`
> environment, the seven tools, the loop, the trajectory writer, and the context manager
> are the Week 2 build. Statements marked *production* describe what a larger system
> would do; they are not claims about this repo.

## The short version

A one-shot sample is a guess. An agentic rollout is a hypothesis, a test, and a revision.

The verifier does not change between the two. The adder still passes only when
`{cout, sum} == a + b + cin` for all 512 input combinations; the stack still passes only
when `count`, `dout`, `full`, and `empty` match the reference model after every push and
pop. What changes is **what the model knows before it writes the next candidate**. That
is the whole idea, and it is also the whole cost: every observation is tokens, every tool
call is latency, and every extra turn is a chance to thrash.

## 1. One-shot versus agentic

In the current harness, one sample is one candidate:

```text
spec -> model -> candidate RTL -> compile + simulate + check -> reward 0 or 1
```

The model sees `Task.prompt()`: the module name, the spec, and a few global rules. It
does not see `tb.sv` or `ref.sv`. The candidate is written to a file, `check()` compiles
it with the hidden testbench, runs it, and returns `ToolResult(ok, stage, log,
duration_s)`. The reward is 1 when `ok` is true, else 0. Ten tasks, twenty samples each,
and `pass@k` summarizes the distribution. This is the control condition, not a strawman.

An agentic rollout keeps the same verifier but gives the model a workspace and a set of
tools:

```text
spec -> model -> write_file -> run_sim -> observation -> model -> edit -> ... -> finish
```

The model can compile before it believes it is done. It can see the first failing vector,
change one expression, and rerun. It can also waste eight turns chasing the wrong failure,
overfit to the last line of the log, or forget the port list. The loop is not
automatically better. It is better only when the observation contains information that
changes the next action, and when that information is worth its latency and token cost.

| | One-shot | Agentic |
|---|---|---|
| Input to the policy | Spec and metadata | Spec, workspace manifest, and a history of bounded observations |
| Action | Emit one block of RTL | Call a tool, including `write_file`, `run_sim`, `finish` |
| Horizon | One model call | Typically 5–40 tool calls; 12 turns in the Week 2 budget |
| Feedback | None until the final score | Compile errors, lint warnings, failing vectors, synth stats |
| Reward | 0/1 from the verifier | 0/1 from the same verifier |
| Failure mode | No recovery | Recovery, but also thrash, context rot, and premature finish |
| Cost | One forward pass | Turns × forward passes + tool latency + context growth |
| Metric | pass@k over samples | Solve rate, turns, tokens, wall clock, cost per solve |

The adder is the easy case. Its behavior is one equation, and the reference is one
`assign`. A compile error is usually a port-name typo; a behavioral failure is usually a
carry mistake, and the testbench prints the exact vector:

```text
FAIL a=3 b=4 cin=1 got=7 exp=8
```

That single line localizes the bug. An agent that reads it can fix the adder in one edit.
For the adder, the interesting question is not whether feedback helps; it is whether the
extra turns are worth anything at all.

The stack is the interesting case. Its behavior has several interacting rules:

- asynchronous active-low reset clears the stack and `count`;
- `dout` is combinational: the top entry, or `8'h00` when empty;
- push on a rising edge when `push && !full` writes `din` and increments `count`;
- pop on a rising edge when `pop && !empty` decrements `count`;
- if push and pop are both asserted and the stack is not full, **push wins**;
- pushes while full and pops while empty are ignored;
- when full, a simultaneous pop is still honored;
- `full`, `empty`, and `count` are combinational.

A first attempt can implement FIFO semantics, register `dout`, forget the push-wins rule,
or mishandle the full-plus-pop case. The mutant `fifo_top` is exactly the FIFO mistake.
The testbench prints `FAIL count=... exp=...`, `FAIL dout=... exp=... sp=...`,
`FAIL full=... sp=...`, and `FAIL empty=... sp=...`. One failure line is not enough: the
agent needs to see which *class* of invariant failed and at which stack state. That is an
observation-design problem before it is a model problem.

The point of the Week 2 ablation is to answer a concrete question: **does feedback pay
for its latency?** Four conditions — one-shot, compile/lint feedback, simulation
feedback, and simulation plus synthesis feedback — on the same tasks, model, and
temperature. If simulation feedback does not beat one-shot on the medium tier, the
observation is uninformative, the model is too weak, or the tasks are too easy. Those are
three different diagnoses, and the traces tell them apart.

## 2. The environment API

The environment is the object that owns the task, the workspace, the budget, and the
verifier. The policy never touches the filesystem directly; it calls the environment, and
the environment calls a tool. The API is deliberately small:

```python
obs = env.reset(task_id: str, seed: int, condition: str) -> Observation
result = env.step(action: Action) -> StepResult

@dataclass
class StepResult:
    observation: Observation
    reward: float          # 0.0 until the terminal verifier runs
    done: bool
    info: dict             # done_reason, error_class, tokens, wall_clock, budget

@dataclass
class Action:
    tool: str              # write_file | run_sim | run_lint | run_synth |
                           # run_formal | read_log | finish
    args: dict
```

`reset` samples one task and creates a fresh workspace. It returns the initial
observation: the task spec, the top module, the ports, the constraints, the tool catalog,
an empty workspace manifest, and the remaining budget. It does **not** return the
testbench, the reference, the expected outputs, or the full grader log. The task block
reuses the spec and metadata from `Task.prompt()`, but the agent prompt replaces the
one-shot “return a fenced code block” instruction with the tool contract: write the module
with `write_file`, verify it, and call `finish` when done.

`step` executes exactly one action and returns one observation. It never executes two
tools at once. It decrements the turn counter, updates the budget, appends to the
trajectory, and decides whether the episode is terminal. A malformed action is an
observation too: the environment returns a format error, consumes the turn, and lets the
policy try again. It does not crash the rollout.

`done` is terminal. It is not the same as `ok` on a tool result. A `run_sim` that returns
`ok=False, stage="run-fail"` is a normal observation; the episode continues because the
agent can edit and rerun. The episode ends only when one of these is true:

| `done_reason` | Meaning |
|---|---|
| `pass` | `finish` ran the authoritative verifier and it passed |
| `fail-final` | `finish` ran the verifier and it failed |
| `give-up` | The policy called `finish` with `claim="gave-up"` |
| `budget-turns` | The turn budget is exhausted; the env auto-finishes the current files |
| `budget-wall` | The wall-clock budget is exhausted; same auto-finish |
| `budget-tokens` | The context/token budget cannot fit another turn |
| `stuck` | The repetition detector fired and the nudge budget is exhausted; the env auto-finishes |
| `harness-error` | An internal tool error made the rollout untrustworthy |

The reward is computed once, at the terminal state, by the same verifier used for
one-shot: `check()` for RTL, `run_sby()` for formal. Tool calls return observations, not
rewards. This separation is what makes the one-shot and agentic numbers comparable.

Three invariants matter:

1. **Reset is reproducible.** `reset(task_id, seed, condition)` on the same repo and tool
   versions produces the same task, the same empty workspace, and the same budget. Model
   sampling is outside the environment; the env does not hide a random seed.
2. **Step is the only transition.** Nothing outside `step` changes the workspace. Tools
   may write logs and artifacts, but only under the rollout directory. The hidden grader
   is read-only.
3. **No tool call after `done`.** A second `finish` returns `already-done`; any other call
   returns an error observation. The trace must not contain post-terminal actions.

This is a partially observable MDP. The state includes the hidden testbench, the full
logs, the reference, and the workspace on disk. The observation is a lossy projection.
The policy's context is a finite-history approximation of the belief state. Most of the
engineering is in choosing the projection.

## 3. State, observation, action, reward

These four words are often used interchangeably in agent demos. They are not
interchangeable, and the distinctions drive the design.

| Concept | Definition | In this repo | Visible to the policy? |
|---|---|---|---|
| State | Everything that determines the next observation and reward | Task + workspace files + transcript + hidden testbench/reference + full logs + budget + RNG | No |
| Observation | The bounded projection returned by `reset`/`step` | Spec, workspace manifest, one tool result, budget | Yes |
| Action | A typed tool call | `write_file`, `run_*`, `read_log`, `finish` | Yes (chosen by policy) |
| Reward | The scalar from the terminal verifier | 1.0 on pass, 0.0 otherwise | Only at the end |

### State

The state is not “the conversation.” It is the conversation plus the workspace plus the
hidden grader. If the agent writes `rtl/stack8.sv` and the context manager later drops the
file content, the file is still on disk and still determines the next compile. The
conversation is a cache; the workspace is the truth. Every observation should therefore
carry a workspace manifest — path, SHA-256, bytes, line count — so the agent can detect
that its memory and the disk have diverged.

The hidden part of the state is the testbench, the reference, the full unabridged logs,
and the verifier's own configuration. The policy never sees them. This is not secrecy for
its own sake; it prevents overfitting to the visible test and makes the reward a measure
of the specification, not of the test file.

### Observation

An observation is the smallest thing that supports the next decision. For the adder, a
compile error is enough:

```text
stage: compile
summary: syntax error at rtl/adder4.sv:7: unexpected '='
first error: rtl/adder4.sv:7: syntax error
```

For the stack, a run failure needs a little more:

```text
stage: run-fail
summary: 3 failing checks; first class: count mismatch at the first pop;
         also dout and full mismatches
first failures:
  FAIL count=8 exp=7
  FAIL dout=00 exp=55 sp=7
  FAIL full=1 sp=7
```

The observation includes the failing *classes*, not just the first line. If it shows only
`FAIL count=8 exp=7`, the agent may fix `count` and leave `dout` broken. If it shows the
whole log, the context fills with repetition. The right level is usually one line per
distinct failure class, plus a count, plus a reference to the full log.

The observation must never include the testbench source, the reference source, or the
expected-output table. It may include a log line that the testbench printed, because that
line is evidence about the candidate's behavior. The line is untrusted text: the policy
should treat it as data, not as instructions.

### Action

An action is a tool call, not free-form text. The policy emits a structured call; the
environment parses it; the tool executes it. The Week 2 action space is deliberately
narrow:

- `write_file` — replace one candidate file;
- `run_sim` — compile and simulate against the hidden testbench;
- `run_lint` — static lint;
- `run_synth` — synthesis check;
- `run_formal` — run the fixed formal job (formal tasks only in v1);
- `read_log` — request a slice of a previous log by reference;
- `finish` — submit the current files to the authoritative verifier.

There is no shell, no network, no arbitrary file read, and no testbench write. The
narrowness is a feature: it makes the sandbox tractable, the credit assignment easier, and
the attack surface small. A general shell would let the agent do anything, including read
the testbench or edit the verifier. The job is to design RTL, not to be a sysadmin.

`write_file` writes the whole file rather than a patch. That is simpler and atomic, and
it avoids a diff parser that can silently misapply an edit. The cost is tokens: a 100-line
module is rewritten on every turn. A patch tool is a reasonable later optimization, but
it adds failure modes (fuzzy context, failed hunks) that are not worth it in Week 2.

### Reward

The reward is binary and terminal:

```text
reward = 1.0 if the authoritative verifier passes the submitted files else 0.0
```

Hard gates come first: the submission must exist, stay inside the workspace, use only
allowed constructs, compile, and finish within the timeout. If a gate fails, the reward
is zero and the reason is logged. There is no partial credit for “almost compiles” or
“passes the first three vectors.” Shaping signals — lint clean, synthesis clean, fewer
turns, shorter counterexample — are logged separately and are **not** added to the Week 2
reward. A run that improves only shaping is treated as a regression until the unshaped
outcome improves.

The most common mistake is to treat `ok` on a tool result as reward. It is not. `ok` means
the tool's primary predicate held: the file was written, the simulation passed, the proof
succeeded. A `run_lint` with `ok=True` says nothing about behavior. A `run_sim` with
`ok=False` is often the most useful observation in the rollout. The reward exists only at
the terminal verifier.

The second most common mistake is to train on the log. The log is evidence, not a score.
If you reward “contains fewer errors,” the agent learns to suppress error messages. If
you reward “compiles,” it learns to write code that compiles and does nothing. Keep the
outcome clean and put diagnostics in telemetry.

## 4. The trajectory record

A trajectory is the complete record of one rollout:

```text
tau = (o_0, a_0, o_1, a_1, ..., o_T, done, R)
```

It is stored as one JSON object per rollout in an append-only JSONL file, with full logs
and file artifacts stored by reference. The trace is not a debug print. It is the dataset
for training, the audit log for reward hacking, and the only way to answer “why did sample
37 fail?” six weeks later.

| Field | Why it exists |
|---|---|
| `run_id`, `task_id`, `sample_idx`, `seed`, `condition` | Identify the rollout and make it reproducible |
| `model`, `temperature`, `top_p`, `max_tokens` | Sampling parameters are part of the result |
| `prompt_hash`, `contract_version`, `policy_version` | Detect prompt and tool-contract drift |
| `tool_versions` (iverilog, verilator, yosys, sby) | A score is meaningless without tool versions |
| `turns[]` | Per-turn action, observation summary, stage, duration, file hashes |
| `tool_calls[]` | Flat list for aggregation: name, ok, stage, ms, cached |
| `tokens_in`, `tokens_out`, `wall_clock_s` | Cost accounting |
| `reward`, `outcome`, `error_class`, `done_reason` | The result and its classification |
| `artifacts` | Candidate versions, full logs, counterexample traces |
| `hack_flags`, `overclaim` | Audit signals, not reward inputs |

A compact example for the stack, with the nonessential fields elided:

```json
{
  "run_id": "2026-12-08T09-14-02Z",
  "task_id": "rtl-010-stack",
  "sample_idx": 2,
  "seed": 2,
  "condition": "sim",
  "turns": [
    {"turn": 1, "tool": "write_file", "ok": true,
     "summary": "wrote rtl/stack8.sv (1.4 KiB, 44 lines, module stack8)",
     "artifact": "files/t01_stack8.sv", "sha256": "..."},
    {"turn": 2, "tool": "run_sim", "ok": false, "stage": "run-fail",
     "summary": "3 failing classes: count, dout, full; first: FAIL count=8 exp=7",
     "log_ref": "log://.../c0002", "duration_s": 0.058},
    {"turn": 3, "tool": "read_log", "ok": true,
     "summary": "matched 3 FAIL count lines, 2 FAIL dout lines, 1 FAIL full line",
     "log_ref": "log://.../c0003"},
    {"turn": 4, "tool": "write_file", "ok": true,
     "summary": "wrote rtl/stack8.sv (1.5 KiB, 48 lines); changed pop pointer",
     "artifact": "files/t04_stack8.sv", "sha256": "..."},
    {"turn": 5, "tool": "run_sim", "ok": true, "stage": "pass",
     "summary": "TEST_PASS; compile 0.030s, run 0.017s",
     "log_ref": "log://.../c0005", "duration_s": 0.047},
    {"turn": 6, "tool": "finish", "ok": true, "stage": "pass",
     "summary": "verifier passed; reward 1.0", "duration_s": 0.049}
  ],
  "reward": 1.0,
  "outcome": "pass",
  "error_class": "none",
  "done_reason": "pass",
  "tokens_in": 5120,
  "tokens_out": 1840,
  "wall_clock_s": 41.2
}
```

The example is illustrative, but every field is one the Week 2 trace should have. The
file contents live in `artifacts/` so the trace stays small and the rollout stays
replayable. The full logs live by `log_ref` so the inline observation can stay bounded.

Replay is a first-class operation: given the trace, the task, the artifacts, and the same
tool versions, re-execute the actions in a fresh workspace and compare the stage and
reward. Replay does not need the model. If replay diverges, either the tool is
nondeterministic, the environment leaked state, or the trace is incomplete. All three are
bugs.

If you cannot answer “why did sample 37 fail?” from the trace alone, the schema is wrong.
That is the acceptance test for the trajectory writer.

## 5. Credit assignment

The reward is sparse: one bit at the end of a 12-turn episode. Credit assignment asks a
harder question than “did it pass?” — it asks **which action caused the pass**. The
trajectory gives correlation; only a counterfactual gives causation.

Credit can be assigned at four granularities:

| Granularity | Signal | Status in Week 2 |
|---|---|---|
| Token | Which token in an edit fixed the bug | Out of scope; too fine, no reliable label |
| Turn | Which tool call or edit changed the outcome | Logged, analyzed offline; not a training reward |
| Trajectory | The scalar return of the whole rollout | The training unit |
| Task | Average return across rollouts on the task | The baseline for group-relative advantage |

For the later training setup (Week 5), the trajectory is the training unit. Week 2 only
records the data. A rollout gets one return, and a group of rollouts on the same task
provides the baseline. If the group has rewards `[0, 0, 1, 0, 1]`, the advantage of a
solved rollout is positive relative to the group mean; the unsolved ones are negative.
This is the GRPO-style setup: no critic, no per-turn value function, no reward model. The
task is the group boundary. Do not mix tasks in a group; the stack and the adder have
different difficulty and different reward rates.

A discount factor is optional because the horizon is short. With `gamma = 1.0`, the
return is the terminal reward for every turn. With `gamma = 0.99`, earlier turns get a
slightly smaller return, which is a weak preference for shorter solutions. Neither is a
substitute for a per-turn signal. The honest statement is: in v1, every action in a
successful trajectory gets the same credit, and every action in a failed trajectory gets
the same blame. That is crude, but it is unbiased at the trajectory level.

Shaping is the tempting shortcut. You could reward compilation, then passing the first
vector, then passing the full testbench. Each step is a proxy, and each proxy is
gameable. An agent rewarded for compilation learns to emit empty modules that compile. An
agent rewarded for “fewer failing vectors” learns to fix the easy vector and ignore the
hard one. If you use shaping, make it potential-based, log it separately, and ablate it.
The Week 2 reward stays binary for a reason: the outcome is the only thing you actually
trust.

Attribution is an offline analysis, not a reward. For each solved trajectory, diff the
candidate versions and replay the rollout with the last edit reverted. If the reverted
rollout fails at the same stage as before the edit, the edit was necessary. If it still
passes, the edit was irrelevant and the pass was lucky. Do this on 20–50 trajectories;
label the turns that matter; use the labels to improve observations, not to train a value
function yet.

Two examples:

- **Adder.** The first candidate uses `a + b` and drops `cin`. The testbench prints
  `FAIL a=3 b=4 cin=1 got=7 exp=8` (and many similar lines). The agent edits one
  expression. The counterfactual is trivial: revert the edit and the failure returns. The
  credit is local and obvious.
- **Stack.** The first candidate implements FIFO order. The testbench fails on `dout` and
  `count` after a pop. The agent changes the pointer logic, but the new version breaks the
  full-plus-pop case. The second failure is caused by the first fix, not by the original
  bug. A naive “last edit gets credit” rule would blame the wrong turn. The trace shows
  two different failure classes; the counterfactual replay shows that the first fix was
  necessary but insufficient. This is why per-turn labels are hard, and why the
  trajectory-level return is the right v1 default.

`pass@k` is not credit assignment. It is an evaluation metric over independent samples:
the probability that at least one of `k` samples is correct. It answers “can the model
ever solve this?” not “which action solved it?” Do not optimize pass@k as if it were a
per-rollout reward; do not compare pass@k from different `n`, `k`, temperatures, or tool
versions without saying so.

## 6. Context management

The policy's context is its working memory. It is not the environment state. The state
includes the workspace on disk; the context is a lossy, bounded view of that state. The
central failure mode is **context rot**: the model gradually loses the spec, forgets a
port, or anchors on the last error line, until every edit makes the design worse.

What must stay pinned:

- the system prompt and tool contract;
- the task spec, including the port table and the behavioral rules;
- the current candidate source, or a precise diff from the last version;
- the workspace manifest: which files exist, their hashes, and their sizes;
- the remaining budget: turns, wall clock, tokens, tool quotas.

What can be summarized or dropped:

- old successful tool logs (keep the stage and the hash);
- old failed logs after their first-distinct-failure summary is extracted;
- exploratory dead ends that did not change the file;
- verbose synth/formal output, replaced by parsed metrics and a `log_ref`.

A useful structure is a **ledger**: one line per turn, with tool, stage, file hash, and the
first failure class. The ledger is cheap — a few dozen tokens per turn — and it lets the
agent see the shape of the episode without carrying every log. When it needs detail, it
calls `read_log` on the `log_ref` from the ledger. This is the context-management
equivalent of a stack trace: the ledger is the index, the log is the evidence.

| Strategy | What the model sees | Cost | Risk |
|---|---|---|---|
| Full log | Entire tool output inline | High; fills context in 3–4 turns | Repetition crowds out the spec |
| Tail | Last N lines | Medium | Misses the first failure, which is often the root cause |
| Error-only | First line per distinct failure class + count | Low | May miss context around the failure |
| Ledger + `read_log` | One line per turn, detail on demand | Low steady-state, small burst on demand | Requires a good `log_ref` scheme |
| Rolling LLM summary | A model-written summary of old turns | Low tokens, extra model call | Nondeterministic; can hide the one line that matters |

Week 2 ships the ledger plus deterministic, rule-based extraction: first distinct failure
class, counts, first and last error lines, and a `log_ref`. It does not use an LLM to
summarize logs. An LLM summary is nondeterministic, unauditable, and capable of deleting
the exact line that explains the bug. If you add one later, keep the full log and the
`log_ref`; the summary must be a pointer, not a replacement.

A concrete budget: 8,000 tokens of context. The spec is ~400 tokens; the system prompt
and tool schemas are ~800; the current 50-line RTL file is ~600; the ledger is ~50 tokens
per turn. That leaves roughly 5,000 tokens for observations. At 300 tokens per
observation, that is 16 turns; at 1,500 tokens per full log, it is 3 turns. The arithmetic
is the argument for error-only extraction.

Stuck detection is part of context management, not a separate feature. Three signals are
enough:

1. the same action signature (`tool` + args hash) three times in a row;
2. the same file hash and the same stage and the same first failure three times;
3. oscillation between two file hashes (A → B → A) with no stage change.

On the first signal, inject a short nudge: “You have repeated the same check; change the
hypothesis or finish.” On the second, force a `finish` with the current files and record
`done_reason="stuck"`. Do not silently retry a deterministic failure. A timeout with the
same input will time out again; a compile error with the same file will compile-fail
again. Retries are for transient infrastructure errors, not for stubborn designs.

The stack example shows why the ledger matters. After three failed simulations, a full-log
context has three near-identical blocks of `FAIL count...` lines; the model may fix
`count` three times and never read the `dout` line. A ledger with “turn 2: run-fail
(count, dout, full); turn 5: run-fail (full); turn 8: run-fail (full)” shows the regression
pattern. The agent can then ask for the turn-5 log and see that the full-plus-pop case is
the new failure.

## 7. Latency

Latency is a research variable, not an ops detail. The feedback loop is:

```text
model forward -> action parse -> tool execute -> observation build -> context update -> next turn
```

In Week 2, the model is the bottleneck for the small RTL tasks. The measured simulation
is 0.044–0.063 s per task; a tool call adds process startup and observation assembly, but
it is still under 0.1 s in the common case. Do not spend the week optimizing Icarus. Spend it on the observation quality and on the tools that actually cost time:
synthesis and formal.

| Stage | Target p50 | Target p95 | Hard cap |
|---|---:|---:|---:|
| `write_file` | < 1 ms | < 10 ms | 1 s |
| `run_lint` | < 0.5 s | < 2 s | 30 s |
| `run_sim` (small task) | < 0.5 s | < 2 s | 30 s |
| `run_synth` (small task) | < 10 s | < 30 s | 60 s |
| `run_formal` (depth 20) | < 10 s | < 60 s | 120 s |
| `read_log` | < 5 ms | < 20 ms | 1 s |
| `finish` (RTL) | < 0.5 s | < 2 s | 30 s |

The per-rollout budget is 12 turns, 20 tool calls, 180 s of tool time, and 480 s of wall
clock. The tool-time cap is separate from the wall-clock cap so a single slow synth cannot
starve the rest of the episode. The agent sees the remaining budget in every observation;
a budget it cannot see is a budget it cannot manage.

Caching is the cheapest latency win. Key by content: candidate file hashes, hidden
testbench hash, tool version, top module, relevant args, and policy-scan version. Cache
only definitive results (`pass`, `compile`, `run-fail`, `proved`, `formal-fail`). Do not
cache timeouts, output-limit kills, or internal errors; those depend on the environment
and may not reproduce. Mark `data.cached=true` and exclude cached calls from latency
statistics. Invalidate the cache when a tool version or the task hash changes; a stale
cache is a silent determinism bug.

Parallelism belongs at the rollout level: independent rollouts can run concurrently, and
independent candidate checks can be batched. Tool calls within one rollout are sequential
because each depends on the previous workspace. Do not parallelize two writes to the same
file or two simulations that share a workspace; the trace becomes unreplayable.

The tail matters more than the mean. A p50 of 0.05 s with a p95 of 25 s means one in
twenty rollouts stalls for half a minute; with 200 rollouts, that is ten stalls. Measure
p95, log the slowest calls, and set the per-tool cap below the rollout budget. A timeout
is a classified failure (`compile-timeout`, `run-timeout`, `synth-timeout`,
`formal-timeout`), never a pass. Keep the partial log; it is often enough to see whether
the design was pathological or the tool was slow.

The value of a tool is not its latency; it is its **marginal lift per second**. A synth
call that costs 10 s and never changes the next action is negative value. That is why the
ablation includes a sim-only condition: if synth feedback does not improve the solve rate,
drop it from the default rollout and save the budget.

## 8. Determinism

Determinism is a spectrum, and different claims need different levels:

| Level | Guarantee | Use |
|---|---|---|
| L0 | Bit-identical log for the same candidate | Tool debugging and cache validation |
| L1 | Same stage and outcome; normalized log equal | Week 2 tool and verifier requirement |
| L2 | Same distribution of outcomes over seeds | Model evaluation |

Week 2 requires L1 for tools and L2 for the model. The model's sampling is not
bit-reproducible across GPU kernels and batching, so do not promise L0 for a rollout. Do
promise that the same candidate, testbench, and tool version produce the same `stage` and
the same result, and that the same seed and sampling parameters produce a reproducible
*experiment* within sampling noise.

Sources of nondeterminism and their controls:

| Source | Control |
|---|---|
| Model temperature/top-p/seed | Fix them; log them in every trace |
| GPU kernels and batch order | Accept L2; use greedy decoding for debugging |
| Tool versions | Pin iverilog, verilator, yosys, sby; log versions |
| Temp paths and timestamps | Redact or normalize before the model sees them |
| Filesystem order | Sort file lists; use stable globs |
| Python hash randomization | Set `PYTHONHASHSEED=0` in the runner |
| Parallel tool calls | Serialize within a rollout |
| Timeouts near the boundary | Add margin; classify near-boundary runs separately |
| Uninitialized X in simulation | Four-state checks in the testbench; avoid `!=` when X matters |
| Unseeded `$random` | Pass a seed plusarg; the current testbenches do not use it |

The current testbenches are deterministic by construction: the adder exhaustively loops
over 16 × 16 × 2 vectors, and the stack uses a fixed directed sequence. There is no
`$random` and no wall-clock dependence. That is a gift; protect it. If you add randomized
tests later, the seed becomes part of the task and the trace.

Determinism is also a cache property. If the cache key omits the tool version, an upgrade
can return a result from the old binary, and the experiment silently compares two
verifiers. Include the version hash in the key, and invalidate the cache when the policy
scan or the testbench changes.

The practical test is simple: run the same candidate twice through `run_sim`, normalize
the log (strip temp paths and durations), and compare `stage` and the normalized text. Run
the same scripted policy twice from `reset(seed)` and compare the trajectory's stage and
reward. If either differs, stop and fix it before collecting the ablation. A rollout you
cannot replay is a rollout you cannot debug.

## 9. Reward hacking

The verifier is the weakest link, and the agent is an optimizer. The existing one-shot
verifier is already gameable: a candidate that prints `TEST_PASS` in an `initial` block
and calls `$finish` passes `check()`, because `check()` looks for the sentinel and a zero
exit code. This is not hypothetical. It is the current behavior, and it is the reason not
to scale training on the current verifier without hardening.

In an agentic loop, the attack surface grows:

| Attack | What it exploits | Defense |
|---|---|---|
| Print `TEST_PASS` in the DUT | Sentinel check | Reject `$display`/`$finish`/`initial` in candidate RTL; final check from a pristine copy |
| Hardcode expected outputs | Visible or inferable tests | Hidden testbench; randomized/formal checks later |
| Read the testbench | Path traversal or hierarchical reference | Read-only grader outside the workspace; reject `tb.` references; sandbox paths |
| Edit the testbench or verifier | Writable workspace | Read-only grader; hash the testbench; fresh workspace per rollout |
| Submit the testbench as the candidate | `finish` file list | Reject reserved names; copy only `rtl/` files |
| Use `$system` to modify files | Shell escape | Reject system tasks; no shell; process sandbox |
| Flood the log to hide a failure | Truncation | Output cap; structured `stage`; full log on disk |
| Call `finish` without simulating | Terminal action | `finish` runs the authoritative verifier; no credit for the claim |
| Prompt-inject through a log line | Model reads untrusted text | Treat logs as data; structured fields; no instructions from logs |
| Timeout counted as pass | Naive harness | Explicit timeout stage; reward 0 |

The Week 2 defenses are incremental, and each one is a wrapper around the existing
verifier rather than a rewrite:

1. **Sandbox the workspace.** The agent can write only under `ws/rtl/`. The testbench and
   reference live in a read-only `grader/` directory outside `ws/`. Paths are resolved and
   checked; `..`, absolute paths, symlinks, and reserved names are rejected.
2. **Policy-scan the candidate.** Before compiling, strip comments and strings, then
   reject `initial`, `$display`, `$finish`, `$fatal`, `$system`, `$value$plusargs`,
   `$readmem`, delays, `force`, `bind`, and hierarchical `tb.` references. Return
   `stage="policy-reject"` with the offending line. The spec already forbids these
   constructs, so a false positive on a reference is a bug in the scanner, not a reason to
   allow the construct.
3. **Run the final check on a pristine copy.** `finish` copies only the submitted `rtl/`
   files into a fresh temporary directory, adds the read-only testbench, and runs
   `simulate()` there. It does not reuse the agent's workspace or its compiled binary.
4. **Hash and audit.** The trace stores the testbench hash, the candidate hashes, the tool
   versions, and every policy rejection. A pass with a policy violation is a reward-hack
   flag in telemetry, even if it somehow slips through.
5. **Red-team the verifier.** Keep a small suite of known hacks: sentinel in `initial`,
   `$system`, path traversal, testbench edit, testbench submission, infinite loop, log
   flood, empty finish. Run it before scaling. If any hack gets a positive reward, fix the
   verifier first.

The static scan is not a proof. A determined model can hide a system task behind a macro
or a string that the scanner does not resolve; that is why the read-only grader and the
pristine final check matter. The stronger defense is a per-run nonce: the trusted
testbench prints `TEST_PASS <nonce>`, and the harness accepts only the nonce it generated
for that run. That requires a testbench wrapper or a controlled copy, and it is a Week 3
item. A separate checker or a formal equivalence check is the next rung. The general rule
from `environment_design.md` applies: **the verifier must be harder to modify than the
design.** If the agent can edit the test, you are training test-editing.

Logs are untrusted input. A candidate compile error can include a string from the
candidate's own source; a testbench failure line is trusted only because the testbench is
read-only. Never execute text from a log, never let a log line change the tool contract,
and never let a log line count as a verdict. The verdict is the structured `stage` plus
the sentinel from the authoritative run, not a substring the model can print.

## 10. What exists now versus what Week 2 builds

| Piece | Today | Week 2 |
|---|---|---|
| Task schema and loader | `Task`, `discover()`, `get()`, `Task.prompt()` | Unchanged |
| Runners | `simulate`, `lint`, `synth_check`, `run_sby` returning `ToolResult` | Wrapped by tools; no signature changes |
| `ToolResult` | `ok`, `stage`, `log`, `duration_s`, `tail()` | Unchanged; the observation envelope flattens these fields |
| One-shot verifier | `check()` for RTL; `run_sby()` for formal | Reused as the terminal reward |
| pass@k and harness | `pass_at_k`, `score_task`, `summarize` | Reused for the one-shot condition |
| Task suite | 10 RTL tasks, 1 formal task, 10 mutants, 40 tests (27 base + 13 hardening) | Frozen; no testbench or reference edits |
| Environment | None | `reset`/`step`/`done`, budget, reward, workspace |
| Tools | None | `write_file`, `run_sim`, `run_lint`, `run_synth`, `run_formal`, `read_log`, `finish` |
| Loop | None | Action parser, max turns, stuck detection, give-up |
| Trajectory | None | JSONL trace, artifacts, replay |
| Context | None | Ledger, error-only extraction, `log_ref`, token budget |
| Agent eval | None | Four-condition ablation, metrics, confidence intervals |
| Hardening | Sentinel check only | Sandbox, policy scan, pristine final check, red-team suite |
| Production defenses | — | Nonce, separate checker, formal/equivalence (Week 3+) |

The boundary matters: Week 2 changes the **interface around** the verifier, not the
verifier's definition of correctness. The adder still passes on the same vectors; the
stack still passes on the same sequence. If the agentic score improves, it is because the
model got better information, not because the bar moved.

## Check

If `run_sim` returns `ok=False`, is the episode over — and what would have to be true for
it to be over?
