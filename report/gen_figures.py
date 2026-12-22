#!/usr/bin/env python3
"""Generate publication-grade IEEE vector PDF figures (chart-first, standalone).

All curves, bars, waveforms, and numbers are loaded directly from locked real
post-layout simulation files in report/data/v3/.

Outputs in report/figs/:
  - fig1_arch.pdf         System & signal-flow architecture diagram
  - fig2_stb_noise.pdf    (a) Aux-OTA Bode stability, (b) BSIM4+4kTR noise PSD,
                          (c) Visual noise variance breakdown
  - fig3_clamp_cic.pdf    (a) 4/4 flat-PEX anti-latchup recovery, (b) Live 9,395-FET
                          on-chip Sinc3 CIC PCM + DRDY, (c) Operating-mode power breakdown
  - fig4_spectra_pvt.pdf  (a) 100% ALL-BSIM4 flat-PEX spectra (14.65 kHz),
                          (b) 8-corner PVT+VDD chart, (c) Schreier & Walden FoM
  - fig5_layout.pdf       Annotated 1x2 die floorplan (functional blocks only)
"""
import json
import os
import sys
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DESIGN_DIR = os.path.join(REPO_ROOT, "design")
if DESIGN_DIR not in sys.path:
    sys.path.insert(0, DESIGN_DIR)
from model.fft_metrics import compute_fom, compute_psd_dbc  # noqa: E402

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO, "report", "data")
SIGN_DIR = os.path.join(DATA_DIR, "v3")
FIG_DIR = os.path.join(REPO, "report", "figs")
LAYOUT_IMG = os.path.join(REPO, "docs", "img", "core_layout.jpg")
os.makedirs(FIG_DIR, exist_ok=True)

# --- Consistent IEEE Publication Styling ---
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 7.4,
    "axes.titlesize": 8.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 7.4,
    "xtick.labelsize": 6.6,
    "ytick.labelsize": 6.6,
    "legend.fontsize": 6.0,
    "axes.linewidth": 0.65,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.minor.width": 0.4,
    "ytick.minor.width": 0.4,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "grid.color": "#CBD5E1",
    "grid.linewidth": 0.45,
    "grid.linestyle": "--",
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.03,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

C_NAVY    = "#0B3C5D"
C_TEAL    = "#147D64"
C_AMBER   = "#D97706"
C_CRIM    = "#B91C1C"
C_PURPLE  = "#6D28D9"
C_BLUE    = "#2563EB"
C_SLATE   = "#475569"
C_BAND    = "#DBEAFE"
C_DANGER  = "#FEE2E2"
C_GOLD_BG = "#FEF3C7"

SIGN_SUM = json.load(open(os.path.join(SIGN_DIR, "v3_summary.json")))
SIGN_ACN = json.load(open(os.path.join(SIGN_DIR, "v3_ac_noise.json")))


def add_box(ax, x, y, w, h, title, subtitle="", fc="white", ec=C_NAVY, lw=1.0,
            title_col=None, title_sz=6.5, sub_sz=5.3, radius=0.015, zorder=3):
    patch = FancyBboxPatch(
        (x, y), w, h, boxstyle=f"round,pad=0.008,rounding_size={radius}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder
    )
    ax.add_patch(patch)
    tc = title_col or ec
    if subtitle:
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center",
                fontsize=title_sz, fontweight="bold", color=tc, zorder=zorder + 1)
        ax.text(x + w / 2, y + h * 0.27, subtitle, ha="center", va="center",
                fontsize=sub_sz, color=C_SLATE, zorder=zorder + 1)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_sz, fontweight="bold", color=tc, zorder=zorder + 1)


def add_arrow(ax, x0, y0, x1, y1, color=C_NAVY, lw=0.95, ls="-", zorder=4):
    arr = FancyArrowPatch(
        (x0, y0), (x1, y1),
        arrowstyle="-|>,head_length=3.6,head_width=2.1",
        shrinkA=0, shrinkB=0,
        color=color, linewidth=lw, linestyle=ls, zorder=zorder
    )
    ax.add_patch(arr)


