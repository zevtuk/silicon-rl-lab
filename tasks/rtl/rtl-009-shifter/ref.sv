module barrel_shifter (
    input  wire [7:0] data,
    input  wire [2:0] shamt,
    input  wire       dir,
    input  wire       arith,
    output reg  [7:0] y
);

  always @* begin
    if (!dir) begin
      y = data << shamt;
    end else if (arith) begin
      y = $signed(data) >>> shamt;
    end else begin
      y = data >> shamt;
    end
  end

endmodule
