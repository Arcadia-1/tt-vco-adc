// Exact structural top-boundary digital netlist matching verify/tt_um_arcadia1_vco_adc_lvs.v
// Used by digital/macro/run_sta_top.tcl for corner-accurate analog-to-CIC boundary STA
// (with exact macro OpenRCX SPEF + top-level Magic PEX wire capacitances).
module top_boundary (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        mode_raw,
    input  wire [6:0]  ph_p,
    input  wire [6:0]  ph_n,
    input  wire        mon_p,
    input  wire        mon_n,
    output wire [7:0]  uo_out,
    output wire [7:0]  uio_out
);
    wire [6:0] qiP, qqP, bitP;
    wire [6:0] qiN, qqN, bitN;
    wire [7:0] raw_p, raw_n;

    // P-half samplers, delay flops, 4x XOR feedback/CIC drivers, and raw bypass buffers
    // Exact instance & pin wiring from verify/tt_um_arcadia1_vco_adc_lvs.v lines 25-54
    sky130_fd_sc_hd__dfxtp_1 dffP0 (.CLK(clk), .D(ph_p[0]), .Q(qiP[0]));
    sky130_fd_sc_hd__dfxtp_1 dffP1 (.CLK(clk), .D(ph_p[2]), .Q(qiP[2]));
    sky130_fd_sc_hd__dfxtp_1 dffP2 (.CLK(clk), .D(ph_p[3]), .Q(qiP[3]));
    sky130_fd_sc_hd__dfxtp_1 dffP3 (.CLK(clk), .D(ph_p[5]), .Q(qiP[5]));
    sky130_fd_sc_hd__dfxtp_1 dffP4 (.CLK(clk), .D(ph_p[1]), .Q(qiP[1]));
    sky130_fd_sc_hd__dfxtp_1 dffP5 (.CLK(clk), .D(ph_p[6]), .Q(qiP[6]));
    sky130_fd_sc_hd__dfxtp_1 dffP6 (.CLK(clk), .D(ph_p[4]), .Q(qiP[4]));

    sky130_fd_sc_hd__dfxtp_1 dqP0 (.CLK(clk), .D(qiP[0]), .Q(qqP[0]));
    sky130_fd_sc_hd__dfxtp_1 dqP1 (.CLK(clk), .D(qiP[1]), .Q(qqP[1]));
    sky130_fd_sc_hd__dfxtp_1 dqP2 (.CLK(clk), .D(qiP[2]), .Q(qqP[2]));
    sky130_fd_sc_hd__dfxtp_1 dqP3 (.CLK(clk), .D(qiP[3]), .Q(qqP[3]));
    sky130_fd_sc_hd__dfxtp_1 dqP4 (.CLK(clk), .D(qiP[4]), .Q(qqP[4]));
    sky130_fd_sc_hd__dfxtp_1 dqP5 (.CLK(clk), .D(qiP[5]), .Q(qqP[5]));
    sky130_fd_sc_hd__dfxtp_1 dqP6 (.CLK(clk), .D(qiP[6]), .Q(qqP[6]));

    sky130_fd_sc_hd__xor2_4 xqP0 (.A(qqP[0]), .B(qiP[0]), .X(bitP[0]));
    sky130_fd_sc_hd__xor2_4 xqP1 (.A(qqP[1]), .B(qiP[1]), .X(bitP[1]));
    sky130_fd_sc_hd__xor2_4 xqP2 (.A(qqP[2]), .B(qiP[2]), .X(bitP[2]));
    sky130_fd_sc_hd__xor2_4 xqP3 (.A(qqP[3]), .B(qiP[3]), .X(bitP[3]));
    sky130_fd_sc_hd__xor2_4 xqP4 (.A(qqP[4]), .B(qiP[4]), .X(bitP[4]));
    sky130_fd_sc_hd__xor2_4 xqP5 (.A(qqP[5]), .B(qiP[5]), .X(bitP[5]));
    sky130_fd_sc_hd__xor2_4 xqP6 (.A(qqP[6]), .B(qiP[6]), .X(bitP[6]));

    sky130_fd_sc_hd__buf_4 obufP0 (.A(qiP[0]), .X(raw_p[6]));
    sky130_fd_sc_hd__buf_4 obufP1 (.A(qiP[2]), .X(raw_p[2]));
    sky130_fd_sc_hd__buf_4 obufP2 (.A(qiP[3]), .X(raw_p[5]));
    sky130_fd_sc_hd__buf_4 obufP3 (.A(qiP[5]), .X(raw_p[1]));
    sky130_fd_sc_hd__buf_4 obufP4 (.A(qiP[1]), .X(raw_p[3]));
    sky130_fd_sc_hd__buf_4 obufP5 (.A(qiP[6]), .X(raw_p[0]));
    sky130_fd_sc_hd__buf_4 obufP6 (.A(qiP[4]), .X(raw_p[4]));
    sky130_fd_sc_hd__buf_4 monP   (.A(mon_p),  .X(raw_p[7]));

    // N-half samplers, delay flops, 4x XOR feedback/CIC drivers, and raw bypass buffers
    // Exact instance & pin wiring from verify/tt_um_arcadia1_vco_adc_lvs.v lines 57-86
    sky130_fd_sc_hd__dfxtp_1 dffN0 (.CLK(clk), .D(ph_n[0]), .Q(qiN[0]));
    sky130_fd_sc_hd__dfxtp_1 dffN1 (.CLK(clk), .D(ph_n[2]), .Q(qiN[2]));
    sky130_fd_sc_hd__dfxtp_1 dffN2 (.CLK(clk), .D(ph_n[3]), .Q(qiN[3]));
    sky130_fd_sc_hd__dfxtp_1 dffN3 (.CLK(clk), .D(ph_n[5]), .Q(qiN[5]));
    sky130_fd_sc_hd__dfxtp_1 dffN4 (.CLK(clk), .D(ph_n[1]), .Q(qiN[1]));
    sky130_fd_sc_hd__dfxtp_1 dffN5 (.CLK(clk), .D(ph_n[6]), .Q(qiN[6]));
    sky130_fd_sc_hd__dfxtp_1 dffN6 (.CLK(clk), .D(ph_n[4]), .Q(qiN[4]));

    sky130_fd_sc_hd__dfxtp_1 dqN0 (.CLK(clk), .D(qiN[0]), .Q(qqN[0]));
    sky130_fd_sc_hd__dfxtp_1 dqN1 (.CLK(clk), .D(qiN[1]), .Q(qqN[1]));
    sky130_fd_sc_hd__dfxtp_1 dqN2 (.CLK(clk), .D(qiN[2]), .Q(qqN[2]));
    sky130_fd_sc_hd__dfxtp_1 dqN3 (.CLK(clk), .D(qiN[3]), .Q(qqN[3]));
    sky130_fd_sc_hd__dfxtp_1 dqN4 (.CLK(clk), .D(qiN[4]), .Q(qqN[4]));
    sky130_fd_sc_hd__dfxtp_1 dqN5 (.CLK(clk), .D(qiN[5]), .Q(qqN[5]));
    sky130_fd_sc_hd__dfxtp_1 dqN6 (.CLK(clk), .D(qiN[6]), .Q(qqN[6]));

    sky130_fd_sc_hd__xor2_4 xqN0 (.A(qqN[0]), .B(qiN[0]), .X(bitN[0]));
    sky130_fd_sc_hd__xor2_4 xqN1 (.A(qqN[1]), .B(qiN[1]), .X(bitN[1]));
    sky130_fd_sc_hd__xor2_4 xqN2 (.A(qqN[2]), .B(qiN[2]), .X(bitN[2]));
    sky130_fd_sc_hd__xor2_4 xqN3 (.A(qqN[3]), .B(qiN[3]), .X(bitN[3]));
    sky130_fd_sc_hd__xor2_4 xqN4 (.A(qqN[4]), .B(qiN[4]), .X(bitN[4]));
    sky130_fd_sc_hd__xor2_4 xqN5 (.A(qqN[5]), .B(qiN[5]), .X(bitN[5]));
    sky130_fd_sc_hd__xor2_4 xqN6 (.A(qqN[6]), .B(qiN[6]), .X(bitN[6]));

    sky130_fd_sc_hd__buf_4 obufN0 (.A(qiN[0]), .X(raw_n[1]));
    sky130_fd_sc_hd__buf_4 obufN1 (.A(qiN[2]), .X(raw_n[5]));
    sky130_fd_sc_hd__buf_4 obufN2 (.A(qiN[3]), .X(raw_n[2]));
    sky130_fd_sc_hd__buf_4 obufN3 (.A(qiN[5]), .X(raw_n[6]));
    sky130_fd_sc_hd__buf_4 obufN4 (.A(qiN[1]), .X(raw_n[4]));
    sky130_fd_sc_hd__buf_4 obufN5 (.A(qiN[6]), .X(raw_n[7]));
    sky130_fd_sc_hd__buf_4 obufN6 (.A(qiN[4]), .X(raw_n[3]));
    sky130_fd_sc_hd__buf_4 monN   (.A(mon_n),  .X(raw_n[0]));

    vco_cic_decim ucic (
        .clk(clk), .rst_n(rst_n), .mode_raw(mode_raw),
        .xor_p(bitP), .xor_n(bitN),
        .raw_p(raw_p), .raw_n(raw_n),
        .uo_out(uo_out), .uio_out(uio_out)
    );
endmodule
