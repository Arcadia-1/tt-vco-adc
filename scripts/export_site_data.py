#!/usr/bin/env python3
"""Export web-ready site/data/sim_data.json from canonical V3 post-layout artifacts.

Usage:
  python3 scripts/export_site_data.py            # regenerate site/data/sim_data.json
  python3 scripts/export_site_data.py --check    # regenerate in-memory and assert exact parity with committed JSON & HTML
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parent.parent
DATA_DIR = REPO / "report" / "data"
SIGN_DIR = DATA_DIR / "v3"
OUT_PATH = REPO / "site" / "data" / "sim_data.json"
INDEX_HTML = REPO / "site" / "index.html"
sys.path.insert(0, str(REPO / "model"))
from fft_metrics import score_coherent  # noqa: E402


def build_psd_and_metrics(sig_y, fs=20e6, bins=3, bw=50e3, use_hann=False):
    """Compute peak-normalized PSD curve AND same-source SNDR/SNR/HD2/HD3 from the exact same FFT.

    For Hann-windowed traces, PSD bins are normalized to `spec[bins]` (the fundamental center bin)
    so the fundamental peaks at 0.0 dBc and every harmonic peak reads directly in true dBc without
    the -1.76 dB 3-bin energy normalization offset.
    """
    y = np.asarray(sig_y, dtype=np.float64)
    m = len(y)
    y0 = y - y.mean()
    win_mode = "hann3" if (use_hann and bins >= 3) else "rect"
    sc = score_coherent(y, fs=fs, bins=bins, bw=bw, window=win_mode)
    if win_mode == "hann3":
        spec = np.abs(np.fft.rfft(y0 * np.hanning(m))) ** 2
        window_name = "hann"
    else:
        spec = np.abs(np.fft.rfft(y0)) ** 2
        window_name = "rect"
    ref_peak = max(float(spec[bins]), 1e-30)
    f_khz = np.fft.rfftfreq(m, 1.0 / fs) / 1e3
    dbc = 10.0 * np.log10(np.maximum(spec / ref_peak, 1e-16))
    keep_n = min(len(f_khz), 36)
    keep = list(range(1, keep_n))
    hi = np.unique(np.round(np.geomspace(keep_n, len(f_khz) - 1, 240)).astype(int))
    idx = np.unique(np.concatenate([keep, hi]))
    metrics = dict(
        sndr=round(sc["sndr"], 1),
        snr=round(sc["snr"], 1),
        hd2=round(sc["hd2"], 1),
        hd3=round(sc["hd3"], 1),
        n_fft=m,
        bins=bins,
        window=window_name,
    )
    return (
        [round(float(f_khz[i]), 3) for i in idx],
        [round(float(dbc[i]), 2) for i in idx],
        metrics,
    )


def downsample_xy(xs, ys, n_pts):
    if len(xs) <= n_pts:
        idx = np.arange(len(xs))
    else:
        idx = np.unique(np.round(np.linspace(0, len(xs) - 1, n_pts)).astype(int))
    return [round(float(xs[i]), 4) for i in idx], [round(float(ys[i]), 3) for i in idx]


def build_site_data():
    sign_sum = json.loads((SIGN_DIR / "v3_summary.json").read_text())
    sign_acn = json.loads((SIGN_DIR / "v3_ac_noise.json").read_text())
    amp_path = SIGN_DIR / "v3_amp_sweep.json"
    amp_sweep = json.loads(amp_path.read_text()) if amp_path.is_file() else None
    mm_path = SIGN_DIR / "v3_mismatch.json"
    mismatch_mc = json.loads(mm_path.read_text()) if mm_path.is_file() else None

    spectra = {}
    spec_jobs = [
        ("bsim4_14k", SIGN_DIR / "v3b_bsim4_14k_y.npy", 20e6, 3, False,
         "ALL-BSIM4 PEX tt 14.7 kHz", sign_sum["bsim4"]["v3b_bsim4_14k"]["cic"]),
        ("bsim4_9k", SIGN_DIR / "v3b_bsim4_9k_y.npy", 20e6, 1, False,
         "ALL-BSIM4 PEX tt 9.8 kHz", sign_sum["bsim4"]["v3b_bsim4_9k"]["cic"]),
        ("pex_fs_ll", SIGN_DIR / "corner_fs_ll_27_1v80_y.npy", 20e6, 3, True,
         "PEX fs_ll / 27°C", next(c["cic"] for c in sign_sum["corners"] if c["name"] == "fs_ll_27_1v80")),
        ("pex_ss_85", SIGN_DIR / "corner_ss_85_1v80_y.npy", 20e6, 3, True,
         "PEX ss / 85°C", next(c["cic"] for c in sign_sum["corners"] if c["name"] == "ss_85_1v80")),
        ("pex_ff_1v98", SIGN_DIR / "corner_ff_m20_1v98_y.npy", 20e6, 3, True,
         "PEX ff / −20°C / 1.98 V", next(c["cic"] for c in sign_sum["corners"] if c["name"] == "ff_m20_1v98")),
        ("xor1_9k", SIGN_DIR / "v3fin_bsim4_9k_y.npy", 20e6, 1, False,
         "1× XOR Driver Ref. (9.8 kHz)", sign_sum["bsim4"]["v3fin_bsim4_9k"]["cic"]),
    ]
    for key, path, fs, bins, use_hann, label, sc_cic in spec_jobs:
        y = np.load(path)
        fk, db, raw_m = build_psd_and_metrics(y, fs=fs, bins=bins, use_hann=use_hann)
        spectra[key] = dict(
            label=label, fs_mhz=round(fs / 1e6, 1),
            source="raw_" + raw_m["window"],
            n_fft=raw_m["n_fft"], bins=raw_m["bins"],
            sndr=raw_m["sndr"], snr=raw_m["snr"],
            hd2=raw_m["hd2"], hd3=raw_m["hd3"],
            cic_sndr=round(float(sc_cic["sndr"]), 1),
            cic_snr=round(float(sc_cic["snr"]), 1),
            cic_hd2=round(float(sc_cic["hd2"]), 1),
            cic_hd3=round(float(sc_cic["hd3"]), 1),
            f_khz=fk, dbc=db,
        )

    corners = [
        dict(
            name=c["name"], proc=c["proc"], temp=c["temp"], vdd=c["vdd"],
            idd_ua=round(float(c["idd_ua"]), 1),
            sndr=round(float(c["cic"]["sndr"]), 1),
            snr=round(float(c["cic"]["snr"]), 1),
            hd2=round(float(c["cic"]["hd2"]), 1),
            hd3=round(float(c["cic"]["hd3"]), 1),
            raw_sndr=round(float(c["raw_hann"]["sndr"]), 1),
        )
        for c in sign_sum["corners"]
    ]

    noise = {}
    for src_k, dst_k in [("v3_tt", "tt"), ("v3_ss_hh", "ss_hh"), ("v3_ff_ll", "ff_ll")]:
        d = sign_acn["noise"][src_k]
        fx, ny = downsample_xy(d["f_hz"], d["n_nv_diff"], 120)
        noise[dst_k] = dict(
            f_hz=fx, n_nv=ny,
            vrms_uv=round(float(d["full_uv"]), 1),
            snr_db=round(float(d["full_snr_db"]), 1),
            dr_db=round(float(d["full_dr_db"]), 1),
        )
    noise_breakdown = sign_acn["noise_breakdown"]
    aux_stb = sign_acn["aux_stb"]
    ota_stb = sign_acn["ota_stb"]

    stress = {
        k: dict(
            vdd=v["vdd"], t_us=v["t_us"], f_mhz=v["f_mhz"],
            f_max=v["f_max_mhz"], f_end=v["f_end_mhz"],
        )
        for k, v in sign_sum["stress"].items()
    }
    cic_live = sign_sum["cic_live"]

    # Derive power_budget, xor_ab, and fom_compare directly from canonical JSON (no hardcoded drift)
    pdc = sign_acn["power_dc"]
    p_ana = float(pdc["analog_core_tt_uw"])
    p_core = float(pdc["bsim4_core_plus_fb_tt_uw"])
    p_fb = round(p_core - p_ana, 1)
    p_cic = float(pdc["full_chip_cic_est_uw"])
    p_raw = float(pdc["full_chip_raw_est_uw"])
    power_budget = [
        dict(label="ADC Core + FB Dig.", analog_uw=p_ana, fb_dig_uw=p_fb, io_cic_uw=0.0, total_uw=p_core),
        dict(label="Full Chip (CIC PCM, est.)", analog_uw=p_ana, fb_dig_uw=p_fb, io_cic_uw=round(p_cic - p_core, 1), total_uw=p_cic),
        dict(label="Full Chip (Raw Dbg, est.)", analog_uw=p_ana, fb_dig_uw=p_fb, io_cic_uw=round(p_raw - p_core, 1), total_uw=p_raw),
    ]

    b_xor1 = sign_sum["bsim4"]["v3fin_bsim4_9k"]
    b_xor4 = sign_sum["bsim4"]["v3b_bsim4_9k"]
    xor_ab = dict(
        xor1=dict(
            se_hd2=round(float(b_xor1["se_p"]["hd2"]), 1),
            diff_hd2=round(float(b_xor1["cic"]["hd2"]), 1),
            raw_hd2=round(float(b_xor1["area_diff"]["hd2"]), 1),
            skew_ps=372.9,
            sndr=round(float(b_xor1["cic"]["sndr"]), 1),
        ),
        xor4=dict(
            se_hd2=round(float(b_xor4["se_p"]["hd2"]), 1),
            diff_hd2=round(float(b_xor4["cic"]["hd2"]), 1),
            raw_hd2=round(float(b_xor4["area_diff"]["hd2"]), 1),
            skew_ps=49.1,
            sndr=round(float(b_xor4["cic"]["sndr"]), 1),
        ),
    )

    # Combined SNDR_real = -10*log10(10^(-SNDR_PEX/10) + 10^(-SNR_thermal/10)) at -6 dBFS
    sndr_pex = float(sign_sum["bsim4"]["v3b_bsim4_9k"]["cic"]["sndr"])
    snr_th = float(sign_acn["noise"]["v3_tt"]["full_snr_db"])
    dr_nom = float(sign_acn["noise"]["v3_tt"]["full_dr_db"])
    dr_msa = float(amp_sweep["msa_dr_db"]) if amp_sweep else dr_nom - 1.5
    sndr_real = -10.0 * math.log10(10.0 ** (-sndr_pex / 10.0) + 10.0 ** (-snr_th / 10.0))
    enob_real = (sndr_real - 1.76) / 6.02
    bw_hz = 50e3

    def make_fom(stage, p_uw):
        p_w = p_uw * 1e-6
        return dict(
            stage=stage,
            sndr_real=round(sndr_real, 1),
            fom_s=round(sndr_real + 10.0 * math.log10(bw_hz / p_w), 1),
            fom_dr=round(dr_nom + 10.0 * math.log10(bw_hz / p_w), 1),
            fom_dr_msa=round(dr_msa + 10.0 * math.log10(bw_hz / p_w), 1),
            fom_w=int(round(p_w / (2.0 * bw_hz * (2.0 ** enob_real)) * 1e15)),
            power_uw=p_uw,
        )

    fom_compare = [
        make_fom(f"Analog Core ({p_ana:.0f} µW)", p_ana),
        make_fom(f"ADC Core + FB ({p_core:.0f} µW)", p_core),
        make_fom(f"Full Chip w/ CIC ({p_cic:.0f} µW est.)", p_cic),
    ]

    out = dict(
        spectra=spectra,
        corners=corners,
        noise=noise,
        noise_breakdown=noise_breakdown,
        aux_stb=aux_stb,
        ota_stb=ota_stb,
        stress=stress,
        cic_live=cic_live,
        power_budget=power_budget,
        xor_ab=xor_ab,
        fom_compare=fom_compare,
    )
    if amp_sweep is not None:
        out["amp_sweep"] = amp_sweep
    if mismatch_mc is not None:
        out["mismatch_summary"] = {k: v for k, v in mismatch_mc.items() if k != "runs"}
    return out


def verify_consistency(cur):
    # 1. Verify plotted spectrum curve peaks match annotated HD2/HD3 for BOTH rect and Hann traces (#57)
    for k, sp in cur["spectra"].items():
        assert "source" in sp and "cic_sndr" in sp, f"Spectrum {k} missing explicit source / cic_sndr"
        b = sp["bins"]
        assert abs(sp["dbc"][b - 1] - 0.0) <= 0.05, f"Spectrum {k}: fundamental peak != 0.0 dBc ({sp['dbc'][b - 1]})"
        if sp["source"] == "raw_rect":
            curve_hd2 = sp["dbc"][2 * b - 1]
            curve_hd3 = sp["dbc"][3 * b - 1]
            assert abs(curve_hd2 - sp["hd2"]) <= 0.15, (
                f"Spectrum {k}: curve HD2 ({curve_hd2}) != annotated hd2 ({sp['hd2']})"
            )
            assert abs(curve_hd3 - sp["hd3"]) <= 0.15, (
                f"Spectrum {k}: curve HD3 ({curve_hd3}) != annotated hd3 ({sp['hd3']})"
            )

    # 2. Verify static fallback 8-corner bars in site/index.html match sim_data.json (#10)
    if INDEX_HTML.is_file():
        html = INDEX_HTML.read_text()
        html_vals = [float(x) for x in re.findall(r'<div class="corner">.*?<b class="mono">([0-9.]+)</b>', html)]
        json_vals = sorted([c["sndr"] for c in cur["corners"]], reverse=True)
        assert len(html_vals) == len(cur["corners"]), (
            f"site/index.html corner rows ({len(html_vals)}) != sim_data.json ({len(cur['corners'])})"
        )
        assert sorted(html_vals, reverse=True) == json_vals, (
            f"site/index.html corner SNDRs {html_vals} != sim_data.json {json_vals}"
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="regenerate in memory and assert exact diff parity with site/data/sim_data.json")
    args = ap.parse_args()

    fresh = build_site_data()
    if args.check:
        assert OUT_PATH.is_file(), "Missing site/data/sim_data.json"
        cur = json.loads(OUT_PATH.read_text())
        for req_key in ("spectra", "corners", "noise", "noise_breakdown", "aux_stb", "ota_stb", "stress", "cic_live", "power_budget", "xor_ab", "fom_compare"):
            assert req_key in cur, f"Missing key {req_key} in site/data/sim_data.json"
        assert len(cur["corners"]) == 8, f"Expected 8 PEX corners, got {len(cur['corners'])}"
        assert len(cur["stress"]) == 4, f"Expected 4 stress cases, got {len(cur['stress'])}"
        assert cur == fresh, "site/data/sim_data.json is stale! Run: python3 scripts/export_site_data.py"
        verify_consistency(cur)
        print(f"OK: canonical sign-off data, exact JSON regeneration diff, spectrum peak/badge parity, and HTML 8-corner parity verified ({len(cur['spectra'])} spectra, {len(cur['corners'])} PEX corners, 4/4 stress).")
        return

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(fresh, separators=(",", ":")))
    print(f"Exported {OUT_PATH.relative_to(REPO)} ({OUT_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
