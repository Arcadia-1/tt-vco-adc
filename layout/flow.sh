#!/usr/bin/env bash
# Full layout build & sign-off flow: generate -> half cell -> top + GDS/LEF -> Magic DRC (top + CIC macro) -> extract (LVS + optional PEX) -> Netgen LVS
#
# Usage:
#   ./layout/flow.sh <rundir_name>
#
# Environment variables (override defaults to match your machine / container setup):
#   REPO_DIR         Repository root (default: auto-detected from script location)
#   WORK_DIR         Scratch workspace holding run dirs, PDK, and tt-support-tools (default: $REPO_DIR/runs)
#   PDK_ROOT         Path to PDK parent containing sky130A/ (default: ${PDK_ROOT:-$HOME/.volare})
#   TT_TOOLS_DIR     Path to tt-support-tools checkout (default: $WORK_DIR/tt-support-tools)
#   CONTAINER_ENGINE Container runtime: podman, docker, or none for native host tools (default: none)
#   LAYOUT_IMAGE     Container image with magic + netgen (used when CONTAINER_ENGINE != none)
#   PRECHECK_IMAGE   Container image with TT precheck magic/extract environment (default: $LAYOUT_IMAGE)
#   RUN_PEX          Optional PEX extraction mode: none (default), pexc, pexc_core, or all
#   SYNC_TO_REPO     If 1, copy generated gds/lef/mag/verify/macro DRC reports back to REPO_DIR (default: 0)
#   CHECK_DIFF       If 1, verify SHA256 parity of all generated sign-off artifacts vs REPO_DIR and exit non-zero on diff/missing (default: 1)
set -euo pipefail

