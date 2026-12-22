`timescale 1ns/1ps

module tb;
  reg        clk   = 0;
  reg        rst_n = 0;
  reg        x     = 0;
  wire       det;

  reg [3:0] hist = 0;
  reg       exp_det;
  integer   errors = 0;
  integer   i;
  reg [31:0] lfsr = 32'h1;

  seqdet dut (
      .clk(clk),
      .rst_n(rst_n),
      .x(x),
      .det(det)
  );

  always #5 clk = ~clk;

  task bit_in(input b);
    begin
      @(negedge clk);
      x    = b;
      hist = {hist[2:0], b};
      @(posedge clk); #1;
      exp_det = (hist == 4'b1011);
      if (det !== exp_det) begin
        errors = errors + 1;
        $display("FAIL x=%0d hist=%04b det=%0d exp=%0d", b, hist, det, exp_det);
      end
    end
  endtask

  initial begin
    repeat (2) @(posedge clk);
    @(negedge clk);
    rst_n = 1;

    // Directed: 1011.
    bit_in(1);
    bit_in(0);
    bit_in(1);
    bit_in(1);

    // Overlapping: 1011011.
    bit_in(0);
    bit_in(1);
    bit_in(1);

    // Random.
    for (i = 0; i < 500; i = i + 1) begin
      lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
      bit_in(lfsr[0]);
    end

    // Assert reset from a non-reset output and check before another posedge.
    bit_in(1); bit_in(0); bit_in(1); bit_in(1);
    @(negedge clk);
    rst_n = 0;
    #1;
    if (det !== 1'b0) begin
      errors = errors + 1;
      $display("FAIL asynchronous reset det=%b", det);
    end

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
