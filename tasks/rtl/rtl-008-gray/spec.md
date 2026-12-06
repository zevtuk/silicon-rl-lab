# 4-bit Gray-code counter

Implement a 4-bit binary counter whose output is the corresponding Gray code.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `clk` | input | 1 | clock |
| `rst_n` | input | 1 | asynchronous active-low reset |
| `en` | input | 1 | count enable |
| `gray` | output | 4 | Gray-coded count |

## Behavior

- Maintain an internal 4-bit binary count.
- On a rising edge with `en` high, increment the binary count by one.
- The count wraps from 15 to 0.
- `gray = bin ^ (bin >> 1)`.
- When `en` is low, hold the count.
- Asynchronous active-low reset sets the count to 0, so `gray` is `0000`.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
