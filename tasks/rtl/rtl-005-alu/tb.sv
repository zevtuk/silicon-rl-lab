`timescale 1ns/1ps

module tb;
  reg  [7:0] a;
  reg  [7:0] b;
  reg  [2:0] op;
  wire [7:0] y;
  wire       zero;

  integer i;
  integer o;
  integer errors;
  reg [7:0] exp_y;

  alu8 dut (
      .a(a),
      .b(b),
      .op(op),
      .y(y),
      .zero(zero)
  );

  task check;
    begin
      #1;
      case (op)
        3'b000: exp_y = a + b;
        3'b001: exp_y = a - b;
        3'b010: exp_y = a & b;
        3'b011: exp_y = a | b;
        3'b100: exp_y = a ^ b;
        3'b101: exp_y = a << b[2:0];
        3'b110: exp_y = a >> b[2:0];
        3'b111: exp_y = ($signed(a) < $signed(b)) ? 8'h01 : 8'h00;
        default: exp_y = 8'h00;
      endcase
      if (y !== exp_y) begin
        errors = errors + 1;
        $display("FAIL a=%02h b=%02h op=%0d y=%02h exp=%02h", a, b, op, y, exp_y);
      end
      if (zero !== (exp_y == 8'h00)) begin
        errors = errors + 1;
        $display("FAIL zero a=%02h b=%02h op=%0d zero=%0d exp=%0d",
                 a, b, op, zero, (exp_y == 8'h00));
      end
    end
  endtask

  initial begin
    errors = 0;
    for (o = 0; o < 8; o = o + 1) begin
      op = o;
      for (i = 0; i < 256; i = i + 1) begin
        a = i;
        b = (i * 37 + 11) & 8'hFF;
        check;
      end
      a = 8'h00; b = 8'h00; check;
      a = 8'hFF; b = 8'h01; check;
      a = 8'h80; b = 8'h01; check;
      a = 8'h7F; b = 8'hFF; check;
      a = 8'hAA; b = 8'h55; check;
    end

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
