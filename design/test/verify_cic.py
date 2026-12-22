#!/usr/bin/env python3
"""Bit-exact RTL vs PnR vs Python verification for vco_cic_decim + pinout & CIC truncation audit.

Checks:
  1. Verilator --lint-only -Wall on digital/vco_cic_decim.v (required unless --allow-skip-sim)
  2. Icarus Verilog simulation of digital/vco_cic_decim.v (RTL) and
     digital/macro/vco_cic_decim_pnr.v (gate-level PnR netlist) on real V3 BSIM4
     modulator data (report/data/v3/v3b_bsim4_14k_y.npy)
  3. 0.0 LSB bit-exact identity across RTL, PnR, and model/fft_metrics.py:cic3_rtl()
  4. CIC truncation noise decomposition on a 65536-sample 2nd-order DSM stream:
     verifies wideband AC (0.781 LSB rms) / total incl. -0.25 LSB floor bias (0.820 LSB rms),
     and 0-50 kHz in-band (0.141 LSB rms, 97.2 dB SQNR @ FS=+-14336),
     decomposed into un-shaped white output-stage sub_y[15:1] LSB drop (0.135 LSB rms) vs.
     Hogenauer i2/i3 pruning (0.048 LSB rms; 7.8x variance ratio, weakly correlated rho=-0.053).
  5. Exact 16-pin raw-bypass pinout parity across info.yaml, layout/ff_plan.json, and
     verify/tt_um_arcadia1_vco_adc_lvs.v (parsing every obufP*/obufN*/monP/monN and dffP*/dffN*).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import numpy as np

DESIGN = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPO = os.path.dirname(DESIGN)
sys.path.insert(0, os.path.join(DESIGN, "model"))
from fft_metrics import cic3_rtl  # noqa: E402


def encode_unary(val: int) -> int:
    """Map integer in [0, 7] to a 7-bit word with popcount == val."""
    return (1 << val) - 1


def split_ydiff(yd: int) -> tuple[int, int]:
    """Map y_diff in [-7, +7] to (yp, yn) in [0, 7]^2 with yn - yp == yd."""
    if yd >= 0:
        return 0, yd
    return -yd, 0


def run_iverilog_sim(dut_files: list[str], vec_path: str, n_vec: int, workdir: str, tag: str) -> np.ndarray:
    exe = os.path.join(workdir, f"sim_{tag}.vvp")
    out = os.path.join(workdir, f"out_{tag}.txt")
    cmd = [
        "iverilog", "-g2012", "-o", exe,
        os.path.join(DESIGN, "test/sky130_hd_behav.v"),
        os.path.join(DESIGN, "test/tb_vco_cic_decim.v"),
        *dut_files,
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    r = subprocess.run(
        ["vvp", exe, f"+VEC={vec_path}", f"+OUT={out}", f"+N={n_vec}"],
        check=True, capture_output=True, text=True,
    )
    assert "PASS:" in r.stdout, f"{tag} TB failed:\n{r.stdout}\n{r.stderr}"
    return np.loadtxt(out, dtype=np.int32)


def check_pinout_parity() -> None:
    plan = json.loads(open(os.path.join(DESIGN, "layout/ff_plan.json")).read())
    info = open(os.path.join(REPO, "info.yaml")).read()

    # Expected silicon mapping from layout/ff_plan.json + layout/gen_layout.py
    expected_uo = {7: "MONP"}
    expected_uio = {0: "MONN"}
    for name, ph in plan["phase"].items():
        if name == "buf":
            continue
        slot = plan["slot"][name]
        expected_uo[7 - slot] = f"PHP{ph}"
        expected_uio[slot] = f"PHN{ph}"

    for pin_idx, sym in sorted(expected_uo.items()):
        m = re.search(rf"^\s*uo\[{pin_idx}\]:\s*\"[^\"]*/\s*(\w+)", info, re.M)
        assert m and m.group(1) == sym, f"info.yaml uo[{pin_idx}] mismatch: expected {sym}, got {m.group(1) if m else None}"
    for pin_idx, sym in sorted(expected_uio.items()):
        m = re.search(rf"^\s*uio\[{pin_idx}\]:\s*\"[^\"]*/\s*(\w+)", info, re.M)
        assert m and m.group(1) == sym, f"info.yaml uio[{pin_idx}] mismatch: expected {sym}, got {m.group(1) if m else None}"

    # Parse verify/tt_um_arcadia1_vco_adc_lvs.v for exact 16-pin raw_p/raw_n mapping
    lvs_v = open(os.path.join(DESIGN, "verify/tt_um_arcadia1_vco_adc_lvs.v")).read()
    assert ".rst_n(rst_n)" in lvs_v, "verify/tt_um_arcadia1_vco_adc_lvs.v missing .rst_n(rst_n) on vco_core"

    # Map qiP*/qiN* -> phP*/phN* from dfxtp_1 dffP*/dffN* instances
    qi_to_ph: dict[str, str] = {}
    for m in re.finditer(
        r"sky130_fd_sc_hd__dfxtp_1\s+dff([PN]\d+)\s*\([^;]*\.D\((ph[PN]\d+)\)[^;]*\.Q\((qi[PN]\d+)\)",
        lvs_v,
    ):
        qi_to_ph[m.group(3)] = m.group(2)

    lvs_uo: dict[int, str] = {}
    lvs_uio: dict[int, str] = {}
    for m in re.finditer(
        r"sky130_fd_sc_hd__buf_4\s+(obuf[PN]\d+|mon[PN])\s*\([^;]*\.A\((\w+)\)[^;]*\.X\((raw_[pn])\[(\d+)\]\)",
        lvs_v,
    ):
        inst, src_net, bus, idx_s = m.groups()
        idx = int(idx_s)
        if inst == "monP":
            sym = "MONP"
        elif inst == "monN":
            sym = "MONN"
        else:
            ph = qi_to_ph[src_net]
            sym = "PHP" + ph[3:] if ph.startswith("phP") else "PHN" + ph[3:]
        if bus == "raw_p":
            lvs_uo[idx] = sym
        else:
            lvs_uio[idx] = sym

    assert lvs_uo == expected_uo, f"LVS raw_p mismatch: lvs={lvs_uo} vs expected={expected_uo}"
    assert lvs_uio == expected_uio, f"LVS raw_n mismatch: lvs={lvs_uio} vs expected={expected_uio}"
    print("PASS: 16-pin raw-bypass parity (info.yaml == layout/ff_plan.json == verify/tt_um_arcadia1_vco_adc_lvs.v)")


def check_hogenauer_sqnr() -> None:
    """Verify exact wideband, in-band, and decomposed (Hogenauer vs output-LSB) CIC truncation noise."""
    fs = 20e6
    r = 64
    n = 65536
    t = np.arange(n) / fs
    fin = 48 * fs / n  # 14.6484375 kHz coherent
    # 2nd-order DSM generating integer y_diff in [-7, +7] at nominal full scale (~+-6.92)
    u = 6.5 * np.sin(2 * np.pi * fin * t)
    s1 = s2 = 0.0
    yd = np.empty(n, dtype=np.int64)
    for i in range(n):
        s1 += u[i] - (yd[i - 1] if i > 0 else 0)
        s2 += s1 - (yd[i - 1] if i > 0 else 0)
        q = int(np.clip(np.round(s2), -7, 7))
        yd[i] = q

    pcm_rtl = cic3_rtl(yd, r=r).astype(np.float64)

    # Exact unpruned integer CIC reference AND intermediate i2/i3-only pruned reference (before [15:1] drop)
    y_i1 = np.zeros(n + 1, dtype=np.int64)
    y_i2 = np.zeros(n + 1, dtype=np.int64)
    y_i3 = np.zeros(n + 1, dtype=np.int64)
    for idx in range(n):
        y_i1[idx + 1] = y_i1[idx] + yd[idx]
        y_i2[idx + 1] = y_i2[idx] + y_i1[idx]
        y_i3[idx + 1] = y_i3[idx] + y_i2[idx]
    dec = y_i3[0:n:r]
    c3 = np.diff(np.diff(np.diff(dec, prepend=0), prepend=0), prepend=0)
    pcm_ideal = c3 / 128.0

    # Hogenauer i2/i3 pruning only (keep exact 16-bit comb output divided by 2.0, without floor [15:1] drop)
    m22, m19, m16 = (1 << 22) - 1, (1 << 19) - 1, (1 << 16) - 1
    cnt = i1 = i2 = i3 = d1 = d2 = d3 = acc = 0
    pcm_no_out_drop = []
    for sample in yd:
        i3_top = (i3 >> 3) & m16
        sub_a, sub_b = (i3_top, d1) if cnt == 0 else ((acc, d2) if cnt == 1 else (acc, d3))
        sub_y = (sub_a - sub_b) & m16
        n_cnt = (cnt + 1) & 0x3F
        n_i1 = (i1 + int(sample)) & m22
        n_i2 = (i2 + i1) & m22
        n_i3 = (i3 + ((i2 >> 3) & m19)) & m19
        if cnt == 0:
            d1, acc = i3_top, sub_y
        elif cnt == 1:
            d2, acc = acc, sub_y
        elif cnt == 2:
            d3 = acc
            signed16 = sub_y - 0x10000 if (sub_y & 0x8000) else sub_y
            pcm_no_out_drop.append(signed16 / 2.0)
        cnt, i1, i2, i3 = n_cnt, n_i1, n_i2, n_i3
    pcm_hog_only = np.asarray(pcm_no_out_drop, dtype=np.float64)

    err_tot = (pcm_rtl - pcm_ideal)[6:]
    err_hog = (pcm_hog_only - pcm_ideal)[6:]
    err_out = (pcm_rtl - pcm_hog_only)[6:]  # exact un-shaped sub_y[15:1] LSB drop in {0, -0.5}

    wb_ac_rms = float(np.std(err_tot))
    wb_tot_rms = float(np.sqrt(np.mean(err_tot ** 2)))
    dc_bias = float(np.mean(err_tot))

    fout = fs / r
    freqs = np.fft.rfftfreq(len(err_tot), 1.0 / fout)
    ib_mask = (freqs > 0) & (freqs <= 50e3)

    def ib_rms_of(e: np.ndarray) -> float:
        sp = np.abs(np.fft.rfft(e - e.mean())) ** 2
        return float(np.sqrt(2.0 * sp[ib_mask].sum() / (len(e) ** 2)))

    ib_rms = ib_rms_of(err_tot)
    ib_hog = ib_rms_of(err_hog)
    ib_out = ib_rms_of(err_out)
    sqnr_fs_ib = 20.0 * np.log10((14336.0 / np.sqrt(2.0)) / ib_rms)

    # Tight assertions (+-0.02 LSB / +-0.5 dB) matching measured Hogenauer + output-LSB truncation
    assert 0.761 < wb_ac_rms < 0.801, f"Unexpected wideband AC truncation rms: {wb_ac_rms:.3f} LSB"
    assert 0.800 < wb_tot_rms < 0.840, f"Unexpected wideband total truncation rms: {wb_tot_rms:.3f} LSB"
    assert -0.270 < dc_bias < -0.230, f"Unexpected floor-truncation DC bias: {dc_bias:.3f} LSB"
    assert 0.121 < ib_rms < 0.161, f"Unexpected 0-50 kHz total truncation rms: {ib_rms:.3f} LSB"
    assert 0.038 < ib_hog < 0.058, f"Unexpected 0-50 kHz Hogenauer i2/i3 rms: {ib_hog:.3f} LSB"
    assert 0.115 < ib_out < 0.155, f"Unexpected 0-50 kHz output-LSB drop rms: {ib_out:.3f} LSB"
    assert 96.7 < sqnr_fs_ib < 97.7, f"Unexpected 0-50 kHz SQNR: {sqnr_fs_ib:.2f} dB"
    # Note: err_out and err_hog are weakly negatively correlated (rho ~= -0.053), so their variances
    # are NOT strictly additive (ib_out^2/ib_rms^2 = 91.7%, ib_hog^2/ib_rms^2 = 11.8%, sum = 103.5%).
    rho_ib = (ib_rms ** 2 - ib_out ** 2 - ib_hog ** 2) / (2.0 * ib_out * ib_hog)
    var_ratio = (ib_out ** 2) / (ib_hog ** 2)
    print(
        f"PASS: CIC truncation noise: WB AC={wb_ac_rms:.3f} LSB (total w/ {dc_bias:+.2f} DC bias={wb_tot_rms:.3f} LSB), "
        f"0-50kHz={ib_rms:.3f} LSB rms (SQNR={sqnr_fs_ib:.1f} dB @ FS=+-14336; "
        f"output [15:1] drop={ib_out:.3f} LSB vs Hogenauer i2/i3={ib_hog:.3f} LSB, "
        f"{var_ratio:.1f}x variance ratio, rho={rho_ib:+.3f})"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-skip-sim", action="store_true", help="Allow skipping verilator/iverilog when uninstalled")
    args = ap.parse_args()

    check_pinout_parity()
    check_hogenauer_sqnr()

    if shutil.which("verilator"):
        r = subprocess.run(
            [
                "verilator", "--lint-only", "-Wall", "--top-module", "vco_cic_decim",
                "-Wno-DECLFILENAME", "-Wno-UNUSED", "-Wno-WIDTHEXPAND",
                os.path.join(DESIGN, "test/sky130_hd_behav.v"),
                os.path.join(DESIGN, "digital/vco_cic_decim.v"),
            ],
            capture_output=True, text=True,
        )
        assert r.returncode == 0, f"verilator lint failed:\n{r.stdout}\n{r.stderr}"
        print("PASS: verilator --lint-only -Wall on digital/vco_cic_decim.v")
    elif args.allow_skip_sim:
        print("SKIP: verilator not installed (--allow-skip-sim)")
    else:
        raise RuntimeError("verilator is required (install verilator or pass --allow-skip-sim)")

    if not shutil.which("iverilog"):
        if args.allow_skip_sim:
            print("SKIP: iverilog not installed (--allow-skip-sim)")
            return
        raise RuntimeError("iverilog is required (install iverilog or pass --allow-skip-sim)")

    y_bsim4 = np.load(os.path.join(REPO, "report/data/v3/v3b_bsim4_14k_y.npy"))
    yd = np.clip(np.rint(y_bsim4).astype(np.int64), -7, 7)

    with tempfile.TemporaryDirectory() as td:
        vec_path = os.path.join(td, "stim.hex")
        with open(vec_path, "w") as f:
            for val in yd:
                yp, yn = split_ydiff(int(val))
                word = (encode_unary(yn) << 8) | encode_unary(yp)
                f.write(f"{word:04x}\n")

        rtl_pcm = run_iverilog_sim([os.path.join(DESIGN, "digital/vco_cic_decim.v")], vec_path, len(yd), td, "rtl")
        pnr_pcm = run_iverilog_sim([os.path.join(DESIGN, "digital/macro/vco_cic_decim_pnr.v")], vec_path, len(yd), td, "pnr")
        py_pcm = cic3_rtl(yd, r=64)

        assert len(rtl_pcm) == len(pnr_pcm) == len(py_pcm), (
            f"Length mismatch: rtl={len(rtl_pcm)} pnr={len(pnr_pcm)} py={len(py_pcm)}"
        )
        max_rtl_pnr = int(np.max(np.abs(rtl_pcm - pnr_pcm)))
        max_rtl_py = int(np.max(np.abs(rtl_pcm - py_pcm)))
        assert max_rtl_pnr == 0, f"RTL vs PnR mismatch: max_err={max_rtl_pnr} LSB"
        assert max_rtl_py == 0, f"RTL vs Python cic3_rtl mismatch: max_err={max_rtl_py} LSB"
        print(f"PASS: 0.0 LSB bit-exact identity across RTL, PnR gate-level, and Python cic3_rtl() ({len(rtl_pcm)} PCM frames)")


if __name__ == "__main__":
    main()
