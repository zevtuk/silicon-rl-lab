`timescale 1ns/1ps

module tb;
  reg  [7:0] data;
  reg  [2:0] shamt;
  reg        dir;
  reg        arith;
  wire [7:0] y;

  integer d, s, r, a;
  integer errors = 0;
  reg [7:0] exp_y;

  barrel_shifter dut (
      .data(data),
      .shamt(shamt),
      .dir(dir),
      .arith(arith),
      .y(y)
  );

  initial begin
    errors = 0;
    for (d = 0; d < 256; d = d + 1) begin
      for (s = 0; s < 8; s = s + 1) begin
        for (r = 0; r < 2; r = r + 1) begin
          for (a = 0; a < 2; a = a + 1) begin
            data  = d;
            shamt = s;
            dir   = r;
            arith = a;
            #1;
            if (!dir) begin
              exp_y = data << shamt;
            end else if (arith) begin
              exp_y = $signed(data) >>> shamt;
            end else begin
              exp_y = data >> shamt;
            end
            if (y !== exp_y) begin
              errors = errors + 1;
              $display("FAIL data=%02h shamt=%0d dir=%0d arith=%0d y=%02h exp=%02h",
                       data, shamt, dir, arith, y, exp_y);
            end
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
