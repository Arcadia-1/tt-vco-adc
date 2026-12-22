#!/usr/bin/env python3
"""Run a V3-matched behavioral SNDR vs. input-amplitude sweep (fs=20 MHz, BW=50 kHz).

Quantifies:
  - Nominal full-scale differential swing: +-0.604 V (code +-3.5 around 3.5 -> 0/7 rail bounds)
  - Actual Maximum Stable Amplitude (MSA): highest input level before quantizer saturation
  - Both nominal-FS DR (85.0 dB with 23.9 uVrms input noise) and linear MSA-referenced DR

Saves canonical results to `report/data/v3/v3_amp_sweep.json`.
"""
import argparse
import json
import sys
from pathlib import Path
import numpy as np

DESIGN = Path(__file__).resolve().parent.parent
REPO = DESIGN.parent
sys.path.insert(0, str(DESIGN / "model"))
from fft_metrics import score_coherent  # noqa: E402
from vco_adc_model import ring_phase_word  # noqa: E402

FS = 20e6
BW = 50e3
N_ST = 7
N_FFT = 1 << 16  # 65,536 samples -> df = 305.18 Hz, 163 bins in 50 kHz
BINS = 47        # fin = 14.343 kHz (HD2 = 28.69 kHz, HD3 = 43.03 kHz, all strictly in-band)
VIN_FS_DIFF = 0.604  # +-0.302 V/side -> +-0.604 V differential nominal full scale
NOISE_UV_DIFF = 23.9  # BSIM4 + thermal integrated input-referred noise (100 Hz - 50 kHz)


def run_diff_v3(dbfs, n=N_FFT, bins=BINS, include_noise=True, seed=7):
    """Pseudo-differential V3 loop matching fs=20 MHz, OSR=200, nominal FS=+-0.604 V diff."""
    rng = np.random.default_rng(seed)
    amp = 10.0 ** (dbfs / 20.0)  # normalized to nominal full scale (code excursion +-3.5)
    fin = FS * bins / n
    f0 = FS * 0.25
    # V3 physical loop gain: a1 = 0.22, kv = 0.26 -> clean 2nd-order shaping, matches PEX swing
    kv, a1, td, sub = 0.26, 0.22, 0.5, 4
    # Calibrate per-half input-referred white noise so differential in-band SNR at 0 dBFS = 85.0 dB
    # (23.9 uVrms differential noise vs 0.604/sqrt(2) Vrms nominal differential full scale).
    osr = FS / (2.0 * BW)
    sig_u_side = (NOISE_UV_DIFF * 1e-6 / VIN_FS_DIFF) * np.sqrt(2.0 * osr) * (N_ST / 2.0)

    def run_half(sign, s_seed):
        hrng = np.random.default_rng(s_seed)
        phi, x = hrng.uniform(), 0.0
        w_prev = ring_phase_word(np.array([phi]), N_ST)[0]
        b_old = np.full(N_ST, 0.5)
        b_new = np.full(N_ST, 0.5)
        y = np.empty(n)
        for k in range(n):
            nk = hrng.normal(0.0, sig_u_side) if include_noise else 0.0
            for s in range(sub):
                t = (k + s / sub) / FS
                u = sign * amp * (N_ST / 2.0) * np.sin(2.0 * np.pi * fin * t) + nk
                dac = (b_old if s / sub < td else b_new).sum()
                x += (a1 / sub) * (u + N_ST / 2.0 - dac)
                # Active clamp limits ring frequency strictly below 0.75*fs (15 MHz)
                f_inst = np.clip(f0 + kv * FS * x, 0.02 * FS, 0.73 * FS)
                phi += f_inst / FS / sub
            w_cur = ring_phase_word(np.array([phi]), N_ST)[0]
            bk = (w_cur ^ w_prev).astype(float)
            y[k] = bk.sum()
            w_prev = w_cur
            b_old, b_new = b_new, bk
        return y

    yp = run_half(-1.0, seed)
    yn = run_half(+1.0, seed + 100)
    return yn - yp, yp, yn, fin


