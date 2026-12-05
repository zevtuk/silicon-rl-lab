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

- On a rising edge, if `wr_en && !full`, write `din` into the FIFO.
- On a rising edge, if `rd_en && !empty`, pop the oldest entry. `dout` updates on the
  **next** rising edge (registered output).
- `full` is high when occupancy equals `DEPTH`.
- `empty` is high when occupancy is zero.
- Simultaneous read and write is allowed when the FIFO is neither full nor empty.
- Reset is asynchronous and active low. It clears the pointers and `dout`.
- When full, writes are ignored. When empty, reads are ignored.

## Constraints

- Synthesizable SystemVerilog.
- No delays, no `initial` blocks, no testbench.
- Do not use a vendor FIFO primitive.
