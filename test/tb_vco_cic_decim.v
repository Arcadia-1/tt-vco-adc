// Self-checking testbench for digital/vco_cic_decim.v and digital/macro/vco_cic_decim_pnr.v.
// Reads stimulus hex vectors (xor_p, xor_n) from +VEC=<path> and writes signed 15-bit PCM
// outputs sampled on posedge DRDY (uio_out[7]) to +OUT=<path>, plus verifies raw bypass mode.
`timescale 1ns/1ps
`default_nettype none

module tb_vco_cic_decim;
    reg        clk;
    reg        rst_n;
    reg        mode_raw;
    reg  [6:0] xor_p;
    reg  [6:0] xor_n;
    reg  [7:0] raw_p;
    reg  [7:0] raw_n;
    wire [7:0] uo_out;
    wire [7:0] uio_out;

    vco_cic_decim dut (
        .clk(clk),
        .rst_n(rst_n),
        .mode_raw(mode_raw),
        .xor_p(xor_p),
        .xor_n(xor_n),
        .raw_p(raw_p),
        .raw_n(raw_n),
        .uo_out(uo_out),
        .uio_out(uio_out)
    );

    initial clk = 1'b0;
    always #25 clk = ~clk; // 20 MHz (50 ns period)

    reg [15:0] stim [0:4095];
    reg [1023:0] vec_path;
    reg [1023:0] out_path;
    integer fd, n_vec, i;
    reg prev_drdy;
    wire signed [14:0] pcm_now = $signed({uio_out[6:0], uo_out[7:0]});

    initial begin
        if (!$value$plusargs("VEC=%s", vec_path)) begin
            $display("ERROR: missing +VEC=<path>");
            $finish(1);
        end
        if (!$value$plusargs("OUT=%s", out_path)) begin
            $display("ERROR: missing +OUT=<path>");
            $finish(1);
        end
        if (!$value$plusargs("N=%d", n_vec)) n_vec = 4096;

        $readmemh(vec_path, stim);
        fd = $fopen(out_path, "w");

        rst_n    = 1'b0;
        mode_raw = 1'b1;
        xor_p    = 7'd0;
        xor_n    = 7'd0;
        raw_p    = 8'hA5;
        raw_n    = 8'h5C;
        prev_drdy = 1'b0;

        // 1. Verify raw bypass mux while in reset (mode_raw=1)
        #10;
        if (uo_out !== 8'hA5 || uio_out !== 8'h5C) begin
            $display("FAIL: raw bypass mismatch: uo=%h uio=%h", uo_out, uio_out);
            $finish(1);
        end
        raw_p = 8'h3C;
        raw_n = 8'hC3;
        #10;
        if (uo_out !== 8'h3C || uio_out !== 8'hC3) begin
            $display("FAIL: raw bypass toggle mismatch: uo=%h uio=%h", uo_out, uio_out);
            $finish(1);
        end

        // 2. Switch to CIC mode while rst_n=0, then release reset cleanly on negedge clk
        @(negedge clk);
        mode_raw = 1'b0;
        @(negedge clk);
        rst_n = 1'b1;

        // 3. Drive n_vec cycles of (xor_p, xor_n) stimulus and sample PCM on posedge DRDY
        for (i = 0; i < n_vec; i = i + 1) begin
            xor_p = stim[i][6:0];
            xor_n = stim[i][14:8];
            @(posedge clk);
            #1;
            if (!prev_drdy && uio_out[7]) begin
                $fwrite(fd, "%0d\n", $signed(pcm_now));
            end
            prev_drdy = uio_out[7];
            @(negedge clk);
        end

        $fclose(fd);
        $display("PASS: tb_vco_cic_decim completed %0d cycles", n_vec);
        $finish(0);
    end
endmodule

`default_nettype wire
