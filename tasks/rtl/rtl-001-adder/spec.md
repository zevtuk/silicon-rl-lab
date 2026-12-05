# 4-bit adder with carry

Implement a combinational 4-bit adder.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `a` | input | 4 | first operand |
| `b` | input | 4 | second operand |
| `cin` | input | 1 | carry in |
| `sum` | output | 4 | low four bits of the sum |
| `cout` | output | 1 | carry out |

## Behavior

```
{cout, sum} = a + b + cin
```

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- Outputs must be combinational (no clock in this module).
