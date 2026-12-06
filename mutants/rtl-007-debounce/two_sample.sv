// Mutant: only two consecutive samples are required.
module debounce (
    input  wire clk,
    input  wire rst_n,
    input  wire noisy,
    output reg  clean
);

  reg [3:0] hist;
  wire [3:0] next_hist;

  assign next_hist = {hist[2:0], noisy};

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      hist  <= 4'b0000;
      clean <= 1'b0;
    end else begin
      hist <= next_hist;
      if (hist[0] & noisy) begin
        clean <= 1'b1;
      end else if (~hist[0] & ~noisy) begin
        clean <= 1'b0;
      end
    end
  end

endmodule
