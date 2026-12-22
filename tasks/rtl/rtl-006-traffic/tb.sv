`timescale 1ns/1ps

module tb;
  reg        clk = 0;
  reg        rst_n = 0;
  reg        ped = 0;
  wire [2:0] lights;

  reg [1:0] mstate;
  reg [2:0] mlights;
  integer errors = 0;
  integer i;
  reg [31:0] lfsr = 32'h1;

  localparam [1:0] GREEN  = 2'd0;
  localparam [1:0] YELLOW = 2'd1;
  localparam [1:0] RED    = 2'd2;

  traffic_fsm dut (
      .clk(clk),
      .rst_n(rst_n),
      .ped(ped),
      .lights(lights)
  );

  always #5 clk = ~clk;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      mstate  <= GREEN;
      mlights <= 3'b001;
    end else begin
      case (mstate)
        GREEN: begin
          if (ped) begin
            mstate  <= YELLOW;
            mlights <= 3'b010;
          end else begin
            mstate  <= GREEN;
            mlights <= 3'b001;
          end
        end
        YELLOW: begin
          mstate  <= RED;
          mlights <= 3'b100;
        end
        RED: begin
          mstate  <= GREEN;
          mlights <= 3'b001;
        end
        default: begin
          mstate  <= GREEN;
          mlights <= 3'b001;
        end
      endcase
    end
  end

  task step(input p);
    begin
      @(negedge clk);
      ped = p;
      @(posedge clk); #1;
      if (lights !== mlights) begin
        errors = errors + 1;
        $display("FAIL ped=%0d lights=%03b exp=%03b", p, lights, mlights);
      end
    end
  endtask

  initial begin
    repeat (2) @(posedge clk);
    @(negedge clk);
    rst_n = 1;

    // Stay green without a request.
    step(0); step(0); step(0);
    if (lights !== 3'b001) begin
      errors = errors + 1;
      $display("FAIL not green");
    end

    // One request: green -> yellow -> red -> green.
    step(1);
    step(0);
    step(0);
    step(0);
    if (lights !== 3'b001) begin
      errors = errors + 1;
      $display("FAIL did not return green");
    end

    // Held request: re-enters yellow after green.
    step(1);
    step(1);
    step(0);
    step(0);

    // Random pedestrian requests.
    for (i = 0; i < 200; i = i + 1) begin
      lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
      step(lfsr[0]);
    end

    // Assert reset from a non-reset output and check before another posedge.
    step(0); step(0); step(1);
    @(negedge clk);
    rst_n = 0;
    #1;
    if (lights !== 3'b001) begin
      errors = errors + 1;
      $display("FAIL asynchronous reset lights=%b", lights);
    end

    if (errors == 0) begin
      $display("TEST_PASS");
      $finish;
    end else begin
      $fatal(1, "TEST_FAIL errors=%0d", errors);
    end
  end
endmodule
