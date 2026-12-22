#!/usr/bin/env python3
"""Canonical V3 post-layout scoring & report-data verification pipeline.

Uses `model/fft_metrics.py` (single shared coherent FFT scorer + bit-exact
Hogenauer-pruned Sinc3 CIC RTL model) to verify ALL 17 committed V3 sign-off
waveforms (3 BSIM4 diff + 6 BSIM4 single-ended `_yp`/`_yn` + 8 PVT PEX corners)
and all AC/noise/power/mismatch JSON invariants.

Usage:
  python3 scripts/export_v3_report_data.py --offline-check
"""
import argparse
import json
import sys
from pathlib import Path
import numpy as np

DESIGN = Path(__file__).resolve().parent.parent
REPO = DESIGN.parent
V3_DIR = REPO / "report" / "data" / "v3"
sys.path.insert(0, str(DESIGN / "model"))
from fft_metrics import cic3_rtl, score_coherent as _score_coherent  # noqa: E402

SIGNOFF_CORNERS = [
    "tt_27_1v80",
    "ff_m20_1v80",
    "ss_85_1v80",
    "sf_27_1v80",
    "fs_27_1v80",
    "fs_ll_27_1v80",
    "ss_85_1v62",
    "ff_m20_1v98",
]


def score_coherent(sig_y, fs, bins, bw=50e3, use_hann=False):
    """Wrapper over canonical model/fft_metrics.py:score_coherent."""
    win = "hann3" if (use_hann and bins >= 3) else "rect"
    res = _score_coherent(sig_y, fs=fs, bins=bins, bw=bw, window=win)
    return dict(
        sndr=round(res["sndr"], 2),
        snr=round(res["snr"], 2),
        hd2=round(res["hd2"], 2),
        hd3=round(res["hd3"], 2),
        dc=round(float(np.mean(sig_y)), 4),
    )


