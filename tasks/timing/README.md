# Timing tasks (Lab 4)

This directory is reserved for the timing-closure environment. The design is specified in
`docs/timing_closure_env.md`.

Planned layout per task:

```
tmg-001-<name>/
├── task.yaml
├── spec.md
├── design.v
├── golden.v
├── constraints.sdc
├── run_synth.tcl
├── run_sta.tcl
├── lib/
└── vectors/
```

Do not add tasks here until the anti-cheat checks (SDC diff + equivalence) exist. A
timing task without those checks trains constraint editing, not timing closure.
