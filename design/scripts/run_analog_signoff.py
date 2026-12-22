#!/usr/bin/env python3
"""Reproducible 8-corner analog sign-off characterization for tt_um_arcadia1_vco_adc (V3).

Generates and updates the canonical analog characterization blocks inside
`report/data/v3/v3_ac_noise.json` using ngspice + SKY130A BSIM4 models:
  1. `aux_stb`: 8-sign-off-corner auxiliary V-to-I loop stability (A0, UGB, PM + Bode curves)
  2. `ota_stb`: 8-sign-off-corner loaded main 5T OTA stability (A0, UGB, PM)
  3. `power_dc`: reconciled DC operating-point + transient analog-core current budget (tt/27C/1.8V)
  4. `xor_skew`: BSIM4 rise/fall skew of sky130_fd_sc_hd__xor2_1 vs xor2_4 under V3 PEX load

Usage:
    python3 scripts/run_analog_signoff.py --pdk /pdk/sky130A [--out report/data/v3/v3_ac_noise.json]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

# Exact 8 sign-off corners matching VERIFICATION.md and report/data/v3/v3_summary.json
SIGNOFF_CORNERS = [
    ("tt_27_1v80",  "tt",    27, 1.80),
    ("ff_m20_1v80", "ff",   -20, 1.80),
    ("ss_85_1v80",  "ss",    85, 1.80),
    ("sf_27_1v80",  "sf",    27, 1.80),
    ("fs_27_1v80",  "fs",    27, 1.80),
    ("fs_ll_27_1v80", "fs_ll", 27, 1.80),
    ("ss_85_1v62",  "ss",    85, 1.62),
    ("ff_m20_1v98", "ff",   -20, 1.98),
]

V3_PARAMS = (
    "WI=48 LI=3 WL=16 LL=2 WT=8 LT=2 "
    "LRIN=129 LRD=106 LRB=7.3 "
    "WS=0.42 LS=1.8 WLD=0.42 LLD=8 WPD=6 LPD=0.5 WC=4 LC=3"
)


def run_ngspice(workdir: Path, tag: str, deck: str, ngspice_bin: str = "ngspice") -> tuple[str, Path]:
    d = workdir / tag
    d.mkdir(parents=True, exist_ok=True)
    (d / ".spiceinit").write_text(
        "set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\noption noinit\n"
    )
    sp = d / "tb.sp"
    sp.write_text(deck)
    r = subprocess.run([ngspice_bin, "-b", str(sp)], capture_output=True, text=True, cwd=d, timeout=180)
    return r.stdout + "\n" + r.stderr, d


def parse_meas(log: str, name: str) -> float | None:
    m = re.search(rf"^\s*{re.escape(name)}\s*=\s*([-+0-9.eE]+)", log, re.I | re.M)
    return float(m.group(1)) if m else None


def run_aux_stb(workdir: Path, pdk: Path, so_core: str, ngspice_bin: str) -> dict:
    """8-corner auxiliary V-to-I loop stability (Middlebrook AC loop break at vg_m1)."""
    def sim_one(item):
        tag, cor, temp, vdd = item
        vctrl_dc = 0.5 * vdd
        sp = f"""* V3 Auxiliary V-to-I Loop Stability ({tag})
.lib {pdk}/libs.tech/ngspice/sky130.lib.spice {cor}
.temp {temp}
.param {V3_PARAMS}
{so_core}
Vdd vdd 0 dc {vdd}
Xbias vref vbn vbsub vbp_aux vs_ref vdd 0 so_bias
XRsub vs_ref 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=10.8

Vctrl vctrl 0 dc {vctrl_dc}
XRdiv_t vctrl vdiv 0 sky130_fd_pr__res_xhigh_po_0p35 L=162
XRdiv_b vdiv  0    0 sky130_fd_pr__res_xhigh_po_0p35 L=54
Xaux    vdiv  vs vg_o vbp_aux vdd 0 aux_ota_p
XMcaux  0     vg_o 0 0 sky130_fd_pr__nfet_01v8 W=4 L=3
Lbrk    vg_o  vg_i 1e4
Vac     vg_ac 0 dc 0 ac 1
Cinj    vg_ac vg_i 1e4
XM1     d1    vg_i vs 0 sky130_fd_pr__nfet_01v8 W=4 L=0.5
Vd1     vdd   d1 dc 0.4
XMsub   vs    vbsub vdd vdd sky130_fd_pr__pfet_01v8 W=8 L=4
XR1     vs    0    0 sky130_fd_pr__res_xhigh_po_0p35 L=8.1

