"""Canonical FFT metrics and bit-exact RTL CIC3 model for tt_um_arcadia1_vco_adc.

Shared across behavioral modeling (model/), ngspice harnesses (sim/), report/site
exporters (scripts/, report/), and CI regression checks so all SNDR/SNR/HD2/HD3
and CIC calculations follow one audited definition.
"""
from __future__ import annotations

import math
import numpy as np


def score_coherent(
    y: np.ndarray,
    fs: float,
    bins: int,
    bw: float = 50e3,
    window: str = "auto",
) -> dict[str, float]:
    """Score a coherent single-tone record at FFT bin `bins` within `[0, bw]`.

    Parameters
    ----------
    y : array_like
        Real-valued time-domain sequence of length N.
    fs : float
        Sample rate in Hz.
    bins : int
        Coherent fundamental bin index k = round(fin * N / fs) >= 1.
    bw : float
        Signal bandwidth upper edge in Hz (default 50 kHz).
    window : {"auto", "rect", "hann3", "hann5", "blackman"}
        Spectral window / main-lobe integration width:
          - "rect":     unwindowed coherent 1-bin signal & harmonics
          - "hann3":    Hann window, 3-bin group [c-1..c+1] (requires k >= 2)
          - "hann5":    Hann window, 5-bin group [c-2..c+2] (requires k >= 5)
          - "blackman": Blackman window, 7-bin group [c-3..c+3] (requires k >= 5)
          - "auto":     selects hann5 if k>=5 & non-overlapping, hann3 if k>=3
                        and >=2 non-signal bins remain in band, else rect.

    Returns
    -------
    dict with keys: sndr, snr, hd2, hd3 (dB / dBc), amp (rms-scaled tone mag),
    window_used, k, kb. Out-of-band tones or harmonics return NaN (never bogus
    +300 dB or -300 dBc clamps).
    """
    y = np.asarray(y, dtype=np.float64)
    n = len(y)
    k = int(bins)
    kb = int(math.floor(bw / fs * n + 1e-9))

    nan_res = dict(
        sndr=float("nan"),
        snr=float("nan"),
        hd2=float("nan"),
        hd3=float("nan"),
        amp=float("nan"),
        k=k,
        kb=kb,
        window_used="invalid",
    )
    if n < 8 or k < 1 or kb < 1 or k > kb:
        return nan_res

    mode = window.lower()
    if mode == "auto":
        if k >= 5 and (2 * k - 2) > (k + 2) and (kb - (k + 2)) >= 2:
            mode = "hann5"
        elif k >= 3 and (kb - (k + 1)) >= 2:
            mode = "hann3"
        else:
            mode = "rect"

    y0 = y - float(np.mean(y))
    if mode == "rect":
        spec = np.abs(np.fft.rfft(y0)) ** 2
        half_w = 0
        dc_end = 0
    elif mode == "hann3":
        w = np.hanning(n)
        spec = np.abs(np.fft.rfft(y0 * w)) ** 2
        half_w = 1
        dc_end = 0
    elif mode == "hann5":
        w = np.hanning(n)
        spec = np.abs(np.fft.rfft(y0 * w)) ** 2
        half_w = 2
        dc_end = 1
    elif mode == "hann7":
        # 7-bin Hann group (kin-3..kin+3, dc_end=0) matching original vco_adc_model.py:sndr()
        w = np.hanning(n)
        spec = np.abs(np.fft.rfft(y0 * w)) ** 2
        half_w = 3
        dc_end = 0
    elif mode == "blackman":
        w = np.blackman(n)
        spec = np.abs(np.fft.rfft(y0 * w)) ** 2
        half_w = 3
        dc_end = 3
    else:
        raise ValueError(f"Unsupported window mode: {window!r}")

    if k - half_w <= dc_end or k + half_w > kb:
        # Requested window overlaps DC or exceeds band edge; fall back to rect if possible
        if mode != "rect" and window == "auto":
            return score_coherent(y, fs, k, bw=bw, window="rect")
        return {**nan_res, "window_used": mode}

    def grp(c: int, hw: int = half_w) -> float:
        lo = max(dc_end + 1, c - hw)
        hi = min(len(spec) - 1, c + hw)
        return float(spec[lo : hi + 1].sum())

    sig = grp(k)
    inband_total = float(spec[dc_end + 1 : kb + 1].sum())
    band_nd = inband_total - sig
    # Relative float64 rounding floor (-240 dBc): cleanly above IEEE-754 FFT residue (~-310..-335 dBc)
    # and >100 dB below any physical/BSIM4/24-bit noise or harmonic floor (#73, #103).
    eps_pwr = 1e-24 * sig
    if sig <= 0.0 or band_nd <= eps_pwr:
        return {**nan_res, "amp": float(math.sqrt(max(sig, 0.0))), "window_used": mode}

    # Harmonics: only scored when strictly inside [dc_end+1, kb] and non-overlapping fundamental
    hd2_in = (2 * k + half_w <= kb) and (2 * k - half_w > k + half_w)
    if not hd2_in and mode == "hann3" and k == 2 and 2 * k <= kb:
        # At k=2, 2k-1=3 overlaps fundamental skirt k+1=3; use center bin only
        hd2_pwr = float(spec[2 * k])
        hd2_in = True
    else:
        hd2_pwr = grp(2 * k) if hd2_in else float("nan")

    hd3_in = (3 * k + half_w <= kb) and (3 * k - half_w > (2 * k + half_w if hd2_in else k + half_w))
    hd3_pwr = grp(3 * k) if hd3_in else float("nan")

    harm = (hd2_pwr if hd2_in else 0.0) + (hd3_pwr if hd3_in else 0.0)
    noise = band_nd - harm
    snr_db = float(10.0 * math.log10(sig / noise)) if noise > eps_pwr else float("nan")
    hd2_db = (
        float(10.0 * math.log10(hd2_pwr / sig))
        if (hd2_in and hd2_pwr > eps_pwr)
        else float("nan")
    )
    hd3_db = (
        float(10.0 * math.log10(hd3_pwr / sig))
        if (hd3_in and hd3_pwr > eps_pwr)
        else float("nan")
    )

    return dict(
        sndr=float(10.0 * math.log10(sig / band_nd)),
        snr=snr_db,
        hd2=hd2_db,
        hd3=hd3_db,
        amp=float(math.sqrt(sig)),
        k=k,
        kb=kb,
        window_used=mode,
    )


