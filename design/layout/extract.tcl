# extract tt_um_arcadia1_vco_adc from the written GDS for LVS / PEX
# env: MODE = lvs | pex (R+C via extresist) | pexc (C-only flat PEX, used for sign-off) | pexc_core (1,840-FET analog+feedback core C-only PEX without CIC macro)
gds flatglob *__example_*
gds read ../gds/tt_um_arcadia1_vco_adc.gds
load tt_um_arcadia1_vco_adc
select top cell
if {$::env(MODE) eq "pex"} {
  flatten tt_um_arcadia1_vco_adc_flat
  load tt_um_arcadia1_vco_adc_flat
  cellname delete tt_um_arcadia1_vco_adc
  cellname rename tt_um_arcadia1_vco_adc_flat tt_um_arcadia1_vco_adc
  select top cell
  extract do resistance
  extract all
  ext2sim labels on
  ext2sim
  extresist tolerance 10
  extresist all
  ext2spice lvs
  ext2spice cthresh 0.01
  ext2spice extresist on
  ext2spice -o tt_um_arcadia1_vco_adc_pex.spice
} elseif {$::env(MODE) eq "pexc"} {
  # Flat C-only post-layout netlist (no wire resistance / IR / EM): flattening before extract
  # eliminates hierarchical negative adjustment caps and unexported cross-hierarchy coupling nodes in magic 8.3.685.
  flatten tt_um_arcadia1_vco_adc_flat
  load tt_um_arcadia1_vco_adc_flat
  cellname delete tt_um_arcadia1_vco_adc
  cellname rename tt_um_arcadia1_vco_adc_flat tt_um_arcadia1_vco_adc
  select top cell
  extract all
  ext2spice lvs
  ext2spice cthresh 0.01
  ext2spice -o tt_um_arcadia1_vco_adc_pex.spice
} elseif {$::env(MODE) eq "pexc_core"} {
  # Analog + feedback-digital core C-only flat PEX (~1,842 BSIM4 FETs, excludes the 467-cell CIC macro):
  # used for fast zero-XSPICE dynamic linearity sign-off runs while keeping full analog & DAC wiring caps.
  foreach inst [cellname list instances vco_cic_decim] {
    select cell $inst
    delete
  }
  select top cell
  flatten tt_um_arcadia1_vco_adc_core_flat
  load tt_um_arcadia1_vco_adc_core_flat
  cellname delete tt_um_arcadia1_vco_adc
  cellname rename tt_um_arcadia1_vco_adc_core_flat tt_um_arcadia1_vco_adc
  select top cell
  extract all
  ext2spice lvs
  ext2spice cthresh 0.01
  ext2spice -o tt_um_arcadia1_vco_adc_core_pex.spice
} else {
  extract all
  ext2spice lvs
  ext2spice -o tt_um_arcadia1_vco_adc_lvs.spice
}
quit -noprompt