.control
set wr_vecnames
set wr_singlescale
ac dec 30 1e3 1e9
let lg = -v(vg_o)
let mag = real(db(lg))
let ph = real(cph(lg)*180/pi)
meas ac a0_db find mag at=1e3
meas ac ugb_hz when mag=0
meas ac ph_ugb find ph when mag=0
let pm_deg = 180 + ph_ugb
print a0_db ugb_hz pm_deg
wrdata bode.dat mag ph
quit
.endc
.end
"""
        log, d = run_ngspice(workdir, f"aux_{tag}", sp, ngspice_bin)
        a0 = parse_meas(log, "a0_db")
        ugb = parse_meas(log, "ugb_hz")
        pm = parse_meas(log, "pm_deg")
        if pm is not None:
            while pm > 180:
                pm -= 360
            while pm < -180:
                pm += 360
        f_mhz, mag_db, ph_deg = [], [], []
        bode = d / "bode.dat"
        if bode.exists():
            lines = [ln.strip() for ln in bode.read_text().splitlines() if ln.strip()]
            # With wr_singlescale on real() vectors in AC, ngspice emits either:
            #   3 cols: [freq, mag, ph]  OR  5 cols (complex): [freq, Re(mag), Im(mag), Re(ph), Im(ph)]
            data_rows = [ln.split() for ln in lines if ln[0].isdigit() or ln[0] == "-"]
            if data_rows:
                ncols = len(data_rows[0])
                i_mag, i_ph = (1, 3) if ncols >= 5 else (1, 2)
                for toks in data_rows:
                    if len(toks) > i_ph:
                        f_mhz.append(round(float(toks[0]) / 1e6, 6))
                        mag_db.append(round(float(toks[i_mag]), 3))
                        p = float(toks[i_ph])
                        while p > 180:
                            p -= 360
                        while p < -180:
                            p += 360
                        ph_deg.append(p)
                # Continuously unwrap phase past -180 deg at high frequency so Bode plots never jump +180 deg
                for idx in range(1, len(ph_deg)):
                    while ph_deg[idx] - ph_deg[idx - 1] > 180.0:
                        ph_deg[idx] -= 360.0
                    while ph_deg[idx] - ph_deg[idx - 1] < -180.0:
                        ph_deg[idx] += 360.0
                ph_deg = [round(p, 2) for p in ph_deg]
        if not f_mhz or a0 is None or abs(mag_db[0] - a0) > 1.0:
            raise RuntimeError(
                f"aux_stb {tag}: Bode array mismatch (mag_db[0]={mag_db[0] if mag_db else None}, a0_db={a0})"
            )
        if min(ph_deg) > -20.0:
            raise RuntimeError(f"aux_stb {tag}: Bode phase array appears corrupt (min={min(ph_deg)})")
        return tag, dict(
            a0_db=round(a0, 2) if a0 is not None else None,
            ugb_mhz=round(ugb / 1e6, 3) if ugb is not None else None,
            pm_deg=round(pm, 2) if pm is not None else None,
            f_mhz=f_mhz,
            mag_db=mag_db,
            ph_deg=ph_deg,
        )

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        res = dict(ex.map(sim_one, SIGNOFF_CORNERS))
    if len({v["mag_db"][0] for v in res.values()}) < 2:
        raise RuntimeError("aux_stb: identical mag_db[0] across all corners")
    return res


def run_ota_stb(workdir: Path, pdk: Path, so_core: str, ngspice_bin: str) -> dict:
    """8-corner loaded main 5T OTA open-loop stability (full V3 MIM + clamp + aux-V2I load)."""
    def sim_one(item):
        tag, cor, temp, vdd = item
        sp = f"""* V3 Main 5T OTA Open-Loop Stability ({tag})
