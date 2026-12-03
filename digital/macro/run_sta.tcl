# Reproducible 3-corner post-route OpenRCX + OpenSTA script for vco_cic_decim macro.
# Usage (inside OpenROAD container or host with openroad + SKY130A PDK):
#   PDK_ROOT=/pdk openroad -exit digital/macro/run_sta.tcl > digital/macro/sta_report.txt
#
# Environment variables:
#   PDK_ROOT                Path containing sky130A/ (default: /pdk)
#   RCX_RULES               OpenRCX sky130hd rules file (auto-searched if unset)
#   ALLOW_PLACEMENT_ESTIMATE  Set to 1 to explicitly permit placement RC fallback (default: 0 -> error)
#   OPENROAD_TAG            Optional tool/container version string logged in header

set script_dir [file dirname [file normalize [info script]]]
set pdk_root [expr {[info exists ::env(PDK_ROOT)] ? $::env(PDK_ROOT) : "/pdk"}]
set tool_tag [expr {[info exists ::env(OPENROAD_TAG)] ? $::env(OPENROAD_TAG) : "openroad/orfs:26Q4-231-gd4559fcdd"}]
set allow_est [expr {[info exists ::env(ALLOW_PLACEMENT_ESTIMATE)] ? $::env(ALLOW_PLACEMENT_ESTIMATE) : 0}]

# Locate technology LEF + cell LEF (prefer PDK_ROOT, fall back to ORFS platform dir)
set tlef_candidates [list \
    "$pdk_root/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef" \
    "/OpenROAD-flow-scripts/flow/platforms/sky130hd/lef/sky130_fd_sc_hd.tlef" \
]
set clef_candidates [list \
    "$pdk_root/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef" \
    "/OpenROAD-flow-scripts/flow/platforms/sky130hd/lef/sky130_fd_sc_hd_merged.lef" \
]
set rcx_candidates [list \
    [expr {[info exists ::env(RCX_RULES)] ? $::env(RCX_RULES) : ""}] \
    "$pdk_root/sky130A/libs.tech/openlane/rules.openrcx.sky130A.nom.magic" \
    "/OpenROAD-flow-scripts/flow/platforms/sky130hd/rcx_patterns.rules" \
]

proc find_first {cands label} {
    foreach c $cands {
        if {$c ne "" && [file exists $c]} { return $c }
    }
    puts stderr "ERROR: Could not locate $label in: $cands"
    exit 1
}

set tlef [find_first $tlef_candidates "tech LEF"]
set clef [find_first $clef_candidates "cell LEF"]
set rcx_rules ""
foreach c $rcx_candidates {
    if {$c ne "" && [file exists $c]} { set rcx_rules $c; break }
}

if {$rcx_rules eq "" && !$allow_est} {
    puts stderr "ERROR: OpenRCX rules file not found (set RCX_RULES or ALLOW_PLACEMENT_ESTIMATE=1)."
    exit 1
}

set lib_dir "$pdk_root/sky130A/libs.ref/sky130_fd_sc_hd/lib"
set def_file "$script_dir/vco_cic_decim.def"
set sdc_file "$script_dir/vco_cic_decim.sdc"

set corners [list \
    [list tt_025C_1v80 sky130_fd_sc_hd__tt_025C_1v80.lib] \
    [list ss_100C_1v60 sky130_fd_sc_hd__ss_100C_1v60.lib] \
    [list ff_n40C_1v95 sky130_fd_sc_hd__ff_n40C_1v95.lib] \
]

# If CORNER_NAME + CORNER_LIB are not provided, dispatch each of the 3 corners in a clean
# OpenROAD subprocess (OpenROAD cannot cleanly reset/reload LEF+DEF+Liberty in-process).
if {![info exists ::env(CORNER_NAME)] || ![info exists ::env(CORNER_LIB)]} {
    set openroad_bin [info nameofexecutable]
    set self_script [file normalize [info script]]
    set first 1
    foreach c $corners {
        set ::env(CORNER_NAME) [lindex $c 0]
        set ::env(CORNER_LIB)  [lindex $c 1]
        if {!$first && [info exists ::env(WRITE_SPEF)]} {
            unset ::env(WRITE_SPEF)
        }
        set first 0
        set out [exec $openroad_bin -exit $self_script 2>@1]
        puts $out
    }
    exit 0
}

set cname $::env(CORNER_NAME)
set clib  $::env(CORNER_LIB)
set lib_path "$lib_dir/$clib"
if {![file exists $lib_path]} {
    puts stderr "ERROR: Missing liberty file $lib_path"
    exit 1
}

puts "# OpenSTA Macro Sign-Off Report — vco_cic_decim"
puts "# Generator: digital/macro/run_sta.tcl"
puts "# Tool: $tool_tag (OpenROAD CLI)"
puts "# DEF: digital/macro/vco_cic_decim.def"
puts "# SDC: digital/macro/vco_cic_decim.sdc"
if {$rcx_rules ne ""} {
    puts "# Parasitics: OpenRCX ($rcx_rules)"
} else {
    puts "# Parasitics: WARNING placement estimate (ALLOW_PLACEMENT_ESTIMATE=1)"
}

puts ""
puts "============================================================"
puts "CORNER: $cname ($clib)"
puts "============================================================"

read_lef $tlef
read_lef $clef
read_liberty $lib_path
read_def $def_file
read_sdc $sdc_file

if {$rcx_rules ne ""} {
    define_process_corner -ext_model_index 0 X
    set_extraction_rules_file $rcx_rules
    extract_parasitics
} else {
    puts "WARNING: Using placement-estimated parasitics (NOT OpenRCX sign-off)."
    set_wire_rc -signal -layer met2
    set_wire_rc -clock  -layer met3
    estimate_parasitics -placement
}

puts "--- SETUP (max) ---"
report_checks -path_delay max -format full_clock_expanded -fields {slew cap input_pins} -digits 3
puts "--- HOLD (min, macro-standalone incl. fixed 0.5 ns SDC input delay) ---"
report_checks -path_delay min -format full_clock_expanded -fields {slew cap input_pins} -digits 3
puts "--- TOP 5 HOLD PATHS (reg-to-reg internal) ---"
report_checks -path_delay min -from [all_registers] -to [all_registers] -group_path_count 5 -format full_clock_expanded -fields {slew cap input_pins} -digits 3
puts "--- SUMMARY ---"
report_tns
report_wns
report_worst_slack -max
report_worst_slack -min
# Write SPEF when requested
if {[info exists ::env(WRITE_SPEF)] && $::env(WRITE_SPEF) ne ""} {
    write_spef $::env(WRITE_SPEF)
    puts "# Wrote macro SPEF: $::env(WRITE_SPEF)"
}
