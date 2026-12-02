# Multi-corner post-route OpenSTA script for vco_cic_decim (SKY130 HD, 20 MHz)
# Usage (inside OpenROAD container with SKY130A mounted at $PDK_ROOT):
#   openroad -exit digital/macro/run_sta.tcl
set pdk $::env(PDK_ROOT)/sky130A
set macro_dir [file dirname [file normalize [info script]]]
set tlef "$pdk/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef"
set clef "$pdk/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef"
set lib_corner [expr {[info exists ::env(STA_LIB)] ? $::env(STA_LIB) : "sky130_fd_sc_hd__tt_025C_1v80.lib"}]
set rcx_rules [expr {[info exists ::env(RCX_RULES)] ? $::env(RCX_RULES) : "/OpenROAD-flow-scripts/flow/platforms/sky130hd/rcx_patterns.rules"}]

read_lef $tlef
read_lef $clef
read_liberty "$pdk/libs.ref/sky130_fd_sc_hd/lib/$lib_corner"
read_def "$macro_dir/vco_cic_decim.def"
read_sdc "$macro_dir/vco_cic_decim.sdc"
set_propagated_clock [all_clocks]

if {[file exists $rcx_rules]} {
  define_process_corner -ext_model_index 0 X
  extract_parasitics -ext_model_file $rcx_rules
} else {
  set_wire_rc -signal -layer met2
  set_wire_rc -clock -layer met3
  estimate_parasitics -placement
}

puts "=== OpenSTA Corner: $lib_corner ==="
report_checks -path_delay max -fields {slew cap input_pins nets} -digits 3
report_checks -path_delay min -from [all_registers] -to [all_registers] -fields {slew cap input_pins nets} -digits 3
report_tns -digits 3
report_wns -digits 3
report_worst_slack -max -digits 3
report_worst_slack -min -digits 3
exit