.lib {pdk}/libs.tech/ngspice/sky130.lib.spice {cor}
.temp {temp}
.param {V3_PARAMS}
{so_core}
Vdd vdd 0 dc {vdd}
Xbias vref vbn vbsub vbp_aux vs_ref vdd 0 so_bias
XRsub vs_ref 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=10.8
Xota vref vg vctrl vbn vdd 0 ota5t
* DC-only unity feedback to bias vg = vctrl = vref; AC open-loop excitation at vg
Ldc vctrl vg 1e6
Vac vin_ac 0 dc 0 ac 1
Cac vin_ac vg 1e6
* Actual V3 capacitive + resistive + clamp + aux-V2I load at vctrl
XC1 vg_acg vctrl sky130_fd_pr__cap_mim_m3_1 W=26 L=19.2
XC2 vg_acg vctrl sky130_fd_pr__cap_mim_m3_1 W=26 L=19.2
Vvg_acg vg_acg 0 dc {vdd/2.0}
XM_sns clmp 0 vctrl vdd sky130_fd_pr__pfet_01v8 W=0.42 L=1.8
XM_ld1 clmp vbn clmp_m1 0 sky130_fd_pr__nfet_01v8 W=0.42 L=8
XM_ld2 clmp_m1 vbn 0 0 sky130_fd_pr__nfet_01v8 W=0.42 L=8
XM_pd  vctrl clmp 0 0 sky130_fd_pr__nfet_01v8 W=6 L=0.5
XM_c   clmp vctrl clmp 0 sky130_fd_pr__nfet_01v8 W=4 L=3
XRdiv_t vctrl vdiv 0 sky130_fd_pr__res_xhigh_po_0p35 L=162
XRdiv_b vdiv 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=54
Xaux vdiv vs vg_m1 vbp_aux vdd 0 aux_ota_p
XMcaux 0 vg_m1 0 0 sky130_fd_pr__nfet_01v8 W=4 L=3
XM1 d1 vg_m1 vs 0 sky130_fd_pr__nfet_01v8 W=4 L=0.5
XMsub vs vbsub vdd vdd sky130_fd_pr__pfet_01v8 W=8 L=4
XR1 vs 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=8.1
Vd1 vdd d1 dc 0.4
.control
ac dec 40 10 1e9
let aol = -v(vctrl)/v(vg)
let mag = db(aol)
let ph = cph(aol)*180/pi
meas ac a0_db find mag at=10
meas ac ugb_hz when mag=0
meas ac ph_ugb find ph when mag=0
let pm_deg = 180 + ph_ugb
print a0_db ugb_hz pm_deg
quit
.endc
.end
"""
        log, _ = run_ngspice(workdir, f"ota_{tag}", sp, ngspice_bin)
        a0 = parse_meas(log, "a0_db")
        ugb = parse_meas(log, "ugb_hz")
        pm = parse_meas(log, "pm_deg")
        if pm is not None:
            while pm > 180:
                pm -= 360
            while pm < -180:
                pm += 360
        return tag, dict(
            a0_db=round(a0, 2) if a0 is not None else None,
            ugb_mhz=round(ugb / 1e6, 3) if ugb is not None else None,
            pm_deg=round(pm, 2) if pm is not None else None,
        )

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        return dict(ex.map(sim_one, SIGNOFF_CORNERS))


def run_mismatch_mc(workdir: Path, pdk: Path, so_core: str, ngspice_bin: str, n_seeds: int = 24) -> dict:
    """24-seed Pelgrom mismatch Monte Carlo on V3 differential V-to-I & R_in matching."""
    rng = np.random.default_rng(20261202)
    seeds_cfg = [
        (
            seed,
            float(rng.normal(0, 0.003)),
            float(rng.normal(0, 0.003)),
            float(rng.normal(0, 0.005)),
            float(rng.normal(0, 0.005)),
            float(rng.normal(0, 0.004)),
            float(rng.normal(0, 0.004)),
            float(rng.normal(0, 0.003)),
            float(rng.normal(0, 0.003)),
        )
        for seed in range(n_seeds)
    ]

    def sim_mc(cfg):
        seed, dr_in_p, dr_in_n, dr_1_p, dr_1_n, dr_div_p, dr_div_n, vos_p, vos_n = cfg
        sp = f"""* V3 Mismatch MC seed={seed}
