#!/usr/bin/env python3
"""Verify physical sign-off artifact integrity in CI without requiring EDA tools (#69, #70, #72, #91).

Checks:
  1. GDS SHA256 matches both `verify/reports/magic_drc.txt` and `digital/macro/drc3.rpt`,
     and both DRC reports record a non-empty Magic version and `TOTAL: 0`.
  2. `verify/tt_um_arcadia1_vco_adc_pex.spice` contains exact 9,817 extracted BSIM4 FETs.
  3. `lef/tt_um_arcadia1_vco_adc.lef` declares exact 53 top-level pins.
  4. `mag/` is self-consistent: every custom/pcell `use` reference in `tt_um_arcadia1_vco_adc.mag`
     and `vco_adc_half.mag` (excluding SKY130 standard cells) exists in `mag/`, with zero orphan `.mag` files.
  5. `site/data/layout3d.json` vertical Z stackup matches `scripts/export_layout3d.py` LAYERS exactly.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def main() -> None:
    # 1. GDS SHA256 & DRC report headers
    gds_sha = hashlib.sha256((REPO / "gds" / "tt_um_arcadia1_vco_adc.gds").read_bytes()).hexdigest()
    for rpt_rel in ("verify/reports/magic_drc.txt", "digital/macro/drc3.rpt"):
        txt = (REPO / rpt_rel).read_text()
        assert gds_sha in txt, f"{rpt_rel} GDS SHA256 mismatch (expected {gds_sha})"
        m_tool = re.search(r"^# Tool:\s*magic\s+([0-9]+\.[0-9]+\.[0-9]+)", txt, re.M)
        assert m_tool, f"{rpt_rel} missing non-empty Magic version in '# Tool:' header"
        assert "TOTAL: 0" in txt, f"{rpt_rel} does not report TOTAL: 0"

    # 2. PEX FET count
    pex_lines = (REPO / "verify" / "tt_um_arcadia1_vco_adc_pex.spice").read_text().splitlines()
    fet_count = sum(1 for l in pex_lines if l.startswith("X") and ("nfet_" in l or "pfet_" in l))
    assert fet_count == 9817, f"Expected 9817 FETs in flat PEX, found {fet_count}"

    # 3. LEF pin count
    lef_txt = (REPO / "lef" / "tt_um_arcadia1_vco_adc.lef").read_text()
    lef_pins = re.findall(r"^\s*PIN\s+\S+", lef_txt, re.M)
    assert len(lef_pins) == 53, f"Expected 53 pins in LEF, found {len(lef_pins)}"

    # 4. mag/ hierarchy consistency (zero missing custom/pcell refs, zero orphans)
    mag_dir = REPO / "mag"
    mag_files = {p.stem for p in mag_dir.glob("*.mag")}
    referenced = {"tt_um_arcadia1_vco_adc"}
    queue = ["tt_um_arcadia1_vco_adc"]
    while queue:
        cell = queue.pop()
        txt = (mag_dir / f"{cell}.mag").read_text()
        for m in re.finditer(r"^use\s+(\S+)\s+", txt, re.M):
            sub = m.group(1)
            if sub.startswith("sky130_fd_sc_hd__"):
                continue
            assert sub in mag_files, f"mag/{cell}.mag instantiates missing cell {sub}.mag"
            if sub not in referenced:
                referenced.add(sub)
                queue.append(sub)
    orphans = mag_files - referenced
    assert not orphans, f"Orphan .mag files in mag/: {sorted(orphans)}"

    # 5. layout3d.json stackup parity with scripts/export_layout3d.py
    exp_txt = (REPO / "scripts" / "export_layout3d.py").read_text()
    exp_layers = {}
    for m in re.finditer(r'\("(\w+)",\s*"[^"]+",\s*\d+,\s*\d+,\s*([-0-9.]+),\s*([-0-9.]+)\)', exp_txt):
        exp_layers[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    l3d = json.loads((REPO / "site" / "data" / "layout3d.json").read_text())
    json_layers = {l["key"]: (float(l["z0"]), float(l["z1"])) for l in l3d["layers"]}
    assert json_layers == exp_layers, f"layout3d.json stackup {json_layers} != export_layout3d.py {exp_layers}"

    # 6. Full-chip BSIM4 PEX hold report provenance & 3-corner PASS >= 100 ps floor (#106, #113)
    pex_sha = hashlib.sha256((REPO / "verify" / "tt_um_arcadia1_vco_adc_pex.spice").read_bytes()).hexdigest()
    hold_rpt = (REPO / "digital" / "macro" / "pex_hold_report.txt").read_text()
    assert gds_sha in hold_rpt, "pex_hold_report.txt GDS_SHA256 mismatch"
    assert pex_sha in hold_rpt, "pex_hold_report.txt PEX_SHA256 mismatch"
    assert "# Provenance:" in hold_rpt, "pex_hold_report.txt missing Provenance header"
    for cname in ("ff_n40C_1v95", "tt_025C_1v80", "ss_100C_1v60"):
        assert f"CORNER: {cname}" in hold_rpt, f"pex_hold_report.txt missing {cname}"
    margins = [float(x) for x in re.findall(r"MIN_HOLD_MARGIN_PS = ([+-]?[0-9.]+) ps \(PASS\)", hold_rpt)]
    assert len(margins) == 3 and all(m >= 100.0 for m in margins), (
        f"pex_hold_report.txt hold margins below 100 ps floor: {margins}"
    )

    print(
        f"OK: sign-off artifacts verified (GDS={gds_sha[:12]}, Magic DRC 0/0, "
        f"PEX={fet_count} FETs, PEX hold min=+{min(margins):.1f} ps, "
        f"LEF={len(lef_pins)} pins, mag/={len(mag_files)} cells clean, layout3d Z-stackup aligned)"
    )


if __name__ == "__main__":
    main()