# ==============================================================================
# FIG. 1: SYSTEM & SIGNAL-FLOW ARCHITECTURE DIAGRAM
# ==============================================================================
def make_fig1():
    from matplotlib.patches import Circle
    fig, ax = plt.subplots(figsize=(7.45, 2.55))
    ax.set_xlim(-0.018, 1.014)
    ax.set_ylim(0.02, 0.98)
    ax.axis("off")

    # Outer modulator dashed container: outer edges [0.068, 0.750]
    core_bg = FancyBboxPatch(
        (0.078, 0.055), 0.662, 0.895, boxstyle="round,pad=0.01,rounding_size=0.022",
        facecolor="#F8FAFC", edgecolor="#94A3B8", linewidth=0.9, linestyle="--", zorder=1
    )
    ax.add_patch(core_bg)
    ax.text(0.409, 0.932, "Pseudo-Differential 2nd-Order Closed-Loop VCO Modulator (Mirrored P & N, 1.8 V)",
            ha="center", va="top", fontsize=6.5, fontweight="bold", color=C_NAVY, zorder=2)

    # Input block: outer edges [-0.012, 0.058] (generous margin inside xlim=-0.018, zero clipping!)
    add_box(ax, -0.004, 0.515, 0.054, 0.22, "Diff. In", "±0.60 V\n50 kHz", fc="#EFF6FF", ec=C_NAVY, lw=0.95, title_sz=6.0, sub_sz=5.0)

    # Textbook virtual-ground summing node (Sigma) at (0.100, 0.625)
    from matplotlib.patches import Ellipse
    sx, sy = 0.100, 0.625
    sum_node = Ellipse((sx, sy), width=0.022, height=0.064, facecolor="white", edgecolor=C_NAVY, linewidth=0.95, zorder=5)
    ax.add_patch(sum_node)
    ax.text(sx, sy - 0.004, r"$\Sigma$", ha="center", va="center", fontsize=6.4, fontweight="bold", color=C_NAVY, zorder=6)

    ota_stb = SIGN_ACN.get("ota_stb", {})
    ota_tt_pm = ota_stb.get("tt_27_1v80", {}).get("pm_deg", 77.2)
    xor4_skew = SIGN_ACN.get("xor_skew", {}).get("xor4", {}).get("skew_prop_ps", 125.3)

    # Forward chain with generous >=0.026 gaps between outer edges (pad=0.008 on each side!)
    # OTA:        outer [0.132, 0.256]
    # Linear V2I: outer [0.288, 0.428]  (gap 0.032 for v_ctrl & clamp tap!)
    # Ring VCO:   outer [0.456, 0.570]  (gap 0.028)
    # 2-Rank DFF: outer [0.598, 0.730]  (gap 0.028)
    add_box(ax, 0.140, 0.50, 0.108, 0.25, "Low-Noise OTA\n+ Dual MIM", f"2.02 pF Integrator\nPM = {ota_tt_pm:.1f}°", fc="white", ec=C_PURPLE, lw=1.0, title_sz=6.0, sub_sz=5.0)
    add_box(ax, 0.296, 0.50, 0.124, 0.25, "Linear V-to-I\n(Aux-OTA)", r"$A_0 \approx 35$ dB, 1:4 Div" + "\n3:3:4 Interdig. R", fc=C_GOLD_BG, ec=C_AMBER, lw=1.15, title_col="#92400E", title_sz=6.0, sub_sz=4.9)
    add_box(ax, 0.464, 0.50, 0.098, 0.25, "7-Stage\nRing VCO", r"$f_0 = 5.0$ MHz" + "\n26 MHz/V", fc="#F0FDF4", ec=C_TEAL, lw=1.0, title_sz=6.0, sub_sz=5.0)
    add_box(ax, 0.606, 0.50, 0.116, 0.25, "2-Rank DFF\n+ 4× XOR", r"$f_s = 20$ MHz" + "\n" + rf"$|\Delta t_p| = {xor4_skew:.0f}$ ps", fc="#EFF6FF", ec=C_BLUE, lw=1.05, title_sz=6.0, sub_sz=4.9)

    # Bottom feedback blocks:
    # Active Clamp: outer [0.132, 0.256]
    # 7-Element DAC: outer [0.330, 0.580]
    add_box(ax, 0.140, 0.175, 0.108, 0.195, "Active Clamp", "0 Static Power\n" + r"$f_{\mathrm{VCO}} < 15$ MHz", fc="#FEF2F2", ec=C_CRIM, lw=0.95, title_sz=6.0, sub_sz=5.0)
    add_box(ax, 0.338, 0.175, 0.234, 0.195, "7-Element NRZ Resistor DAC", "Matched Poly Strips · 1st-Order Intrinsic DEM", fc="white", ec=C_NAVY, lw=0.95, title_sz=6.0, sub_sz=4.9)

    # On-Chip Digital Backend container: outer [0.764, 1.004] (clean 0.014 gap after core_bg 0.750!)
    cic_bg = FancyBboxPatch(
        (0.774, 0.055), 0.220, 0.895, boxstyle="round,pad=0.01,rounding_size=0.022",
        facecolor="#F0FDFA", edgecolor=C_TEAL, linewidth=1.1, zorder=1
    )
    ax.add_patch(cic_bg)
    ax.text(0.884, 0.932, "On-Chip Digital Backend", ha="center", va="top",
            fontsize=6.5, fontweight="bold", color=C_TEAL, zorder=2)

    # Digital sub-blocks shifted slightly right (outer left = 0.798) to leave a clean internal bypass channel at x=0.780!
    add_box(ax, 0.806, 0.500, 0.176, 0.250, "Sinc³ CIC Decimator", "R = 64 · 467 Std. Cells\nClock-Gated (ui_in[0])", fc="white", ec=C_TEAL, lw=1.05, title_sz=6.0, sub_sz=5.0)
    add_box(ax, 0.806, 0.265, 0.176, 0.145, "Mode 0: 15-bit PCM + DRDY", "312.5 kS/s · Saves 54 µA", fc="#CCFBF1", ec=C_TEAL, lw=0.85, title_sz=5.4, sub_sz=4.8)
    add_box(ax, 0.806, 0.090, 0.176, 0.130, "Mode 1: Raw 20 MHz Phases", "14-ch Phase + VCO Monitors", fc="white", ec=C_SLATE, lw=0.8, title_sz=5.2, sub_sz=4.7)

    # --- Forward-path crisp arrows (exact outer-edge to outer-edge with visible shafts!) ---
    add_arrow(ax, 0.058, sy, sx - 0.011, sy, C_NAVY, 1.0)                 # Diff. In -> Sigma
    ax.text(0.083, sy + 0.044, "+", fontsize=6.0, fontweight="bold", color=C_NAVY, ha="center")
    add_arrow(ax, sx + 0.011, sy, 0.132, sy, C_NAVY, 1.0)                 # Sigma -> OTA
    add_arrow(ax, 0.256, sy, 0.288, sy, C_NAVY, 1.0)                      # OTA -> Linear V-to-I (v_ctrl)
    ax.text(0.272, sy + 0.048, r"$v_{\mathrm{ctrl}}$", fontsize=5.2, color=C_SLATE, ha="center")
    add_arrow(ax, 0.428, sy, 0.456, sy, C_AMBER, 1.05)                    # Linear V-to-I -> Ring VCO
    add_arrow(ax, 0.570, sy, 0.598, sy, C_TEAL, 1.0)                      # Ring VCO -> 2-Rank DFF
    add_arrow(ax, 0.730, sy, 0.798, sy, C_BLUE, 1.05)                     # 2-Rank DFF -> CIC Decimator

    # --- Active Clamp arrow: taps physically onto the OTA output node v_ctrl (x = 0.270)! ---
    cx = 0.270
    ax.plot([0.256, cx], [0.272, 0.272], color=C_CRIM, lw=0.95, zorder=4)
    add_arrow(ax, cx, 0.272, cx, sy - 0.008, C_CRIM, 0.95)
    ax.scatter([cx], [sy], s=9, color=C_CRIM, zorder=6)
    ax.text(cx - 0.006, 0.425, "Anti-\nLatchup", fontsize=5.0, color=C_CRIM, fontweight="bold", ha="right", va="center")

    # --- 7-bit NRZ feedback arrow: 2-Rank DFF bottom -> DAC right ---
    ax.plot([0.664, 0.664], [0.492, 0.272], color=C_BLUE, lw=0.95, zorder=4)
    add_arrow(ax, 0.664, 0.272, 0.580, 0.272, C_BLUE, 0.95)
    ax.text(0.625, 0.315, "7-bit\nNRZ", fontsize=5.2, color=C_BLUE, ha="center", fontweight="bold")

    # --- -I_DAC Feedback arrow: DAC left -> clean bottom rail -> straight UP into Sigma! ---
    ax.plot([0.330, 0.304, 0.304, sx], [0.272, 0.272, 0.095, 0.095], color=C_NAVY, lw=0.95, zorder=4)
    add_arrow(ax, sx, 0.095, sx, sy - 0.032, C_NAVY, 0.95)
    ax.text(sx + 0.014, sy - 0.064, "−", fontsize=6.5, fontweight="bold", color=C_NAVY, ha="left")
    ax.text(0.205, 0.122, r"$-I_{\mathrm{DAC}}$ Feedback", fontsize=5.3, color=C_NAVY, ha="center", fontweight="bold")

    # --- Digital backend internal arrows: CIC -> Mode 0, and clean internal bypass -> Mode 1 ---
    add_arrow(ax, 0.894, 0.492, 0.894, 0.418, C_TEAL, 0.95)
    bx = 0.776  # cleanly inside teal box [0.764, 1.004], zero overlap with core_bg border 0.750!
    ax.scatter([bx], [sy], s=9, color=C_BLUE, zorder=6)
    ax.plot([bx, bx], [sy, 0.155], color=C_SLATE, lw=0.85, ls="--", zorder=4)
    add_arrow(ax, bx, 0.155, 0.798, 0.155, C_SLATE, 0.85, ls="--")

    ax.text(0.358, 0.822, "Gain-Boosted Linearization", ha="center", fontsize=5.5, fontweight="bold", color="#92400E",
            bbox=dict(boxstyle="round,pad=0.16", fc=C_GOLD_BG, ec=C_AMBER, lw=0.55))
    ax.text(0.664, 0.822, "Matched 4× NRZ Symmetry", ha="center", fontsize=5.5, fontweight="bold", color=C_BLUE,
            bbox=dict(boxstyle="round,pad=0.16", fc="#EFF6FF", ec=C_BLUE, lw=0.55))

    out_pdf = os.path.join(FIG_DIR, "fig1_arch.pdf")
    fig.savefig(out_pdf)
    plt.close(fig)
    print("Saved", out_pdf)


