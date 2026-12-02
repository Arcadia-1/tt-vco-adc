# Reproducible 3-corner top+macro boundary OpenSTA script (analog dfxtp_1+xor2_4 -> ucic).
# Requires the macro SPEF produced by run_sta.tcl (remapped to ucic/ internal scope by
# digital/macro/run_all_sta.sh) and applies exact top-level Magic PEX wire capacitances
# extracted from verify/tt_um_arcadia1_vco_adc_pex.spice.

set script_dir [file dirname [file normalize [info script]]]
set pdk_root [expr {[info exists ::env(PDK_ROOT)] ? $::env(PDK_ROOT) : "/pdk"}]
set tool_tag [expr {[info exists ::env(OPENROAD_TAG)] ? $::env(OPENROAD_TAG) : "openroad/orfs:26Q4-231-gd4559fcdd"}]
set spef_file $::env(UCIC_SPEF)
set cname $::env(CORNER_NAME)
set clib  $::env(CORNER_LIB)

set tlef_candidates [list \
    "$pdk_root/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef" \
    "/OpenROAD-flow-scripts/flow/platforms/sky130hd/lef/sky130_fd_sc_hd.tlef" \
]
set clef_candidates [list \
    "$pdk_root/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef" \
    "/OpenROAD-flow-scripts/flow/platforms/sky130hd/lef/sky130_fd_sc_hd_merged.lef" \
]
proc find_first {cands label} {
    foreach c $cands {
        if {$c ne "" && [file exists $c]} { return $c }
    }
    puts stderr "ERROR: Could not locate $label"
    exit 1
}

set tlef [find_first $tlef_candidates "tech LEF"]
set clef [find_first $clef_candidates "cell LEF"]
set lib_path "$pdk_root/sky130A/libs.ref/sky130_fd_sc_hd/lib/$clib"

puts "============================================================"
puts "TOP+MACRO SPEF+PEX CORNER: $cname ($clib)"
puts "# Tool: $tool_tag | Netlist: top_boundary.v + vco_cic_decim_pnr.v"
puts "# Macro SPEF: OpenRCX (from vco_cic_decim.def) + top-level Magic PEX wire caps"
puts "============================================================"

read_lef $tlef
read_lef $clef
read_liberty $lib_path
read_verilog "$script_dir/vco_cic_decim_pnr.v"
read_verilog "$script_dir/top_boundary.v"
link_design top_boundary
read_spef $spef_file

create_clock -name clk -period 50.0 [get_ports clk]
set_propagated_clock [get_clocks clk]
set_input_transition 0.10 [get_ports clk]
set_clock_uncertainty -setup 0.25 [get_clocks clk]
set_clock_uncertainty -hold  0.10 [get_clocks clk]
set_false_path -from [get_ports {rst_n mode_raw ph_p[*] ph_n[*] mon_p mon_n}]
set_output_delay -clock clk -max 5.0 [get_ports {uo_out[*] uio_out[*]}]
set_output_delay -clock clk -min 0.0 [get_ports {uo_out[*] uio_out[*]}]
set_load 0.05 [get_ports {uo_out[*] uio_out[*]}]

# Exact top-level Magic PEX wire capacitances (pF) from verify/tt_um_arcadia1_vco_adc_pex.spice
set_load 0.03866 [get_nets {bitP[0]}]
set_load 0.04615 [get_nets {bitP[1]}]
set_load 0.05789 [get_nets {bitP[2]}]
set_load 0.04680 [get_nets {bitP[3]}]
set_load 0.05377 [get_nets {bitP[4]}]
set_load 0.04050 [get_nets {bitP[5]}]
set_load 0.03374 [get_nets {bitP[6]}]
set_load 0.05303 [get_nets {bitN[0]}]
set_load 0.04120 [get_nets {bitN[1]}]
set_load 0.03921 [get_nets {bitN[2]}]
set_load 0.04016 [get_nets {bitN[3]}]
set_load 0.03734 [get_nets {bitN[4]}]
set_load 0.03747 [get_nets {bitN[5]}]
set_load 0.03081 [get_nets {bitN[6]}]
set_load 0.00366 [get_nets {qqP[*]}]
set_load 0.00366 [get_nets {qqN[*]}]

puts "--- SETUP (max, all reg-to-reg incl. analog->ucic) ---"
report_checks -path_delay max -format full_clock_expanded -fields {slew cap input_pins} -digits 3
puts "--- TOP 5 HOLD PATHS (all reg-to-reg incl. analog->ucic, hold unc=0.10 ns) ---"
report_checks -path_delay min -group_path_count 5 -format full_clock_expanded -fields {slew cap input_pins} -digits 3
puts "--- WORST INTERNAL UCIC HOLD PATH (hold unc=0.10 ns) ---"
report_checks -path_delay min -from [get_cells ucic/*] -to [get_cells ucic/*] -format full_clock_expanded -fields {slew cap input_pins} -digits 3
puts "--- SUMMARY (hold unc=0.10 ns) ---"
report_tns
report_wns
report_worst_slack -max
report_worst_slack -min
set_clock_uncertainty -hold 0.00 [get_clocks clk]
puts "--- SUMMARY (hold unc=0.00 ns, nominal silicon margin) ---"
report_worst_slack -min