if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ] || [ $# -lt 1 ]; then
  sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
fi

RUN_NAME="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="${REPO_DIR:-$(cd "$SCRIPT_DIR/.." && pwd)}"
WORK_DIR="${WORK_DIR:-$REPO_DIR/runs}"
PDK_ROOT="${PDK_ROOT:-$HOME/.volare}"
TT_TOOLS_DIR="${TT_TOOLS_DIR:-$WORK_DIR/tt-support-tools}"
CONTAINER_ENGINE="${CONTAINER_ENGINE:-none}"
LAYOUT_IMAGE="${LAYOUT_IMAGE:-ghcr.io/tinytapeout/tt-precheck:ttsky26e}"
PRECHECK_IMAGE="${PRECHECK_IMAGE:-$LAYOUT_IMAGE}"
RUN_PEX="${RUN_PEX:-none}"
SYNC_TO_REPO="${SYNC_TO_REPO:-0}"
CHECK_DIFF="${CHECK_DIFF:-1}"

R="$WORK_DIR/$RUN_NAME"
DEF_DIR="$WORK_DIR/tt-def"
DEF_SRC="$TT_TOOLS_DIR/tech/sky130A/def/analog/tt_analog_1x2.def"
mkdir -p "$R/mag" "$R/ext" "$DEF_DIR"

if [ -f "$DEF_SRC" ]; then
  cp "$DEF_SRC" "$DEF_DIR/tt_analog_1x2.def"
elif [ ! -f "$DEF_DIR/tt_analog_1x2.def" ]; then
  echo "ERROR: Missing $DEF_SRC (clone TinyTapeout/tt-support-tools and set TT_TOOLS_DIR)" >&2
  exit 1
fi

run_in_env() {
  local img="$1"; shift
  local cmd="$*"
  if [ "$CONTAINER_ENGINE" = "none" ]; then
    PDK_ROOT="$PDK_ROOT" PDK=sky130A bash -lc "$cmd"
  else
    "$CONTAINER_ENGINE" run --rm \
      -v "$WORK_DIR:/w:z" \
      -v "$REPO_DIR:/repo:ro,z" \
      -v "$PDK_ROOT:/pdk:ro,z" \
      -e PDK_ROOT=/pdk -e PDK=sky130A \
      --entrypoint bash "$img" -lc "$cmd"
  fi
}

if [ "$CONTAINER_ENGINE" = "none" ]; then
  DEF_FOR_GEN="$DEF_DIR/tt_analog_1x2.def"
  RUN_ROOT="$R"
  PROJ_IN_ENV="$REPO_DIR"
  PDK_IN_ENV="$PDK_ROOT"
else
  DEF_FOR_GEN="/w/tt-def/tt_analog_1x2.def"
  RUN_ROOT="/w/$RUN_NAME"
  PROJ_IN_ENV="/repo"
  PDK_IN_ENV="/pdk"
fi

python3 "$REPO_DIR/layout/gen_layout.py" "$DEF_FOR_GEN" "$R" "$PROJ_IN_ENV/digital/macro/vco_cic_decim.def"
cat >> "$R/top.tcl" <<'TCL'
load tt_um_arcadia1_vco_adc
select top cell
file mkdir ../gds ../lef
lef write ../lef/tt_um_arcadia1_vco_adc.lef -hide -pinonly
cif *hier write disable
gds write ../gds/tt_um_arcadia1_vco_adc.gds
quit -noprompt
TCL

# Reproducible full euclidean Magic DRC for BOTH top tile and hardened CIC macro (with Tool & PDK metadata)
cat > "$R/run_drc.tcl" <<'TCL'
set gds_path $::env(GDS_PATH)
set gds_sha  $::env(GDS_SHA)
set mver     $::env(MAGIC_VER)
set pdk_ver  $::env(PDK_VER)
gds flatglob *__example_*
gds read $gds_path

foreach pair [list \
  [list tt_um_arcadia1_vco_adc ../magic_drc.txt "tt_um_arcadia1_vco_adc" "gds/tt_um_arcadia1_vco_adc.gds (SHA256: $gds_sha)"] \
  [list vco_cic_decim ../drc3.rpt "vco_cic_decim (hardened CIC macro)" "gds/tt_um_arcadia1_vco_adc.gds (cell vco_cic_decim, SHA256: $gds_sha)"] \
] {
  set cell [lindex $pair 0]
  set outf [lindex $pair 1]
  set desc [lindex $pair 2]
  set gstr [lindex $pair 3]
  load $cell
  select top cell
  drc style drc(full)
  drc euclidean on
  drc check
  drc catchup
  set fp [open $outf w]
  puts $fp "# Magic DRC Report — $desc"
  puts $fp "# GDS: $gstr"
  puts $fp "# Tool: magic $mver"
  puts $fp "# PDK: sky130A ($pdk_ver)"
  puts $fp "# Style: drc(full) euclidean"
  puts $fp "TOTAL: [drc list count total]"
  foreach {t errs} [drc listall why] {
    puts $fp "  $t: [llength $errs]"
  }
  close $fp
}
quit -noprompt
TCL

M="ulimit -n 1024; magic -dnull -noconsole -rcfile $PDK_IN_ENV/sky130A/libs.tech/magic/sky130A.magicrc"
run_in_env "$LAYOUT_IMAGE" "cd $RUN_ROOT/mag && $M ../half.tcl > ../half.log 2>&1 && $M ../cic.tcl > ../cic.log 2>&1 && $M ../top.tcl > ../top.log 2>&1"
grep -E "RBOX|rror" "$R/half.log" "$R/cic.log" "$R/top.log" | head -20 || true

run_in_env "$LAYOUT_IMAGE" "cd $RUN_ROOT/mag && export MAGIC_VER=\$(magic --version | tr -d '\r\n') GDS_PATH=../gds/tt_um_arcadia1_vco_adc.gds GDS_SHA=\$(sha256sum ../gds/tt_um_arcadia1_vco_adc.gds | awk '{print \$1}') PDK_VER=\$(grep -m1 version $PDK_IN_ENV/sky130A/libs.tech/magic/sky130A.tech 2>/dev/null || echo sky130A) && $M ../run_drc.tcl > ../drc.log 2>&1 && grep TOTAL ../magic_drc.txt ../drc3.rpt"

# Export self-consistent custom/pcell mag/ hierarchy directly from the generated GDS
run_in_env "$LAYOUT_IMAGE" "mkdir -p $RUN_ROOT/mag_sync && cd $RUN_ROOT/mag_sync && $M <<'EOF' > ../mag_sync.log 2>&1
gds flatglob *__example_*
gds read ../gds/tt_um_arcadia1_vco_adc.gds
load tt_um_arcadia1_vco_adc
writeall force
quit -noprompt
EOF
rm -f sky130_fd_sc_hd__*.mag"

cp "$R/lvs_ref.v" "$R/ext/"
run_in_env "$PRECHECK_IMAGE" "cd $RUN_ROOT/ext && MODE=lvs $M $PROJ_IN_ENV/layout/extract.tcl > extract.log 2>&1"
run_in_env "$LAYOUT_IMAGE" "cd $RUN_ROOT/ext && (\$(command -v netgen-lvs || command -v netgen) -batch source $PROJ_IN_ENV/layout/lvs.tcl > lvs.log 2>&1); grep -E 'Netlists match|Circuits match|do not match|roperty errors' lvs_report.txt | sort | uniq -c"

if [ "$RUN_PEX" = "pexc" ] || [ "$RUN_PEX" = "all" ]; then
  run_in_env "$PRECHECK_IMAGE" "cd $RUN_ROOT/ext && MODE=pexc $M $PROJ_IN_ENV/layout/extract.tcl > extract_pexc.log 2>&1"
fi
if [ "$RUN_PEX" = "pexc_core" ] || [ "$RUN_PEX" = "all" ]; then
  run_in_env "$PRECHECK_IMAGE" "cd $RUN_ROOT/ext && MODE=pexc_core $M $PROJ_IN_ENV/layout/extract.tcl > extract_pexc_core.log 2>&1"
fi

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    shasum -a 256 "$1" | awk '{print $1}'
  fi
}