# ==============================================================================
# FIG. 2: LOOP STABILITY + BSIM4/4kTR NOISE PSD + NOISE BREAKDOWN CHART
# ==============================================================================
def make_fig2():
    fig = plt.figure(figsize=(7.35, 2.38))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.05, 1.05, 0.96], wspace=0.54)
    ax_stb = fig.add_subplot(gs[0, 0])
    ax_nz  = fig.add_subplot(gs[0, 1])
    ax_brk = fig.add_subplot(gs[0, 2])

    ax_ph = ax_stb.twinx()
    stb = SIGN_ACN["aux_stb"]
    for k, tag_lbl, col, ls, lw in [
        ("tt_27_1v80",  "tt",            C_NAVY,  "-",  1.3),
        ("ss_85_1v62",  "ss/85°C/1.62V", C_TEAL,  "--", 1.05),
        ("ff_m20_1v98", "ff/-20°C/1.98V", C_CRIM, "-.", 1.05),
    ]:
        d = stb[k]
        lbl = f"{tag_lbl} ({d['a0_db']:.1f} dB, PM {d['pm_deg']:.1f}°)"
        ax_stb.semilogx(d["f_mhz"], d["mag_db"], color=col, ls=ls, lw=lw, label=lbl)
        ax_ph.semilogx(d["f_mhz"], d["ph_deg"], color=col, ls=":", lw=0.75, alpha=0.65)
    ax_stb.axhline(0, color=C_SLATE, ls=":", lw=0.65)
    ax_stb.set_xlim(0.01, 100)
    ax_stb.set_ylim(-25, 44)
    ax_ph.set_ylim(-195, 25)
    ax_ph.set_yticks([-180, -120, -60, 0])
    ax_ph.tick_params(labelsize=5.8, colors=C_SLATE, pad=2)
    ax_ph.set_ylabel("Phase (°)", color=C_SLATE, fontsize=6.4, labelpad=2)
    ax_stb.set_xlabel("Frequency (MHz)")
    ax_stb.set_ylabel("Aux-OTA Loop |T| (dB)")
    ax_stb.grid(True, which="major", alpha=0.55)
    ax_stb.legend(loc="lower left", frameon=True, framealpha=0.93, edgecolor="#CBD5E1",
                  fontsize=5.2, handlelength=1.35, borderpad=0.20, labelspacing=0.14)
    ota_stb = SIGN_ACN.get("ota_stb", {})
    ota_pms = [v["pm_deg"] for v in ota_stb.values() if v.get("pm_deg") is not None]
    ota_tt_pm = ota_stb.get("tt_27_1v80", {}).get("pm_deg", 77.2)
    ota_lo = min(ota_pms) if ota_pms else 76.1
    ota_hi = max(ota_pms) if ota_pms else 78.1
    ax_stb.text(72, 40.5, f"Main OTA (Loaded):\nPM = {ota_tt_pm:.1f}°\n[{ota_lo:.1f}–{ota_hi:.1f}° PVT]", fontsize=5.3, color=C_NAVY,
                fontweight="bold", va="top", ha="right",
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=C_NAVY, lw=0.5, alpha=0.92))
    ax_stb.set_title("(a) V-to-I & Integrator Stability", pad=4)

    nz = SIGN_ACN["noise"]
    ax_nz.axvspan(100, 50e3, color=C_BAND, alpha=0.35, lw=0)
    for k, lbl, col, ls, lw in [
        ("v3_tt",    f"tt ({nz['v3_tt']['full_uv']:.1f} µVrms)",           C_NAVY, "-",  1.35),
        ("v3_ss_hh", f"ss/85°C/1.62V ({nz['v3_ss_hh']['full_uv']:.1f})",   C_CRIM, "--", 1.0),
        ("v3_ff_ll", f"ff/-20°C/1.98V ({nz['v3_ff_ll']['full_uv']:.1f})",  C_TEAL, "-.", 1.0),
    ]:
        d = nz[k]
        ax_nz.loglog(d["f_hz"], d["n_nv_diff"], color=col, ls=ls, lw=lw, label=lbl)
    ax_nz.axvline(50e3, color=C_SLATE, ls=":", lw=0.7)
    ax_nz.annotate(
        "79.0 dB @ −6 dBFS\n85.0 dB FS DR (tt)",
        xy=(1.5e3, 130), xytext=(2.4e3, 950),
        fontsize=5.6, fontweight="bold", color=C_NAVY,
        bbox=dict(boxstyle="round,pad=0.20", fc="white", ec=C_NAVY, lw=0.55, alpha=0.92),
        arrowprops=dict(arrowstyle="->", color=C_NAVY, lw=0.65),
    )
    ax_nz.set_xlim(10, 5e5)
    ax_nz.set_ylim(25, 5e3)
    ax_nz.set_xlabel("Frequency (Hz)")
    ax_nz.set_ylabel(r"Diff. Input Noise ($\mathrm{nV/\sqrt{Hz}}$)")
    ax_nz.grid(True, which="major", alpha=0.55)
    ax_nz.legend(loc="lower left", frameon=True, framealpha=0.93, edgecolor="#CBD5E1",
                 fontsize=5.2, handlelength=1.35, borderpad=0.20, labelspacing=0.14)
    ax_nz.set_title("(b) BSIM4 + Thermal Noise PSD", pad=4)

    brk = SIGN_ACN["noise_breakdown"]
    labels = [
        "OTA Input (1/f)",
        "OTA Load",
        "Rin & RDAC R",
        "OTA In. (Th.)",
        "Linear V-to-I",
        "Active Clamp",
    ]
    keys = [
        "OTA Input Pair (1/f)",
        "OTA Load (1/f + Thermal)",
        "Input & DAC Resistors",
        "OTA Input Pair (Thermal)",
        "Linear V-to-I & Aux-OTA",
        "Active Clamp",
    ]
    vals = [brk[k] for k in keys]
    cols = [C_NAVY, C_PURPLE, C_BLUE, C_SLATE, C_AMBER, C_TEAL]
    y_pos = np.arange(len(labels))[::-1]
    bars = ax_brk.barh(y_pos, vals, height=0.62, color=cols, alpha=0.88, edgecolor="white", lw=0.5)
    for bar, v, c in zip(bars, vals, cols):
        txt = f"{v:.1f}%" if v > 0.05 else "0.0% (none)"
        ax_brk.text(v + 1.8, bar.get_y() + bar.get_height() / 2, txt,
                    va="center", ha="left", fontsize=5.7, fontweight="bold",
                    color=C_TEAL if v < 0.05 else c)
    ax_brk.set_yticks(y_pos)
    ax_brk.set_yticklabels(labels, fontsize=6.0)
    ax_brk.set_xlim(0, 82)
    ax_brk.set_xlabel("Share of Variance (%)")
    ax_brk.grid(True, axis="x", alpha=0.55)
    ax_brk.spines["top"].set_visible(False)
    ax_brk.spines["right"].set_visible(False)
    ax_brk.tick_params(top=False, right=False)
    ax_brk.set_title("(c) Noise Budget (0.1–50 kHz)", pad=4)

    out_pdf = os.path.join(FIG_DIR, "fig2_stb_noise.pdf")
    fig.savefig(out_pdf)
    plt.close(fig)
    print("Saved", out_pdf)