def score_free_tone(
    y: np.ndarray,
    fs: float,
    bw: float = 50e3,
    window: str = "blackman",
) -> tuple[float, dict[str, float]]:
    """Locate the strongest in-band tone and score it via `score_coherent`.

    Used for bench / raw captures where the input tone frequency is not fixed
    a priori. Falls back cleanly to `window="auto"` when a short record cannot
    accommodate a 7-bin Blackman main lobe inside `[0, bw]`.
    """
    y = np.asarray(y, dtype=np.float64)
    n = len(y)
    if n < 8:
        return float("nan"), score_coherent(y, fs, 1, bw=bw, window="rect")
    kb = int(math.floor(bw / fs * n + 1e-9))
    if kb < 1:
        return float("nan"), score_coherent(y, fs, 1, bw=bw, window="rect")

    y0 = y - float(np.mean(y))
    # Locate tone using Blackman window when record is long enough, else unwindowed
    if window == "blackman" and kb >= 8:
        spec = np.abs(np.fft.rfft(y0 * np.blackman(n))) ** 2
        k = 4 + int(np.argmax(spec[4 : kb + 1]))
        res = score_coherent(y, fs, k, bw=bw, window="blackman")
        if math.isfinite(res["sndr"]):
            return float(k * fs / n), res

    spec_r = np.abs(np.fft.rfft(y0)) ** 2
    k = 1 + int(np.argmax(spec_r[1 : kb + 1]))
    res = score_coherent(y, fs, k, bw=bw, window="auto")
    return float(k * fs / n), res


def compute_psd_dbc(
    y: np.ndarray,
    fs: float,
    bins: int,
    window: str = "rect",
    floor_pwr: float = 1e-16,
) -> tuple[np.ndarray, np.ndarray]:
    """Canonical normalized single-sided PSD (f_hz, dbc) with unified floor.

    Both `rect` and `hann` normalize to the fundamental power `spec[bins]` so
    the carrier peaks at `0.0 dBc`, floored uniformly at `floor_pwr` (`1e-16`
    = `-160 dBc`). Returns `(f_hz, dbc)` starting at bin 1 (DC omitted).
    """
    y = np.asarray(y, dtype=np.float64)
    n = len(y)
    y0 = y - float(np.mean(y))
    w_mode = window.lower()
    if w_mode in ("hann", "hann3", "hann5"):
        w = np.hanning(n)
    elif w_mode == "blackman":
        w = np.blackman(n)
    elif w_mode == "rect":
        w = np.ones(n, dtype=np.float64)
    else:
        raise ValueError(f"Unsupported PSD window: {window!r}")
    spec = np.abs(np.fft.rfft(y0 * w)) ** 2
    f_hz = np.fft.rfftfreq(n, 1.0 / fs)
    ref_peak = float(spec[bins])
    if ref_peak <= 0.0:
        return f_hz[1:], np.full(len(f_hz) - 1, float("nan"), dtype=np.float64)
    dbc = 10.0 * np.log10(np.maximum(spec[1:] / ref_peak, floor_pwr))
    return f_hz[1:], dbc


