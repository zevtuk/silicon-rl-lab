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

  reg [7:0] q [0:7];
  integer head = 0;
  integer size = 0;
  reg [7:0] expected_dout = 0;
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

  task check_outputs;
    begin
      if (full !== (size == 8) || empty !== (size == 0) || dout !== expected_dout) begin
        errors = errors + 1;
        $display("FAIL rst_n=%b wr=%b rd=%b size=%0d full=%b empty=%b dout=%02h exp=%02h",
                 rst_n, wr_en, rd_en, size, full, empty, dout, expected_dout);
      end
    end
  endtask

  // Decide both transfers from pre-edge model occupancy, independent of DUT flags.
  task step(input wr, input rd, input [7:0] value);
    reg take_read, take_write;
    begin
      @(negedge clk);
      wr_en = wr;
      rd_en = rd;
      din = value;
      take_read = rd && size > 0;
      take_write = wr && size < 8;
      @(posedge clk);
      if (take_write) q[(head + size) % 8] = value;
      if (take_read) begin
        expected_dout = q[head];
        head = (head + 1) % 8;
      end
      size = size + take_write - take_read;
      #1;
      check_outputs();
    end
  endtask

  initial begin
    repeat (2) @(posedge clk);
    #1;
    check_outputs();
    rst_n = 1;

    step(0, 1, 0);                   // Underflow.
    step(1, 1, 8'hA0);              // Empty accepts only the write.
    for (i = 1; i < 8; i = i + 1) step(1, 0, 8'hA0 + i);
    step(1, 0, 8'hEE);              // Overflow.
    step(1, 1, 8'hFF);              // Full accepts only the read.
    step(0, 0, 0);                   // Registered output must hold.
    step(1, 1, 8'hB0);              // Both succeed, write pointer wraps.
    step(0, 1, 0);
    step(1, 0, 8'hB1);
    repeat (7) step(0, 1, 0);
    step(0, 1, 0);                   // Hold last nonzero read on underflow.

    step(1, 0, 8'hC0);
    step(1, 0, 8'hC1);
    @(negedge clk);
    wr_en = 0;
    rst_n = 0;
    head = 0;
    size = 0;
    expected_dout = 0;
    #1;
    check_outputs();                 // Before another rising edge.
    @(posedge clk); #1;
    check_outputs();
    rst_n = 1;
    step(1, 0, 8'hD0);
    step(0, 1, 0);

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
