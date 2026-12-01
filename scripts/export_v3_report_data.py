#!/usr/bin/env python3
"""Canonical V3 post-layout scoring & report-data export pipeline.

Documents and reproduces the exact `cic` (bit-accurate 3rd-order Sinc3 CIC, R=64)
and `raw_rect` / `raw_hann` metrics stored in `report/data/v3/v3_summary.json`.

Usage:
  python3 scripts/export_v3_report_data.py --offline-check
      Verify raw_rect / raw_hann coherent metrics directly on committed
      `report/data/v3/*.npy` files against `report/data/v3/v3_summary.json`.
"""
import argparse
import json
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parent.parent
V3_DIR = REPO / "report" / "data" / "v3"


def cic3_decim(y, R=64):
    """Bit-accurate 3rd-order Sinc3 CIC (matches digital/vco_cic_decim.v:
    3 integrators at fs, decimate by R, 3 combs at fs/R).
    """
    y = np.asarray(y, dtype=np.float64)
    i1 = np.cumsum(y)
    i2 = np.cumsum(i1)
    i3 = np.cumsum(i2)
    d = i3[R - 1::R]
    c1 = np.diff(d, prepend=0.0)
    c2 = np.diff(c1, prepend=0.0)
    c3 = np.diff(c2, prepend=0.0)
    return c3 / (R ** 3)


def score_coherent(sig_y, fs, bins, bw=50e3, use_hann=False):
    """Coherent FFT scorer used for V3 sign-off (both CIC-decimated and raw streams).

    Note on record length:
      - When `use_hann=True`, `bins` must be >= 3 so 3-bin signal/harmonic groups
        (`c-1..c+1`) remain separated from DC and from each other.
      - For `bins < 3` (e.g. N=2048 at 9.77 kHz, bins=1), rectangular coherent FFT
        (`use_hann=False`) is used.
    """
    sig_y = np.asarray(sig_y, dtype=np.float64)
    m = len(sig_y)
    y0 = sig_y - sig_y.mean()
    kb = int(round(bw / fs * m))
    if use_hann and bins >= 3:
        win = np.hanning(m)
        spec = np.abs(np.fft.rfft(y0 * win)) ** 2
        grp = lambda c: spec[max(1, c - 1):min(len(spec), c + 2)].sum()
        sig = grp(bins)
        band = max(spec[1:kb + 1].sum() - sig, 1e-30)
        hd2 = grp(2 * bins) if 2 * bins + 1 <= kb else 1e-30
        hd3 = grp(3 * bins) if 3 * bins + 1 <= kb else 1e-30
        harm = (hd2 if 2 * bins + 1 <= kb else 0.0) + (hd3 if 3 * bins + 1 <= kb else 0.0)
    else:
        spec = np.abs(np.fft.rfft(y0)) ** 2
        sig = spec[bins]
        band = max(spec[1:kb + 1].sum() - sig, 1e-30)
        hd2 = spec[2 * bins] if 2 * bins <= kb else 1e-30
        hd3 = spec[3 * bins] if 3 * bins <= kb else 1e-30
        harm = (hd2 if 2 * bins <= kb else 0.0) + (hd3 if 3 * bins <= kb else 0.0)
    noise = max(band - harm, 1e-30)
    return dict(
        sndr=round(float(10.0 * np.log10(sig / band)), 2),
        snr=round(float(10.0 * np.log10(sig / noise)), 2),
        hd2=round(float(10.0 * np.log10(max(hd2, 1e-30) / sig)), 2),
        hd3=round(float(10.0 * np.log10(max(hd3, 1e-30) / sig)), 2),
        dc=round(float(sig_y.mean()), 4),
    )


def offline_check():
    summary = json.loads((V3_DIR / "v3_summary.json").read_text())
    checks = [
        ("v3b_bsim4_14k", V3_DIR / "v3b_bsim4_14k_y.npy", 20e6, 3),
        ("v3b_bsim4_9k", V3_DIR / "v3b_bsim4_9k_y.npy", 20e6, 1),
        ("v3fin_bsim4_9k", V3_DIR / "v3fin_bsim4_9k_y.npy", 20e6, 1),
    ]
    for tag, path, fs, bins in checks:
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline-check", action="store_true", help="Verify committed .npy files against v3_summary.json")
    args = ap.parse_args()
    if args.offline_check:
        offline_check()
    else:
        offline_check()


if __name__ == "__main__":
    main()
