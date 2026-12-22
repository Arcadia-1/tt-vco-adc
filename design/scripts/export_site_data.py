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

DESIGN = Path(__file__).resolve().parent.parent
REPO = DESIGN.parent
DATA_DIR = REPO / "report" / "data"
SIGN_DIR = DATA_DIR / "v3"
OUT_PATH = REPO / "site" / "data" / "sim_data.json"
INDEX_HTML = REPO / "site" / "index.html"
REPORT_HTML = REPO / "site" / "report.html"
VERIF_MD = REPO / "docs" / "VERIFICATION.md"
INFO_MD = REPO / "docs" / "info.md"
sys.path.insert(0, str(DESIGN / "model"))
from fft_metrics import compute_fom, compute_psd_dbc, score_coherent  # noqa: E402


def build_psd_and_metrics(sig_y, fs=20e6, bins=3, bw=50e3, use_hann=False):
    """Compute canonical peak-normalized PSD curve AND same-source SNDR/SNR/HD2/HD3.

    Uses `model/fft_metrics.py:compute_psd_dbc` (unified `1e-16` floor). For Hann-windowed
    traces (`use_hann=True`), the two `-6.02 dBc` fundamental main-lobe skirt bins at
    `bins +- 1` are omitted from plotted points while ALL other bins retain their exact,
    unmodified single-bin Hann PSD values (never pasted from badge scalars).
    """
    y = np.asarray(sig_y, dtype=np.float64)
    m = len(y)
    win_mode = "hann3" if (use_hann and bins >= 3) else "rect"
    sc = score_coherent(y, fs=fs, bins=bins, bw=bw, window=win_mode)
    window_name = "hann" if win_mode == "hann3" else "rect"
    f_hz, dbc = compute_psd_dbc(y, fs=fs, bins=bins, window=win_mode, floor_pwr=1e-16)
    f_khz = f_hz / 1e3
    # dbc is 0-indexed starting at FFT bin 1 (so bin `b` is at index `b - 1`)
    omit = set()
    if win_mode == "hann3":
        # Omit only the synthetic -6.02 dBc fundamental carrier skirts; keep all noise/harmonic bins authentic
        omit.update([bins - 2, bins])  # 0-based indices for FFT bins (bins-1) and (bins+1)
    keep_n = min(len(f_khz), 35)
    keep = [i for i in range(0, keep_n) if i not in omit]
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
    xskew = sign_acn["xor_skew"]
    xor_ab = dict(
        xor1=dict(
            se_hd2=round(float(b_xor1["se_p"]["hd2"]), 1),
            diff_hd2=round(float(b_xor1["cic"]["hd2"]), 1),
            raw_hd2=round(float(b_xor1["area_diff"]["hd2"]), 1),
            skew_ps=round(float(xskew["xor1"]["skew_prop_ps"]), 1),
            sndr=round(float(b_xor1["cic"]["sndr"]), 1),
        ),
        xor4=dict(
            se_hd2=round(float(b_xor4["se_p"]["hd2"]), 1),
            diff_hd2=round(float(b_xor4["cic"]["hd2"]), 1),
            raw_hd2=round(float(b_xor4["area_diff"]["hd2"]), 1),
            skew_ps=round(float(xskew["xor4"]["skew_prop_ps"]), 1),
            sndr=round(float(b_xor4["cic"]["sndr"]), 1),
        ),
    )

    # Combined SNDR_real & canonical FoM via model/fft_metrics.py:compute_fom()
    sndr_pex = float(sign_sum["bsim4"]["v3b_bsim4_9k"]["cic"]["sndr"])
    snr_th = float(sign_acn["noise"]["v3_tt"]["full_snr_db"])
    dr_nom = float(sign_acn["noise"]["v3_tt"]["full_dr_db"])
    dr_msa = float(amp_sweep["msa_dr_db"]) if amp_sweep else dr_nom - 1.5

    def make_fom(stage, p_uw):
        f = compute_fom(sndr_pex, snr_th, dr_nom, dr_msa, p_uw, bw_hz=50e3)
        return dict(stage=stage, **{k: f[k] for k in ("sndr_real", "fom_s", "fom_dr", "fom_dr_msa", "fom_w", "power_uw")})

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
    # 1. Verify plotted spectrum curve peaks match annotated HD2/HD3 for ALL traces (rect AND Hann, #79)
    for k, sp in cur["spectra"].items():
        assert "source" in sp and "cic_sndr" in sp, f"Spectrum {k} missing explicit source / cic_sndr"
        b = sp["bins"]
        df_khz = (sp["fs_mhz"] * 1e3) / sp["n_fft"]

        def at_bin(bin_idx):
            target_f = bin_idx * df_khz
            best_i = min(range(len(sp["f_khz"])), key=lambda i: abs(sp["f_khz"][i] - target_f))
            assert abs(sp["f_khz"][best_i] - target_f) < 0.05, f"Spectrum {k}: missing bin {bin_idx} ({target_f:.3f} kHz)"
            return sp["dbc"][best_i]

        assert abs(at_bin(b) - 0.0) <= 0.05, f"Spectrum {k}: fundamental peak != 0.0 dBc ({at_bin(b)})"
        if sp["source"] == "raw_hann":
            # Ensure -6.02 dBc carrier skirts are omitted and independently verify 3-bin-group
            # harmonic power reconstructed from the untouched single-bin Hann PSD matches badges (#110)
            for skirt_b in (b - 1, b + 1):
                target_f = skirt_b * df_khz
                assert all(abs(f - target_f) > 0.05 for f in sp["f_khz"]), (
                    f"Spectrum {k}: unremoved Hann carrier skirt at bin {skirt_b}"
                )
            def hann3_group_dbc(center_b):
                # Fundamental 3-bin coherent Hann sum = 1 + 2*(0.5)^2 = 1.5x center-bin power
                p = sum(10.0 ** (at_bin(j) / 10.0) for j in (center_b - 1, center_b, center_b + 1)) / 1.5
                return 10.0 * math.log10(p)
            grp_hd2 = hann3_group_dbc(2 * b)
            grp_hd3 = hann3_group_dbc(3 * b)
            assert abs(grp_hd2 - sp["hd2"]) <= 0.15, (
                f"Spectrum {k}: reconstructed Hann 3-bin HD2 ({grp_hd2:.2f}) != badge ({sp['hd2']})"
            )
            assert abs(grp_hd3 - sp["hd3"]) <= 0.15, (
                f"Spectrum {k}: reconstructed Hann 3-bin HD3 ({grp_hd3:.2f}) != badge ({sp['hd3']})"
            )
        else:
            curve_hd2 = at_bin(2 * b)
            curve_hd3 = at_bin(3 * b)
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

    # 3. Verify published FoM numbers across HTML & docs match canonical sim_data.json (#83)
    f_ana, f_core, f_cic = cur["fom_compare"]
    expected_fom_s_cic = f"{f_cic['fom_s']:.1f}"
    expected_fom_w_core = str(f_core["fom_w"])
    expected_fom_w_cic = str(f_cic["fom_w"])
    for doc_path in (INDEX_HTML, REPORT_HTML, VERIF_MD, INFO_MD):
        if not doc_path.is_file():
            continue
        txt = doc_path.read_text()
        assert expected_fom_s_cic in txt, f"{doc_path.name} missing canonical full-chip FoM_S {expected_fom_s_cic} dB"
        assert expected_fom_w_core in txt, f"{doc_path.name} missing canonical ADC FoM_W {expected_fom_w_core} fJ/step"
        if doc_path != INDEX_HTML:
            assert expected_fom_w_cic in txt, f"{doc_path.name} missing canonical full-chip FoM_W {expected_fom_w_cic} fJ/step"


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
