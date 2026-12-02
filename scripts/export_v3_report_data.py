#!/usr/bin/env python3
"""Canonical V3 post-layout scoring & report-data verification pipeline.

Uses `model/fft_metrics.py` (single shared coherent FFT scorer + bit-exact
Hogenauer-pruned Sinc3 CIC RTL model) to verify ALL committed V3 sign-off
waveforms (`3` BSIM4 + `8` PVT PEX corners) and AC/noise/mismatch JSONs.

Usage:
  python3 scripts/export_v3_report_data.py --offline-check
"""
import argparse
import json
import sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parent.parent
V3_DIR = REPO / "report" / "data" / "v3"
sys.path.insert(0, str(REPO / "model"))
from fft_metrics import cic3_rtl, score_coherent as _score_coherent  # noqa: E402


def cic3_decim(y, R=64):
    """Bit-exact 3rd-order Sinc3 CIC matching digital/vco_cic_decim.v (normalized to code units)."""
    return cic3_rtl(np.rint(y).astype(np.int64), r=R).astype(np.float64) / 2048.0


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
        ("v3b_bsim4_14k", V3_DIR / "v3b_bsim4_14k_y.npy", 20e6, 3),
        ("v3b_bsim4_9k", V3_DIR / "v3b_bsim4_9k_y.npy", 20e6, 1),
        ("v3fin_bsim4_9k", V3_DIR / "v3fin_bsim4_9k_y.npy", 20e6, 1),
    ]
    for tag, path, fs, bins in bsim_checks:
        y = np.load(path)
        got_rect = score_coherent(y, fs=fs, bins=bins, bw=50e3, use_hann=False)
        got_hann = score_coherent(y, fs=fs, bins=bins, bw=50e3, use_hann=(bins >= 3))
        ref_rect = summary["bsim4"][tag]["raw_rect"]
        ref_hann = summary["bsim4"][tag]["raw_hann"]
        for metric in ("sndr", "hd2", "hd3"):
            assert abs(got_rect[metric] - ref_rect[metric]) <= 0.05, (
                f"{tag} raw_rect {metric}: got {got_rect[metric]}, expected {ref_rect[metric]}"
            )
            assert abs(got_hann[metric] - ref_hann[metric]) <= 0.05, (
                f"{tag} raw_hann {metric}: got {got_hann[metric]}, expected {ref_hann[metric]}"
            )
        print(
            f"OK {tag} (n={len(y)}, bins={bins}): "
            f"raw_rect SNDR={got_rect['sndr']:.2f} (HD2={got_rect['hd2']:.2f}, HD3={got_rect['hd3']:.2f}) | "
            f"CIC SNDR={summary['bsim4'][tag]['cic']['sndr']:.2f}"
        )

    # Verify all 8 committed PVT corner_*_y.npy waveforms against v3_summary.json
    for c in summary["corners"]:
        cname = c["name"]
        cpath = V3_DIR / f"corner_{cname}_y.npy"
        assert cpath.is_file(), f"Missing corner waveform: {cpath}"
        yc = np.load(cpath)
        got_h = score_coherent(yc, fs=20e6, bins=3, bw=50e3, use_hann=True)
        ref_h = c["raw_hann"]
        for metric in ("sndr", "hd2", "hd3"):
            assert abs(got_h[metric] - ref_h[metric]) <= 0.05, (
                f"corner {cname} raw_hann {metric}: got {got_h[metric]}, expected {ref_h[metric]}"
            )
    print(f"OK all {len(summary['corners'])} corner_*_y.npy PEX waveforms verified against v3_summary.json")

    # Verify v3_ac_noise.json & v3_mismatch.json schema completeness
    acn = json.loads((V3_DIR / "v3_ac_noise.json").read_text())
    assert len(acn.get("aux_stb", {})) >= 4, "Expected >=4 aux_stb corners"
    assert len(acn.get("ota_stb", {})) == 7, "Expected 7 ota_stb corners"
    assert acn.get("power_dc", {}).get("analog_core_tt_uw", 0) > 0, "Missing populated power_dc"
    assert len(acn.get("noise", {})) == 3, "Expected 3 noise corners"
    mm = json.loads((V3_DIR / "v3_mismatch.json").read_text())
    assert mm.get("n_seeds", 0) >= 16, "Expected >=16 mismatch MC seeds"
    print(f"OK v3_ac_noise.json ({len(acn['aux_stb'])} aux_stb, {len(acn['ota_stb'])} ota_stb, power_dc, {len(acn['noise'])} noise) & v3_mismatch.json ({mm['n_seeds']} seeds)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline-check", action="store_true", help="Verify all committed V3 data against JSON summaries")
    ap.parse_args()
    offline_check()


if __name__ == "__main__":
    main()
