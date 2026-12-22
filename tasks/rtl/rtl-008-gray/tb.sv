`timescale 1ns/1ps

module tb;
  reg        clk = 0;
  reg        rst_n = 0;
  reg        en = 0;
  wire [3:0] gray;

  reg [3:0] mbin;
  integer   errors = 0;
  integer   i;
  reg [31:0] lfsr = 32'h1;

  gray_counter dut (
      .clk(clk),
      .rst_n(rst_n),
      .en(en),
      .gray(gray)
  );

  always #5 clk = ~clk;

  task step(input e);
    begin
      @(negedge clk);
      en = e;
      @(posedge clk); #1;
      if (e) mbin = mbin + 4'd1;
      if (gray !== (mbin ^ (mbin >> 1))) begin
        errors = errors + 1;
        $display("FAIL en=%0d gray=%04b exp=%04b bin=%04b",
                 e, gray, mbin ^ (mbin >> 1), mbin);
      end
    end
  endtask

  initial begin
    mbin = 4'd0;
    repeat (2) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    if (gray !== 4'b0000) begin
      errors = errors + 1;
      $display("FAIL reset");
    end

    for (i = 0; i < 20; i = i + 1) step(1);
    if (gray !== (mbin ^ (mbin >> 1))) begin
      errors = errors + 1;
      $display("FAIL after 20");
    end

    // Hold.
    for (i = 0; i < 5; i = i + 1) step(0);

    // Random enables.
    for (i = 0; i < 200; i = i + 1) begin
      lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
      step(lfsr[0]);
    end

    // Assert reset from a non-reset output and check before another posedge.
    if (mbin == 0) step(1);
    @(negedge clk);
    rst_n = 0;
    #1;
    if (gray !== 4'b0000) begin
      errors = errors + 1;
      $display("FAIL asynchronous reset gray=%b", gray);
    end

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