def compute_fom(
    sndr_pex_db: float,
    snr_th_db: float,
    dr_nom_db: float,
    dr_msa_db: float,
    power_uw: float,
    bw_hz: float = 50e3,
) -> dict[str, float]:
    """Single canonical Schreier & Walden FoM calculation shared by site, report, and docs.

    Uses exact IEEE ENOB constants `(SNDR - 1.7609126) / 6.0205999` on unrounded
    combined `SNDR_real = -10*log10(10^(-SNDR_PEX/10) + 10^(-SNR_th/10))`.
    """
    sndr_real = -10.0 * math.log10(10.0 ** (-sndr_pex_db / 10.0) + 10.0 ** (-snr_th_db / 10.0))
    enob_real = (sndr_real - 1.7609125905568124) / 6.020599913279624
    p_w = power_uw * 1e-6
    return dict(
        sndr_real=round(sndr_real, 1),
        enob_real=round(enob_real, 2),
        fom_s=round(sndr_real + 10.0 * math.log10(bw_hz / p_w), 1),
        fom_dr=round(dr_nom_db + 10.0 * math.log10(bw_hz / p_w), 1),
        fom_dr_msa=round(dr_msa_db + 10.0 * math.log10(bw_hz / p_w), 1),
        fom_w=int(round(p_w / (2.0 * bw_hz * (2.0 ** enob_real)) * 1e15)),
        power_uw=power_uw,
    )


def cic3_rtl(y_diff: np.ndarray, r: int = 64) -> np.ndarray:
    """Bit-exact model of digital/vco_cic_decim.v (Hogenauer-pruned Sinc3 CIC, R=64).

    Exact register widths and truncation shifts from RTL:
      - i1: 22-bit wrapping accumulator  (i1 <= i1 + sign_extend(y_diff))
      - i2: 22-bit wrapping accumulator  (i2 <= i2 + i1)
      - i3: 19-bit wrapping accumulator  (i3 <= i3 + i2[21:3])
      - time-shared 16-bit 3-stage comb on i3[18:3] at cnt == 0, 1, 2
      - output pcm_reg <= sub_y[15:1] (15-bit two's-complement signed integer)

    Returns int32 array of signed 15-bit PCM outputs (one per R=64 input clocks,
    matching the values latched into pcm_reg at cnt == 2).
    """
    if r != 64:
        raise ValueError("RTL model is specialized for R=64 (cnt[5:0])")
    yd = np.asarray(y_diff, dtype=np.int64)
    m22 = (1 << 22) - 1
    m19 = (1 << 19) - 1
    m16 = (1 << 16) - 1

    cnt = 0
    i1 = 0
    i2 = 0
    i3 = 0
    d1 = 0
    d2 = 0
    d3 = 0
    acc = 0
    out: list[int] = []

    for sample in yd:
        # Combinational comb path evaluated on pre-edge state (Verilog non-blocking semantics)
        i3_top = (i3 >> 3) & m16
        if cnt == 0:
            sub_a, sub_b = i3_top, d1
        elif cnt == 1:
            sub_a, sub_b = acc, d2
        else:
            sub_a, sub_b = acc, d3
        sub_y = (sub_a - sub_b) & m16

        # Non-blocking register updates on posedge clk
        next_cnt = (cnt + 1) & 0x3F
        next_i1 = (i1 + int(sample)) & m22
        next_i2 = (i2 + i1) & m22
        next_i3 = (i3 + ((i2 >> 3) & m19)) & m19

        if cnt == 0:
            d1 = i3_top
            acc = sub_y
        elif cnt == 1:
            d2 = acc
            acc = sub_y
        elif cnt == 2:
            d3 = acc
            pcm15 = (sub_y >> 1) & 0x7FFF
            if pcm15 & 0x4000:
                pcm15 -= 0x8000
            out.append(pcm15)

        cnt, i1, i2, i3 = next_cnt, next_i1, next_i2, next_i3

    return np.asarray(out, dtype=np.int32)