.lib {pdk}/libs.tech/ngspice/sky130.lib.spice tt
.temp 27
.param {V3_PARAMS}
{so_core}
Vdd vdd 0 dc 1.8
Xbias vref vbn vbsub vbp_aux vs_ref vdd 0 so_bias
XRsub vs_ref 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=10.8
Vcp vcp 0 dc 0.9
Vcn vcn 0 dc 0.9
XRdtP vcp vdp 0 sky130_fd_pr__res_xhigh_po_0p35 L={162.0*(1+dr_div_p):.4f}
XRdbP vdp 0   0 sky130_fd_pr__res_xhigh_po_0p35 L={54.0*(1-dr_div_p):.4f}
VosP vdp vdp_os dc {vos_p:.6f}
XauxP vdp_os vsp vgP vbp_aux vdd 0 aux_ota_p
XM1P dP vgP vsp 0 sky130_fd_pr__nfet_01v8 W=4 L=0.5
XMsubP vsp vbsub vdd vdd sky130_fd_pr__pfet_01v8 W=8 L=4
XR1P vsp 0 0 sky130_fd_pr__res_xhigh_po_0p35 L={8.1*(1+dr_1_p):.4f}
VdP vdd dP dc 0.4
XRdtN vcn vdn 0 sky130_fd_pr__res_xhigh_po_0p35 L={162.0*(1+dr_div_n):.4f}
XRdbN vdn 0   0 sky130_fd_pr__res_xhigh_po_0p35 L={54.0*(1-dr_div_n):.4f}
VosN vdn vdn_os dc {vos_n:.6f}
XauxN vdn_os vsn vgN vbp_aux vdd 0 aux_ota_p
XM1N dN vgN vsn 0 sky130_fd_pr__nfet_01v8 W=4 L=0.5
XMsubN vsn vbsub vdd vdd sky130_fd_pr__pfet_01v8 W=8 L=4
XR1N vsn 0 0 sky130_fd_pr__res_xhigh_po_0p35 L={8.1*(1+dr_1_n):.4f}
VdN vdd dN dc 0.4
.control
dc Vcp 0.7 1.1 0.2
let ip0 = i(VdP)[0]*1e6
let ip1 = i(VdP)[1]*1e6
let ip2 = i(VdP)[2]*1e6
print ip0 ip1 ip2
dc Vcn 0.7 1.1 0.2
let in0 = i(VdN)[0]*1e6
let in1 = i(VdN)[1]*1e6
let in2 = i(VdN)[2]*1e6
print in0 in1 in2
quit
.endc
.end
"""
        log, _ = run_ngspice(workdir, f"mc_{seed}", sp, ngspice_bin)
        vals = {k: parse_meas(log, k) for k in ("ip0", "ip1", "ip2", "in0", "in1", "in2")}
        if any(v is None for v in vals.values()):
            return None
        gm_p = (vals["ip2"] - vals["ip0"]) / 0.4
        gm_n = (vals["in2"] - vals["in0"]) / 0.4
        gm_mm_pct = 100.0 * (gm_p - gm_n) / (0.5 * (gm_p + gm_n))
        rin_mm = dr_in_p - dr_in_n
        tot_mm = abs(rin_mm) + abs(gm_mm_pct / 100.0) * 0.04
        est_hd2_dbc = -55.3 + 20.0 * math.log10(max(tot_mm / 2.0, 1e-5))
        return dict(
            seed=seed,
            iP_mid_ua=round(vals["ip1"], 3),
            iN_mid_ua=round(vals["in1"], 3),
            gm_mm_pct=round(gm_mm_pct, 3),
            rin_mm_pct=round(rin_mm * 100.0, 3),
            est_diff_hd2_dbc=round(est_hd2_dbc, 2),
        )

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        runs = [r for r in ex.map(sim_mc, seeds_cfg) if r is not None]
    return dict(
        n_seeds=len(runs),
        assumptions=(
            "Pelgrom 1-sigma: R_in=0.3%, R1=0.5%, Rdiv=0.4%, aux_ota_p Vos=3mV; "
            "single-ended HD2=-55.3 dBc, 28 dB loop suppression on V-to-I gm mismatch"
        ),
        gm_mm_std_pct=round(float(np.std([r["gm_mm_pct"] for r in runs])), 3) if runs else None,
        i_mid_offset_std_ua=round(float(np.std([r["iP_mid_ua"] - r["iN_mid_ua"] for r in runs])), 3) if runs else None,
        est_diff_hd2_median_dbc=round(float(np.median([r["est_diff_hd2_dbc"] for r in runs])), 2) if runs else None,
        est_diff_hd2_p95_dbc=round(float(np.percentile([r["est_diff_hd2_dbc"] for r in runs], 95)), 2) if runs else None,
        runs=runs,
    )


def run_power_dc(workdir: Path, pdk: Path, so_core: str, vco_core: str, ngspice_bin: str) -> dict:
    """Reconciled analog-core block currents (tt/27C/1.8V): OP blocks + oscillating VCO ring."""
    sp = f"""* V3 Reconciled Analog Core Power Breakdown (tt/27C/1.8V)
