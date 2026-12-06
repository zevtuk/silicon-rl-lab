// Mutant: carry-in is dropped.
module adder4 (
    input  wire [3:0] a,
    input  wire [3:0] b,
    input  wire       cin,
    output wire [3:0] sum,
    output wire       cout
);

  assign {cout, sum} = a + b;

endmodule
