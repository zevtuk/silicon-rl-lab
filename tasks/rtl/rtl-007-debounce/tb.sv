`timescale 1ns/1ps

module tb;
  reg  clk = 0;
  reg  rst_n = 0;
  reg  noisy = 0;
  wire clean;

  reg [3:0] mhist;
  reg       mclean;
  integer   errors = 0;
  integer   i;
  reg [31:0] lfsr = 32'h1;

  debounce dut (
      .clk(clk),
      .rst_n(rst_n),
      .noisy(noisy),
      .clean(clean)
  );

  always #5 clk = ~clk;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      mhist  <= 4'b0000;
      mclean <= 1'b0;
    end else begin
      mhist <= {mhist[2:0], noisy};
      if (&{mhist[2:0], noisy}) begin
        mclean <= 1'b1;
      end else if (~|{mhist[2:0], noisy}) begin
        mclean <= 1'b0;
      end
    end
  end

  task sample(input b);
    begin
      @(negedge clk);
      noisy = b;
      @(posedge clk); #1;
      if (clean !== mclean) begin
        errors = errors + 1;
        $display("FAIL b=%0d clean=%0d exp=%0d hist=%04b", b, clean, mclean, mhist);
      end
    end
  endtask

  initial begin
    repeat (2) @(posedge clk);
    @(negedge clk);
    rst_n = 1;

    // Three ones are not enough.
    sample(1); sample(1); sample(1);
    if (clean !== 1'b0) begin
      errors = errors + 1;
      $display("FAIL early rise");
    end

    // Fourth one sets.
    sample(1);
    if (clean !== 1'b1) begin
      errors = errors + 1;
      $display("FAIL no rise");
    end

    // A short low glitch must not clear.
    sample(0); sample(0); sample(1);
    if (clean !== 1'b1) begin
      errors = errors + 1;
      $display("FAIL glitch cleared");
    end

    // Four zeros clear.
    sample(0); sample(0); sample(0);
    if (clean !== 1'b1) begin
      errors = errors + 1;
      $display("FAIL early fall");
    end
    sample(0);
    if (clean !== 1'b0) begin
      errors = errors + 1;
      $display("FAIL no fall");
    end

    // Random.
    for (i = 0; i < 500; i = i + 1) begin
      lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
      sample(lfsr[0]);
    end

    // Assert reset from a non-reset output and check before another posedge.
    repeat (4) sample(1);
    @(negedge clk);
    rst_n = 0;
    #1;
    if (clean !== 1'b0) begin
      errors = errors + 1;
      $display("FAIL asynchronous reset clean=%b", clean);
    end

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
