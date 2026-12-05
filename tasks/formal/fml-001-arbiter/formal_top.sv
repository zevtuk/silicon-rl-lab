// Formal harness: force reset for two cycles, then free-run requests.
module formal_top (
    input wire clk
);

  reg [1:0] rst_cnt = 2'b00;
  wire rst_n = rst_cnt[1];

  always @(posedge clk) begin
    if (!rst_n) begin
      rst_cnt <= rst_cnt + 1'b1;
    end
  end

  (* anyseq *) reg [1:0] req;

  wire [1:0] gnt;

  arb2 dut (
      .clk(clk),
      .rst_n(rst_n),
      .req(req),
      .gnt(gnt)
  );

  arb2_props props (
      .clk(clk),
      .rst_n(rst_n),
      .req(req),
      .gnt(gnt)
  );

endmodule