def offline_check():
    summary = json.loads((V3_DIR / "v3_summary.json").read_text())
    bsim_checks = [
        ("v3b_bsim4_14k", 20e6, 3),
        ("v3b_bsim4_9k", 20e6, 1),
        ("v3fin_bsim4_9k", 20e6, 1),
    ]
    checked_npys = set()
    for tag, fs, bins in bsim_checks:
        p_y = V3_DIR / f"{tag}_y.npy"
        p_yp = V3_DIR / f"{tag}_yp.npy"
        p_yn = V3_DIR / f"{tag}_yn.npy"
        y = np.load(p_y)
        yp = np.load(p_yp)
        yn = np.load(p_yn)
        checked_npys.update([p_y.name, p_yp.name, p_yn.name])

        assert np.allclose(yn - yp, y, atol=1e-5), f"{tag}: yn - yp != y"
        got_rect = score_coherent(y, fs=fs, bins=bins, bw=50e3, use_hann=False)
        got_hann = score_coherent(y, fs=fs, bins=bins, bw=50e3, use_hann=(bins >= 3))
        ref_rect = summary["bsim4"][tag]["raw_rect"]
        ref_hann = summary["bsim4"][tag]["raw_hann"]
        for metric in ("sndr", "snr", "hd2", "hd3"):
            assert abs(got_rect[metric] - ref_rect[metric]) <= 0.05, (
                f"{tag} raw_rect {metric}: got {got_rect[metric]}, expected {ref_rect[metric]}"
            )
            assert abs(got_hann[metric] - ref_hann[metric]) <= 0.05, (
                f"{tag} raw_hann {metric}: got {got_hann[metric]}, expected {ref_hann[metric]}"
            )

        # Verify single-ended se_p / se_n directly from committed _yp.npy / _yn.npy
        got_sep = score_coherent(-yp, fs=fs, bins=bins, bw=50e3, use_hann=False)
        got_sen = score_coherent(yn, fs=fs, bins=bins, bw=50e3, use_hann=False)
        for se_key, got_se in (("se_p", got_sep), ("se_n", got_sen)):
            ref_se = summary["bsim4"][tag][se_key]
            for metric in ("sndr", "hd2", "hd3"):
                assert abs(got_se[metric] - ref_se[metric]) <= 0.05, (
                    f"{tag} {se_key} {metric}: got {got_se[metric]}, expected {ref_se[metric]}"
                )

        # Exercise bit-exact cic3_rtl() on periodic-settled tiling of the BSIM4 stream
        # (full pre-settled ngspice streams are longer; periodic tiling verifies CIC passband stability)
        y_tiled = np.tile(np.rint(y).astype(np.int64), 3)
        pcm = cic3_rtl(y_tiled, r=64)[-len(y) // 64 :]
        assert len(pcm) == len(y) // 64 and np.max(np.abs(pcm)) < 16384, f"{tag}: CIC output out of range"

        print(
            f"OK {tag} (n={len(y)}, bins={bins}): "
            f"raw_rect SNDR={got_rect['sndr']:.2f} (HD2={got_rect['hd2']:.2f}, HD3={got_rect['hd3']:.2f}), "
            f"se_p/n HD2={got_sep['hd2']:.2f}/{got_sen['hd2']:.2f} | "
            f"published CIC SNDR={summary['bsim4'][tag]['cic']['sndr']:.2f}"
        )

    # Verify all 8 committed PVT corner_*_y.npy waveforms against v3_summary.json
    corner_names = [c["name"] for c in summary["corners"]]
    assert corner_names == SIGNOFF_CORNERS, f"Unexpected corner order: {corner_names}"
    for c in summary["corners"]:
        cname = c["name"]
        cpath = V3_DIR / f"corner_{cname}_y.npy"
        assert cpath.is_file(), f"Missing corner waveform: {cpath}"
        checked_npys.add(cpath.name)
        yc = np.load(cpath)
        got_h = score_coherent(yc, fs=20e6, bins=3, bw=50e3, use_hann=True)
        ref_h = c["raw_hann"]
        for metric in ("sndr", "snr", "hd2", "hd3"):
            assert abs(got_h[metric] - ref_h[metric]) <= 0.05, (
                f"corner {cname} raw_hann {metric}: got {got_h[metric]}, expected {ref_h[metric]}"
            )

    all_npys = {p.name for p in V3_DIR.glob("*.npy")}
    assert all_npys == checked_npys, f"Unchecked .npy files in {V3_DIR}: {sorted(all_npys - checked_npys)}"
    print(f"OK all {len(checked_npys)}/17 committed V3 .npy waveforms verified against v3_summary.json")

    # Verify v3_ac_noise.json: exact 8 sign-off corners in both aux_stb & ota_stb, reconciled power_dc, xor_skew
    acn = json.loads((V3_DIR / "v3_ac_noise.json").read_text())
    assert set(acn.get("aux_stb", {}).keys()) == set(SIGNOFF_CORNERS), (
        f"aux_stb corners mismatch: {sorted(acn.get('aux_stb', {}).keys())}"
    )
    # Verify actual aux_stb Bode arrays are genuine gain/phase curves across all 8 corners (#99)
    aux_a0s = set()
    for cname, entry in acn["aux_stb"].items():
        fm, mg, ph = entry.get("f_mhz", []), entry.get("mag_db", []), entry.get("ph_deg", [])
        assert len(fm) == len(mg) == len(ph) and len(fm) >= 100, f"aux_stb {cname}: short Bode arrays ({len(fm)})"
        assert abs(mg[0] - entry["a0_db"]) <= 1.0, (
            f"aux_stb {cname}: mag_db[0]={mg[0]} disagrees with a0_db={entry['a0_db']}"
        )
        assert min(ph) < -20.0 and max(ph) <= 10.0, f"aux_stb {cname}: corrupt ph_deg range [{min(ph)}, {max(ph)}]"
        aux_a0s.add(mg[0])
    assert len(aux_a0s) >= 4, f"aux_stb mag_db[0] lacks corner variation: {aux_a0s}"
    assert set(acn.get("ota_stb", {}).keys()) == set(SIGNOFF_CORNERS), (
        f"ota_stb corners mismatch: {sorted(acn.get('ota_stb', {}).keys())}"
    )
    pdc = acn.get("power_dc", {})
    block_sum = pdc["ibias_ua"] + 2.0 * (
        pdc["iota_half_ua"]
        + pdc["iaux_half_ua"]
        + pdc["isub_half_ua"]
        + pdc["im1_half_ua"]
        + pdc["imir_half_ua"]
        + pdc["iring_half_ua"]
    )
    reconciled = block_sum + pdc["pex_dyn_residual_ua"]
    assert abs(reconciled - pdc["analog_core_tt_ua"]) <= 0.05, (
        f"power_dc reconciliation mismatch: {reconciled:.2f} vs {pdc['analog_core_tt_ua']:.2f} uA"
    )
    assert "xor1" in acn.get("xor_skew", {}) and "xor4" in acn.get("xor_skew", {}), "Missing xor_skew measurement"
    assert len(acn.get("noise", {})) == 3, "Expected 3 noise corners"

    # Recompute v3_mismatch.json summary stats directly from committed MC runs
    mm = json.loads((V3_DIR / "v3_mismatch.json").read_text())
    runs = mm.get("runs", [])
    assert len(runs) == mm.get("n_seeds") and len(runs) >= 24, f"Unexpected mismatch MC seed count: {len(runs)}"
    gm_std = round(float(np.std([r["gm_mm_pct"] for r in runs])), 3)
    ioff_std = round(float(np.std([r["iP_mid_ua"] - r["iN_mid_ua"] for r in runs])), 3)
    hd2_med = round(float(np.median([r["est_diff_hd2_dbc"] for r in runs])), 2)
    hd2_p95 = round(float(np.percentile([r["est_diff_hd2_dbc"] for r in runs], 95)), 2)
    assert abs(gm_std - mm["gm_mm_std_pct"]) <= 0.005, f"gm_mm_std_pct mismatch: {gm_std} vs {mm['gm_mm_std_pct']}"
    assert abs(ioff_std - mm["i_mid_offset_std_ua"]) <= 0.005
    assert abs(hd2_med - mm["est_diff_hd2_median_dbc"]) <= 0.05
    assert abs(hd2_p95 - mm["est_diff_hd2_p95_dbc"]) <= 0.05
    print(
        f"OK v3_ac_noise.json (8 aux_stb, 8 ota_stb, reconciled power_dc={reconciled:.2f} uA, xor_skew, 3 noise) "
        f"& v3_mismatch.json ({len(runs)} seeds recomputed: gm_std={gm_std}%, HD2 med/p95={hd2_med}/{hd2_p95} dBc)"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline-check", action="store_true", help="Verify all committed V3 data against JSON summaries")
    ap.parse_args()
    offline_check()


if __name__ == "__main__":
    main()
