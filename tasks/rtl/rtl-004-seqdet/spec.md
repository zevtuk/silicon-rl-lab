# Overlapping 1011 sequence detector

Implement a synchronous sequence detector for the pattern `1011`.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `clk` | input | 1 | clock |
| `rst_n` | input | 1 | asynchronous active-low reset |
| `x` | input | 1 | serial input, one bit per cycle |
| `det` | output | 1 | registered detection pulse |

## Behavior

- `det` is a registered output.
- `det` is high for exactly one cycle after the bit that completes a `1011` pattern.
- Overlapping patterns must be detected. For example, the input `1011011` contains
  two matches (bits 4 and 7).
- After reset, `det` is low.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- Use a state machine or an equivalent synchronous implementation.
