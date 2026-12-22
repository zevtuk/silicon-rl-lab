`timescale 1ns/1ps

module tb;
  reg        clk = 0;
  reg        rst_n = 0;
  reg        push = 0;
  reg        pop = 0;
  reg  [7:0] din = 0;
  wire [7:0] dout;
  wire       full;
  wire       empty;
  wire [3:0] count;

  integer errors = 0;
  integer i;
  integer sp = 0;
  reg [7:0] model [0:7];

  stack8 dut (
      .clk(clk),
      .rst_n(rst_n),
      .push(push),
      .pop(pop),
      .din(din),
      .dout(dout),
      .full(full),
      .empty(empty),
      .count(count)
  );

  always #5 clk = ~clk;

  task check(input [7:0] exp_top);
    begin
      #1;
      if (count !== sp) begin
        errors = errors + 1;
        $display("FAIL count=%0d exp=%0d", count, sp);
      end
      if (empty !== (sp == 0)) begin
        errors = errors + 1;
        $display("FAIL empty=%0d sp=%0d", empty, sp);
      end
      if (full !== (sp == 8)) begin
        errors = errors + 1;
        $display("FAIL full=%0d sp=%0d", full, sp);
      end
      if (dout !== exp_top) begin
        errors = errors + 1;
        $display("FAIL dout=%02h exp=%02h sp=%0d", dout, exp_top, sp);
      end
    end
  endtask

  task do_push(input [7:0] v);
    begin
      @(negedge clk);
      push = 1; pop = 0; din = v;
      if (sp < 8) begin
        model[sp] = v;
        sp = sp + 1;
      end
      @(posedge clk);
      check((sp == 0) ? 8'h00 : model[sp-1]);
      push = 0; din = 0;
    end
  endtask

  task do_pop;
    begin
      @(negedge clk);
      push = 0; pop = 1;
      if (sp > 0) sp = sp - 1;
      @(posedge clk);
      check((sp == 0) ? 8'h00 : model[sp-1]);
      pop = 0;
    end
  endtask

  initial begin
    repeat (2) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    check(8'h00);

    do_push(8'h11);
    do_push(8'h22);
    do_push(8'h33);
    do_pop();
    do_push(8'h44);
    do_pop();
    do_pop();
    do_pop();

    // Fill to full.
    for (i = 0; i < 8; i = i + 1) do_push(8'h80 + i);
    if (!full) begin
      errors = errors + 1;
      $display("FAIL expected full");
    end

    // Push while full is ignored.
    @(negedge clk); push = 1; din = 8'hEE;
    @(posedge clk); #1; push = 0;
    if (count !== 4'd8) begin
      errors = errors + 1;
      $display("FAIL full push changed count");
    end
    if (dout !== 8'h87) begin
      errors = errors + 1;
      $display("FAIL full push changed top");
    end

    // At full occupancy the write is ignored, but the pop still succeeds.
    @(negedge clk); push = 1; pop = 1; din = 8'hDD;
    @(posedge clk);
    sp = sp - 1;
    check(model[sp-1]);
    push = 0; pop = 0;

    // Drain and attempt one extra pop on empty.
    repeat (8) do_pop();
    check(8'h00);

    // Simultaneous push and pop: push wins when not full.
    do_push(8'h55);
    @(negedge clk); push = 1; pop = 1; din = 8'h66;
    @(posedge clk); #1;
    push = 0; pop = 0;
    sp = sp + 1;
    model[sp-1] = 8'h66;
    check(8'h66);
    do_pop();
    check(8'h55);
    do_pop();
    check(8'h00);

    // Reset mid-stream.
    do_push(8'hAA);
    do_push(8'hBB);
    @(negedge clk); rst_n = 0; sp = 0;
    check(8'h00);  // Before the next rising edge.
    repeat (2) @(posedge clk);
    @(negedge clk); rst_n = 1;
    check(8'h00);

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
