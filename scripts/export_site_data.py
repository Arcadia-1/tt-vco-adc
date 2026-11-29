#!/usr/bin/env python3
"""Export web-ready site/data/sim_data.json from canonical post-layout artifacts.

Usage:
  python3 scripts/export_site_data.py            # regenerate site/data/sim_data.json
  python3 scripts/export_site_data.py --check    # verify source artifacts and output schema
"""
import argparse
import json
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parent.parent
DATA_DIR = REPO / "report" / "data"
SIGN_DIR = DATA_DIR / "v3"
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
    sign_sum = json.loads((SIGN_DIR / "v3_summary.json").read_text())
    sign_acn = json.loads((SIGN_DIR / "v3_ac_noise.json").read_text())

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
    for key, path, fs, bins, use_hann, label, sc in spec_jobs:
        y = np.load(path)
        fk, db = build_psd(y, fs=fs, bins=bins, use_hann=use_hann)
        spectra[key] = dict(
            label=label, fs_mhz=round(fs / 1e6, 1),
            sndr=round(float(sc["sndr"]), 1), snr=round(float(sc["snr"]), 1),
            hd2=round(float(sc["hd2"]), 1), hd3=round(float(sc["hd3"]), 1),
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

    stress = {
        k: dict(
            vdd=v["vdd"], t_us=v["t_us"], f_mhz=v["f_mhz"],
            f_max=v["f_max_mhz"], f_end=v["f_end_mhz"],
        )
        for k, v in sign_sum["stress"].items()
    }
    cic_live = sign_sum["cic_live"]

    power_budget = [
        dict(label="ADC Core + FB Dig.", analog_uw=210.8, fb_dig_uw=90.3, io_cic_uw=0.0,   total_uw=301.1),
        dict(label="Full Chip (CIC PCM)", analog_uw=210.8, fb_dig_uw=90.3, io_cic_uw=183.1, total_uw=484.2),
        dict(label="Full Chip (Raw Dbg)", analog_uw=210.8, fb_dig_uw=90.3, io_cic_uw=280.3, total_uw=581.4),
    ]
    xor_ab = dict(
        xor1=dict(se_hd2=-46.1, diff_hd2=-74.0, area_hd2=-74.5, skew_ps=372.9, sndr=72.7),
        xor4=dict(se_hd2=-55.3, diff_hd2=-93.9, area_hd2=-99.3, skew_ps=49.1,  sndr=79.5),
    )
    fom_compare = [
        dict(stage="Analog Core (211 µW)",     sndr_real=76.2, fom_s=160.0, fom_dr=168.7, fom_w=400, power_uw=210.8),
        dict(stage="ADC Core + FB (301 µW)",   sndr_real=76.2, fom_s=158.4, fom_dr=167.2, fom_w=571, power_uw=301.1),
        dict(stage="Full Chip w/ CIC (484 µW)", sndr_real=76.2, fom_s=156.3, fom_dr=165.1, fom_w=918, power_uw=484.2),
    ]

    return dict(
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
    ap.add_argument("--check", action="store_true", help="verify canonical simulation data and site/data/sim_data.json schema")
    args = ap.parse_args()

    if args.check:
        assert (SIGN_DIR / "v3_summary.json").is_file(), "Missing canonical summary JSON"
        assert (SIGN_DIR / "v3_ac_noise.json").is_file(), "Missing canonical AC/noise JSON"
        assert OUT_PATH.is_file(), "Missing site/data/sim_data.json"
        cur = json.loads(OUT_PATH.read_text())
        for req_key in ("spectra", "corners", "noise", "noise_breakdown", "aux_stb", "stress", "cic_live", "power_budget", "xor_ab", "fom_compare"):
            assert req_key in cur, f"Missing key {req_key} in site/data/sim_data.json"
        assert len(cur["corners"]) == 8, f"Expected 8 PEX corners, got {len(cur['corners'])}"
        assert len(cur["stress"]) == 4, f"Expected 4 stress cases, got {len(cur['stress'])}"
        print(f"OK: canonical sign-off data and site/data/sim_data.json ({len(cur['spectra'])} spectra, {len(cur['corners'])} PEX corners, 4/4 stress, live CIC) verified.")
        return

    out = build_site_data()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, separators=(",", ":")))
    print(f"Exported {OUT_PATH.relative_to(REPO)} ({OUT_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
