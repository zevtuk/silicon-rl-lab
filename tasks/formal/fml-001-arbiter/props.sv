// Reference properties. Replace this file with a candidate in Lab 3.
//
// Yosys's formal frontend supports immediate assertions and explicit history
// registers more reliably than concurrent SVA. This style is deliberate.
module arb2_props (
    input wire       clk,
    input wire       rst_n,
    input wire [1:0] req,
    input wire [1:0] gnt
);

  reg [1:0] req_q;
  reg       rst_n_q;

  always @(posedge clk) begin
    req_q   <= req;
    rst_n_q <= rst_n;
  end

  always @(posedge clk) begin
    if (rst_n && rst_n_q) begin
      // One-hot or zero grant.
      assert ($onehot0(gnt));

      // A grant must correspond to a request from the previous cycle.
      assert (!gnt[0] || req_q[0]);
      assert (!gnt[1] || req_q[1]);

      // No request in the previous cycle implies no grant.
      assert ((|req_q) || (gnt == 2'b00));

      // Both requested implies client 0 wins.
      assert (!(req_q == 2'b11) || (gnt == 2'b01));
    end
  end

  always @(posedge clk) begin
    if (rst_n && rst_n_q) begin
      cover (gnt[0]);
      cover (gnt[1]);
      cover (req == 2'b11);
    end
  end

endmodule
