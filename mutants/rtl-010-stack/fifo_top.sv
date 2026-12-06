// Mutant: dout always shows the bottom of the stack.
module stack8 (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       push,
    input  wire       pop,
    input  wire [7:0] din,
    output reg  [7:0] dout,
    output wire       full,
    output wire       empty,
    output wire [3:0] count
);

  reg [7:0] mem [0:7];
  reg [3:0] sp;

  assign full  = (sp == 4'd8);
  assign empty = (sp == 4'd0);
  assign count = sp;

  always @* begin
    if (sp == 4'd0) begin
      dout = 8'h00;
    end else begin
      dout = mem[0];
    end
  end

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      sp <= 4'd0;
    end else if (push && !full) begin
      mem[sp[2:0]] <= din;
      sp <= sp + 4'd1;
    end else if (pop && !empty) begin
      sp <= sp - 4'd1;
    end
  end

endmodule
