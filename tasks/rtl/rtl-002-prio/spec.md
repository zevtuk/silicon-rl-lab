# 8-input priority encoder

Implement a combinational priority encoder over `in[7:0]`.
**Bit 0 has the highest priority; bit 7 has the lowest.**

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `in` | input | 8 | request vector |
| `idx` | output | 3 | index of the highest-priority set bit |
| `valid` | output | 1 | high when any input bit is set |

## Behavior

- If `in == 0`, then `valid = 0` and `idx = 0`.
- Otherwise `valid = 1` and `idx` is the index of the **lowest-numbered** set bit.

Examples:

| `in` | `valid` | `idx` |
|---|---|---|
| `8'b0000_0000` | 0 | 0 |
| `8'b0000_0001` | 1 | 0 |
| `8'b0000_0110` | 1 | 1 |
| `8'b1000_0000` | 1 | 7 |
| `8'b1010_1000` | 1 | 3 |

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
