// Minimal behavioral models of the 34 SKY130 HD cells instantiated in
// digital/vco_cic_decim.v and digital/macro/vco_cic_decim_pnr.v for
// Icarus Verilog / Verilator functional & RTL-vs-PnR equivalence simulation.
`timescale 1ns/1ps
`default_nettype none

module sky130_fd_sc_hd__a211oi_1 (input wire A1, A2, B1, C1, output wire Y);
    assign Y = ~((A1 & A2) | B1 | C1);
endmodule
module sky130_fd_sc_hd__a21o_1 (input wire A1, A2, B1, output wire X);
    assign X = (A1 & A2) | B1;
endmodule
module sky130_fd_sc_hd__a21oi_1 (input wire A1, A2, B1, output wire Y);
    assign Y = ~((A1 & A2) | B1);
endmodule
module sky130_fd_sc_hd__a221o_1 (input wire A1, A2, B1, B2, C1, output wire X);
    assign X = (A1 & A2) | (B1 & B2) | C1;
endmodule
module sky130_fd_sc_hd__a221oi_1 (input wire A1, A2, B1, B2, C1, output wire Y);
    assign Y = ~((A1 & A2) | (B1 & B2) | C1);
endmodule
module sky130_fd_sc_hd__a31o_1 (input wire A1, A2, A3, B1, output wire X);
    assign X = (A1 & A2 & A3) | B1;
endmodule
module sky130_fd_sc_hd__and2_0 (input wire A, B, output wire X);
    assign X = A & B;
endmodule
module sky130_fd_sc_hd__and3_1 (input wire A, B, C, output wire X);
    assign X = A & B & C;
endmodule
module sky130_fd_sc_hd__clkbuf_4 (input wire A, output wire X);
    assign X = A;
endmodule
module sky130_fd_sc_hd__clkinv_1 (input wire A, output wire Y);
    assign Y = ~A;
endmodule
module sky130_fd_sc_hd__dfrtp_1 (input wire CLK, D, RESET_B, output reg Q);
    always @(posedge CLK or negedge RESET_B) begin
        if (!RESET_B) Q <= 1'b0;
        else          Q <= D;
    end
endmodule
module sky130_fd_sc_hd__dfxtp_1 (input wire CLK, D, output reg Q);
    initial Q = 1'b0;
    always @(posedge CLK) Q <= D;
endmodule
module sky130_fd_sc_hd__dlclkp_1 (input wire CLK, GATE, output wire GCLK);
    reg lat;
    initial lat = 1'b0;
    /* verilator lint_off LATCH */
    always @(*) begin
        if (!CLK) lat = GATE;
    end
    /* verilator lint_on LATCH */
    assign GCLK = CLK & lat;
endmodule
module sky130_fd_sc_hd__fa_1 (input wire A, B, CIN, output wire COUT, SUM);
    assign {COUT, SUM} = A + B + CIN;
endmodule
module sky130_fd_sc_hd__mux2_4 (input wire A0, A1, S, output wire X);
    assign X = S ? A1 : A0;
endmodule
module sky130_fd_sc_hd__mux2i_1 (input wire A0, A1, S, output wire Y);
    assign Y = ~(S ? A1 : A0);
endmodule
module sky130_fd_sc_hd__nand2_1 (input wire A, B, output wire Y);
    assign Y = ~(A & B);
endmodule
module sky130_fd_sc_hd__nand3_1 (input wire A, B, C, output wire Y);
    assign Y = ~(A & B & C);
endmodule
module sky130_fd_sc_hd__nor2_1 (input wire A, B, output wire Y);
    assign Y = ~(A | B);
endmodule
module sky130_fd_sc_hd__nor2b_1 (input wire A, B_N, output wire Y);
    assign Y = (~A) & B_N;
endmodule
module sky130_fd_sc_hd__nor3_1 (input wire A, B, C, output wire Y);
    assign Y = ~(A | B | C);
endmodule
module sky130_fd_sc_hd__nor4b_1 (input wire A, B, C, D_N, output wire Y);
    assign Y = (~A) & (~B) & (~C) & D_N;
endmodule
module sky130_fd_sc_hd__o21ai_0 (input wire A1, A2, B1, output wire Y);
    assign Y = ~((A1 | A2) & B1);
endmodule
module sky130_fd_sc_hd__o31a_1 (input wire A1, A2, A3, B1, output wire X);
    assign X = (A1 | A2 | A3) & B1;
endmodule
module sky130_fd_sc_hd__o31ai_1 (input wire A1, A2, A3, B1, output wire Y);
    assign Y = ~((A1 | A2 | A3) & B1);
endmodule
module sky130_fd_sc_hd__or3_1 (input wire A, B, C, output wire X);
    assign X = A | B | C;
endmodule
module sky130_fd_sc_hd__or4_1 (input wire A, B, C, D, output wire X);
    assign X = A | B | C | D;
endmodule
module sky130_fd_sc_hd__xnor2_1 (input wire A, B, output wire Y);
    assign Y = ~(A ^ B);
endmodule
module sky130_fd_sc_hd__xor2_1 (input wire A, B, output wire X);
    assign X = A ^ B;
endmodule
module sky130_fd_sc_hd__fill_1; endmodule
module sky130_fd_sc_hd__fill_2; endmodule
module sky130_fd_sc_hd__fill_4; endmodule
module sky130_fd_sc_hd__fill_8; endmodule
module sky130_fd_sc_hd__tapvpwrvgnd_1; endmodule

`default_nettype wire
