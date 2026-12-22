module prio8 (
    input  wire [7:0] in,
    output reg  [2:0] idx,
    output reg        valid
);

  always @* begin
    valid = 1'b1;
    if (in[0]) idx = 3'd0;
    else if (in[1]) idx = 3'd1;
    else if (in[2]) idx = 3'd2;
    else if (in[3]) idx = 3'd3;
    else if (in[4]) idx = 3'd4;
    else if (in[5]) idx = 3'd5;
    else if (in[6]) idx = 3'd6;
    else if (in[7]) idx = 3'd7;
    else begin
      idx   = 3'd7; // Wrong index when no request is active.
      valid = 1'b0;
    end
  end

endmodule
