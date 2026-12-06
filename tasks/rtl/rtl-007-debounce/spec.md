# 4-sample debouncer

Implement a synchronous debouncer that only changes its output after four consecutive
equal input samples.

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `clk` | input | 1 | clock |
| `rst_n` | input | 1 | asynchronous active-low reset |
| `noisy` | input | 1 | raw input |
| `clean` | output | 1 | debounced output |

## Behavior

- On each rising edge, shift `noisy` into a 4-bit history.
- Set `clean` to 1 when the last four samples are all 1.
- Clear `clean` to 0 when the last four samples are all 0.
- Otherwise hold `clean`.
- Asynchronous active-low reset clears the history and `clean`.
- Latency: a new level appears on `clean` on the fourth consecutive sample.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- Use a shift register or an equivalent synchronous implementation.
