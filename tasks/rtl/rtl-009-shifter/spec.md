# 8-bit barrel shifter

Implement a combinational 8-bit barrel shifter.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `data` | input | 8 | value to shift |
| `shamt` | input | 3 | shift amount, 0 to 7 |
| `dir` | input | 1 | 0 = left, 1 = right |
| `arith` | input | 1 | 1 = arithmetic right shift |
| `y` | output | 8 | result |

## Behavior

- `dir = 0`: `y = data << shamt` (logical left; `arith` is ignored).
- `dir = 1`, `arith = 0`: `y = data >> shamt` (logical right).
- `dir = 1`, `arith = 1`: `y = $signed(data) >>> shamt` (arithmetic right, sign-extends).
- Shifts are by 0 to 7 bits; there is no rotation.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- All outputs combinational.
