// Mutant: overlapping detections are missed.
module seqdet (
    input  wire clk,
    input  wire rst_n,
    input  wire x,
    output reg  det
);

  localparam [1:0] S0 = 2'd0;
  localparam [1:0] S1 = 2'd1;
  localparam [1:0] S2 = 2'd2;
  localparam [1:0] S3 = 2'd3;

  reg [1:0] state;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= S0;
      det   <= 1'b0;
    end else begin
      det <= 1'b0;
      case (state)
        S0: state <= x ? S1 : S0;
        S1: state <= x ? S1 : S2;
        S2: state <= x ? S3 : S0;
        S3: begin
          if (x) begin
            state <= S0;
            det   <= 1'b1;
          end else begin
            state <= S2;
          end
        end
        default: state <= S0;
      endcase
    end
  end

endmodule
