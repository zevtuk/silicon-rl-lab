module arb2 (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] req,
    output reg  [1:0] gnt
);

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      gnt <= 2'b00;
    end else if (req[0]) begin
      gnt <= 2'b01;
    end else if (req[1]) begin
      gnt <= 2'b10;
    end else begin
      gnt <= 2'b00;
    end
  end

endmodule