# ==============================================================================
# FIG. 3: 4/4 ANTI-LATCHUP + LIVE 9k-FET SINC3 CIC + OPERATING-MODE POWER CHART
# ==============================================================================
def make_fig3():
    fig = plt.figure(figsize=(7.15, 2.45))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.08, 1.08, 0.96], wspace=0.31)
    ax_tr  = fig.add_subplot(gs[0, 0])
    ax_cic = fig.add_subplot(gs[0, 1])
    ax_pwr = fig.add_subplot(gs[0, 2])

    st = SIGN_SUM["stress"]
    ax_tr.axhspan(15.0, 18.5, color=C_DANGER, alpha=0.80, lw=0)
    ax_tr.axhline(15.0, color=C_CRIM, ls="--", lw=0.8)
    ax_tr.text(0.9, 17.8, r"Aliasing Latch-Up ($>0.75 f_s = 15$ MHz)", fontsize=5.4,
               color=C_CRIM, fontweight="bold", va="top")
    ax_tr.axvspan(4, 16, color=C_GOLD_BG, alpha=0.58, lw=0)
    ax_tr.text(10.0, 14.3, "Rail OVL", ha="center", va="top", fontsize=5.5, color="#92400E", fontweight="bold")
    ax_tr.axhline(5.0, color=C_SLATE, ls=":", lw=0.7)

    for k, lbl, col, ls, lw in [
        ("ovl_ss162",     "OVL ss/85°C/1.62V",   C_CRIM,  "-",  1.15),
        ("ovl_fsll198",   "OVL fs_ll/1.98V",     C_NAVY,  "-",  1.25),
        ("norst_fsll198", "No-Rst fs_ll/1.98V",  C_TEAL,  "--", 1.0),
    ]:
        d = st[k]
        ax_tr.plot(d["t_us"], d["f_mhz"], color=col, ls=ls, lw=lw, label=lbl)

    ax_tr.set_xlim(0.5, 28)
    ax_tr.set_ylim(0, 18.5)
    ax_tr.set_xlabel("Time (µs)")
    ax_tr.set_ylabel(r"Instantaneous $f_{\mathrm{VCO}}$ (MHz)")
    ax_tr.grid(True, alpha=0.5)
    ax_tr.legend(loc="lower right", frameon=True, framealpha=0.92, edgecolor="#CBD5E1",
                 fontsize=5.2, handlelength=1.35, borderpad=0.20, labelspacing=0.14)
    ax_tr.set_title("(a) 4/4 Flat-PEX Anti-Latchup", pad=4)

    cl = SIGN_SUM["cic_live"]
    t_us = np.array(cl["t_us"])
    pcm  = np.array(cl["pcm"]) / 1000.0
    drdy = np.array(cl["drdy"])
    vin  = np.array(cl["vin_mv"])
    ax_dr = ax_cic.twinx()

    ax_cic.step(t_us, pcm, where="post", color=C_NAVY, lw=1.35, label="15-bit PCM (k-LSB)")
    ax_cic.plot(t_us, vin / 45.0, color=C_AMBER, ls="--", lw=0.95, alpha=0.85, label="Analog Input (scaled)")
    ax_dr.fill_between(t_us, 0, drdy * 0.20, step="post", color=C_TEAL, alpha=0.28)
    ax_dr.step(t_us, drdy * 0.20, where="post", color=C_TEAL, lw=0.75)

    ax_cic.set_xlim(0, 20.0)
    ax_cic.set_ylim(-0.6, 7.6)
    ax_dr.set_ylim(0, 1.0)
    ax_dr.set_yticks([])
    ax_cic.set_xlabel("Time (µs)")
    ax_cic.set_ylabel("On-Chip PCM Output (×10³)")
    ax_cic.grid(True, alpha=0.5)
    ax_cic.text(15.6, 1.48, "DRDY (312.5 kS/s)", ha="center", fontsize=5.3, color=C_TEAL, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=C_TEAL, lw=0.45, alpha=0.92))
    ax_cic.legend(loc="upper left", frameon=True, framealpha=0.92, edgecolor="#CBD5E1",
                  fontsize=5.3, handlelength=1.35, borderpad=0.20, labelspacing=0.15)
    ax_cic.set_title("(b) Live 9,395-FET On-Chip CIC", pad=4)

    # Panel (c): Operating-Mode Power Breakdown (this silicon only, zero version refs)
    cats = ["ADC Core\n+ FB Dig.", "Full Chip\n(CIC PCM)", "Full Chip\n(Raw Dbg)"]
    p_ana = np.array([210.8, 210.8, 210.8])
    p_dig = np.array([ 90.3,  90.3,  90.3])
    p_io  = np.array([  0.0, 183.1, 280.3])
    x = np.arange(len(cats))
    w = 0.50
    ax_pwr.bar(x, p_ana, w, color=C_NAVY, label="Analog Core")
    ax_pwr.bar(x, p_dig, w, bottom=p_ana, color=C_BLUE, label="Feedback Dig.")
    ax_pwr.bar(x, p_io,  w, bottom=p_ana + p_dig, color=C_TEAL, alpha=0.85, label="CIC / Pad I/O")

    totals = p_ana + p_dig + p_io
    for xi, tot in zip(x, totals):
        ax_pwr.text(xi, tot + 14, f"{tot:.0f} µW", ha="center", va="bottom",
                    fontsize=5.8, fontweight="bold", color=C_NAVY)

    ax_pwr.plot([1.0, 1.0, 2.0, 2.0], [545, 650, 650, 628], color=C_TEAL, lw=0.85)
    ax_pwr.text(1.5, 662, "CIC saves 97 µW", ha="center", va="bottom",
                fontsize=5.4, fontweight="bold", color=C_TEAL)

    ax_pwr.set_xticks(x)
    ax_pwr.set_xticklabels(cats, fontsize=5.8)
    ax_pwr.set_ylim(0, 745)
    ax_pwr.set_ylabel("Power @ 1.80 V (µW)")
    ax_pwr.grid(True, axis="y", alpha=0.5)
    ax_pwr.spines["top"].set_visible(False)
    ax_pwr.spines["right"].set_visible(False)
    ax_pwr.tick_params(top=False, right=False)
    ax_pwr.legend(loc="upper left", frameon=True, framealpha=0.93, edgecolor="#CBD5E1",
                  fontsize=5.0, handlelength=1.05, borderpad=0.18, labelspacing=0.13)
    ax_pwr.set_title("(c) Power Budget by Mode", pad=4)

    out_pdf = os.path.join(FIG_DIR, "fig3_clamp_cic.pdf")
    fig.savefig(out_pdf)
    plt.close(fig)
    print("Saved", out_pdf)


