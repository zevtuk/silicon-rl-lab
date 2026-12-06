// Mutant: writes are allowed when the FIFO is full.
module fifo8 #(
    parameter WIDTH = 8,
    parameter DEPTH = 8
) (
    input  wire             clk,
    input  wire             rst_n,
    input  wire             wr_en,
    input  wire             rd_en,
    input  wire [WIDTH-1:0] din,
    output reg  [WIDTH-1:0] dout,
    output wire             full,
    output wire             empty
);

  localparam AW = $clog2(DEPTH);
  localparam [AW:0] DEPTH_COUNT = DEPTH;

  reg [WIDTH-1:0] mem [0:DEPTH-1];
  reg [AW:0] wptr;
  reg [AW:0] rptr;

  assign full  = ((wptr - rptr) == DEPTH_COUNT);
  assign empty = (wptr == rptr);

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wptr <= {(AW + 1){1'b0}};
      rptr <= {(AW + 1){1'b0}};
      dout <= {WIDTH{1'b0}};
    end else begin
      if (wr_en) begin
        mem[wptr[AW-1:0]] <= din;
        wptr <= wptr + 1'b1;
      end
      if (rd_en && !empty) begin
        dout <= mem[rptr[AW-1:0]];
        rptr <= rptr + 1'b1;
      end
    end
  end

endmodule