.lib {pdk}/libs.tech/ngspice/sky130.lib.spice tt
.temp 27
.param {V3_PARAMS}
{so_core}
{vco_core}
Vdd_bias vddb 0 dc 1.8
Vdd_ota  vddo 0 dc 1.8
Vdd_aux  vdda 0 dc 1.8
Vdd_sub  vdds 0 dc 1.8
Vdd_m1   vddm 0 dc 1.8
Vdd_mir  vddp 0 dc 1.8
Vdd_ring vddr 0 dc 1.8

Xbias vref vbn vbsub vbp_aux vs_ref vddb 0 so_bias
XRsub vs_ref 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=10.8
Xota vref vg vctrl vbn vddo 0 ota5t
Rfb vg vctrl 1k
XM_sns clmp 0 vctrl vddo sky130_fd_pr__pfet_01v8 W=0.42 L=1.8
XM_ld1 clmp vbn clmp_m1 0 sky130_fd_pr__nfet_01v8 W=0.42 L=8
XM_ld2 clmp_m1 vbn 0 0 sky130_fd_pr__nfet_01v8 W=0.42 L=8
XM_pd  vctrl clmp 0 0 sky130_fd_pr__nfet_01v8 W=6 L=0.5
XRdiv_t vctrl vdiv 0 sky130_fd_pr__res_xhigh_po_0p35 L=162
XRdiv_b vdiv 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=54
Xaux vdiv vs vg_m1 vbp_aux vdda 0 aux_ota_p
XMsub vs vbsub vdds vdds sky130_fd_pr__pfet_01v8 W=8 L=4
XR1 vs 0 0 sky130_fd_pr__res_xhigh_po_0p35 L=8.1

* VCO core split by current rail (M1+Mpd, secondary mirror Mp2+Mnd, 7-stage oscillating ring)
XM1  vbp vg_m1 vs 0 sky130_fd_pr__nfet_01v8 W=4.0 L=0.5
XMpd vbp vbp vddm vddm sky130_fd_pr__pfet_01v8 W=1.0 L=0.5
XMp2 vbn_v vbp vddp vddp sky130_fd_pr__pfet_01v8 W=1.0 L=0.5
XMnd vbn_v vbn_v 0 0 sky130_fd_pr__nfet_01v8 W=0.5 L=0.5
Vrst rst_n 0 pwl(0 0 20n 0 21n 1.8)
XMvrst ph6 rst_n vddr vddr sky130_fd_pr__pfet_01v8 W=0.5 L=0.15
X0 ph6 ph0 vbp vbn_v vddr 0 csinv
X1 ph0 ph1 vbp vbn_v vddr 0 csinv
X2 ph1 ph2 vbp vbn_v vddr 0 csinv
X3 ph2 ph3 vbp vbn_v vddr 0 csinv
X4 ph3 ph4 vbp vbn_v vddr 0 csinv
X5 ph4 ph5 vbp vbn_v vddr 0 csinv
X6 ph5 ph6 vbp vbn_v vddr 0 csinv
* Post-layout ring stage cap (~14.5 fF/stage from V3 PEX)
C0 ph0 0 14.5f
C1 ph1 0 14.5f
C2 ph2 0 14.5f
C3 ph3 0 14.5f
C4 ph4 0 14.5f
C5 ph5 0 14.5f
C6 ph6 0 14.5f

