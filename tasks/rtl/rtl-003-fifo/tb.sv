`timescale 1ns/1ps

module tb;
  reg        clk   = 0;
  reg        rst_n = 0;
  reg        wr_en = 0;
  reg        rd_en = 0;
  reg  [7:0] din   = 0;
  wire [7:0] dout;
  wire       full;
  wire       empty;

  reg [7:0] q [0:1023];
  integer head = 0;
  integer tail = 0;
  integer errors = 0;
  integer i;

  fifo8 dut (
      .clk(clk),
      .rst_n(rst_n),
      .wr_en(wr_en),
      .rd_en(rd_en),
      .din(din),
      .dout(dout),
      .full(full),
      .empty(empty)
  );

  always #5 clk = ~clk;

  task push(input [7:0] value);
    reg was_full;
    begin
      @(negedge clk);
      was_full = full;
      din   = value;
      wr_en = 1;
      rd_en = 0;
      @(posedge clk); #1;
      if (!was_full) begin
        q[tail] = value;
        tail = tail + 1;
      end
      @(negedge clk);
      wr_en = 0;
    end
  endtask

  task pop;
    reg was_empty;
    begin
      @(negedge clk);
      was_empty = empty;
      rd_en = 1;
      wr_en = 0;
      @(posedge clk); #1;
      if (!was_empty) begin
        if (dout !== q[head]) begin
          errors = errors + 1;
          $display("FAIL pop got=%02h exp=%02h", dout, q[head]);
        end
        head = head + 1;
      end
      @(negedge clk);
      rd_en = 0;
    end
  endtask

  initial begin
    repeat (2) @(posedge clk);
    @(negedge clk);
    rst_n = 1;

    // Fill to full.
    for (i = 0; i < 8; i = i + 1) begin
      push(8'hA0 + i);
    end
    @(negedge clk);
    if (!full) begin
      errors = errors + 1;
      $display("FAIL expected full");
    end

    // Overflow must be ignored.
    push(8'hEE);
    @(negedge clk);
    if (!full) begin
      errors = errors + 1;
      $display("FAIL lost full after overflow attempt");
    end

    // Drain three.
    pop();
    pop();
    pop();

    // Refill two.
    push(8'hB0);
    push(8'hB1);

    // Drain the remaining seven.
    repeat (7) pop();

    @(negedge clk);
    if (!empty) begin
      errors = errors + 1;
      $display("FAIL expected empty");
    end
    if (head !== tail) begin
      errors = errors + 1;
      $display("FAIL model mismatch head=%0d tail=%0d", head, tail);
    end

    // Reset in the middle of a stream.
    push(8'hC0);
    push(8'hC1);
    @(negedge clk);
    rst_n = 0;
    repeat (2) @(posedge clk);
    @(negedge clk); #1;
    if (!empty) begin
      errors = errors + 1;
      $display("FAIL not empty after reset");
    end
    if (dout !== 8'h00) begin
      errors = errors + 1;
      $display("FAIL dout=%02h after reset", dout);
    end

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