def score_blackman(y, fs=FS, bins=BINS, bw=BW):
    return score_coherent(y, fs=fs, bins=bins, bw=bw, window="blackman")["sndr"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Verify committed v3_amp_sweep.json matches exact regeneration")
    args = ap.parse_args()

    levels = [-40.0, -30.0, -20.0, -12.0, -9.0, -6.0, -4.0, -3.0, -2.0, -1.5, -1.0, -0.5, 0.0]
    rows = []
    for lv in levels:
        yd, yp, yn, fin = run_diff_v3(lv, include_noise=True)
        sndr_db = score_blackman(yd)
        sat_frac = float(((yp <= 0) | (yp >= 7) | (yn <= 0) | (yn >= 7)).mean())
        rows.append(dict(
            dbfs=lv,
            vin_peak_diff_v=round(VIN_FS_DIFF * (10.0 ** (lv / 20.0)), 4),
            sndr_db=round(sndr_db, 2),
            y_min=int(min(yp.min(), yn.min())),
            y_max=int(max(yp.max(), yn.max())),
            sat_pct=round(sat_frac * 100.0, 3),
        ))
        if not args.check:
            print(f"  {lv:+5.1f} dBFS ({rows[-1]['vin_peak_diff_v']:.3f} Vpk): SNDR={sndr_db:5.2f} dB  "
                  f"code=[{rows[-1]['y_min']},{rows[-1]['y_max']}]  sat={rows[-1]['sat_pct']:.3f}%")

    peak_row = max(rows, key=lambda r: r["sndr_db"])
    # MSA = highest input level before overload collapse (within 1.5 dB of peak SNDR)
    stable_rows = [r for r in rows if r["sndr_db"] >= peak_row["sndr_db"] - 1.5]
    msa_row = max(stable_rows, key=lambda r: r["dbfs"])
    zero_sat_rows = [r for r in rows if r["sat_pct"] == 0.0]
    linear_nosat_dbfs = max(r["dbfs"] for r in zero_sat_rows) if zero_sat_rows else -6.0
    dr_nom = round(float(20.0 * np.log10((VIN_FS_DIFF / np.sqrt(2.0)) / (NOISE_UV_DIFF * 1e-6))), 2)
    dr_msa = round(float(dr_nom + msa_row["dbfs"]), 2)

    out = dict(
        fs_mhz=FS / 1e6,
        bw_khz=BW / 1e3,
        n_fft=N_FFT,
        fin_khz=round(FS * BINS / N_FFT / 1e3, 3),
        nominal_fs_diff_v=VIN_FS_DIFF,
        noise_uv_diff=NOISE_UV_DIFF,
        nominal_dr_db=dr_nom,
        msa_dbfs=msa_row["dbfs"],
        msa_diff_v=msa_row["vin_peak_diff_v"],
        msa_dr_db=dr_msa,
        zero_sat_max_dbfs=linear_nosat_dbfs,
        peak_sndr_db=peak_row["sndr_db"],
        peak_dbfs=peak_row["dbfs"],
        sweep=rows,
    )
    out_path = REPO / "report" / "data" / "v3" / "v3_amp_sweep.json"
    if args.check:
        cur = json.loads(out_path.read_text())
        assert cur == out, f"{out_path} is out of date with scripts/run_amp_sweep.py; re-run without --check"
        print(f"OK: {out_path} matches exact regeneration across {len(rows)} levels (MSA={msa_row['dbfs']} dBFS, peak={peak_row['sndr_db']} dB)")
        return
    out_path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"Wrote {out_path} (nom DR={dr_nom} dB, MSA={msa_row['dbfs']} dBFS -> linear DR={dr_msa} dB, peak={peak_row['sndr_db']} dB @ {peak_row['dbfs']} dBFS)")


if __name__ == "__main__":
    main()