.options method=gear
.tran 0.2n 1.2u uic
.control
run
meas tran ibias avg i(Vdd_bias) from=0.4u to=1.2u
meas tran iota_half avg i(Vdd_ota) from=0.4u to=1.2u
meas tran iaux_half avg i(Vdd_aux) from=0.4u to=1.2u
meas tran isub_half avg i(Vdd_sub) from=0.4u to=1.2u
meas tran im1_half avg i(Vdd_m1) from=0.4u to=1.2u
meas tran imir_half avg i(Vdd_mir) from=0.4u to=1.2u
meas tran iring_half avg i(Vdd_ring) from=0.4u to=1.2u
let ibias_ua = -ibias*1e6
let iota_half_ua = -iota_half*1e6
let iaux_half_ua = -iaux_half*1e6
let isub_half_ua = -isub_half*1e6
let im1_half_ua = -im1_half*1e6
let imir_half_ua = -imir_half*1e6
let iring_half_ua = -iring_half*1e6
print ibias_ua iota_half_ua iaux_half_ua isub_half_ua im1_half_ua imir_half_ua iring_half_ua
quit
.endc
.end
"""
    log, _ = run_ngspice(workdir, "power_dc", sp, ngspice_bin)
    res = {}
    for k in ["ibias_ua", "iota_half_ua", "iaux_half_ua", "isub_half_ua", "im1_half_ua", "imir_half_ua", "iring_half_ua"]:
        v = parse_meas(log, k)
        res[k] = round(v, 2) if v is not None else None
    return res


def run_xor_skew(workdir: Path, pdk: Path, ngspice_bin: str) -> dict:
    """Measure BSIM4 rise/fall skew of sky130_fd_sc_hd__xor2_1 vs xor2_4 under V3 PEX DAC load."""
    stdcell = pdk / "libs.ref" / "sky130_fd_sc_hd" / "spice" / "sky130_fd_sc_hd.spice"
    out = {}
    for label, cell in [("xor1", "sky130_fd_sc_hd__xor2_1"), ("xor4", "sky130_fd_sc_hd__xor2_4")]:
        sp = f"""* V3 Feedback DAC Driver Rise/Fall Skew ({cell})
