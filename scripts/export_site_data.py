#!/usr/bin/env python3
"""Export web-ready site/data/sim_data.json from canonical report/data/ simulation artifacts.

Single source of truth:
  - report/data/report_sim_data.json   (OP, power, Tian STB, BSIM4 .noise, CLAMP_A5 I-V/VCO/stress, dig_iso)
  - report/data/stb/*.dat              (Tian stability frequency sweeps)
  - report/data/pex_flat/*_y.npy       (6/6 full-transistor flat-PEX 14.65 kHz time series)
  - report/data/p2/*_y.npy             (schematic 14.65 kHz time series)
  - report/data/p3/*_y.npy             (21-corner PVT + R/C + VDD time series)
  - report/data/p4/mc_s*_y.npy         (16-seed tt_mm mismatch MC time series)

Usage:
  python3 scripts/export_site_data.py            # regenerate site/data/sim_data.json
  python3 scripts/export_site_data.py --check    # verify source artifacts and output schema
"""
import argparse
import glob
import json
import math
import os
import sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parent.parent
DATA_DIR = REPO / "report" / "data"
OUT_PATH = REPO / "site" / "data" / "sim_data.json"


def score_hann3(sig_y, fs=10e6, bins=3, bw=50e3):
    m = len(sig_y)
    win = np.hanning(m)
    spec = np.abs(np.fft.rfft((sig_y - sig_y.mean()) * win)) ** 2
    k = bins
    kb = int(round(bw / fs * m))
    grp = lambda c: spec[max(1, c - 1):min(len(spec), c + 2)].sum()
    sig = grp(k)
    band = spec[1:kb + 1].sum() - sig
    harm = sum(grp(h * k) for h in (2, 3) if h * k + 1 <= kb)
    noise = max(band - harm, 1e-30)
    return dict(
        sndr=round(float(10 * np.log10(sig / max(band, 1e-30))), 1),
        snr=round(float(10 * np.log10(sig / noise)), 1),
        hd2=round(float(10 * np.log10(max(grp(2 * k), 1e-30) / sig)), 1),
        hd3=round(float(10 * np.log10(max(grp(3 * k), 1e-30) / sig)), 1),
        dc=round(float(sig_y.mean()), 4),
    )


def build_psd(sig_y, fs=10e6, bins=3):
    m = len(sig_y)
    win = np.hanning(m)
    spec = np.abs(np.fft.rfft((sig_y - sig_y.mean()) * win)) ** 2
    f_khz = np.fft.rfftfreq(m, 1.0 / fs) / 1e3
    sig = spec[bins - 1:bins + 2].sum()
    dbc = 10.0 * np.log10(np.maximum(spec / sig, 1e-16))
    # Keep full resolution below 100 kHz and log-spaced bins above 100 kHz for compact JSON
    keep = list(range(1, min(len(f_khz), 30)))
    hi = np.unique(np.round(np.geomspace(30, len(f_khz) - 1, 254)).astype(int))
    idx = np.unique(np.concatenate([keep, hi]))
    return [round(float(f_khz[i]), 3) for i in idx], [round(float(dbc[i]), 2) for i in idx]


def downsample_xy(xs, ys, n_pts):
    if len(xs) <= n_pts:
        idx = np.arange(len(xs))
    else:
        idx = np.unique(np.round(np.linspace(0, len(xs) - 1, n_pts)).astype(int))
    return [float(xs[i]) for i in idx], [float(ys[i]) for i in idx]


def load_tian_dat(path):
    d = np.loadtxt(path)
    freq = d[:, 0]
    t_loop = d[:, 1] + 1j * d[:, 3]
    mag = 20.0 * np.log10(np.maximum(np.abs(t_loop), 1e-12))
    mb = (freq >= 10e3) & (freq <= 5e6)
    pk_i = np.where(mb)[0][np.argmax(mag[mb])]
    ph = np.unwrap(np.angle(t_loop)) * 180.0 / np.pi
    ph = ph - 360.0 * np.round(ph[pk_i] / 360.0)
    if ph[pk_i] > 90.0:
        ph -= 360.0
    elif ph[pk_i] < -90.0:
        ph += 360.0
    idx = np.unique(np.round(np.linspace(0, len(freq) - 1, 140)).astype(int))
    return dict(
        f_mhz=[round(float(freq[i] / 1e6), 5) for i in idx],
        mag_db=[round(float(mag[i]), 2) for i in idx],
        ph_deg=[round(float(ph[i]), 2) for i in idx],
    )


