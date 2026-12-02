# Timing constraints for vco_cic_decim (SKY130 HD, 20 MHz system clock)
create_clock -name clk -period 50.0 [get_ports clk]
set_clock_uncertainty -setup 0.25 [get_clocks clk]
set_clock_uncertainty -hold  0.10 [get_clocks clk]
set_clock_transition 0.15 [get_clocks clk]

set non_clk_inputs [all_inputs -no_clocks]
set_input_delay  -clock clk -max 5.0 $non_clk_inputs
set_input_delay  -clock clk -min 0.5 $non_clk_inputs
set_output_delay -clock clk -max 5.0 [all_outputs]
set_output_delay -clock clk -min 0.5 [all_outputs]
set_load 0.05 [all_outputs]
set_driving_cell -lib_cell sky130_fd_sc_hd__buf_4 -pin X $non_clk_inputs

# mode_raw (ui_in[0]) is a static configuration strap changed only under rst_n=0
set_false_path -from [get_ports mode_raw]
set_false_path -from [get_ports rst_n]