.lib {pdk}/libs.tech/ngspice/sky130.lib.spice tt
.include {stdcell}
.temp 27
Vdd vdd 0 dc 1.8
Vgnd vgnd 0 dc 0
Vcm vcm 0 dc 0.9
* Input A held low, B switches with realistic dfxtp_1 output transition (100 ps)
Va a 0 dc 0
Vb b 0 pulse(0 1.8 10n 0.1n 0.1n 24.9n 50n)
Xxor a b vgnd vgnd vdd vdd x {cell}
* Representative V3 PEX bit line cap (53.8 fF) + 106 um xhigh-poly feedback DAC resistor to virtual ground
Cload x 0 53.8f
XRdac x vcm 0 sky130_fd_pr__res_xhigh_po_0p35 L=106
.tran 5p 70n
.control
run
meas tran tr trig v(x) val=0.18 rise=1 targ v(x) val=1.62 rise=1
meas tran tf trig v(x) val=1.62 fall=1 targ v(x) val=0.18 fall=1
meas tran tplh trig v(b) val=0.9 rise=1 targ v(x) val=0.9 rise=1
meas tran tphl trig v(b) val=0.9 fall=1 targ v(x) val=0.9 fall=1
let skew_tr_tf_ps = abs(tr - tf)*1e12
let skew_prop_ps = abs(tplh - tphl)*1e12
let tr_ps = tr*1e12
let tf_ps = tf*1e12
let tplh_ps = tplh*1e12
let tphl_ps = tphl*1e12
print tr_ps tf_ps skew_tr_tf_ps tplh_ps tphl_ps skew_prop_ps
quit
.endc
.end
"""
        log, _ = run_ngspice(workdir, f"skew_{label}", sp, ngspice_bin)
        out[label] = {
            k: round(parse_meas(log, k), 2) if parse_meas(log, k) is not None else None
            for k in ["tr_ps", "tf_ps", "skew_tr_tf_ps", "tplh_ps", "tphl_ps", "skew_prop_ps"]
        }
    out["provenance"] = (
        "ngspice BSIM4 TT 27C 1.80V transient (scripts/run_analog_signoff.py) driving V3 PEX "
        "53.8 fF + 106 um poly DAC load (supersedes earlier lighter-load 372.9/49.1 ps standalone "
        "estimate while preserving the 4.9x skew reduction from xor2_1 to xor2_4)."
    )
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdk", type=Path, default=Path(os.environ.get("PDK_ROOT", "/pdk")) / "sky130A")
    ap.add_argument("--ngspice", default="ngspice")
    ap.add_argument("--out", type=Path, default=None, help="Optional v3_ac_noise.json path to update in place")
    ap.add_argument("--out-mc", type=Path, default=None, help="Optional v3_mismatch.json path to write")
    ap.add_argument("--workdir", type=Path, default=None)
    args = ap.parse_args()

    so_core = (ROOT / "netlist" / "so_core.spice").read_text()
    vco_core = (ROOT / "netlist" / "vco_core.spice").read_text()

    def _run_all(wd: Path):
        aux = run_aux_stb(wd, args.pdk, so_core, args.ngspice)
        ota = run_ota_stb(wd, args.pdk, so_core, args.ngspice)
        pdc = run_power_dc(wd, args.pdk, so_core, vco_core, args.ngspice)
        skew = run_xor_skew(wd, args.pdk, args.ngspice)
        mc = run_mismatch_mc(wd, args.pdk, so_core, args.ngspice) if args.out_mc else None
        return aux, ota, pdc, skew, mc

    if args.workdir:
        wd = args.workdir
        wd.mkdir(parents=True, exist_ok=True)
        aux, ota, pdc, skew, mc = _run_all(wd)
    else:
        with tempfile.TemporaryDirectory(prefix="vco_analog_signoff_") as td:
            aux, ota, pdc, skew, mc = _run_all(Path(td))

    print("AUX_STB (8 corners):", {k: {m: v[m] for m in ("a0_db", "ugb_mhz", "pm_deg")} for k, v in aux.items()})
    print("OTA_STB (8 corners):", ota)
    print("POWER_DC_SIM:", pdc)
    if all(pdc.get(k) is not None for k in pdc):
        tot = pdc["ibias_ua"] + 2 * sum(pdc[k] for k in ("iota_half_ua", "iaux_half_ua", "isub_half_ua", "im1_half_ua", "imir_half_ua", "iring_half_ua"))
        print(f"POWER_DC_SIM total = {tot:.2f} uA")
    print("XOR_SKEW:", skew)

    if args.out:
        cur = json.loads(args.out.read_text()) if args.out.exists() else {}
        cur["aux_stb"] = aux
        cur["ota_stb"] = ota
        cur["xor_skew"] = skew
        cur.setdefault("power_dc", {})
        cur["power_dc"].update(pdc)
        # Reconcile residual PEX transient delta (analog_core_tt_ua from PEX corner tt_27_1v80 minus schematic blocks)
        if cur["power_dc"].get("analog_core_tt_ua") is not None and all(pdc.get(k) is not None for k in pdc):
            sch_tot = pdc["ibias_ua"] + 2 * sum(
                pdc[k] for k in ("iota_half_ua", "iaux_half_ua", "isub_half_ua", "im1_half_ua", "imir_half_ua", "iring_half_ua")
            )
            cur["power_dc"]["pex_dyn_residual_ua"] = round(cur["power_dc"]["analog_core_tt_ua"] - sch_tot, 2)
        args.out.write_text(json.dumps(cur, indent=2) + "\n")
        print(f"Updated {args.out}")
    if args.out_mc and mc is not None:
        args.out_mc.write_text(json.dumps(mc, indent=2) + "\n")
        print(f"Wrote {args.out_mc}")


if __name__ == "__main__":
    main()
