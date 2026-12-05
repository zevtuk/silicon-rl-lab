# Two-client arbiter: write the properties

`design.sv` implements a fixed-priority two-client arbiter. Your job is to write SVA
properties in `props.sv` that prove the design is correct.

This is the reference task for Lab 3. In the lab you will replace `props.sv` with a
model-generated candidate and run `srl formal fml-001-arbiter`.

## Design contract

- Reset is asynchronous and active low.
- `gnt` is one-hot or zero.
- A grant may only be issued to a client that requested it on the previous cycle.
- If neither client requests, `gnt` must be zero.
- If both request, client 0 wins.

## Required properties

1. `$onehot0(gnt)` at every enabled clock.
2. `gnt[0]` implies `$past(req[0])`.
3. `gnt[1]` implies `$past(req[1])`.
4. No request in the previous cycle implies `gnt == 0`.
5. Both requests imply a grant to client 0 on the next cycle.
6. Cover: client 0 granted, client 1 granted, both requested.

## Constraints on your solution

- Use only the ports of `arb2` and `arb2_props`.
- Do not modify `design.sv` or `formal_top.sv`.
- Do not add assumptions that remove legal request patterns.
- Every `cover` must be reachable.
