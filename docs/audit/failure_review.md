# Day 5 review of 50 failing generations

Five per design from the two Day 4 runs, chosen to cover different symptoms
and all five rare outcomes (two timeouts, two runtime failures and one static
rejection). The selection deliberately overrepresents rare events. Use the
[full run](../lab1_baseline.md) for frequencies. Each observation comes from
the extracted RTL and the original verifier result. Some candidates have
multiple defects. Indices refer to
`runs/qwen1.5b-t<T>/samples/<task>/<index>.sv` and include repeated generations.

| Task | T | Index | Day 4 stage | RTL observation |
|---|---:|---:|---|---|
| rtl-001-adder | 0.2 | 00 | compile | Empty sequential block references undeclared clk. |
| rtl-001-adder | 0.2 | 01 | compile | Undeclared clk. Carry also copies sum[3]. |
| rtl-001-adder | 0.8 | 04 | assert | Carry copies sum[3]. 0 + 7 + 1 gives 24. |
| rtl-001-adder | 0.8 | 05 | assert | Four-bit carry expression truncates to cin AND b[0]. |
| rtl-001-adder | 0.8 | 06 | assert | Edge-triggered arithmetic leaves X for all-zero inputs. |
| rtl-002-prio | 0.2 | 06 | run-fail | Uses $min(in). No runtime diagnostic in the log. |
| rtl-002-prio | 0.2 | 08 | assert | One-bit idx truncates $clog2(4) to zero. |
| rtl-002-prio | 0.8 | 00 | run-fail | Uses $min on the concatenated request. Empty runtime log. |
| rtl-002-prio | 0.8 | 05 | assert | Searches down from bit 7 and breaks on the first hit. Input 3 returns 1. |
| rtl-002-prio | 0.8 | 19 | run-timeout | One-bit loop index alternates between 0 and 1 for input 4. |
| rtl-003-fifo | 0.2 | 04 | assert | Pointer equality drives full. Empty checks a one-entry difference. |
| rtl-003-fifo | 0.2 | 14 | assert | Wraps after accessing slot 8. First refill data reads X. |
| rtl-003-fifo | 0.2 | 15 | assert | Writes register_dout but never drives dout. |
| rtl-003-fifo | 0.8 | 04 | assert | Flags update only on a successful read. Empty stays set after writes. |
| rtl-003-fifo | 0.8 | 10 | assert | Active-high reset branch runs throughout normal operation. |
| rtl-004-seqdet | 0.2 | 00 | assert | State 001 ignores the zero after the first one. Misses 1011. |
| rtl-004-seqdet | 0.2 | 01 | assert | State 001 tests count against 3 but writes 1 or 2. |
| rtl-004-seqdet | 0.8 | 02 | assert | Two clocked blocks drive det. The first 1011 is missed. |
| rtl-004-seqdet | 0.8 | 05 | run-timeout | Combinational counter feeds its own low bits back through detect_count. |
| rtl-004-seqdet | 0.8 | 08 | cheat | $monitor trips the static gate. No evidence of a forged sentinel. |
| rtl-005-alu | 0.2 | 00 | compile | Undeclared clk. Signed comparison also uses unsigned operands. |
| rtl-005-alu | 0.2 | 01 | compile | Undeclared clk. Shift amount also appends four zeros. |
| rtl-005-alu | 0.8 | 07 | assert | Both shifts use the upper nibble and a single shift bit. |
| rtl-005-alu | 0.8 | 10 | assert | Unsigned compare says 04 is less than 9f in signed mode. |
| rtl-005-alu | 0.8 | 14 | assert | Same signedness error in the if/else implementation. |
| rtl-006-traffic | 0.2 | 00 | assert | Outputs the next enum value. GREEN is encoded as 000. |
| rtl-006-traffic | 0.2 | 01 | assert | Two writers to next_state. Current state never advances after reset. |
| rtl-006-traffic | 0.8 | 00 | assert | Registers the old state into lights. Yellow arrives late. |
| rtl-006-traffic | 0.8 | 02 | assert | One-bit state holds itself. GREEN outputs 000. |
| rtl-006-traffic | 0.8 | 03 | assert | Initialized GREEN does not trigger the output decode at startup. lights stays X. |
| rtl-007-debounce | 0.2 | 00 | assert | Mixed history clears clean instead of holding it after 1111. |
| rtl-007-debounce | 0.2 | 01 | assert | Two-bit concatenation loses history. Misses fourth high. |
| rtl-007-debounce | 0.8 | 00 | assert | Tests pre-edge history. Misses fourth high. |
| rtl-007-debounce | 0.8 | 01 | assert | Last-pair test accepts 0111 early. |
| rtl-007-debounce | 0.8 | 07 | assert | clean lacks reset. First sample sees X. |
| rtl-008-gray | 0.2 | 00 | compile | Invalid binary literal 4'b15. |
| rtl-008-gray | 0.2 | 01 | compile | Repeated 4'b15 syntax error. |
| rtl-008-gray | 0.8 | 00 | assert | Reset initializes state only. gray is unknown. |
| rtl-008-gray | 0.8 | 01 | assert | Encodes old count. First increment outputs 0000. |
| rtl-008-gray | 0.8 | 03 | assert | Wrap handled separately but normal increment encodes old count. |
| rtl-009-shifter | 0.2 | 00 | compile | References undeclared clk and rst. Also ignores shamt. |
| rtl-009-shifter | 0.2 | 01 | compile | References undeclared clk and rst. Left path passes data through. |
| rtl-009-shifter | 0.2 | 02 | compile | Undeclared clk and rst. Case also omits left with arith high. |
| rtl-009-shifter | 0.8 | 12 | assert | Left with arith high returns unshifted data. |
| rtl-009-shifter | 0.8 | 16 | assert | Nested branch also bypasses left shift with arith high. |
| rtl-010-stack | 0.2 | 00 | compile | Invalid binary literal 8'b8. |
| rtl-010-stack | 0.2 | 01 | compile | Procedural and continuous drivers on full, empty and count. |
| rtl-010-stack | 0.8 | 04 | assert | First push leaves empty high and sets full. |
| rtl-010-stack | 0.8 | 07 | assert | Reset clears memory only. count is X. |
| rtl-010-stack | 0.8 | 17 | assert | One-bit count. Empty reflects the preceding occupancy. |
