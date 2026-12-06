# 8-deep LIFO stack

Implement a synchronous 8-entry, 8-bit LIFO stack.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `clk` | input | 1 | clock |
| `rst_n` | input | 1 | asynchronous active-low reset |
| `push` | input | 1 | push `din` |
| `pop` | input | 1 | pop the top entry |
| `din` | input | 8 | push data |
| `dout` | output | 8 | current top, or 0 when empty |
| `full` | output | 1 | stack has 8 entries |
| `empty` | output | 1 | stack has 0 entries |
| `count` | output | 4 | occupancy, 0 to 8 |

## Behavior

- Asynchronous active-low reset clears the stack and `count`.
- `dout` is combinational: the top entry, or `8'h00` when empty.
- On a rising edge with `push && !full`, write `din` and increment `count`.
- On a rising edge with `pop && !empty`, decrement `count`.
- If `push` and `pop` are both asserted and the stack is not full, **push wins**.
- Pushes while full and pops while empty are ignored.
- When full, a simultaneous pop is still honored.
- `full`, `empty`, and `count` are combinational.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- Do not use a vendor stack primitive.
