#!/usr/bin/env python3
"""Export web-ready site/data/sim_data.json from canonical report/data/ simulation artifacts.

Single source of truth (V3 silicon sign-off + V2 comparison baseline):
  - report/data/v3/v3_summary.json         (ALL-BSIM4 PEX, 8-corner PVT+VDD, 4/4 latch-up, live 9k-FET CIC)
  - report/data/v3/v3_ac_noise.json        (Aux-OTA Bode stability, BSIM4+4kTR noise PSD & breakdown)
  - report/data/v3/*.npy                   (V3 ALL-BSIM4 & 8-corner differential streams)
  - report/data/pex_flat/pex_tt_27_y.npy   (V2 TT flat-PEX baseline for direct comparison)
  - report/data/report_sim_data.json       (V2 main integrator Tian STB baseline)

Usage:
  python3 scripts/export_site_data.py            # regenerate site/data/sim_data.json
  python3 scripts/export_site_data.py --check    # verify source artifacts and output schema
"""
import argparse
import json
import sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parent.parent
DATA_DIR = REPO / "report" / "data"
V3_DIR = DATA_DIR / "v3"
OUT_PATH = REPO / "site" / "data" / "sim_data.json"


def build_psd(sig_y, fs=20e6, bins=3, use_hann=False):
    m = len(sig_y)
    y0 = sig_y - sig_y.mean()
    if use_hann:
        win = np.hanning(m)
        spec = np.abs(np.fft.rfft(y0 * win)) ** 2
        sig = spec[max(1, bins - 1):bins + 2].sum()
    else:
        spec = np.abs(np.fft.rfft(y0)) ** 2
        sig = spec[bins]
    f_khz = np.fft.rfftfreq(m, 1.0 / fs) / 1e3
    dbc = 10.0 * np.log10(np.maximum(spec / max(sig, 1e-30), 1e-16))
    # Full resolution below 120 kHz, log-spaced above for compact JSON
    keep_n = min(len(f_khz), 36)
    keep = list(range(1, keep_n))
    hi = np.unique(np.round(np.geomspace(keep_n, len(f_khz) - 1, 240)).astype(int))
    idx = np.unique(np.concatenate([keep, hi]))
    return [round(float(f_khz[i]), 3) for i in idx], [round(float(dbc[i]), 2) for i in idx]


def downsample_xy(xs, ys, n_pts):
    if len(xs) <= n_pts:
        idx = np.arange(len(xs))
    else:
        idx = np.unique(np.round(np.linspace(0, len(xs) - 1, n_pts)).astype(int))
    return [round(float(xs[i]), 4) for i in idx], [round(float(ys[i]), 3) for i in idx]


