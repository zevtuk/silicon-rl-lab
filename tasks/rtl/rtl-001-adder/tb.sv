`timescale 1ns/1ps

module tb;
  reg  [3:0] a;
  reg  [3:0] b;
  reg        cin;
  wire [3:0] sum;
  wire       cout;

  integer i, j, k, errors;
  reg [4:0] expected;

  adder4 dut (
      .a(a),
      .b(b),
      .cin(cin),
      .sum(sum),
      .cout(cout)
  );

  initial begin
    errors = 0;
    for (i = 0; i < 16; i = i + 1) begin
      for (j = 0; j < 16; j = j + 1) begin
        for (k = 0; k < 2; k = k + 1) begin
          a   = i;
          b   = j;
          cin = k;
          #1;
          expected = {1'b0, a} + {1'b0, b} + cin;
          if ({cout, sum} !== expected) begin
            errors = errors + 1;
            $display("FAIL a=%0d b=%0d cin=%0d got=%0d exp=%0d",
                     a, b, cin, {cout, sum}, expected);
          end
        end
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
