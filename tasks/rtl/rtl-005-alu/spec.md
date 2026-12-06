# 8-bit ALU with zero flag

Implement a combinational 8-bit ALU.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `a` | input | 8 | first operand |
| `b` | input | 8 | second operand |
| `op` | input | 3 | operation select |
| `y` | output | 8 | result |
| `zero` | output | 1 | high when `y == 0` |

## Operations

| `op` | result |
|---|---|
| `000` | `a + b` |
| `001` | `a - b` |
| `010` | bitwise AND of `a` and `b` |
| `011` | bitwise OR of `a` and `b` |
| `100` | bitwise XOR of `a` and `b` |
| `101` | `a << b[2:0]` |
| `110` | `a >> b[2:0]` |
| `111` | signed: `a < b ? 8'h01 : 8'h00` |

Arithmetic wraps modulo 256. Shifts are logical and use the low three bits of `b`
as the shift amount. `zero` is combinational and reflects `y`.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- All outputs combinational.
