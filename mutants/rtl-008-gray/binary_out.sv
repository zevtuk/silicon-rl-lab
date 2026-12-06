// Mutant: the output is binary, not Gray-coded.
module gray_counter (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       en,
    output wire [3:0] gray
);

  reg [3:0] bin;

  assign gray = bin;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      bin <= 4'b0000;
    end else if (en) begin
      bin <= bin + 4'd1;
    end
  end

endmodule
