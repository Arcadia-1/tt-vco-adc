#!/usr/bin/env bash
# Full layout build & sign-off flow: generate -> half cell -> top + GDS/LEF -> Magic DRC -> extract (LVS + optional PEX) -> Netgen LVS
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
#   SYNC_TO_REPO     If 1, copy generated gds/lef/mag/verify reports back to REPO_DIR (default: 0)
#   CHECK_DIFF       If 1, print SHA256 diff between generated artifacts and REPO_DIR (default: 1)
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
  DRC_TCL="$TT_TOOLS_DIR/precheck/magic_drc.tcl"
else
  DEF_FOR_GEN="/w/tt-def/tt_analog_1x2.def"
  RUN_ROOT="/w/$RUN_NAME"
  PROJ_IN_ENV="/repo"
  PDK_IN_ENV="/pdk"
  DRC_TCL="/w/tt-support-tools/precheck/magic_drc.tcl"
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

M="ulimit -n 1024; magic -dnull -noconsole -rcfile $PDK_IN_ENV/sky130A/libs.tech/magic/sky130A.magicrc"
run_in_env "$LAYOUT_IMAGE" "cd $RUN_ROOT/mag && $M ../half.tcl > ../half.log 2>&1 && $M ../cic.tcl > ../cic.log 2>&1 && $M ../top.tcl > ../top.log 2>&1"
grep -E "RBOX|rror" "$R/half.log" "$R/cic.log" "$R/top.log" | head -20 || true

run_in_env "$LAYOUT_IMAGE" "cd $RUN_ROOT/mag && $M $DRC_TCL ../gds/tt_um_arcadia1_vco_adc.gds tt_um_arcadia1_vco_adc $PDK_IN_ENV/sky130A ../magic_drc.txt ../magic_drc.mag > ../drc.log 2>&1; grep COUNT ../magic_drc.txt"
cp "$R/lvs_ref.v" "$R/ext/"
run_in_env "$PRECHECK_IMAGE" "cd $RUN_ROOT/ext && MODE=lvs $M $PROJ_IN_ENV/layout/extract.tcl > extract.log 2>&1"
run_in_env "$LAYOUT_IMAGE" "cd $RUN_ROOT/ext && (\$(command -v netgen-lvs || command -v netgen) -batch source $PROJ_IN_ENV/layout/lvs.tcl > lvs.log 2>&1); grep -E 'Netlists match|Circuits match|do not match|roperty errors' lvs_report.txt | sort | uniq -c"

if [ "$RUN_PEX" = "pexc" ] || [ "$RUN_PEX" = "all" ]; then
  run_in_env "$PRECHECK_IMAGE" "cd $RUN_ROOT/ext && MODE=pexc $M $PROJ_IN_ENV/layout/extract.tcl > extract_pexc.log 2>&1"
fi
if [ "$RUN_PEX" = "pexc_core" ] || [ "$RUN_PEX" = "all" ]; then
  run_in_env "$PRECHECK_IMAGE" "cd $RUN_ROOT/ext && MODE=pexc_core $M $PROJ_IN_ENV/layout/extract.tcl > extract_pexc_core.log 2>&1"
fi

if [ "$SYNC_TO_REPO" = "1" ]; then
  cp "$R/gds/tt_um_arcadia1_vco_adc.gds" "$REPO_DIR/gds/tt_um_arcadia1_vco_adc.gds"
  cp "$R/lef/tt_um_arcadia1_vco_adc.lef" "$REPO_DIR/lef/tt_um_arcadia1_vco_adc.lef"
  cp "$R/mag/tt_um_arcadia1_vco_adc.mag" "$REPO_DIR/mag/tt_um_arcadia1_vco_adc.mag"
  cp "$R/lvs_ref.v" "$REPO_DIR/verify/tt_um_arcadia1_vco_adc_lvs.v"
  cp "$R/ext/lvs_report.txt" "$REPO_DIR/verify/reports/lvs_report.txt"
  cp "$R/magic_drc.txt" "$REPO_DIR/verify/reports/magic_drc.txt"
  [ -f "$R/ext/tt_um_arcadia1_vco_adc_pex.spice" ] && cp "$R/ext/tt_um_arcadia1_vco_adc_pex.spice" "$REPO_DIR/verify/tt_um_arcadia1_vco_adc_pex.spice"
  echo "Synced layout & sign-off artifacts from $R into $REPO_DIR"
elif [ "$CHECK_DIFF" = "1" ]; then
  echo "=== Artifact parity check vs repository ==="
  for pair in \
    "$R/gds/tt_um_arcadia1_vco_adc.gds:$REPO_DIR/gds/tt_um_arcadia1_vco_adc.gds" \
    "$R/lef/tt_um_arcadia1_vco_adc.lef:$REPO_DIR/lef/tt_um_arcadia1_vco_adc.lef" \
    "$R/lvs_ref.v:$REPO_DIR/verify/tt_um_arcadia1_vco_adc_lvs.v"; do
    a="${pair%%:*}"; b="${pair#*:}"
    if [ -f "$a" ] && [ -f "$b" ]; then
      if cmp -s "$a" "$b"; then
        echo "  MATCH: $(basename "$b")"
      else
        echo "  DIFF:  $(basename "$b") (set SYNC_TO_REPO=1 to update repo)"
      fi
    fi
  done
fi
