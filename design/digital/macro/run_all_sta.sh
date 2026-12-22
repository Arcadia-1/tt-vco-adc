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
#    Properly terminates *NAME_MAP before *PORTS, preserves valid *PORTS directions,
#    and drops every macro port-net *D_NET block so top-level Magic PEX set_load caps
#    are never double-counted with macro-port parasitics.
python3 - "$TMPDIR/vco_cic_decim.spef" "$TMPDIR/ucic_internal.spef" << 'PY'
import re, sys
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
section = None
skip_dnet = False
dropped_dnets = 0
kept_dnets = 0
for l in lines:
    s = l.strip()
    if s.startswith("*NAME_MAP"):
        section = "NAME_MAP"; out.append(l); continue
    if s.startswith("*PORTS"):
        section = "PORTS"; out.append(l); continue
    if s.startswith("*D_NET "):
        section = "D_NET"
        tok = s.split()[1]
        netname = id_to_name.get(tok, tok)
        if netname in port_map:
            skip_dnet = True
            dropped_dnets += 1
            continue
        skip_dnet = False
        kept_dnets += 1
        out.append(l)
        continue
    if section == "D_NET":
        if skip_dnet:
            if s == "*END":
                skip_dnet = False
            continue
        out.append(l)
        continue
    if section == "NAME_MAP":
        if re.match(r"^\*\d+\s+", s):
            parts = s.split(None, 1)
            id_to_name[parts[0]] = parts[1]
            out.append(f"{parts[0]} {port_map[parts[1]]}" if parts[1] in port_map else f"{parts[0]} ucic/{parts[1]}")
            continue
        if s.startswith("*"):
            section = None
    if section == "PORTS":
        # Keep port direction entries intact (do not prefix 'I'/'O' with ucic/)
        if s.startswith("*") and not re.match(r"^\*\d+\s+[IOB]\b", s):
            section = None
        out.append(l)
        continue
    out.append(l)
open(dst, "w").write("\n".join(out) + "\n")
print(f"# SPEF remap: mapped={len(id_to_name)}, kept_internal_dnets={kept_dnets}, dropped_port_dnets={dropped_dnets}", file=sys.stderr)
assert dropped_dnets > 0 and kept_dnets > 0, f"Unexpected SPEF counts: dropped={dropped_dnets}, kept={kept_dnets}"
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
