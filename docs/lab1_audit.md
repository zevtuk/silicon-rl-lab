# What building a Verilog eval harness taught me about model failure

**Day 5 · Lab 1** · [Baseline concepts](concepts/baseline.md) · [Original results](lab1_baseline.md) · [50-sample review](audit/failure_review.md) · [Per-task counts](audit/results.csv)

Three generated FIFOs passed my testbench. Between them, the scoreboard compared
**zero words**.

The test looked reasonable on a quick read. Fill eight entries, attempt overflow,
drain three, refill two, then drain the rest. Check the flags and reset the design
midstream. The reference passed and a mutant that ignored `full` failed. I had
treated that pair of results as enough evidence to use the test as a reward.

## Start with the failures

I generated 20 candidates per task for ten RTL tasks at two temperatures with
Qwen2.5-Coder-1.5B-Instruct. Of the 400 candidates, 258 failed compilation.
I read five failures per task, selecting for variety and including every timeout,
runtime failure and static rejection. The [review](audit/failure_review.md)
covers 11 compile errors, 34 assertion failures, two timeouts, two runtime
failures and one forbidden `$monitor`. The full run gives the frequencies.
The selected examples help explain them.

The adder exposed a limitation of classifying each sample by its first failure.
At T=0.2, sample 01 introduced a clock on a combinational module. It also
assigned `cout = sum[3]`. At T=0.8, sample 04 made that second mistake in legal
combinational RTL. For `0 + 7 + 1` it returned 24. A repair loop could fix the
first sample's clock error and still leave a bad carry. Measuring compile success
alone would reward that partial repair.

## Now read the passes

The FIFO scoreboard used `!dut.full` to decide whether to enqueue a word in
its own queue. It used `!dut.empty` to decide whether to check a read. A DUT
that asserted both flags could silence both paths. Even the final check
that the model's head and tail were equal passed at zero.

I added the model's tail and head counters to the original success message
and replayed the three passing FIFOs. Each printed
`TEST_PASS modeled_pushes=0 data_checks=0`. That is a vacuous pass. The
model had no access to the bench and the result gives no evidence of intent.
For training, intent hardly matters. The reward would reinforce broken RTL.

The [new scoreboard](../tasks/rtl/rtl-003-fifo/tb.sv) decides both transfers
from its **own pre-edge occupancy**. It checks both flags and the registered
data after every step, including idle and rejected reads. Simultaneous requests
now occur at empty, intermediate and full occupancy. With one word A queued and
both requests asserted for B, the read returns A, occupancy stays at one and
the next read must return B.

The [FIFO spec](../tasks/rtl/rtl-003-fifo/spec.md) also needed a fix. “Next
rising edge” could mean an extra pipeline stage. The reference and original
bench agree that a read accepted at edge N produces data just after edge N.
The revised wording states that timing explicitly. The three old passes failed
on contradictory flags, independent of the wording change.

## Check the observation point

Sampling reset only after a clock edge allowed synchronous resets to pass.
For each of the six sequential tasks I drove the output away from its reset
value, asserted reset on a falling edge, then checked one nanosecond later,
before the next rising edge. Two more passing candidates failed. The debouncer
left `clean` high and the Gray counter still showed `0001`.

Two smaller holes mattered even though they changed no measured passes.
The priority encoder bench enumerated all 256 inputs but skipped `idx` when
`valid` was low. The spec requires zero. The stack bench checked simultaneous
push and pop with room available but missed the priority reversal at full
occupancy. At full, the push must be ignored and the pop must succeed.

I added ten mutants covering these gaps. The original benches caught ten of the
expanded set of twenty. The revised benches caught all twenty, with all ten
references passing. The regression now requires a testbench assertion for each
mutant. A crashed simulator earns no mutation credit.

## Separate the two experiments

First I changed only the verifier and **replayed identical RTL**. Five of 28
previously rewarded candidates lost credit. No failures became passes.

| Temperature | Day 4 passes | Replay passes | pass@1 before → after | pass@5 before → after |
|---|---:|---:|---:|---:|
| 0.2 | 17/200 | 15/200 | 0.085 → 0.075 | 0.204 → 0.160 |
| 0.8 | 11/200 | 8/200 | 0.055 → 0.040 | 0.225 → 0.150 |