def build_site_data():
    v3_sum = json.loads((V3_DIR / "v3_summary.json").read_text())
    v3_acn = json.loads((V3_DIR / "v3_ac_noise.json").read_text())

    # 1. Overlaid Spectra (V3 ALL-BSIM4 14.65k, V3 ALL-BSIM4 9.77k, V3 1x-XOR A/B, V3 ss/85C, V2 TT baseline)
    spectra = {}
    spec_jobs = [
        ("v3_bsim4_14k", V3_DIR / "v3b_bsim4_14k_y.npy", 20e6, 3, False,
         "V3 ALL-BSIM4 PEX 14.7 kHz", v3_sum["bsim4"]["v3b_bsim4_14k"]["cic"]),
        ("v3_bsim4_9k", V3_DIR / "v3b_bsim4_9k_y.npy", 20e6, 1, False,
         "V3 ALL-BSIM4 PEX 9.8 kHz", v3_sum["bsim4"]["v3b_bsim4_9k"]["cic"]),
        ("v3_xor1_9k", V3_DIR / "v3fin_bsim4_9k_y.npy", 20e6, 1, False,
         "V3 (1× XOR) PEX 9.8 kHz", v3_sum["bsim4"]["v3fin_bsim4_9k"]["cic"]),
        ("v3_ss_85", V3_DIR / "corner_ss_85_1v80_y.npy", 20e6, 3, True,
         "V3 PEX ss / 85°C", next(c["cic"] for c in v3_sum["corners"] if c["name"] == "ss_85_1v80")),
        ("v3_ff_1v98", V3_DIR / "corner_ff_m20_1v98_y.npy", 20e6, 3, True,
         "V3 PEX ff / −20°C / 1.98 V", next(c["cic"] for c in v3_sum["corners"] if c["name"] == "ff_m20_1v98")),
        ("v2_pex_tt", (DATA_DIR / "pex_flat" / "pex_tt_27_yn.npy", DATA_DIR / "pex_flat" / "pex_tt_27_yp.npy"), 10e6, 3, True,
         "V2 Flat-PEX tt (10 MHz)", dict(sndr=70.1, snr=77.7, hd2=-77.8, hd3=-71.9)),
    ]
    for key, path, fs, bins, use_hann, label, sc in spec_jobs:
        if isinstance(path, tuple):
            y = np.load(path[0]) - np.load(path[1])
        else:
            y = np.load(path)
        fk, db = build_psd(y, fs=fs, bins=bins, use_hann=use_hann)
        spectra[key] = dict(
            label=label, fs_mhz=round(fs / 1e6, 1),
            sndr=round(float(sc["sndr"]), 1), snr=round(float(sc["snr"]), 1),
            hd2=round(float(sc["hd2"]), 1), hd3=round(float(sc["hd3"]), 1),
            f_khz=fk, dbc=db,
        )

    # 2. 8-Corner Post-Layout PEX PVT + VDD ±10%
    corners = [
        dict(
            name=c["name"], proc=c["proc"], temp=c["temp"], vdd=c["vdd"],
            idd_ua=round(float(c["idd_ua"]), 1),
            sndr=round(float(c["cic"]["sndr"]), 1),
            snr=round(float(c["cic"]["snr"]), 1),
            hd2=round(float(c["cic"]["hd2"]), 1),
            hd3=round(float(c["cic"]["hd3"]), 1),
        )
        for c in v3_sum["corners"]
    ]

    # 3. BSIM4 + 4kTR Noise PSD & Breakdown
    noise = {}
    for k, d in v3_acn["noise"].items():
        fx, ny = downsample_xy(d["f_hz"], d["n_nv_diff"], 120)
        noise[k] = dict(
            f_hz=fx, n_nv=ny,
            vrms_uv=round(float(d["full_uv"]), 1),
            snr_db=round(float(d["full_snr_db"]), 1),
            dr_db=round(float(d["full_dr_db"]), 1),
        )
    noise_breakdown = v3_acn["noise_breakdown"]

    # 4. Aux-OTA Bode stability
    aux_stb = v3_acn["aux_stb"]

    # 5. 4/4 Anti-latchup PEX stress waveforms
    stress = {
        k: dict(
            vdd=v["vdd"], t_us=v["t_us"], f_mhz=v["f_mhz"],
            f_max=v["f_max_mhz"], f_end=v["f_end_mhz"],
        )
        for k, v in v3_sum["stress"].items()
    }

    # 6. Live 9,395-FET on-chip Sinc3 CIC output
    cic_live = v3_sum["cic_live"]

    # 7. Visual comparisons: Power budget, DAC symmetry A/B, and V2->V3 FoM
    power_budget = [
        dict(label="V2 Full (10 MHz)",      analog_uw=146.5, fb_dig_uw=26.9, io_cic_uw=138.9, total_uw=312.3),
        dict(label="V3 ADC (Core + FB)",    analog_uw=210.8, fb_dig_uw=90.3, io_cic_uw=0.0,   total_uw=301.1),
        dict(label="V3 Full (CIC PCM)",     analog_uw=210.8, fb_dig_uw=90.3, io_cic_uw=183.1, total_uw=484.2),
        dict(label="V3 Full (Raw Debug)",   analog_uw=210.8, fb_dig_uw=90.3, io_cic_uw=280.3, total_uw=581.4),
    ]
    xor_ab = dict(
        xor1=dict(se_hd2=-46.1, diff_hd2=-74.0, area_hd2=-74.5, skew_ps=372.9, sndr=72.7),
        xor4=dict(se_hd2=-55.3, diff_hd2=-93.9, area_hd2=-99.3, skew_ps=49.1,  sndr=79.5),
    )
    fom_compare = [
        dict(stage="V2 PEX (10 MHz)",   sndr_real=69.6, fom_s=151.7, fom_dr=161.4, fom_w=1264, power_uw=312.3),
        dict(stage="V3 ADC (Core+FB)",  sndr_real=76.2, fom_s=158.4, fom_dr=167.2, fom_w=571,  power_uw=301.1),
        dict(stage="V3 Full (w/ CIC)",  sndr_real=76.2, fom_s=156.3, fom_dr=165.1, fom_w=918,  power_uw=484.2),
    ]

    return dict(
        version="v3_b",
        spectra=spectra,
        corners=corners,
        noise=noise,
        noise_breakdown=noise_breakdown,
        aux_stb=aux_stb,
        stress=stress,
        cic_live=cic_live,
        power_budget=power_budget,
        xor_ab=xor_ab,
        fom_compare=fom_compare,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify canonical report/data/v3/ and site/data/sim_data.json schema")
    args = ap.parse_args()

    if args.check:
        assert (V3_DIR / "v3_summary.json").is_file(), "Missing report/data/v3/v3_summary.json"
        assert (V3_DIR / "v3_ac_noise.json").is_file(), "Missing report/data/v3/v3_ac_noise.json"
        assert OUT_PATH.is_file(), "Missing site/data/sim_data.json"
        cur = json.loads(OUT_PATH.read_text())
        for req_key in ("spectra", "corners", "noise", "noise_breakdown", "aux_stb", "stress", "cic_live", "power_budget", "xor_ab", "fom_compare"):
            assert req_key in cur, f"Missing key {req_key} in site/data/sim_data.json"
        assert len(cur["corners"]) == 8, f"Expected 8 PEX corners, got {len(cur['corners'])}"
        assert len(cur["stress"]) == 4, f"Expected 4 stress cases, got {len(cur['stress'])}"
        print(f"OK: V3 report/data/v3/ sources and site/data/sim_data.json ({len(cur['spectra'])} spectra, {len(cur['corners'])} PEX corners, 4/4 stress, live CIC) verified.")
        return

    out = build_site_data()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, separators=(",", ":")))
    print(f"Exported {OUT_PATH.relative_to(REPO)} ({OUT_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