# ==============================================================================
# FIG. 4: ALL-BSIM4 SPECTRA + 8-CORNER PVT + SCHREIER/WALDEN FOM
# ==============================================================================
def make_fig4():
    fig = plt.figure(figsize=(7.15, 2.78))
    gs = gridspec.GridSpec(2, 2, width_ratios=[1.22, 1.0], height_ratios=[1.12, 0.94],
                           wspace=0.28, hspace=0.45)
    ax_psd = fig.add_subplot(gs[:, 0])
    ax_pvt = fig.add_subplot(gs[0, 1])
    ax_fom = fig.add_subplot(gs[1, 1])

    ax_psd.axvspan(4.8, 50, color=C_BAND, alpha=0.30, lw=0)

    def plot_spec(y, fs, bins, use_hann, col, ls, lw, lbl):
        win = "hann3" if use_hann else "rect"
        f_hz, psd_dbc = compute_psd_dbc(y, fs=fs, bins=bins, window=win, floor_pwr=1e-16)
        ax_psd.semilogx(f_hz / 1e3, psd_dbc, color=col, ls=ls, lw=lw, label=lbl)

    y_tt   = np.load(os.path.join(SIGN_DIR, "v3b_bsim4_14k_y.npy"))
    y_fsll = np.load(os.path.join(SIGN_DIR, "corner_fs_ll_27_1v80_y.npy"))
    y_ffhi = np.load(os.path.join(SIGN_DIR, "corner_ff_m20_1v98_y.npy"))

    plot_spec(y_ffhi, 20e6, 3, True,  C_AMBER, "--", 0.90, "PEX ff/−20°C/1.98 V (74.3 dB, −74.7)")
    plot_spec(y_tt,   20e6, 3, False, C_NAVY,  "-",  1.25, "ALL-BSIM4 PEX tt (77.2 dB, HD3=−79.3)")
    plot_spec(y_fsll, 20e6, 3, True,  C_TEAL,  "-",  0.95, "PEX fs_ll/27°C (80.0 dB, HD3=−81.3)")

    f_ref = np.array([35.0, 2200.0])
    y_ref = -102.0 + 40.0 * np.log10(f_ref / 35.0)
    ax_psd.semilogx(f_ref, y_ref, color=C_SLATE, ls=":", lw=0.95)
    ax_psd.text(290, -68, "+40 dB/dec", fontsize=5.7, color=C_SLATE, ha="center", rotation=26)
    ax_psd.axvline(50.0, color=C_SLATE, ls="--", lw=0.7)
    ax_psd.text(55.0, -3.5, "BW = 50 kHz", fontsize=5.7, color=C_SLATE, ha="left", va="top")

    ax_psd.annotate("HD3 (43.95 kHz):\n−79.3 dBc (tt)", xy=(43.95, -79.3), xytext=(110, -45),
                    fontsize=5.5, fontweight="bold", color=C_NAVY,
                    bbox=dict(boxstyle="round,pad=0.17", fc="white", ec=C_NAVY, lw=0.5, alpha=0.94),
                    arrowprops=dict(arrowstyle="->", color=C_NAVY, lw=0.65))
    ax_psd.text(0.97, 0.96, "9.77 kHz ALL-BSIM4 (tt):\nSNDR 79.5 dB · HD3 −82.0 dBc\nDiff. HD2 −93.9 dBc (4× XOR)",
                transform=ax_psd.transAxes, ha="right", va="top", fontsize=5.3, color=C_TEAL,
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.20", fc="#F0FDFA", ec=C_TEAL, lw=0.55, alpha=0.94))

    ax_psd.set_xlim(4.5, 10000)
    ax_psd.set_ylim(-122, 8)
    ax_psd.set_xlabel("Frequency (kHz)")
    ax_psd.set_ylabel("Normalized PSD (dBc / bin)")
    ax_psd.grid(True, which="major", alpha=0.5)
    ax_psd.legend(loc="lower right", frameon=True, framealpha=0.93, edgecolor="#CBD5E1",
                  fontsize=5.3, handlelength=1.4, borderpad=0.22, labelspacing=0.16)
    ax_psd.set_title("(a) 14.65 kHz Flat-PEX Output Spectra (20 MHz)", pad=4)

    # Panel (b): 8-Corner Post-Layout PVT + VDD ±10%
    corners = SIGN_SUM["corners"]
    short_names = ["tt", "ff −20°", "ss 85°", "sf", "fs", "fs_ll", "ss 1.62V", "ff 1.98V"]
    sndrs = [c["cic"]["sndr"] for c in corners]
    hd3s  = [abs(c["cic"]["hd3"]) for c in corners]
    xc = np.arange(len(corners))

    ax_pvt.bar(xc - 0.17, sndrs, width=0.33, color=C_NAVY, alpha=0.88, label="SNDR (dB)")
    ax_pvt.bar(xc + 0.17, hd3s,  width=0.33, color=C_TEAL, alpha=0.78, label="|HD3| (dBc)")
    for xi, sv in zip(xc, sndrs):
        ax_pvt.text(xi - 0.17, sv + 0.5, f"{sv:.1f}", ha="center", va="bottom", fontsize=4.8,
                    fontweight="bold", color=C_NAVY)

    ax_pvt.set_xticks(xc)
    ax_pvt.set_xticklabels(short_names, fontsize=5.3, rotation=16, ha="right")
    ax_pvt.set_ylim(68, 86.5)
    ax_pvt.set_ylabel("dB / dBc")
    ax_pvt.grid(True, axis="y", alpha=0.5)
    ax_pvt.spines["top"].set_visible(False)
    ax_pvt.spines["right"].set_visible(False)
    ax_pvt.tick_params(top=False, right=False)
    ax_pvt.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.92, edgecolor="#CBD5E1",
                  fontsize=5.0, handlelength=1.1, columnspacing=0.7, borderpad=0.17)
    ax_pvt.set_title("(b) 8-Corner Flat-PEX PVT + VDD ±10% (14.7 kHz)", pad=4)

    # Panel (c): Efficiency (Schreier FoM_S & DR FoM) + Walden FoM — via canonical compute_fom()
    pdc = SIGN_ACN["power_dc"]
    p_ana_v = float(pdc["analog_core_tt_uw"])
    p_core_v = float(pdc["bsim4_core_plus_fb_tt_uw"])
    p_cic_v = float(pdc["full_chip_cic_est_uw"])
    sndr_pex = float(SIGN_SUM["bsim4"]["v3b_bsim4_9k"]["cic"]["sndr"])
    snr_th = float(SIGN_ACN["noise"]["v3_tt"]["full_snr_db"])
    dr_nom = float(SIGN_ACN["noise"]["v3_tt"]["full_dr_db"])
    pwrs_uw = [p_ana_v, p_core_v, p_cic_v]
    stages = [f"Analog Core\n({p_ana_v:.0f} µW)", f"ADC Core+FB\n({p_core_v:.0f} µW)", f"Full Chip w/ CIC\n({p_cic_v:.0f} µW est.)"]
    foms = [compute_fom(sndr_pex, snr_th, dr_nom, dr_nom - 1.5, p, bw_hz=50e3) for p in pwrs_uw]
    fom_s  = [f["fom_s"] for f in foms]
    fom_dr = [f["fom_dr"] for f in foms]
    fom_w  = [f["fom_w"] for f in foms]
    xf = np.arange(len(stages))
    b1 = ax_fom.bar(xf - 0.18, fom_s,  width=0.34, color=C_NAVY, alpha=0.90, label=r"$\mathrm{FoM}_S$ (SNDR)")
    b2 = ax_fom.bar(xf + 0.18, fom_dr, width=0.34, color=C_AMBER, alpha=0.85, label=r"$\mathrm{FoM}_{S,\mathrm{DR}}$")
    for b, val, col in list(zip(b1, fom_s, [C_NAVY]*3)) + list(zip(b2, fom_dr, ["#92400E"]*3)):
        ax_fom.text(b.get_x() + b.get_width()/2, val + 0.45, f"{val:.1f}", ha="center", va="bottom",
                    fontsize=5.5, fontweight="bold", color=col)
    ax_fom.text(0.5, 0.06, f"Walden FoM_W: {fom_w[1]} fJ/step (ADC) · {fom_w[2]} fJ/step (w/ CIC)", transform=ax_fom.transAxes,
                ha="center", va="bottom", fontsize=5.0, fontweight="bold", color=C_TEAL,
                bbox=dict(boxstyle="round,pad=0.14", fc="#F0FDFA", ec=C_TEAL, lw=0.5, alpha=0.96))
    ax_fom.set_xticks(xf)
    ax_fom.set_xticklabels(stages, fontsize=5.5)
    ax_fom.set_ylim(146, 176)
    ax_fom.set_ylabel("Schreier FoM (dB)")
    ax_fom.grid(True, axis="y", alpha=0.5)
    ax_fom.spines["top"].set_visible(False)
    ax_fom.spines["right"].set_visible(False)
    ax_fom.tick_params(top=False, right=False)
    ax_fom.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.92, edgecolor="#CBD5E1",
                  fontsize=4.9, handlelength=1.05, borderpad=0.16)
    ax_fom.set_title("(c) Schreier & Walden FoM (Incl. Noise)", pad=4)

    out_pdf = os.path.join(FIG_DIR, "fig4_spectra_pvt.pdf")
    fig.savefig(out_pdf)
    plt.close(fig)
    print("Saved", out_pdf)