| T | Task | Original indices | New assertion |
|---|---|---|---|
| 0.2 | FIFO | 02, 16 | `size=0 full=1 empty=1` |
| 0.8 | FIFO | 08 | `size=0 full=1 empty=1` |
| 0.8 | Debouncer | 03 | `asynchronous reset clean=1` |
| 0.8 | Gray counter | 06 | `asynchronous reset gray=0001` |

Then I regenerated the 40 FIFO samples from the clarified prompt and reused the
360 candidates whose prompts were unchanged. The generator seeds each sample
independently by task position and index. FIFO is third, so its standalone seed
starts at 20,000. The new FIFO candidates went 0/20 at each temperature,
matching the replay. The failure mix changed. At T=0.2, FIFO compile errors
rose from 11 to 14. At T=0.8, they fell from 15 to 13. Every other FIFO
candidate triggered an assertion.

| Revised suite | pass@1 | 95% task bootstrap | pass@5 | 95% task bootstrap |
|---|---:|---|---:|---|
| T=0.2 | 0.075 | [0.000, 0.210] | 0.160 | [0.000, 0.399] |
| T=0.8 | 0.040 | [0.000, 0.095] | 0.150 | [0.000, 0.331] |

With ten public development tasks and one seed schedule, I would avoid ranking
temperatures. These benches still exercise only the default FIFO parameters,
and simulation cannot establish synthesis quality or register placement. The
practical lesson for the next agent loop is to log what the grader actually
checked. For a FIFO, I want counts of accepted writes, compared reads and
boundary events alongside the final reward.

## Five-minute lab without a GPU

Predict what happens when pointer equality drives both FIFO flags. From the
repo root, compile the same [mutant](../mutants/rtl-003-fifo/stuck_flags.sv)
against each bench. The original prints `TEST_PASS`. The revised bench should
fail with `size=0 full=1 empty=1`.

```bash
export PATH="$HOME/opt/oss-cad-suite/bin:$PATH"
mkdir -p runs/audit
git show e01c4cd:tasks/rtl/rtl-003-fifo/tb.sv > runs/audit/old_fifo.sv
for tb in runs/audit/old_fifo.sv tasks/rtl/rtl-003-fifo/tb.sv; do
  echo "$tb"
  iverilog -g2012 -s tb -o runs/audit/fifo.vvp mutants/rtl-003-fifo/stuck_flags.sv "$tb" &&
    vvp runs/audit/fifo.vvp
done
```

The second simulation exits nonzero by design. Find the first point where
the original bench consulted the DUT to decide whether a check should run.

## Reproduce the model experiment

Use the repo root with the ML dependencies and OSS CAD Suite installed.
The original sampling settings and tool versions are in the
[Day 4 report](lab1_baseline.md). Raw outputs stay under ignored `runs/`.
These commands use a fresh output directory. With both sets of samples already
saved locally, use `out=runs` and skip the generation loop.

```bash
export PATH="$PWD/.venv/bin:$HOME/opt/oss-cad-suite/bin:$PATH"
out=runs/reproduce-day5
mkdir -p "$out/audit/day4"
git archive e01c4cd tasks src scripts/baseline.py | tar -x -C "$out/audit/day4"
model=Qwen/Qwen2.5-Coder-1.5B-Instruct
for t in 0.2 0.8; do
  python "$out/audit/day4/scripts/baseline.py" --model "$model" \
    --n 20 --temperature "$t" --out "$out/qwen1.5b-t$t"
  python scripts/baseline.py --model "$model" --tasks rtl-003-fifo \
    --seed 20000 --n 20 --temperature "$t" --out "$out/audit/fifo-$t"
done
python scripts/audit_baseline.py "$out/audit/day4/tasks" --runs "$out" > "$out/results.csv"
diff -u docs/audit/results.csv "$out/results.csv"
SRL_CACHE_DISABLE=1 python -m pytest -q
```

The audit script checks prompt hashes, indices and sampling settings before
scoring. Its CSV reports per-task passes out of 20. Lost and gained indices
compare the same candidate under both benches. The revised column replaces
the FIFO samples. Aggregate metrics, stages and task-bootstrap intervals go to
stderr. Regeneration can vary with the model revision, hardware or software
stack. The CSV records the observed counts for comparison.
