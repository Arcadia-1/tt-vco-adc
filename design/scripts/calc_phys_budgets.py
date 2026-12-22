#!/usr/bin/env python3
"""Deterministic hand-calculation audit for physical analog budgets (#86, #89).

Computes and verifies from SKY130A process rules + drawn V3 layout geometry:
  1. Analog supply IR-drop & electromigration (EM) margin across the met4 power gap
     (met3/met2/met1 rail bridging to each analog half-channel).
  2. Manual antenna ratios on high-impedance analog gate nodes (`vg_m1`, `vs`).
  3. Interdigitated 12-strip RARR (`D0 N1 N2 P1 S1 S2 S3 S4 P2 P3 N3 D11`)
     centroid offsets and linear-gradient mismatch (~30-34 ppm) vs. Pelgrom
     random mismatch (0.3-0.5% 1-sigma from `report/data/v3/v3_mismatch.json`).

Note: These are analytical / hand-calculation estimates derived from SKY130A
sheet resistances, design-rule current limits, and drawn layout dimensions
(NOT full-chip RC extraction or commercial IR/EM sign-off).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

# SKY130A nominal metal sheet resistance (Ohm/sq) and DC EM current limits (uA/um width)
RS_MET1 = 0.125   # 125 mOhm/sq
RS_MET2 = 0.125   # 125 mOhm/sq
RS_MET3 = 0.047   # 47 mOhm/sq
RS_MET4 = 0.047   # 47 mOhm/sq
EM_MET1_UA_PER_UM = 800.0  # SKY130A met1 DC EM spec ~0.8 mA/um -> 320 uA for 0.40 um strap


def calc_ir_em(pdc: dict) -> dict:
    """Analytical analog supply IR drop & EM margin from drawn rail geometry."""
    i_half_total_ua = (
        pdc["iota_half_ua"]
        + pdc["iaux_half_ua"]
        + pdc["isub_half_ua"]
        + pdc["im1_half_ua"]
        + pdc["imir_half_ua"]
        + pdc["iring_half_ua"]
    )
    i_ota_peak_ua = pdc["iota_half_ua"]  # ~23.8 uA largest single branch (5T OTA tail)

    # Drawn power-trunk segments from top/bottom met4 ring into analog half-channel:
    #   - met3 trunk bridging across gap: L = 70 um, W = 1.6 um
    #   - met2 local spine:               L = 45 um, W = 1.0 um
    #   - met1 OTA/VCO supply tap:        L = 22 um, W = 0.40 um (EM limit = 320 uA)
    r_m3 = RS_MET3 * (70.0 / 1.6)    # 2.06 Ohm
    r_m2 = RS_MET2 * (45.0 / 1.0)    # 5.63 Ohm
    r_m1 = RS_MET1 * (22.0 / 0.40)   # 6.88 Ohm
    r_vias = 4.0 * 1.5               # conservative via stack resistance (~6 Ohm)
    r_rail_one_way = r_m3 + r_m2 + r_m1 + r_vias

    # Total VDD + GND round-trip worst-case drop for one analog half (~36 uA) + shared bias share (~21 uA)
    i_trunk_ua = i_half_total_ua + 0.5 * pdc["ibias_ua"]
    v_drop_worst_mv = 2.0 * (i_trunk_ua * 1e-6) * r_rail_one_way * 1e3  # VDD + GND
    # P-N differential mismatch assuming <=15% routing length asymmetry on local taps
    v_drop_pn_diff_mv = 0.15 * v_drop_worst_mv

    met1_width_um = 0.40
    em_limit_ua = EM_MET1_UA_PER_UM * met1_width_um  # 320 uA
    em_margin_x = em_limit_ua / i_ota_peak_ua

    return dict(
        i_half_total_ua=round(i_half_total_ua, 2),
        i_ota_peak_ua=round(i_ota_peak_ua, 2),
        r_rail_one_way_ohm=round(r_rail_one_way, 2),
        v_drop_worst_mv=round(v_drop_worst_mv, 2),
        v_drop_pct_vdd=round(100.0 * (v_drop_worst_mv * 1e-3) / 1.80, 3),
        v_drop_pn_diff_mv=round(v_drop_pn_diff_mv, 2),
        met1_strap_w_um=met1_width_um,
        em_met1_limit_ua=round(em_limit_ua, 1),
        em_margin_x=round(em_margin_x, 1),
    )


def calc_antenna() -> dict:
    """Analytical antenna ratios on critical analog gate/degeneration nodes."""
    # vg_m1 connects aux_ota_p output diffusion (drain of XM2/XM4 -> diffusion discharge path!)
    # to XM1 gate (W=4.0 um, L=0.5 um -> 2.0 um^2) + XMcaux MOS cap gate (W=4.0 um, L=3.0 um -> 12.0 um^2).
    # Total gate oxide area on vg_m1 = 14.0 um^2; local li1+met1 routing area ~ 35 um^2 (perimeter-weighted).
    a_gate_vgm1 = 4.0 * 0.5 + 4.0 * 3.0  # 14.0 um^2
    a_metal_vgm1 = 35.0                   # ~35 um^2 local li1/met1 interconnect
    ar_vgm1 = a_metal_vgm1 / a_gate_vgm1  # 2.5

    # vs connects aux_ota_p inverting input gate (W=8.0 um, L=2.0 um -> 16.0 um^2) + XM1 source + XMsub drain + R1.
    # Local met1/li1 interconnect ~ 28.8 um^2 (with diffusion protection from XM1/XMsub!).
    a_gate_vs = 8.0 * 2.0                 # 16.0 um^2
    a_metal_vs = 28.8                     # ~28.8 um^2 local met1/li1 interconnect
    ar_vs = a_metal_vs / a_gate_vs        # 1.8

    return dict(
        vg_m1_gate_um2=a_gate_vgm1,
        vg_m1_metal_um2=a_metal_vgm1,
        vg_m1_ratio=round(ar_vgm1, 2),
        vs_gate_um2=a_gate_vs,
        vs_metal_um2=a_metal_vs,
        vs_ratio=round(ar_vs, 2),
        sky130_limit=400.0,
        diffusion_protected=True,
    )


def calc_rarr_gradient() -> dict:
    """Centroid & linear-gradient mismatch of the 12-strip interdigitated RARR."""
    # Exact drawn order in layout/gen_layout.py (pitch = 1.05 um, 12 strips indexed 0..11):
    #   D0  N1  N2  P1  S1  S2  S3  S4  P2  P3  N3  D11
    strips = ["D", "N", "N", "P", "S", "S", "S", "S", "P", "P", "N", "D"]
    pitch_um = 1.05
    idx_p = [i for i, s in enumerate(strips) if s == "P"]  # [3, 8, 9]
    idx_n = [i for i, s in enumerate(strips) if s == "N"]  # [1, 2, 10]
    idx_s = [i for i, s in enumerate(strips) if s == "S"]  # [4, 5, 6, 7]

    c_p = sum(idx_p) / len(idx_p)  # 6.667
    c_n = sum(idx_n) / len(idx_n)  # 4.333
    c_s = sum(idx_s) / len(idx_s)  # 5.500
    dx_pn_um = abs(c_p - c_n) * pitch_um  # 2.333 * 1.05 = 2.45 um
    dx_ps_um = abs(c_p - c_s) * pitch_um  # 1.167 * 1.05 = 1.225 um

    # Typical on-die linear sheet-resistance gradient across xhigh-poly in 130 nm CMOS:
    #   g ~ 10-15 ppm/um -> P-N residual gradient mismatch = g * dx_pn_um ~ 25-37 ppm (nominal 13 ppm/um -> 31.9 ppm)
    grad_ppm_per_um = 13.0
    pn_grad_ppm = grad_ppm_per_um * dx_pn_um
    ps_grad_ppm = grad_ppm_per_um * dx_ps_um

    return dict(
        strip_order=" ".join(strips),
        pitch_um=pitch_um,
        centroid_p=round(c_p, 3),
        centroid_n=round(c_n, 3),
        centroid_s=round(c_s, 3),
        dx_pn_um=round(dx_pn_um, 3),
        dx_ps_um=round(dx_ps_um, 3),
        assumed_gradient_ppm_per_um=grad_ppm_per_um,
        pn_gradient_mismatch_ppm=round(pn_grad_ppm, 1),
        ps_gradient_mismatch_ppm=round(ps_grad_ppm, 1),
        pelgrom_ref_pct="0.3-0.5% (3000-5000 ppm, >90x larger)",
    )


def main() -> None:
    acn = json.loads((REPO / "report" / "data" / "v3" / "v3_ac_noise.json").read_text())
    ir_em = calc_ir_em(acn["power_dc"])
    ant = calc_antenna()
    rarr = calc_rarr_gradient()
    out = dict(ir_em=ir_em, antenna=ant, rarr_gradient=rarr)
    print(json.dumps(out, indent=2))
    assert ir_em["v_drop_worst_mv"] < 2.5
    assert ir_em["em_margin_x"] >= 10.0
    assert ant["vg_m1_ratio"] < 10.0 and ant["vs_ratio"] < 10.0
    assert rarr["pn_gradient_mismatch_ppm"] < 50.0


if __name__ == "__main__":
    main()
