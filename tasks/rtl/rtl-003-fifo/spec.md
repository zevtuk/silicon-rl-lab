# 8-deep synchronous FIFO

Implement a synchronous FIFO with a registered read data output.

## Parameters

| parameter | default | meaning |
|---|---|---|
| `WIDTH` | 8 | data width |
| `DEPTH` | 8 | number of entries |

## Ports

| port | direction | width | meaning |
|---|---|---|---|
| `clk` | input | 1 | clock |
| `rst_n` | input | 1 | asynchronous active-low reset |
| `wr_en` | input | 1 | write enable |
| `rd_en` | input | 1 | read enable |
| `din` | input | `WIDTH` | write data |
| `dout` | output | `WIDTH` | registered read data |
| `full` | output | 1 | FIFO is full |
| `empty` | output | 1 | FIFO is empty |

## Behavior

- Use the occupancy just before each rising edge to decide which requests succeed.
- Accept a write when `wr_en && !full`. Append `din` to the FIFO.
- Accept a read when `rd_en && !empty`. Remove the oldest entry. If the read is
  accepted at edge N, the registered `dout` presents that entry immediately after
  edge N, before edge N+1. Hold `dout` when no read succeeds.
- With both requests high, accept both at intermediate occupancy, only the write
  when empty, and only the read when full.
- `full` indicates occupancy equal to `DEPTH`. `empty` indicates zero occupancy.
- Asynchronous active-low reset clears the pointers and `dout`, leaving the FIFO empty.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- Do not use a vendor FIFO primitive.