def build_site_data():
    sim = json.loads((DATA_DIR / "report_sim_data.json").read_text())

    # 1. Spectra (6 flat-PEX + 3 schematic corners)
    spec_specs = [
        ("pex_tt_27",    DATA_DIR / "pex_flat" / "pex_tt_27_y.npy",    "Flat-PEX tt (27°C, 1.80 V)",    "pex"),
        ("pex_sf_27",    DATA_DIR / "pex_flat" / "pex_sf_27_y.npy",    "Flat-PEX sf (27°C, 1.80 V)",    "pex"),
        ("pex_fs_ll_27", DATA_DIR / "pex_flat" / "pex_fs_ll_27_y.npy", "Flat-PEX fs_ll (27°C, 1.80 V)", "pex"),
        ("pex_ss_85",    DATA_DIR / "pex_flat" / "pex_ss_85_y.npy",    "Flat-PEX ss (85°C, 1.80 V)",    "pex"),
        ("pex_ff_m20",   DATA_DIR / "pex_flat" / "pex_ff_m20_y.npy",   "Flat-PEX ff (-20°C, 1.80 V)",   "pex"),
        ("pex_fs_27",    DATA_DIR / "pex_flat" / "pex_fs_27_y.npy",    "Flat-PEX fs (27°C, 1.80 V)",    "pex"),
        ("V2A5_tt",      DATA_DIR / "p2" / "V2A5_tt_y.npy",            "Schematic tt (27°C, 1.80 V)",   "sch"),
        ("V2A5_sf",      DATA_DIR / "p2" / "V2A5_sf_y.npy",            "Schematic sf (27°C, 1.80 V)",   "sch"),
        ("V2A5_ffhh",    DATA_DIR / "p2" / "V2A5_ffhh_y.npy",          "Schematic ff_hh (-20°C, 1.80 V)","sch"),
    ]
    spectra = {}
    for key, path, label, kind in spec_specs:
        y = np.load(path)
        sc = score_hann3(y)
        fk, db = build_psd(y)
        spectra[key] = dict(label=label, kind=kind, **sc, f_khz=fk, dbc=db)

    # 2. 16-seed MC
    mc = []
    for seed in range(1, 17):
        fp = DATA_DIR / "p4" / f"mc_s{seed:02d}_y.npy"
        if not fp.is_file():
            fp = DATA_DIR / "p4" / f"mc_s{seed}_y.npy"
        if fp.is_file():
            mc.append(dict(seed=seed, **score_hann3(np.load(fp))))

    # 3. 21-corner PVT
    pvt = []
    for fp in sorted((DATA_DIR / "p3").glob("*_y.npy")):
        nm = fp.stem.replace("_y", "").replace("pvt_", "")
        vdd = 1.62 if "1.62" in nm else (1.98 if "1.98" in nm else 1.80)
        pvt.append(dict(name=nm, vdd=vdd, **score_hann3(np.load(fp))))

    # 4. BSIM4 differential noise PSD
    noise = {}
    for key in ("Base_S13_tt", "V2_NoClmp_tt", "V2_A5_tt", "V2_A5_ss_hh", "V2_A5_ff_ll"):
        d = sim["noise"][key]
        f_hz, n_nv = downsample_xy(d["freq"], [v * math.sqrt(2.0) * 1e9 for v in d["vn_v_rthz"]], 130)
        noise[key] = dict(
            f_hz=[round(x, 2) for x in f_hz],
            n_nv=[round(x, 2) for x in n_nv],
            vrms_uv=round(float(d["dn50_uv"]), 1),
            snr_db=round(float(d["snr50_tone_db"]), 1),
            dr_db=round(float(d["snr50_tone_db"]) + 6.02, 1),
        )

    # 5. Tian stability Bode
    stb_map = {
        "V2_A5_tt":    DATA_DIR / "stb" / "stb_V2_A5_2x8_m4x3_tt.dat",
        "V2_A5_ss_hh": DATA_DIR / "stb" / "stb_V2_A5_2x8_m4x3_ss_hh.dat",
        "V2_A5_ff_ll": DATA_DIR / "stb" / "stb_V2_A5_2x8_m4x3_ff_ll.dat",
        "Base_S13_tt": DATA_DIR / "stb" / "stb_Base_S13_tt.dat",
    }
    stb = {k: load_tian_dat(p) for k, p in stb_map.items() if p.is_file()}

    # 6. Clamp VCO tuning, ceilings, I-V, stress waveforms, and digital isolation
    vt = sim["clamp"]["vco_tune"]
    civ = sim["clamp"]["clamp_iv"]
    clamp_vco = {}
    clamp_ceil = {}
    for ck, d in vt.items():
        vx, fy = downsample_xy(d["vctrl"], d["f_mhz"], 120)
        clamp_vco[ck] = dict(vctrl=[round(x, 4) for x in vx], f_mhz=[round(x, 3) for x in fy])
        if ck in civ.get("CLAMP_A5", {}):
            cinfo = civ["CLAMP_A5"][ck]
            clamp_ceil[ck] = dict(v=round(float(cinfo["vctrl_clamped"]), 3), f=round(float(cinfo["f_clamped_mhz"]), 2))

    clamp_iv = {}
    for cname in ("CLAMP_A5", "1FET_W8"):
        if cname in civ and "tt_27_1.80" in civ[cname]:
            d = civ[cname]["tt_27_1.80"]
            vx, iy = downsample_xy(d["vctrl"], [max(v, 1e-11) * 1e6 for v in d["i_clamp_a"]], 120)
            clamp_iv[cname] = dict(vctrl=[round(x, 4) for x in vx], ic_ua=[round(x, 5) for x in iy])

    stress = {}
    for k in ("Base_fsll198_norst", "V2A5_fsll198_norst", "Base_fsll198_ovl", "V2A5_fsll198_ovl"):
        if k in sim["clamp"]["stress_wf"]:
            d = sim["clamp"]["stress_wf"][k]
            tx, fy = downsample_xy(d["tf_us"], d["fp_mhz"], 160)
            stress[k] = dict(
                t_us=[round(x, 3) for x in tx],
                f_mhz=[round(x, 3) for x in fy],
                f_end=round(float(d["f_end_mhz"]), 2),
            )

    dig_iso = [
        dict(
            arch=r["arch"], corner=r["corner"], cload_pf=float(r["cload_pf"]),
            loss_ns=round(float(r["loss_max_ns"]), 4),
            asym_ns=round(float(r["asym_ns"]), 4),
        )
        for r in sim["dig_iso"]
    ]

    return dict(
        spectra=spectra, mc=mc, pvt=pvt, noise=noise, stb=stb,
        clamp_vco=clamp_vco, clamp_ceil=clamp_ceil, clamp_iv=clamp_iv,
        stress=stress, dig_iso=dig_iso,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify canonical report/data/ and site/data/sim_data.json schema")
    args = ap.parse_args()

    if args.check:
        assert (DATA_DIR / "report_sim_data.json").is_file(), "Missing report/data/report_sim_data.json"
        assert OUT_PATH.is_file(), "Missing site/data/sim_data.json"
        cur = json.loads(OUT_PATH.read_text())
        for req_key in ("spectra", "mc", "pvt", "noise", "stb", "clamp_vco", "clamp_ceil", "clamp_iv", "stress", "dig_iso"):
            assert req_key in cur, f"Missing key {req_key} in site/data/sim_data.json"
        assert len(cur["mc"]) == 16 and len(cur["pvt"]) == 21
        print(f"OK: report/data/ sources and site/data/sim_data.json ({len(cur['spectra'])} spectra, {len(cur['mc'])} MC, {len(cur['pvt'])} PVT) verified.")
        return

    out = build_site_data()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, separators=(",", ":")))
    print(f"Exported {OUT_PATH.relative_to(REPO)} ({OUT_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