if [ "$SYNC_TO_REPO" = "1" ]; then
  cp "$R/gds/tt_um_arcadia1_vco_adc.gds" "$REPO_DIR/gds/tt_um_arcadia1_vco_adc.gds"
  cp "$R/lef/tt_um_arcadia1_vco_adc.lef" "$REPO_DIR/lef/tt_um_arcadia1_vco_adc.lef"
  rm -f "$REPO_DIR/mag"/*.mag
  cp "$R/mag_sync"/*.mag "$REPO_DIR/mag/"
  cp "$R/lvs_ref.v" "$REPO_DIR/verify/tt_um_arcadia1_vco_adc_lvs.v"
  cp "$R/ext/lvs_report.txt" "$REPO_DIR/verify/reports/lvs_report.txt"
  cp "$R/magic_drc.txt" "$REPO_DIR/verify/reports/magic_drc.txt"
  cp "$R/drc3.rpt" "$REPO_DIR/digital/macro/drc3.rpt"
  [ -f "$R/ext/tt_um_arcadia1_vco_adc_pex.spice" ] && cp "$R/ext/tt_um_arcadia1_vco_adc_pex.spice" "$REPO_DIR/verify/tt_um_arcadia1_vco_adc_pex.spice"
  echo "Synced all layout, mag/, DRC, LVS, and PEX sign-off artifacts from $R into $REPO_DIR"
fi

if [ "$CHECK_DIFF" = "1" ]; then
  echo "=== SHA256 artifact parity check vs repository ==="
  DIFF_FAIL=0
  PAIRS=(
    "$R/gds/tt_um_arcadia1_vco_adc.gds:$REPO_DIR/gds/tt_um_arcadia1_vco_adc.gds"
    "$R/lef/tt_um_arcadia1_vco_adc.lef:$REPO_DIR/lef/tt_um_arcadia1_vco_adc.lef"
    "$R/lvs_ref.v:$REPO_DIR/verify/tt_um_arcadia1_vco_adc_lvs.v"
    "$R/ext/lvs_report.txt:$REPO_DIR/verify/reports/lvs_report.txt"
    "$R/magic_drc.txt:$REPO_DIR/verify/reports/magic_drc.txt"
    "$R/drc3.rpt:$REPO_DIR/digital/macro/drc3.rpt"
  )
  # Compare ALL mag/ cells (top, half, CIC macro, and all 7 pcells — zero omissions, #108)
  while IFS= read -r mname; do
    [ -n "$mname" ] && PAIRS+=("$R/mag_sync/$mname:$REPO_DIR/mag/$mname")
  done < <( (cd "$R/mag_sync" && ls -1 *.mag 2>/dev/null; cd "$REPO_DIR/mag" && ls -1 *.mag 2>/dev/null) | sort -u )
  if [ "$RUN_PEX" = "pexc" ] || [ "$RUN_PEX" = "all" ]; then
    PAIRS+=("$R/ext/tt_um_arcadia1_vco_adc_pex.spice:$REPO_DIR/verify/tt_um_arcadia1_vco_adc_pex.spice")
  fi
  for pair in "${PAIRS[@]}"; do
    a="${pair%%:*}"; b="${pair#*:}"
    if [ ! -f "$a" ] || [ ! -f "$b" ]; then
      echo "  MISSING: $a or $b" >&2
      DIFF_FAIL=1
      continue
    fi
    ha="$(sha256_of "$a")"; hb="$(sha256_of "$b")"
    if [ "$ha" = "$hb" ]; then
      echo "  MATCH: $(basename "$b") (${ha:0:12})"
    else
      echo "  DIFF:  $(basename "$b") (gen=${ha:0:12} vs repo=${hb:0:12}; set SYNC_TO_REPO=1 to update)" >&2
      DIFF_FAIL=1
    fi
  done
  if [ "$DIFF_FAIL" -ne 0 ]; then
    echo "ERROR: Sign-off artifact parity check failed." >&2
    exit 1
  fi
fi
