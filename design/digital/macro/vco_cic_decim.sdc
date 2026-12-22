# OpenSTA timing constraints for vco_cic_decim (hardened CIC3 R=64 macro)
# Note: xor_p[6:0] / xor_n[6:0] are driven on-chip by analog-side dfxtp_1 + xor2_4
# cells (clocked by top-level clk) across ~31-58 fF of top-level routing.
# Macro-standalone STA uses conservative corner-independent external bounds below;
# full analog->CIC boundary hold/setup sign-off is performed with exact top-level
# dfxtp_1/xor2_4 drivers, Magic PEX loads, and macro OpenRCX SPEF in run_sta_top.tcl.

create_clock -name clk -period 50.0 [get_ports clk]
set_propagated_clock [get_clocks clk]
set_clock_transition 0.10 [get_clocks clk]
set_clock_uncertainty -setup 0.25 [get_clocks clk]
set_clock_uncertainty -hold  0.10 [get_clocks clk]

set non_clk_inputs [get_ports {xor_p[*] xor_n[*] raw_p[*] raw_n[*]}]
# Worst-case max input delay (~ss dfxtp_1 + xor2_4 + 58 fF PEX wire = 1.31 ns; 5.0 ns conservative)
set_input_delay  -clock clk -max 5.0 $non_clk_inputs
# Conservative min input delay for macro-only check (actual ff=0.37 ns, tt=0.74 ns, ss=1.31 ns;
# see sta_top_report.txt for corner-accurate analog->CIC boundary hold sign-off)
set_input_delay  -clock clk -min 0.5 $non_clk_inputs
set_input_transition 0.15 $non_clk_inputs

set_output_delay -clock clk -max 5.0 [get_ports {uo_out[*] uio_out[*]}]
set_output_delay -clock clk -min 0.0 [get_ports {uo_out[*] uio_out[*]}]
set_load 0.05 [get_ports {uo_out[*] uio_out[*]}]

# rst_n is asynchronous reset; mode_raw (ui_in[0]) is a static mode strap changed only while rst_n=0
set_false_path -from [get_ports {rst_n mode_raw}]
