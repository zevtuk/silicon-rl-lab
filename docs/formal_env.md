# Formal verification environment

Formal is the best reward signal in chip design: a proof is binary, a counterexample is
informative, and the search is bounded. It is also easy to fake. This document defines
the environment and its defenses.

## 1. Task types

| Type | Given | Ask | Verifier |
|---|---|---|---|
| Property generation | RTL + spec | Write SVA properties | Prove + mutation kill rate |
| Bug hunting | RTL with a bug | Find a counterexample | CEX reproduces in simulation |
| Invariant strengthening | RTL + failing proof | Add invariants | Proof succeeds, no overconstraint |
| Assumption repair | Overconstrained proof | Remove unjustified assumptions | Proof still succeeds, covers reachable |
| Protocol check | RTL + protocol spec | Prove safety/liveness | sby + independent oracle |

Start with property generation. It is the cleanest signal and the closest to the job.

## 2. Verifier pipeline

```
parse -> elaborate -> BMC (depth d) -> induction (if needed) -> covers -> mutation score
```

- **BMC** finds shallow bugs. Cheap, good shaping signal.
- **Induction** proves unbounded safety. More expensive; use when BMC passes.
- **Covers** prevent vacuous proofs. A proof with unreachable covers is suspicious.
- **Mutation score** is the real test of property strength: inject known bugs and check
  that at least one property fails on each mutant.

A candidate that proves the design but kills zero mutants has written `assert(1)`.

## 3. Reward

```python
hard_fail = (
    not parses
    or overconstrains
    or covers_unreachable
    or assumption_budget_exceeded
)

if hard_fail:
    reward = 0.0
elif found_real_bug:
    reward = 1.0 + 0.2 * cex_quality      # shorter, more diagnostic CEX
elif proof_succeeds:
    reward = 1.0 + 0.3 * mutation_kill_rate
else:
    reward = 0.1 * bmc_depth_reached      # partial progress, logged separately
```

Keep proof success and mutation score separate in telemetry. A proof is not a grade.

## 4. Anti-cheat checklist

| Attack | Check |
|---|---|
| `assume(0)` or overconstraining inputs | Assumption audit: count, diff against spec, rerun with assumptions removed |
| `disable iff (1)` | Parse and reject unconditional disable |
| Vacuity via unreachable antecedent | Covers must be reachable; add `cover` for each antecedent |
| `$anyconst` / `$anyseq` abuse | Reject in candidate properties; allow only in the harness |
| Proving a different top | Hash the RTL and top module; reject changes |
| Editing the harness | Read-only harness; hash it |
| Claiming a CEX that does not reproduce | Replay the trace in simulation; require a mismatch |
| Deep BMC as "proof" | Distinguish `mode bmc` from `mode prove` in the result |
| Timeout counted as pass | Explicit `timeout` outcome, reward 0 |

## 5. Counterexample quality

A CEX is a trace. Score it on:

- **Length**: shorter is better (easier to diagnose).
- **Realism**: does it violate an input assumption? Reject if so.
- **Reproducibility**: does it replay in simulation against the same RTL?
- **Root cause**: does it hit the intended bug class?

Use CEX quality as shaping only after the binary "found a real bug" gate.

## 6. Curriculum

1. **Combinational invariants**: one-hot, bounds, mutual exclusion.
2. **Sequential safety**: FIFO no-overflow, arbiter no-spurious-grant, FSM unreachable states.
3. **Data integrity**: push/pop ordering, handshake stability.
4. **Protocol**: request/grant, valid/ready, credit flow control.
5. **Liveness** (harder): no starvation, eventual grant. Needs fair assumptions and
   stronger engines; keep out of the first suite.

## 7. Latency

- Depth 20 on a small design is usually seconds. Cap at 60 s per candidate.
- Run prove and cover as separate sby tasks; parallelize.
- Cache by (RTL hash, property hash, depth, engine).
- If a candidate times out, return `timeout` with the partial log; never silently pass.

## 8. Reference task

`tasks/formal/fml-001-arbiter/` is a working example:

```bash
srl formal fml-001-arbiter
```

It runs `sby -f job.sby` with `smtbmc`, proves the safety properties, and checks covers.
In Lab 3 you will swap `props.sv` for candidate properties and add a mutation harness.