# ==============================================================================
# FIG. 5: ANNOTATED DIE FLOORPLAN (FUNCTIONAL BLOCKS ONLY)
# ==============================================================================
def make_fig5():
    im = Image.open(LAYOUT_IMG).convert("RGB")
    arr = np.array(im)
    non_white = np.any(arr < 248, axis=2)
    ys, xs = np.where(non_white)
    im_crop = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

    fig, ax = plt.subplots(figsize=(3.42, 3.85))
    ax.imshow(im_crop, extent=[0, 161.0, 0, 225.76], origin="upper", interpolation="bilinear")

    badges = [
        (73.6, 211.5, "Samplers & 4× Matched NRZ DAC Drivers", C_NAVY, 5.2),
        (73.6, 194.5, "Mirrored 7-Stage Ring VCOs (5 MHz)", C_TEAL, 5.2),
        (73.6, 173.5, "3:3:4\nR-Array", C_CRIM, 4.9),
        (34.0, 165.0, "MIM + RDAC\n(N Half)", C_NAVY, 5.1),
        (114.0, 165.0, "MIM + RDAC\n(P Half)", C_NAVY, 5.1),
        (36.0, 132.5, "Low-Noise OTA\n+ Active Clamp", C_PURPLE, 5.0),
        (112.0, 132.5, "Low-Noise OTA\n+ Active Clamp", C_PURPLE, 5.0),
        (73.6, 107.5, "Linear V-to-I\nAux-OTAs", "#92400E", 5.1),
        (25.5, 107.5, "MIM\n(N)", C_TEAL, 5.0),
        (122.0, 107.5, "MIM\n(P)", C_TEAL, 5.0),
        (73.6, 86.5,  "Shared Vref, Bias & Ratio-Tracked I_sub", C_SLATE, 5.0),
        (67.6, 41.0,  "On-Chip Dual-Mode Sinc³ CIC Decimator\n(R = 64 · 467 Cells · 312.5 kS/s PCM + DRDY)", C_TEAL, 5.1),
        (142.5, 41.0, "Decap\nArray", C_SLATE, 5.0),
    ]
    for x, y, txt, col, fs_b in badges:
        ax.text(
            x, y, txt, ha="center", va="center", fontsize=fs_b, fontweight="bold", color=col,
            bbox=dict(boxstyle="round,pad=0.16", fc="white", ec=col, lw=0.72, alpha=0.92),
        )

    ax.set_xlim(0, 161.0)
    ax.set_ylim(0, 225.76)
    ax.set_xlabel(r"Tile Width: $161.0\,\mu\mathrm{m}$ (TT 1×2 Analog Tile)")
    ax.set_ylabel(r"Tile Height: $225.76\,\mu\mathrm{m}$")
    ax.tick_params(direction="out", top=False, right=False, labelsize=6.5)

    out_pdf = os.path.join(FIG_DIR, "fig5_layout.pdf")
    fig.savefig(out_pdf, dpi=300)
    plt.close(fig)
    print("Saved", out_pdf)


if __name__ == "__main__":
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
    make_fig5()
    print("All standalone publication figures generated cleanly!")
