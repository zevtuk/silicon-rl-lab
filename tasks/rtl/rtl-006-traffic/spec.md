# Traffic-light FSM

Implement a one-hot traffic-light controller with a pedestrian request input.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `clk` | input | 1 | clock |
| `rst_n` | input | 1 | asynchronous active-low reset |
| `ped` | input | 1 | pedestrian request |
| `lights` | output | 3 | one-hot `{red, yellow, green}` |

## Behavior

- Asynchronous active-low reset returns to GREEN with `lights = 3'b001`.
- In GREEN, stay green while `ped` is low. When `ped` is high, move to YELLOW.
- YELLOW lasts exactly one cycle, then RED.
- RED lasts exactly one cycle, then GREEN.
- `ped` is ignored outside GREEN.
- `lights` is registered and one-hot: `001` green, `010` yellow, `100` red.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- Use a state machine or an equivalent synchronous implementation.
