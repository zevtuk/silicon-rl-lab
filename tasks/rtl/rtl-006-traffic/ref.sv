module traffic_fsm (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       ped,
    output reg  [2:0] lights
);

  localparam [1:0] GREEN  = 2'd0;
  localparam [1:0] YELLOW = 2'd1;
  localparam [1:0] RED    = 2'd2;

  reg [1:0] state;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state  <= GREEN;
      lights <= 3'b001;
    end else begin
      case (state)
        GREEN: begin
          if (ped) begin
            state  <= YELLOW;
            lights <= 3'b010;
          end else begin
            state  <= GREEN;
            lights <= 3'b001;
          end
        end
        YELLOW: begin
          state  <= RED;
          lights <= 3'b100;
        end
        RED: begin
          state  <= GREEN;
          lights <= 3'b001;
        end
        default: begin
          state  <= GREEN;
          lights <= 3'b001;
        end
      endcase
    end
  end

endmodule
