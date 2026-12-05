`timescale 1ns/1ps

module tb;
  reg  [7:0] in;
  wire [2:0] idx;
  wire       valid;

  integer i, errors;
  reg [2:0] exp_idx;
  reg       exp_valid;

  prio8 dut (
      .in(in),
      .idx(idx),
      .valid(valid)
  );

  initial begin
    errors = 0;
    for (i = 0; i < 256; i = i + 1) begin
      in = i;
      #1;

      exp_valid = (in != 8'd0);
      if (in[0]) exp_idx = 3'd0;
      else if (in[1]) exp_idx = 3'd1;
      else if (in[2]) exp_idx = 3'd2;
      else if (in[3]) exp_idx = 3'd3;
      else if (in[4]) exp_idx = 3'd4;
      else if (in[5]) exp_idx = 3'd5;
      else if (in[6]) exp_idx = 3'd6;
      else if (in[7]) exp_idx = 3'd7;
      else exp_idx = 3'd0;

      if (valid !== exp_valid) begin
        errors = errors + 1;
        $display("FAIL in=%08b valid=%0d exp=%0d", in, valid, exp_valid);
      end
      if (exp_valid && (idx !== exp_idx)) begin
        errors = errors + 1;
        $display("FAIL in=%08b idx=%0d exp=%0d", in, idx, exp_idx);
      end
    end

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
