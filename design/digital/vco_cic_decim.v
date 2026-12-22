`default_nettype none
// On-chip Dual-Mode 3rd-order Sinc3 CIC Decimation Filter (R=64, fs=20 MHz -> 312.5 kS/s)
// Hogenauer-pruned datapath (i1=22b, i2=22b, i3=19b, time-shared 16b comb -> 15b signed PCM):
//   - Net DC gain = 64^3 / 2^7 = 2048 (y_diff in [-7, +7] -> PCM in [-14336, +14336]).
//   - Truncation noise (verified by test/verify_cic.py): 0.781 LSB rms wideband AC
//     (0.820 LSB rms total incl. -0.25 LSB floor-truncation DC bias) and 0.141 LSB rms in 0-50 kHz
//     (97.2 dB in-band SQNR @ FS +-14336; 91.2 dB @ -6 dBFS). In-band error is dominated by the
//     un-shaped white output-stage LSB drop `sub_y[15:1]` (0.135 LSB rms) rather than Hogenauer
//     i2/i3 pruning (0.048 LSB rms; 7.8x variance ratio, weakly negatively correlated rho=-0.053
//     so the two terms are not strictly RMS-additive).
//   - Passband droop: -1.11 dB at 50 kHz (-0.18 dB at 20 kHz); first alias at 262.5 kHz: -44.3 dB.
//
// Mode select — mode_raw (ui_in[0]) is an unsynchronized STATIC configuration strap:
//   Change mode_raw only while rst_n=0 (or with clk stopped). Toggling mode_raw asynchronously
//   while clk is running can violate GATE setup/hold across the 5 sky130_fd_sc_hd__dlclkp_1 ICG
//   cells (causing clock-gating runt glitches or cross-branch skew), produce combinational glitches
//   on the 16 output mux2_4 cells, and leave 3 stale PCM frames (~9.6 us) upon re-enabling CIC mode.
//   When held static before rst_n release (or changed while clk=0), dlclkp_1 is glitch-free.
//   mode_raw = 0 (default): 15-bit signed PCM + 50%-duty DRDY
//       uo_out[7:0]  = pcm[7:0]
//       uio_out[6:0] = pcm[14:8] (uio_out[6] = sign MSB)
//       uio_out[7]   = drdy (312.5 kHz, 50% duty; 1.5 us setup & 1.7 us hold around posedge drdy)
//   mode_raw = 1 (debug raw bypass): all CIC clocks hard-gated OFF via sky130_fd_sc_hd__dlclkp_1
//       Top-level bit order matches layout/ff_plan.json & verify/tt_um_arcadia1_vco_adc_lvs.v:
//       uo_out[7:0]  = raw_p[7:0] = {MONP, PHP0, PHP3, PHP4, PHP1, PHP2, PHP5, PHP6}
//       uio_out[7:0] = raw_n[7:0] = {PHN6, PHN5, PHN2, PHN1, PHN4, PHN3, PHN0, MONN}
module vco_cic_decim (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        mode_raw,
    input  wire [6:0]  xor_p,
    input  wire [6:0]  xor_n,
    input  wire [7:0]  raw_p,
    input  wire [7:0]  raw_n,
    output wire [7:0]  uo_out,
    output wire [7:0]  uio_out
);
    // 7-bit unary popcount per channel -> signed differential code y_diff in [-7, +7]
    wire [2:0] yp = xor_p[0] + xor_p[1] + xor_p[2] + xor_p[3] + xor_p[4] + xor_p[5] + xor_p[6];
    wire [2:0] yn = xor_n[0] + xor_n[1] + xor_n[2] + xor_n[3] + xor_n[4] + xor_n[5] + xor_n[6];
    wire signed [4:0] y_diff = $signed({2'b00, yn}) - $signed({2'b00, yp});

    // Single-level ICGs directly on clk (clean CTS + 0 switching when mode_raw=1)
    wire en_run = ~mode_raw;
    wire gclk;
    sky130_fd_sc_hd__dlclkp_1 u_icg_main (.CLK(clk), .GATE(en_run), .GCLK(gclk));

    // Decimation counter (R=64): cnt[5] gives 50%-duty DRDY
    reg [5:0] cnt;
    always @(posedge gclk or negedge rst_n) begin
        if (!rst_n)
            cnt <= 6'd0;
        else
            cnt <= cnt + 6'd1;
    end

    // Hogenauer-pruned 3-stage integrator: i1=22b, i2=22b, i3=19b
    reg [21:0] i1, i2;
    reg [18:0] i3;
    always @(posedge gclk or negedge rst_n) begin
        if (!rst_n) begin
            i1 <= 22'd0;
            i2 <= 22'd0;
            i3 <= 19'd0;
        end else begin
            i1 <= i1 + {{17{y_diff[4]}}, y_diff};
            i2 <= i2 + i1;
            i3 <= i3 + i2[21:3];
        end
    end

    // Time-multiplexed 16-bit 3-stage comb (1 subtractor shared over cnt=0,1,2 -> 15-bit signed PCM)
    wire clk_c1, clk_c2, clk_c3, clk_acc;
    sky130_fd_sc_hd__dlclkp_1 u_icg_c1  (.CLK(clk), .GATE(en_run & (cnt == 6'd0)), .GCLK(clk_c1));
    sky130_fd_sc_hd__dlclkp_1 u_icg_c2  (.CLK(clk), .GATE(en_run & (cnt == 6'd1)), .GCLK(clk_c2));
    sky130_fd_sc_hd__dlclkp_1 u_icg_c3  (.CLK(clk), .GATE(en_run & (cnt == 6'd2)), .GCLK(clk_c3));
    sky130_fd_sc_hd__dlclkp_1 u_icg_acc (.CLK(clk), .GATE(en_run & ((cnt == 6'd0) | (cnt == 6'd1))), .GCLK(clk_acc));

    reg [15:0] d1, d2, d3, acc;
    reg [14:0] pcm_reg;
    wire [15:0] i3_top = i3[18:3];
    wire [15:0] sub_a  = (cnt == 6'd0) ? i3_top : acc;
    wire [15:0] sub_b  = (cnt == 6'd0) ? d1 : ((cnt == 6'd1) ? d2 : d3);
    wire [15:0] sub_y  = sub_a - sub_b;

    always @(posedge clk_c1 or negedge rst_n) begin
        if (!rst_n) d1 <= 16'd0; else d1 <= i3_top;
    end
    always @(posedge clk_c2 or negedge rst_n) begin
        if (!rst_n) d2 <= 16'd0; else d2 <= acc;
    end
    always @(posedge clk_c3 or negedge rst_n) begin
        if (!rst_n) begin
            d3      <= 16'd0;
            pcm_reg <= 15'd0;
        end else begin
            d3      <= acc;
            pcm_reg <= sub_y[15:1];
        end
    end
    always @(posedge clk_acc) begin
        acc <= sub_y;
    end

    // Strong 4x pad-driving dual-mode output muxes (sky130_fd_sc_hd__mux2_4)
    wire [7:0] cic_uo  = pcm_reg[7:0];
    wire [7:0] cic_uio = {cnt[5], pcm_reg[14:8]};
    sky130_fd_sc_hd__mux2_4 u_mux_uo0  (.A0(cic_uo[0]),  .A1(raw_p[0]), .S(mode_raw), .X(uo_out[0]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio0 (.A0(cic_uio[0]), .A1(raw_n[0]), .S(mode_raw), .X(uio_out[0]));
    sky130_fd_sc_hd__mux2_4 u_mux_uo1  (.A0(cic_uo[1]),  .A1(raw_p[1]), .S(mode_raw), .X(uo_out[1]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio1 (.A0(cic_uio[1]), .A1(raw_n[1]), .S(mode_raw), .X(uio_out[1]));
    sky130_fd_sc_hd__mux2_4 u_mux_uo2  (.A0(cic_uo[2]),  .A1(raw_p[2]), .S(mode_raw), .X(uo_out[2]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio2 (.A0(cic_uio[2]), .A1(raw_n[2]), .S(mode_raw), .X(uio_out[2]));
    sky130_fd_sc_hd__mux2_4 u_mux_uo3  (.A0(cic_uo[3]),  .A1(raw_p[3]), .S(mode_raw), .X(uo_out[3]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio3 (.A0(cic_uio[3]), .A1(raw_n[3]), .S(mode_raw), .X(uio_out[3]));
    sky130_fd_sc_hd__mux2_4 u_mux_uo4  (.A0(cic_uo[4]),  .A1(raw_p[4]), .S(mode_raw), .X(uo_out[4]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio4 (.A0(cic_uio[4]), .A1(raw_n[4]), .S(mode_raw), .X(uio_out[4]));
    sky130_fd_sc_hd__mux2_4 u_mux_uo5  (.A0(cic_uo[5]),  .A1(raw_p[5]), .S(mode_raw), .X(uo_out[5]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio5 (.A0(cic_uio[5]), .A1(raw_n[5]), .S(mode_raw), .X(uio_out[5]));
    sky130_fd_sc_hd__mux2_4 u_mux_uo6  (.A0(cic_uo[6]),  .A1(raw_p[6]), .S(mode_raw), .X(uo_out[6]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio6 (.A0(cic_uio[6]), .A1(raw_n[6]), .S(mode_raw), .X(uio_out[6]));
    sky130_fd_sc_hd__mux2_4 u_mux_uo7  (.A0(cic_uo[7]),  .A1(raw_p[7]), .S(mode_raw), .X(uo_out[7]));
    sky130_fd_sc_hd__mux2_4 u_mux_uio7 (.A0(cic_uio[7]), .A1(raw_n[7]), .S(mode_raw), .X(uio_out[7]));
endmodule
`default_nettype wire
