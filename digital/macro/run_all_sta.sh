#!/usr/bin/env bash
# Reproducible 3-corner OpenRCX + OpenSTA runner for BOTH macro-standalone
# (sta_report.txt) and top+macro analog-to-CIC boundary (sta_top_report.txt).
#
# Usage (inside OpenROAD container or host with `openroad` + SKY130A PDK):
#   PDK_ROOT=/pdk bash digital/macro/run_all_sta.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OPENROAD_BIN="${OPENROAD_BIN:-openroad}"
export PDK_ROOT="${PDK_ROOT:-/pdk}"
export OPENROAD_TAG="${OPENROAD_TAG:-openroad/orfs:26Q4-231-gd4559fcdd}"

TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

CORNERS=(
  "tt_025C_1v80:sky130_fd_sc_hd__tt_025C_1v80.lib"
  "ss_100C_1v60:sky130_fd_sc_hd__ss_100C_1v60.lib"
  "ff_n40C_1v95:sky130_fd_sc_hd__ff_n40C_1v95.lib"
)

# 1. Macro-standalone 3-corner OpenRCX + OpenSTA (also exports OpenRCX SPEF on first corner)
: > "$SCRIPT_DIR/sta_report.txt"
first=1
for pair in "${CORNERS[@]}"; do
  CN="${pair%%:*}"
  CL="${pair##*:}"
  if [ "$first" -eq 1 ]; then
    CORNER_NAME="$CN" CORNER_LIB="$CL" WRITE_SPEF="$TMPDIR/vco_cic_decim.spef" \
      "$OPENROAD_BIN" -exit "$SCRIPT_DIR/run_sta.tcl" >> "$SCRIPT_DIR/sta_report.txt" 2>&1
    first=0
  else
    CORNER_NAME="$CN" CORNER_LIB="$CL" \
      "$OPENROAD_BIN" -exit "$SCRIPT_DIR/run_sta.tcl" >> "$SCRIPT_DIR/sta_report.txt" 2>&1
  fi
done

# 2. Remap macro SPEF internal nets into ucic/ hierarchy for top_boundary.v
python3 - "$TMPDIR/vco_cic_decim.spef" "$TMPDIR/ucic_internal.spef" << 'PY'
import sys
src, dst = sys.argv[1], sys.argv[2]
lines = open(src).read().splitlines()
port_map = {"clk": "clk", "rst_n": "rst_n", "mode_raw": "mode_raw"}
for i in range(7):
    port_map[f"xor_p[{i}]"] = f"bitP[{i}]"
    port_map[f"xor_n[{i}]"] = f"bitN[{i}]"
for i in range(8):
    port_map[f"raw_p[{i}]"] = f"raw_p[{i}]"
    port_map[f"raw_n[{i}]"] = f"raw_n[{i}]"
    port_map[f"uo_out[{i}]"] = f"uo_out[{i}]"
    port_map[f"uio_out[{i}]"] = f"uio_out[{i}]"

id_to_name = {}
out = []
in_map = False
skip_dnet = False
for l in lines:
    if l.startswith("*NAME_MAP"):
        in_map = True; out.append(l); continue
    if l.startswith("*D_NET "):
        in_map = False
        tok = l.split()[1]
        netname = id_to_name.get(tok, tok)
        if netname in port_map:
            skip_dnet = True; continue
        skip_dnet = False; out.append(l); continue
    if skip_dnet:
        if l.strip() == "*END": skip_dnet = False
        continue
    if in_map and l.startswith("*"):
        parts = l.split(None, 1)
        if len(parts) == 2:
            id_to_name[parts[0]] = parts[1]
            out.append(f"{parts[0]} {port_map[parts[1]]}" if parts[1] in port_map else f"{parts[0]} ucic/{parts[1]}")
            continue
    out.append(l)
open(dst, "w").write("\n".join(out) + "\n")
PY

# 3. Top+macro 3-corner OpenSTA with remapped OpenRCX SPEF + Magic PEX wire loads
: > "$SCRIPT_DIR/sta_top_report.txt"
for pair in "${CORNERS[@]}"; do
  CN="${pair%%:*}"
  CL="${pair##*:}"
  CORNER_NAME="$CN" CORNER_LIB="$CL" UCIC_SPEF="$TMPDIR/ucic_internal.spef" \
    "$OPENROAD_BIN" -exit "$SCRIPT_DIR/run_sta_top.tcl" >> "$SCRIPT_DIR/sta_top_report.txt" 2>&1
done

echo "Generated $SCRIPT_DIR/sta_report.txt and $SCRIPT_DIR/sta_top_report.txt"
