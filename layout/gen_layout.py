"""Layout generator for tt_um_arcadia1_vco_adc (sky130A, TT 1x2 analog tile), v3.

Floorplan (mirror-symmetric about the tile centre line x = XC = 73.60 um):
  * cell vco_adc_half:
      - VCO core (v3: LS=0.5, XMc W=1.4 L=0.20 co-sized with ~14.5 fF ring parasitics for f0=5.0 MHz) inside p-tap guard ring
      - 7 isolated sampling pairs (dfxtp_1 + buf_4) + monitor buf_4 above VCO; raw outputs drop
        straight down on planar met4 tracks (x_raw = SLOTS[j] + 1.38) into vco_cic_decim
      - 2nd register (dq/xq) + 7-element NRZ resistor DAC + Rin; xor_p/xor_n extend down on met3
      - Common-centroid A B B A low-noise 5T OTA + CLAMP_A5 (LS=1.8 for fs=20 MHz) + reset switch
      - Dual identical MIM integrator caps (CM1 + CM2, 2x 26x19.2 = 2.02 pF) at x=43.0
      - V3 linearized V-to-I inside the freed inner pocket (x=7..36, y=95..120):
        PMOS-input aux_ota_p + XMsub (8/4) + XMcaux (4/3) + 1:4 poly divider RDIV (12x L=18 um)
  * Shared center interdigitated 3:3:4 resistor array RARR (12x L=2.7 um: D0 N1 N2 P1 S1 S2 S3 S4 P2 P3 N3 D11):
      R1_P (3x2.7 = 8.1 um), R1_N (3x2.7 = 8.1 um), and ratio-tracked R_sub (4x2.7 = 10.8 um)
  * Shared bias strip (so_bias, y=82.9..93.0):
      4:3:1 Vref/Vref_div divider (16x L=4.5 um -> VDD/2 & VDD/8), XMc/XMcd decaps,
      Rb/Mb main tail bias, XMaux_n/p aux tail mirror, 3rd aux_ota_p + XMc_ref + XM1_ref + XMsubd
  * Bottom hardened digital macro vco_cic_decim (x=6.44..128.80, y=6.00..76.72, 26 rows, met1-met3):
      Dual-mode 3rd-order Sinc3 CIC (R=64, 312.5 kS/s, 15-bit signed PCM + 50% DRDY) with
      16x mux2_4 pad drivers & dlclkp_1 clock-gating (ui_in[0]=1 halts CIC with 0 switching noise).
      Analog inputs ua[0]/ua[1] (x=152.26/132.94) stay strictly outside digital over quiet decap_12.
  * Quiet decap_12 isolation row (Row 26, y=76.72..79.44) + BIAS_ROW (Row 27, y=79.44..82.16)
    separate digital CIC from analog so_bias.

usage: python3 gen_layout.py <template.def> <outdir>
       writes <outdir>/half.tcl, <outdir>/top.tcl, <outdir>/lvs_ref.v
"""
import json
import os
import sys

TOP = "tt_um_arcadia1_vco_adc"
HALF = "vco_adc_half"
CIC = "vco_cic_decim"
L = []


def q(v):
    return f"{round(v * 200) / 200:.3f}um"


def rect(layer, x1, y1, x2, y2):
    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    L.append(f"box {q(x1)} {q(y1)} {q(x2)} {q(y2)}; paint {layer}")


def sq(layer, cx, cy, s):
    rect(layer, cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2)


def mcon(cx, cy, m1=0.29):
    sq("mcon", cx, cy, 0.17)
    sq("met1", cx, cy, m1)


def via1(cx, cy):
    sq("met1", cx, cy, 0.38); sq("met2", cx, cy, 0.38); sq("via1", cx, cy, 0.26)


def via2(cx, cy):
    sq("met2", cx, cy, 0.42); sq("met3", cx, cy, 0.5); sq("via2", cx, cy, 0.28)


def via3(cx, cy):
    sq("met3", cx, cy, 0.52); sq("met4", cx, cy, 0.52); sq("via3", cx, cy, 0.32)


def stack(cx, cy, frm, to):
    f = {1: via1, 2: via2, 3: via3}
    for lv in range(frm, to):
        f[lv](cx, cy)


def hwire(layer, x1, x2, y, w):
    rect(layer, x1, y - w / 2, x2, y + w / 2)


def vwire(layer, x, y1, y2, w):
    rect(layer, x - w / 2, y1, x + w / 2, y2)


def place(cell, x, y, inst, orient=""):
    L.append(f"box {q(x)} {q(y)} {q(x)} {q(y)}")
    L.append(f"getcell {cell} {orient} child 0 0".replace("  ", " "))
    L.append(f"identify {inst}")


def ptap_ring(x0, y0, x1, y1, w=0.44, pitch=0.5):
    """p+ substrate tap ring (psd + licon + li) centred on the rectangle edges."""
    h = w / 2
    for (a0, b0, a1, b1) in ((x0 - h, y0 - h, x1 + h, y0 + h), (x0 - h, y1 - h, x1 + h, y1 + h),
                             (x0 - h, y0 - h, x0 + h, y1 + h), (x1 - h, y0 - h, x1 + h, y1 + h)):
        rect("psd", a0, b0, a1, b1)
    for (a0, b0, a1, b1) in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        rect("li", a0 - 0.085, b0 - 0.085, a1 + 0.085, b1 + 0.085)
        n = int(max(a1 - a0, b1 - b0) / pitch)
        for k in range(1, n):
            cx = a0 + (a1 - a0) * k / n
            cy = b0 + (b1 - b0) * k / n
            sq("psubdiffcont", cx, cy, 0.17)


# ============================================================ tile constants (absolute)
DIE_W, DIE_H = 161.0, 225.76
XC = 73.6
STRIPES = {"VGND": [(1.0, 2.6), (158.4, 160.0)], "VDPWR": [(3.4, 5.0), (156.0, 157.6)]}
INNER = {"VGND": [(XC - 28.2, XC - 27.0), (XC + 27.0, XC + 28.2)],
         "VDPWR": [(XC - 30.96, XC - 29.76), (XC + 29.76, XC + 30.96)]}
STRIPE_Y = (5.0, 220.76)
INNER_Y = (186.0, 219.50)
UA0_X, UA1_X = 152.26, 132.94

# Hardened Sinc3 CIC macro bounds (absolute, aligned to exact unithd site & 2.72 um rail grid)
CIC_X0, CIC_Y0 = 6.44, 6.00
CIC_W, CIC_H = 122.36, 70.72         # x = 6.44..128.80 (< ua[1]=132.94), y = 6.00..76.72 (rows 0..25)
CIC_ROWS = 26

# ============================================================ half-cell constants
VDP_X = (29.76, 30.96)
VGN_X = (27.0, 28.2)
VDP_C = sum(VDP_X) / 2
VGN_C = sum(VGN_X) / 2
XV, YV = 2.6, 191.88
PITCH, NST, XSTAGE0 = 2.4, 7, 5.5
# V3 VCO: XMc W=1.4 L=0.20 um (poly 0.95..1.15), LS = 0.50 um (XG0=0.83..XG1=1.33 -> keeps XI0..XDE identical to V2!)
Y_CAP = (0.14, 1.95)
Y_GND = (2.9, 3.38)
Y_VBN = (3.6, 3.9)
Y_N = (4.3, 4.8)
Y_P = (6.1, 7.1)
Y_VBP = (7.5, 7.8)
Y_VDD = (8.1, 8.58)
Y_NW = (5.9, 8.9)
Y_IN = (5.37, 5.54)
Y_RB = 5.07
Y_TAP = 5.985
LS = 0.5
XG0, XG1 = 0.83, 0.83 + LS            # 0.83..1.33 -> L=0.50 um while keeping XI0..XDE & phase_x unchanged!
XI0 = XG1 + 0.30                      # 1.63
XI1 = XI0 + 0.15                      # 1.78
XD0, XD1 = XI1 + 0.10, XI1 + 0.27     # 1.88..2.05
XDE = XD1 + 0.06                      # 2.11
RING = (XV - 1.6, YV - 4.6, XV + XSTAGE0 + PITCH * (NST - 1) + XDE + 1.4, YV + 9.6)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPT_DIR)
PLAN = json.load(open(os.path.join(SCRIPT_DIR, "ff_plan.json")))
CIC_PINS = json.load(open(os.path.join(REPO_DIR, "digital", "macro", "pins.json")))
assert abs(PLAN["XV"] - XV) < 1e-9 and abs(PLAN["YV"] - YV) < 1e-9
Y0 = PLAN["Y0"]
TAPW, DFFW, BUFW = 0.46, 7.36, 2.76
SLOTS = [1.38 + 2.76 * j for j in range(8)]
TRK = [YV + 10.4 + 0.8 * t for t in range(NST)]
CLK_FEED_Y = Y0 + 16.02

DY_SHIFT = 8.16
QBUS_Y = [219.4 + 0.6 * j for j in range(NST)]
SPINE_X = 39.0
XD = [48.6 - 0.85 * r for r in range(NST)]
BLK_X = 49.0
XB = [61.4 + 0.85 * r for r in range(NST)]
RD_YC, RD_LS, RD_NX, RD_DUM = 167.8, 30.3, 6, 1
RDA_N = NST * RD_NX + 2 * RD_DUM
RDA_XC = 12.185 + 0.415 * (RDA_N - 1) + 0.74
RIN_XC, RIN_YC, RIN_LS = 9.5, 154.8, 4.3
VG_BUS_Y = 149.8
BIT_Y = [148.8 - 0.6 * r for r in range(NST)]
UA_Y, UA_X, UA_LOW = 143.5, 63.0, 97.8 - DY_SHIFT
OTA_X0, OTA_Y0 = 9.0, 130.5 - DY_SHIFT                    # 122.34
OTA_GND_DY, OTA_VDD_DY = 0.22, 14.4
# V3: two IDENTICAL parallel MIM integrator caps totaling 2.02 pF (matches 9-corner sign-off 2.01 pF across all PVT/VDD!):
#   CM1 (W=26, L=19.2 = 1.01 pF) at (43.0, 107.4) -> C2 met4 strap at xsrp = 56.82
#   CM2 (W=26, L=19.2 = 1.01 pF) over open met3/met4 sky above RDA at (43.0, 165.0) -> C2 met4 strap ALSO at 56.82!
CAP_XC, CAP_YC, CAP_W, CAP_L = (43.0,), 107.4, 26, 19.2
CAP2_XC, CAP2_YC, CAP2_W, CAP2_L = 43.0, 165.0, 26, 19.2
VG_X, VG_BR_Y, VG_H_Y = 8.0, 130.2 - DY_SHIFT, 130.75 - DY_SHIFT
# Vertical analog risers along inner edge of half-cell (strictly disjoint, ZERO crossings!):
VBSUB_X = 2.0      # met2 up to 117.55 -> hops under met3 risers to VBSUB_HOP_X -> met3 to XMsub.G
VCTRL_X = 2.9      # met3 from y=99.60 (aux_ota_p out) UP to VCO XM1 GATE (189.345); passes BELOW VS_X=3.7!
VS_X = 3.7         # met3 from y=104.75 (aux_ota_p inn) UP to VCO XM1 SRC (188.345); strictly RIGHT of VCTRL_X=2.9!
VBSUB_HOP_X = 4.45 # met2->met3 hop for vbsub (0.35 um right of VS_X met3, 0.29 um left of VREF_X met2!)
VREF_X, VBN_X, RST_X = 5.1, 5.9, 6.7
PAD_Y = OTA_Y0 + 0.85                                     # 123.19
VBN_JOG_Y = PAD_Y + 0.85                                  # 124.04
Y_BP = OTA_Y0 + 2.5                                       # 124.84
VREF_JOG_Y = 122.04                                       # met3 jog from VREF_X to x=19.5 -> rises to PAD_Y (123.19)
RST_M3_Y = 121.20                                         # >= 1.35 um > 1.34 um above CM1 capm top (119.60)!
RES_X0, RES_Y = 58.4, OTA_Y0 + 3.3                        # 125.64
RST_Y = RES_Y + 0.42 + 0.55                               # 126.61
# Five quiet DC/reset met3 buses below so_half (y=85..89, all below ua[0]/ua[1] at 89.84/90.64!)
BUS_Y = dict(vbsub=85.20, vbp_aux=86.00, vref=95.0 - DY_SHIFT, vbn=95.8 - DY_SHIFT, rst=96.6 - DY_SHIFT)
RAIL_END, NVDP, NVGN = 72.6, 69.4, 71.8

# V3 CLAMP_A5 tuned for fs = 20 MHz + 3:3:4 interdigitated RARR (LS = 1.8 um -> 0 dB HD3 penalty & 4/4 anti-latchup PASS!)
CLAMP_PARAMS = dict(ws=0.42, ls=1.8, wld=0.42, lld=8.0, wpd=6.0, lpd=0.5, wc=4.0, lc=3.0)

# local positions exported to the top level
GATE = (XV + 1.08, YV - 2.535)       # XM1 gate (vg_m1) via1
VSRC = (XV + 0.145, YV - 3.535)      # XM1 source (vs) mcon
VS_ROUTE_Y = VSRC[1]
RAW_BOT_Y = 78.00                    # met4 raw phase descent landing y above vco_cic_decim
XOR_BOT_Y = 82.40                    # met2 xor bit descent bottom inside half-cell (above yt[6]=82.22!)


def lrect(layer, x1, y1, x2, y2):
    rect(layer, XV + x1, YV + y1, XV + x2, YV + y2)


def contact_col(diff, cx0, cx1, y0, y1):
    c = {"ndiff": "ndiffc", "pdiff": "pdiffc", "psd": "psubdiffcont", "nsd": "nsubdiffcont"}[diff]
    lrect(c, cx0, y0, cx1, y1)
    lrect("li", cx0, y0 - 0.08, cx1, y1 + 0.08)


def poly_contact(cx, cy):
    lrect("pc", cx - 0.085, cy - 0.085, cx + 0.085, cy + 0.085)
    lrect("poly", cx - 0.135, cy - 0.165, cx + 0.135, cy + 0.165)
    lrect("li", cx - 0.085, cy - 0.165, cx + 0.085, cy + 0.165)


def lmcon(x, y):
    mcon(XV + x, YV + y)


def draw_vco():
    lrect("nwell", -0.4, Y_NW[0], XSTAGE0 + PITCH * (NST - 1) + XDE + 0.4, Y_NW[1])
    rect("met1", XV - 0.5, YV + Y_GND[0], VGN_X[1] - 0.3, YV + Y_GND[1])
    rect("met1", XV - 0.5, YV + Y_VDD[0], VDP_X[1] - 0.3, YV + Y_VDD[1])
    lrect("poly", XG0, Y_VBP[0], XSTAGE0 + PITCH * (NST - 1) + XG1, Y_VBP[1])
    lrect("poly", PITCH + XG0, Y_VBN[0], XSTAGE0 + PITCH * (NST - 1) + XG1, Y_VBN[1])

    def ptap(xc):
        lrect("psd", xc - 0.22, 2.95, xc + 0.22, 3.33)
        lrect("psubdiffcont", xc - 0.085, 3.055, xc + 0.085, 3.225)
        lrect("li", xc - 0.085, 2.975, xc + 0.085, 3.305)
        lmcon(xc, 3.14)

    def ntap(xc):
        lrect("nsd", xc - 0.22, 7.98, xc + 0.22, 8.42)
        lrect("nsubdiffcont", xc - 0.085, 8.115, xc + 0.085, 8.285)
        lrect("li", xc - 0.085, 8.035, xc + 0.085, 8.43)
        lmcon(xc, 8.34)

    # column A: M1 (W=4, L=0.5, gate=vg_m1, source=vs, drain=vbp) and Mpd (W=1, L=0.5 diode vbp)
    a = 0.0
    lrect("ndiff", a, -2.0, a + XG1 + 0.33, 2.0)
    lrect("poly", a + XG0, -2.75, a + XG1, 2.13)
    contact_col("ndiff", a + 0.06, a + 0.23, -1.9, 1.9)
    contact_col("ndiff", a + XG1 + 0.10, a + XG1 + 0.27, -1.9, 1.9)
    poly_contact(a + 1.08, -2.535)
    lmcon(a + 1.08, -2.535)
    lrect("pdiff", a, Y_P[0], a + XG1 + 0.33, Y_P[1])
    lrect("poly", a + XG0, Y_P[0] - 0.13, a + XG1, Y_VBP[1])
    contact_col("pdiff", a + 0.06, a + 0.23, Y_P[0] + 0.06, Y_P[1] - 0.06)
    contact_col("pdiff", a + XG1 + 0.10, a + XG1 + 0.27, Y_P[0] + 0.06, Y_P[1] - 0.06)
    lrect("li", a + 0.06, Y_P[0], a + 0.23, Y_VDD[1] - 0.1)
    lmcon(a + 0.145, 8.34)
    lrect("li", a + XG1 + 0.10, -1.98, a + XG1 + 0.27, 7.82)
    lrect("pc", a + XG1 + 0.10, 7.565, a + XG1 + 0.27, 7.735)
    lrect("li", a + 0.06, -3.62, a + 0.23, -1.9)
    lmcon(a + 0.145, -3.535)
    ptap(a + 0.7)
    ntap(a + 0.7)

    # column B: Mp2 (W=1, L=0.5 vbp -> vbn) and Mnd (W=0.5, L=0.5 diode vbn)
    b = PITCH
    lrect("pdiff", b, Y_P[0], b + XG1 + 0.33, Y_P[1])
    lrect("poly", b + XG0, Y_P[0] - 0.13, b + XG1, Y_VBP[1])
    contact_col("pdiff", b + 0.06, b + 0.23, Y_P[0] + 0.06, Y_P[1] - 0.06)
    contact_col("pdiff", b + XG1 + 0.10, b + XG1 + 0.27, Y_P[0] + 0.06, Y_P[1] - 0.06)
    lrect("li", b + 0.06, Y_P[0], b + 0.23, Y_VDD[1] - 0.1)
    lmcon(b + 0.145, 8.34)
    lrect("ndiff", b, Y_N[0], b + XG1 + 0.33, Y_N[1])
    lrect("poly", b + XG0, Y_VBN[0], b + XG1, Y_N[1] + 0.13)
    contact_col("ndiff", b + 0.06, b + 0.23, Y_N[0] + 0.06, Y_N[1] - 0.06)
    contact_col("ndiff", b + XG1 + 0.10, b + XG1 + 0.27, Y_N[0] + 0.06, Y_N[1] - 0.06)
    lrect("li", b + 0.06, Y_GND[0] + 0.1, b + 0.23, Y_N[1])
    lmcon(b + 0.145, 3.14)
    lrect("li", b + XG1 + 0.10, 3.585, b + XG1 + 0.27, Y_P[1] - 0.02)
    lrect("pc", b + XG1 + 0.10, 3.665, b + XG1 + 0.27, 3.835)
    ptap(b + 0.7)
    ntap(b + 0.7)

    # VCO hardware reset switch XMvrst (PMOS W=0.5, L=0.15, S=VDD, D=ph6, G=rst_n):
    # Sits cleanly inside the 1.44 um gap between Column B (x=4.06) and Stage 0 (x=5.50) within existing N-well.
    # When rst_n=0, clamps ph6=VDD and forces the 7-stage ring into a static deterministic single-edge state.
    vr_x0 = 4.38
    lrect("pdiff", vr_x0, Y_P[0], vr_x0 + 0.81, Y_P[0] + 0.50)
    lrect("poly", vr_x0 + 0.33, 4.50, vr_x0 + 0.48, Y_P[0] + 0.63)
    contact_col("pdiff", vr_x0 + 0.06, vr_x0 + 0.23, Y_P[0] + 0.06, Y_P[0] + 0.44)
    contact_col("pdiff", vr_x0 + 0.58, vr_x0 + 0.75, Y_P[0] + 0.06, Y_P[0] + 0.44)
    # Source -> VDD rail (Y_VDD)
    lrect("li", vr_x0 + 0.06, Y_P[0], vr_x0 + 0.23, Y_VDD[1] - 0.1)
    lmcon(vr_x0 + 0.145, 8.34)
    # Drain -> ph6 (joins Stage 0 input li1 at Y_IN=5.37..5.54, x_in0=4.985)
    lrect("li", vr_x0 + 0.58, Y_IN[0], vr_x0 + 0.75, Y_P[0] + 0.50)
    # Gate -> rst_n met2 bus at y_local=4.50 (y_abs=196.38, completely unobstructed met2 track)
    vr_gx, vr_gy = vr_x0 + 0.405, 4.50
    poly_contact(vr_gx, vr_gy)
    lmcon(vr_gx, vr_gy)
    via1(XV + vr_gx, YV + vr_gy)

    # 7 current-starved ring stages (LS=0.5, XMc W=1.4 L=0.20)
    for i in range(NST):
        s = XSTAGE0 + PITCH * i
        lrect("ndiff", s, Y_N[0], s + XDE, Y_N[1])
        lrect("poly", s + XG0, Y_VBN[0], s + XG1, Y_N[1] + 0.13)
        contact_col("ndiff", s + 0.06, s + 0.23, Y_N[0] + 0.06, Y_N[1] - 0.06)
        contact_col("ndiff", s + XD0, s + XD1, Y_N[0] + 0.06, Y_N[1] - 0.06)
        lrect("pdiff", s, Y_P[0], s + XDE, Y_P[1])
        lrect("poly", s + XG0, Y_P[0] - 0.13, s + XG1, Y_VBP[1])
        contact_col("pdiff", s + 0.06, s + 0.23, Y_P[0] + 0.06, Y_P[1] - 0.06)
        contact_col("pdiff", s + XD0, s + XD1, Y_P[0] + 0.06, Y_P[1] - 0.06)
        lrect("poly", s + XI0, Y_N[0] - 0.13, s + XI1, Y_P[1] + 0.13)
        lrect("poly", s + XI0 - 0.32, 5.29, s + XI1, 5.62)
        lrect("pc", s + XI0 - 0.27, Y_IN[0], s + XI0 - 0.10, Y_IN[1])
        lrect("li", s + XI0 - 0.27, 5.29, s + XI0 - 0.10, 5.62)
        x_prev_out = s - PITCH + XD0 if i > 0 else s - 0.6
        lrect("li", x_prev_out, Y_IN[0], s + XI0 - 0.10, Y_IN[1])
        # V3 load cap: W=1.4 along x, L=0.20 along y (poly 0.95..1.15; sized so C_XMc + ~14.5 fF layout parasitics = 16.8 fF -> Kvco=26.3 MHz/V!)
        lrect("ndiff", s + 0.40, Y_CAP[0], s + 1.80, Y_CAP[1])
        lrect("poly", s + 0.27, 0.95, s + 1.93, 1.15)
        lrect("poly", s + 1.875, 0.95, s + 2.13, 2.50)
        lrect("poly", s + 1.80, 2.12, s + 2.13, 2.50)
        lrect("ndiffc", s + 0.46, 0.20, s + 1.74, 0.37)
        lrect("ndiffc", s + 0.46, 1.70, s + 1.74, 1.87)
        lrect("li", s + 0.06, 0.12, s + 1.74, 0.45)
        lrect("li", s + 0.06, 1.62, s + 1.74, 1.95)
        lrect("pc", s + XD0, 2.25, s + XD1, 2.42)
        lrect("li", s + 0.06, 0.12, s + 0.23, Y_N[1] - 0.02)
        lmcon(s + 0.145, 3.14)
        lrect("li", s + 0.06, Y_P[0], s + 0.23, Y_VDD[1] - 0.1)
        lmcon(s + 0.145, 8.34)
        lrect("li", s + XD0, 2.17, s + XD1, Y_P[1] - 0.02)
        xo = s + (XD0 + XD1) / 2
        lmcon(xo, Y_TAP)
        via1(XV + xo, YV + Y_TAP)
        ptap(s + 1.15)
        ntap(s + 1.15)

    s6 = XSTAGE0 + PITCH * (NST - 1)
    xo6 = s6 + (XD0 + XD1) / 2
    lmcon(xo6, Y_RB)
    x_in0 = XSTAGE0 - 0.515
    lmcon(x_in0, (Y_IN[0] + Y_IN[1]) / 2)
    lrect("met1", x_in0 - 0.145, Y_RB - 0.145, xo6 + 0.145, Y_RB + 0.145)
    lrect("met1", x_in0 - 0.145, Y_RB - 0.145, x_in0 + 0.145, (Y_IN[0] + Y_IN[1]) / 2 + 0.145)

    ptap_ring(*RING)
    mcon(RING[2], YV + sum(Y_GND) / 2)


def phase_x(i):
    return XV + XSTAGE0 + PITCH * i + (XD0 + XD1) / 2


def pin_pad(x, y, h=0.5):
    sq("mcon", x, y, 0.17)
    rect("met1", x - 0.16, y - h / 2, x + 0.16, y + h / 2)
    sq("via1", x, y, 0.26)
    rect("met2", x - 0.16, y - 0.19, x + 0.16, y + 0.19)


def build_half():
    L.append("drc off")
    L.append("snap internal")
    L.append("addpath $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/mag")
    L.append(f"load {HALF}")
    L.append("box 0um 0um 1um 1um")
    draw_vco()
    slot, phase = PLAN["slot"], PLAN["phase"]
    trk = {int(k): v for k, v in PLAN["trk"].items()}
    cells, ends, dff_next = [], [], 0
    for r in range(4):
        yb = Y0 + 2.72 * r
        flip = r % 2 == 1
        yplace, orient = (yb + 2.72, "v") if flip else (yb, "")
        fy = (lambda y, yb=yb: yb + 2.72 - y) if flip else (lambda y, yb=yb: yb + y)
        if r == PLAN["short_row"]:
            members = ["buf", "6"] if PLAN["buf_first"] else ["6", "buf"]
        else:
            members = [str(dff_next), str(dff_next + 1)]
            dff_next += 2
        x = 0.46 * PLAN["ks"][r]
        for m in members:
            place("sky130_fd_sc_hd__tapvpwrvgnd_1", x, yplace, f"tap{r}_{m}", orient)
            x += TAPW
            if m == "buf":
                place("sky130_fd_sc_hd__buf_4", x, yplace, "mon", orient)
                cells.append(dict(n=m, D=(x + 0.28, fy(1.195)), Dh=0.36,
                                  QI=None, Q=(x + 1.94, fy(2.15)), C=None, row=r))
                x += BUFW
            else:
                place("sky130_fd_sc_hd__dfxtp_1", x, yplace, f"dff{m}", orient)
                place("sky130_fd_sc_hd__buf_4", x + DFFW, yplace, f"obuf{m}", orient)
                qlx, qly = x + 7.19, fy(1.195)
                ax = x + DFFW + 0.28
                sq("mcon", qlx, qly, 0.17)
                sq("mcon", ax, qly, 0.17)
                rect("met1", qlx - 0.145, qly - 0.145, ax + 0.145, qly + 0.145)
                xc = (1.10, 1.94)[PLAN["xcol"][int(m)]]
                cells.append(dict(n=m, D=(x + 1.51, fy(0.95)), Dh=0.36,
                                  QI=(x + 7.05, fy(2.05)),
                                  Q=(x + DFFW + xc, fy(2.15)),
                                  C=(x + 0.265, fy(1.30)), row=r))
                x += DFFW + BUFW
        place("sky130_fd_sc_hd__tapvpwrvgnd_1", x, yplace, f"tap{r}_e", orient)
        ends.append(x + TAPW)
    for k in range(5):
        y = Y0 + 2.72 * k
        xa = min(ends[j] for j in (k - 1, k) if 0 <= j < 4) - 0.2
        rect("met1", xa, y - 0.24, RAIL_END, y + 0.24)
        if k % 2 == 0:
            stack(VGN_C, y, 1, 4); stack(NVGN, y, 1, 4)
        else:
            stack(VDP_C, y, 1, 4); stack(NVDP, y, 1, 4)
    stack(VDP_C, YV + sum(Y_VDD) / 2, 1, 4)
    stack(VGN_C, YV + sum(Y_GND) / 2, 1, 4)
    for i in range(NST):
        xt, ty = phase_x(i), TRK[trk[i]]
        vwire("met2", xt, YV + Y_TAP, ty, 0.3)
        via2(xt, ty)
        xs = [xt]
        for c in cells:
            if phase[c["n"]] == i:
                xd, yd = c["D"]
                pin_pad(xd, yd, h=c["Dh"])
                vwire("met2", xd, ty, yd, 0.3)
                via2(xd, ty)
                xs.append(xd)
        hwire("met3", min(xs) - 0.25, max(xs) + 0.25, ty, 0.5)
    # V3 raw outputs: obuf.X (or mon.X) -> met3 jog to x_raw = SLOTS[j] + 1.38 -> straight met4 down to vco_cic_decim!
    # Leaves SLOTS[j] 100% open on met4 for top-level muxed uo_out / uio_out risers from vco_cic_decim!
    for c in cells:
        xq, yq = c["Q"]
        pin_pad(xq, yq, h=0.36)
        via2(xq, yq)
        x_raw = SLOTS[slot[c["n"]]] + 1.38
        hwire("met3", min(xq, x_raw) - 0.26, max(xq, x_raw) + 0.26, yq, 0.52)
        via3(x_raw, yq)
        vwire("met4", x_raw, RAW_BOT_Y, yq + 0.26, 0.30)
    ycs = []
    for r in range(4):
        cs = [c["C"] for c in cells if c["row"] == r and c["C"]]
        for xc, yc in cs:
            pin_pad(xc, yc, h=0.36)
            via2(xc, yc)
        yc = cs[0][1]
        ycs.append(yc)
        hwire("met3", -0.25, max(x for x, _ in cs) + 0.25, yc, 0.5)
        via2(0.0, yc)
    vwire("met2", 0.0, min(ycs), CLK_FEED_Y, 0.3)
    so_half(cells)
    L.append("select top cell")
    L.append("writeall force")
    L.append("quit -noprompt")
    return cells


def gencell(name, kind, params, xc, yc, top):
    L.append(f"box {q(xc)} {q(yc)} {q(xc)} {q(yc)}")
    L.append(f"magic::gencell sky130::{kind} {name} {params}")
    L.append(f"load {top}")
    L.append(f"select cell {name}")
    L.append("set b [box values]")
    L.append(f"set nx [expr {{round({xc}*200 - ([lindex $b 2]-[lindex $b 0])/2.0)}}]")
    L.append(f"set ny [expr {{round({yc}*200 - ([lindex $b 3]-[lindex $b 1])/2.0)}}]")
    L.append("move to ${nx}i ${ny}i")
    L.append("select clear")


RES = "sky130_fd_pr__res_xhigh_po_" + "0p35"


def res_pads(xc, yc, ls, nx):
    dx = 0.415 * (nx - 1)
    return (xc - dx, xc + dx), (yc - (ls / 2 + 2.05), yc - (ls / 2 - 0.055))


def chain_res(name, xc, yc, ls, nx, top):
    gencell(name, RES, f"w 0.35 l {ls} nx {nx} snake 0 guard 1", xc, yc, top)
    xs = [xc - 0.415 * (nx - 1) + 0.83 * i for i in range(nx)]
    for i in range(nx - 1):
        y = yc + ls / 2 + 1.0 if i % 2 == 0 else yc - ls / 2 - 1.0
        rect("met1", xs[i] - 0.125, y - 0.15, xs[i + 1] + 0.125, y + 0.15)
    return res_pads(xc, yc, ls, nx)


def so_half(cells):
    import devlib as D
    D.init(rect, sq)
    phase, qtrack = PLAN["phase"], PLAN["qtrack"]
    cell_of_phase = {phase[c["n"]]: c for c in cells if c["n"] != "buf"}
    for k in (-3, -2, -1):
        y = Y0 + 2.72 * k
        rect("met1", 32.0, y - 0.24, RAIL_END, y + 0.24)
        stack(NVGN if k % 2 == 0 else NVDP, y, 1, 4)
    hwire("met3", -0.25, SPINE_X + 0.25, CLK_FEED_Y, 0.3)
    ylow = []
    for r in range(NST):
        k = 3 - r
        yb = Y0 + 2.72 * k
        flip = k % 2 == 1
        yplace, orient = (yb + 2.72, "v") if flip else (yb, "")
        fy = (lambda y, yb=yb: yb + 2.72 - y) if flip else (lambda y, yb=yb: yb + y)
        x = BLK_X
        place("sky130_fd_sc_hd__tapvpwrvgnd_1", x, yplace, f"tq{r}a", orient); x += TAPW
        dffx = x
        place("sky130_fd_sc_hd__dfxtp_1", x, yplace, f"dq{r}", orient); x += 7.36
        xorx = x
        # V3-B: xor2_4 (4x drive, 7.6x lower |tr-tf| pulse-width asymmetry than xor2_1 -> crushes BSIM4 DAC HD2!)
        # Commutative XOR: A (li1 at x=0.425..2.80, y=1.075..1.275) <- dq.Q on straight met1;
        #                  B (li1 at x=2.970..5.74, y=1.075..1.275) <- qi via mcon at y=1.16 + met1 pad down to via1/via2 at y=0.90;
        #                  X (met1 at x=7.905..8.195, y=0.735..0.965) -> via1 at (8.05, 0.85) -> met2 jog to XB[r]!
        place("sky130_fd_sc_hd__xor2_4", x, yplace, f"xq{r}", orient); x += 10.12
        place("sky130_fd_sc_hd__tapvpwrvgnd_1", x, yplace, f"tq{r}b", orient)
        pd, pc = (dffx + 1.51, fy(0.9)), (dffx + 0.265, fy(1.1))
        pa, px = (xorx + 3.50, fy(0.9)), (xorx + 8.05, fy(0.85))
        pin_pad(*pd, h=0.32); pin_pad(*pc, h=0.32)
        # PIN B (li1 at fy(1.160)) -> mcon + met1 bar to via1 at pa=(xorx+3.50, fy(0.90)) (clears internal OBS met1 at 1.415 by 0.145 um!)
        ym_b = fy(1.160)
        sq("mcon", pa[0], ym_b, 0.17)
        y_b_lo, y_b_hi = sorted((fy(0.71), fy(1.275)))
        rect("met1", pa[0] - 0.16, y_b_lo, pa[0] + 0.16, y_b_hi)
        via1(*pa)
        # PIN X (already met1 at xorx+7.905..8.195, fy(0.735..0.965)) -> via1 directly to met2!
        via1(*px)
        # dq.Q (dffx+7.19, fy(1.155)) -> straight met1 to xor2_4.A (xorx+0.56, fy(1.175))
        qx, qy, ax_, ay_ = dffx + 7.19, fy(1.155), xorx + 0.56, fy(1.175)
        sq("mcon", qx, qy, 0.17); sq("mcon", ax_, ay_, 0.17)
        rect("met1", qx - 0.145, min(qy, ay_) - 0.145, ax_ + 0.145, max(qy, ay_) + 0.145)
        via2(SPINE_X, pc[1])
        hwire("met2", SPINE_X, pc[0], pc[1], 0.3)
        ylow.append(pc[1])
        c_n = cell_of_phase[r]
        qix, qiy = c_n["QI"]
        yq = QBUS_Y[qtrack[c_n["n"]]]
        pin_pad(qix, qiy, h=0.36)
        vwire("met2", qix, qiy, yq + 0.15, 0.30)
        hwire("met2", qix - 0.15, XD[r], yq, 0.30)
        via2(XD[r], yq)
        vwire("met3", XD[r], pd[1] - 0.15, yq, 0.30)
        via2(*pd); via2(*pa)
        hwire("met3", XD[r] - 0.15, pa[0] + 0.25, pd[1], 0.30)
        # bit r: xor X -> met2 jog to XB[r] -> met3 descent to y=144.6 (or BIT_Y[6]=145.2 for r=6 -> 0 met3.2 notch!)
        # then via2 -> met2 descent to XOR_BOT_Y=82.4 (passes cleanly UNDER UA_Y and all top-level met3 buses!)
        hwire("met2", min(px[0], XB[r]) - 0.15, max(px[0], XB[r]) + 0.15, px[1], 0.3)
        via2(XB[r], px[1])
        if r == NST - 1:
            vwire("met3", XB[r], BIT_Y[r], px[1], 0.3)
            vwire("met2", XB[r], XOR_BOT_Y, BIT_Y[r], 0.3)
        else:
            vwire("met3", XB[r], 144.6, px[1], 0.3)
            via2(XB[r], 144.6)
            vwire("met2", XB[r], XOR_BOT_Y, 144.6, 0.3)
    vwire("met3", SPINE_X, min(ylow), CLK_FEED_Y, 0.3)

    # ---- DAC resistor array
    gencell("RDA", RES, f"w 0.35 l {RD_LS} nx {RDA_N} snake 0 guard 1", RDA_XC, RD_YC, HALF)
    xs = [RDA_XC - 0.415 * (RDA_N - 1) + 0.83 * i for i in range(RDA_N)]
    yjt, yjb = RD_YC + RD_LS / 2 + 1.0, RD_YC - RD_LS / 2 - 1.0
    py0 = RD_YC - (RD_LS / 2 + 2.05)
    for x in (xs[0], xs[-1]):
        yr = RD_YC - RD_LS / 2 - 2.645
        vwire("met1", x, min(yjb, yr), max(yjb, yr), 0.25)
        sq("mcon", x, yr, 0.17)
        rect("met1", x - 0.125, yr - 0.205, x + 0.125, yr + 0.205)
    for k in range(NST):
        g = xs[RD_DUM + RD_NX * k: RD_DUM + RD_NX * (k + 1)]
        for i in range(RD_NX - 1):
            y = yjt if i % 2 == 0 else yjb
            rect("met1", g[i] - 0.125, y - 0.15, g[i + 1] + 0.125, y + 0.15)
        xl, xr = g[0], g[-1]
        vwire("met1", xr, VG_BUS_Y, py0 + 0.15, 0.25); via1(xr, VG_BUS_Y)
        vwire("met1", xl, BIT_Y[k], py0 + 0.15, 0.25); via1(xl, BIT_Y[k])
        via2(XB[k], BIT_Y[k])
        hwire("met2", xl, XB[k], BIT_Y[k], 0.3)
    x_vg_last = xr

    # ---- input resistor: left = ua, right = vg
    (xl, xr), (py0, py1) = chain_res("RIN", RIN_XC, RIN_YC, RIN_LS, 2, HALF)
    vwire("met1", xr, VG_BUS_Y, py0 + 0.15, 0.25); via1(xr, VG_BUS_Y)
    vwire("met1", xl, UA_Y, py0 + 0.15, 0.25); via1(xl, UA_Y); via2(xl, UA_Y)
    hwire("met3", xl, UA_X, UA_Y, 0.4)
    via3(UA_X, UA_Y)
    vwire("met4", UA_X, UA_LOW, UA_Y + 0.26, 0.6)
    hwire("met2", VG_X - 0.15, x_vg_last + 0.19, VG_BUS_Y, 0.3)

    # ---- Common-centroid 5T OTA + 5-FET CLAMP_A5 (LS=1.8)
    o = D.ota(OTA_X0, OTA_Y0, vbn_jog_y=VBN_JOG_Y, clamp_params=CLAMP_PARAMS)
    assert abs(o["gnd_y"] - (OTA_Y0 + OTA_GND_DY)) < 1e-6
    assert abs(o["vdd_y"] - (OTA_Y0 + OTA_VDD_DY)) < 1e-6
    D.tap("p", RES_X0 - 0.2, OTA_Y0, RES_X0 + 1.2, OTA_Y0 + 0.44)
    hwire("met1", o["x1"] - 0.3, RAIL_END, o["gnd_y"], 0.32); stack(NVGN, o["gnd_y"], 1, 4)
    hwire("met1", o["vdd_x1"] - 0.3, RAIL_END, o["vdd_y"], 0.32); stack(NVDP, o["vdd_y"], 1, 4)

    # ---- vg: bus -> OTA inn, reset drain, dual MIM top plates (CM1 + CM2)
    vwire("met2", VG_X, VG_BR_Y, VG_BUS_Y, 0.3)
    xin, yin = o["inn"]
    hwire("met2", VG_X - 0.15, RES_X0 + 0.665 + 0.15, VG_H_Y, 0.3)
    vwire("met2", xin, VG_H_Y, yin, 0.3); via1(xin, yin)
    x_cm1_top = CAP_XC[0] - 5.1
    hwire("met2", VG_X - 0.15, x_cm1_top, VG_BR_Y, 0.3)
    via2(x_cm1_top, VG_BR_Y); via3(x_cm1_top, VG_BR_Y)
    rect("met4", x_cm1_top - 1.0, CAP_YC + CAP_L / 2 - 0.5, x_cm1_top + 1.0, VG_BR_Y + 0.26)
    x_cm2_top = 40.0
    via2(x_cm2_top, VG_BUS_Y); via3(x_cm2_top, VG_BUS_Y)
    rect("met4", x_cm2_top - 1.0, VG_BUS_Y - 0.26, x_cm2_top + 1.0, CAP2_YC - CAP2_L / 2 + 0.6)

    # ---- vctrl: OTA out -> CM1+CM2 bottom plates (shared xsrp=56.82!), RES source (58.55), and RDIV strip 0 riser (x_vc_up=60.42)
    xo, yo = o["out"]
    via2(xo, yo)
    y_bp = Y_BP
    xsrp = CAP_XC[0] + CAP_W / 2 + 0.82
    assert abs((CAP2_XC + CAP2_W / 2 + 0.82) - xsrp) < 1e-6
    x_vc_up = 60.42
    rect("met4", xsrp - 0.24, CAP_YC, xsrp + 0.24, CAP2_YC)
    via3(xsrp, y_bp)
    hwire("met3", xo - 0.15, x_vc_up + 0.25, y_bp, 0.3)
    vwire("met3", xo, y_bp - 0.15, yo, 0.3)

    # Dual identical parallel MIM integrator caps: CM1 (26x19.2 = 1.01 pF) + CM2 (26x19.2 = 1.01 pF) = 2.02 pF total!
    gencell("CM1", "sky130_fd_pr__cap_mim_m3_1", f"w {CAP_W} l {CAP_L}", CAP_XC[0], CAP_YC, HALF)
    gencell("CM2", "sky130_fd_pr__cap_mim_m3_1", f"w {CAP2_W} l {CAP2_L}", CAP2_XC, CAP2_YC, HALF)

    # ---- vref: riser -> met3 jog at VREF_JOG_Y (122.04) to x=19.5 -> rises to PAD_Y (123.19) -> via2+via1 directly on inp_l/inp_r!
    #      (strictly ABOVE VG_H_Y=122.59 met2 -> ZERO met2/met3 crossings, ZERO met4!)
    vwire("met2", VREF_X, BUS_Y["vref"], VREF_JOG_Y + 0.15, 0.3); via2(VREF_X, VREF_JOG_Y)
    xl_, yl_ = o["inp_l"]
    xr_, yr_ = o["inp_r"]
    x_vr_jog = 19.5
    hwire("met3", VREF_X - 0.15, x_vr_jog + 0.15, VREF_JOG_Y, 0.3)
    vwire("met3", x_vr_jog, VREF_JOG_Y - 0.15, yl_ + 0.15, 0.3)
    hwire("met3", x_vr_jog - 0.15, xr_ + 0.15, yl_, 0.3)
    for xp_, yp_ in ((xl_, yl_), (xr_, yr_)):
        via2(xp_, yp_); via1(xp_, yp_)

    # ---- vbn: riser -> met3 to M5 gate -> jog up to VBN_JOG_Y to clamp
    vwire("met2", VBN_X, BUS_Y["vbn"], PAD_Y, 0.3); via2(VBN_X, PAD_Y)
    xb_, yb_ = o["vbn"]
    xbc, ybc = o["vbn_c"]
    hwire("met3", VBN_X, xb_, PAD_Y, 0.3); via2(xb_, yb_); via1(xb_, yb_)
    vwire("met3", xb_, PAD_Y, VBN_JOG_Y + 0.15, 0.3)
    hwire("met3", xb_ - 0.15, xbc + 0.15, VBN_JOG_Y, 0.3)
    via2(xbc, ybc)

    # ---- reset switch: drain vg, source vctrl, gate rst via met3 at RST_M3_Y (121.20) to x=59.65 (right of VG_H_Y=59.22, left of xsrp=60.42)
    m = D.fet("n", RES_X0, RES_Y, 0.42, 0.15, 1, gate="top")
    xs_, xd_ = m["cols"][0][0], m["cols"][1][0]
    vwire("met1", xd_, VG_H_Y + 1.25, RES_Y + 0.1, 0.29); via1(xd_, VG_H_Y + 1.25)
    vwire("met2", xd_, VG_H_Y, VG_H_Y + 1.25, 0.3)
    vwire("met1", xs_, y_bp, RES_Y + 0.1, 0.29); via1(xs_, y_bp); via2(xs_, y_bp)
    gx, gy = m["g"]
    x_rst_up = 59.65
    vwire("met2", RST_X, BUS_Y["rst"], RST_M3_Y + 0.15, 0.3); via2(RST_X, RST_M3_Y)
    hwire("met3", RST_X - 0.15, x_rst_up + 0.15, RST_M3_Y, 0.3)
    via2(x_rst_up, RST_M3_Y)
    vwire("met2", x_rst_up, RST_M3_Y - 0.15, gy + 0.15, 0.3)
    hwire("met2", gx - 0.15, x_rst_up + 0.15, gy, 0.3); via1(gx, gy)

    # ============================================================ V3 Linear V-to-I (x=7..36, y=95..120; RDIV under CM1 poly/met1/met2 only!)
    ao = D.aux_ota_p(7.0, 95.2)
    mcaux = D.fet("n", 18.2, 108.4, 4.0, 3.0, 1, gate="top")
    p_caux_y = D.tap("p", 18.0, 107.2, 24.1, 107.64)
    for x, _ in mcaux["cols"]:
        vwire("met1", x, p_caux_y, 108.5, 0.29)
    msub = D.fet("p", 7.2, 113.0, 4.0, 4.0, 2, gate="top")
    rect("nwell", msub["x0"] - 0.6, 111.5, msub["x1"] + 0.6, 118.4)
    n_sub_y = D.tap("n", msub["x0"] - 0.2, 111.88, msub["x1"] + 0.2, 112.32)
    for x, k in msub["cols"]:
        if k == "S":
            vwire("met1", x, n_sub_y, 113.1, 0.29)
    hwire("met1", ao["x1"] - 0.3, RAIL_END, ao["gnd_y"], 0.32); stack(NVGN, ao["gnd_y"], 1, 4)
    # Route p_caux_y GND riser on met2 (NOT met1!) so it crosses cleanly OVER ao["vdd_y"]=99.60 met1!
    via1(24.3, ao["gnd_y"])
    vwire("met2", 24.3, ao["gnd_y"] - 0.15, p_caux_y + 0.15, 0.30)
    via1(24.3, p_caux_y)
    hwire("met1", 24.0, 24.49, p_caux_y, 0.32)
    hwire("met1", 6.4 - 0.16, ao["x0"] + 0.2, ao["vdd_y"], 0.32)
    hwire("met1", 6.4 - 0.16, msub["x0"] + 0.2, n_sub_y, 0.32)
    vwire("met1", 6.4, ao["vdd_y"] - 0.16, n_sub_y + 0.16, 0.32)
    hwire("met1", ao["m5"]["x1"] - 0.2, RAIL_END, ao["vdd_y"], 0.32); stack(NVDP, ao["vdd_y"], 1, 4)

    # 4. 1:4 Poly Divider RDIV (12 strips of L=18.0 um, strictly poly/li/met1/met2 under CM1!)
    rdiv_xc, rdiv_yc, rdiv_ls, rdiv_nx = 30.6, 107.8, 18.0, 12
    gencell("RDIV", RES, f"w 0.35 l {rdiv_ls} nx {rdiv_nx} snake 0 guard 1", rdiv_xc, rdiv_yc, HALF)
    rxs = [rdiv_xc - 0.415 * (rdiv_nx - 1) + 0.83 * i for i in range(rdiv_nx)]
    ryt, ryb = rdiv_yc + rdiv_ls / 2 + 1.0, rdiv_yc - rdiv_ls / 2 - 1.0
    ry_ring_b = rdiv_yc - rdiv_ls / 2 - 2.645
    for i in range(rdiv_nx - 1):
        y = ryt if i % 2 == 0 else ryb
        rect("met1", rxs[i] - 0.125, y - 0.15, rxs[i + 1] + 0.125, y + 0.15)
    vwire("met1", rxs[-1], ry_ring_b, ryb + 0.15, 0.25)
    sq("mcon", rxs[-1], ry_ring_b, 0.17)
    rect("met1", rxs[-1] - 0.125, ry_ring_b - 0.205, rxs[-1] + 0.125, ry_ring_b + 0.205)
    vwire("met1", rxs[-1], ao["gnd_y"], ry_ring_b, 0.29)
    # Strip 0 bottom = vctrl -> met1 down to ryb - 1.45 (96.35, clears strip contact heads 96.75 & gnd_y 95.42)
    # -> met2 EAST to x_vc_up=60.42 -> met2 UP to y_bp=124.84 -> via2 to vctrl met3 (ZERO crossings with vdiv/vg/rst!)
    y_vc_bot = ryb - 1.45
    vwire("met1", rxs[0], y_vc_bot, ryb + 0.15, 0.25)
    via1(rxs[0], y_vc_bot)
    hwire("met2", rxs[0] - 0.15, x_vc_up + 0.15, y_vc_bot, 0.30)
    vwire("met2", x_vc_up, y_vc_bot - 0.15, y_bp + 0.15, 0.30)
    via2(x_vc_up, y_bp)
    # Tap vdiv between strips 8 and 9 at top -> pull met1 stub UP to ryt + 1.45 (119.25, clears 118.85 contact heads -> 0 met1.2!)
    x_vdiv_tap = (rxs[8] + rxs[9]) / 2
    y_vd_top = ryt + 1.45
    vwire("met1", x_vdiv_tap, ryt, y_vd_top, 0.25)
    via1(x_vdiv_tap, y_vd_top)
    x_ai, y_ai = ao["inp"]
    hwire("met2", x_ai - 0.15, x_vdiv_tap + 0.15, y_vd_top, 0.30)
    vwire("met2", x_ai, y_ai - 0.15, y_vd_top + 0.15, 0.30)
    via1(x_ai, y_ai)

    # 5. Net vg_m1: ao["out"] (15.345, 99.60) -> met3 directly to VCTRL_X=2.9 (UP to GATE) & to x_cg=21.15 (UP to 106.2 -> met2 to mcaux.G)
    #    (strictly left of CM1 by >=2.20 um -> 0 capm.11, strictly BELOW VS_X=3.7 start y=104.75 -> ZERO crossing!)
    x_ao, y_ao = ao["out"]
    x_cg, y_cg = mcaux["g"]
    via2(x_ao, y_ao)
    hwire("met3", VCTRL_X - 0.15, x_cg + 0.15, y_ao, 0.30)
    vwire("met3", x_cg, y_ao - 0.15, 106.2 + 0.15, 0.30)
    via2(x_cg, 106.2)
    vwire("met2", x_cg, 106.2 - 0.15, y_cg + 0.15, 0.30); via1(x_cg, y_cg)
    vwire("met3", VCTRL_X, y_ao - 0.15, GATE[1] + 0.15, 0.30)
    hwire("met3", VCTRL_X - 0.15, GATE[0] + 0.25, GATE[1], 0.30)
    via1(*GATE); via2(*GATE)

    # 6. Net vs: strictly RIGHT of VCTRL_X=2.9 (x >= 3.7, y >= 104.75 -> ZERO crossing with vg_m1!)
    #    At VCO top (y=188.345), jog east on met1 from VSRC (2.745) to VS_X (3.70) before via1/via2!
    hwire("met1", VSRC[0] - 0.145, VS_X + 0.19, VSRC[1], 0.30)
    via1(VS_X, VSRC[1]); via2(VS_X, VSRC[1])
    x_an, y_an = ao["inn"]
    vwire("met3", VS_X, y_an - 0.15, VSRC[1] + 0.15, 0.30)
    x_sd = msub["cols"][1][0]
    via1(x_an, y_an); via2(x_an, y_an)
    hwire("met3", VS_X - 0.15, x_an + 0.15, y_an, 0.30)
    via2(x_sd, y_an)
    vwire("met2", x_sd, y_an - 0.15, 114.5, 0.30); via1(x_sd, 114.5)

    # 7. Net vbp_aux: met3 at y=94.30 (0.90 um ABOVE top-level vs_ref=93.40 -> 0 short!) to x=22.0 (1.60 um left of CM1!) -> met2 up to ao["vbp_tail"]!
    y_vb_m3 = 94.30
    vwire("met2", VS_X, BUS_Y["vbp_aux"], y_vb_m3 + 0.15, 0.30); via2(VS_X, y_vb_m3)
    x_vt, y_vt = ao["vbp_tail"]
    x_vb_r = 22.00
    hwire("met3", VS_X - 0.15, x_vb_r + 0.15, y_vb_m3, 0.30); via2(x_vb_r, y_vb_m3)
    vwire("met2", x_vb_r, y_vb_m3 - 0.15, y_vt + 0.15, 0.30)
    hwire("met2", x_vt - 0.15, x_vb_r + 0.15, y_vt, 0.30); via1(x_vt, y_vt)

    # 8. Net vbsub: rises on met2 at VBSUB_X=2.0 to y_sg=117.55 -> passes UNDER VS_X/VCTRL_X met3 to VBSUB_HOP_X=4.45
    #    -> switches via2 to met3 -> passes OVER VREF_X/VBN_X/RST_X/inp met2 to XMsub.G (x=11.72)!
    x_sg, y_sg = msub["g"]
    vwire("met2", VBSUB_X, BUS_Y["vbsub"], y_sg + 0.15, 0.30)
    hwire("met2", VBSUB_X - 0.15, VBSUB_HOP_X + 0.15, y_sg, 0.30)
    via2(VBSUB_HOP_X, y_sg)
    hwire("met3", VBSUB_HOP_X - 0.15, x_sg + 0.15, y_sg, 0.30)
    via2(x_sg, y_sg); via1(x_sg, y_sg)


# ============================================================ top level
RX, RY = XC, YV - 18.5
# V3 interdigitated 3:3:4 RARR: 12 strips of L=2.7 um (D0 N1 N2 P1 S1 S2 S3 S4 P2 P3 N3 D11 -> exact 3:3:4!)
R_LS = 2.7
R_NX = 12
R_STRIP = [0.83 * (i - 5.5) for i in range(R_NX)]   # -4.565 .. +4.565
R_TOP, R_BOT = R_LS / 2 + 1.0, -(R_LS / 2 + 1.0)    # +2.6, -2.6
R_RING_Y = R_LS / 2 + 2.645                         # 4.245
DEC_Y0, DEC_ROWS = 6.0, 28
BIAS_ROW = DEC_ROWS - 1
ISO_ROW = DEC_ROWS - 2
N_RAILS = DEC_ROWS + 1
if os.environ.get("NODECAP"):
    DEC_ROWS = 0
DEC_X0, DEC_X1 = 5.6, 155.4
INV_GAP = (79.66, 82.42)


def pin_x(name):
    tbl = {f"uo_out[{i}]": 94.3 - 2.76 * i for i in range(8)}
    tbl.update({f"uio_out[{i}]": 72.22 - 2.76 * i for i in range(8)})
    tbl.update({f"uio_oe[{i}]": 50.14 - 2.76 * i for i in range(8)})
    tbl["clk"] = 143.98
    tbl["rst_n"] = 141.22
    tbl["ui_in[0]"] = 138.46
    return tbl[name]


def P(xl):
    return XC + xl


def N(xl):
    return XC - xl


def met4_stub(xp, y):
    vwire("met4", xp, 222.0, DIE_H, 0.3)
    vwire("met4", xp, y - 0.23, 222.2, 0.6)


def so_top():
    """Shared V3 bias block (y=82.9..93.0, left to right x=13..124):
      Xaux_r | XMc_ref | XM1_ref | RB | MB | XMaux_n | XMc | RT_DIV (4:3:1) | XMcd | XMaux_p | XMsubd
    plus reset inverter, 5 met3 buses, analog inputs, and P-side rail extensions."""
    import devlib as D
    D.init(rect, sq)
    flip_bias = BIAS_ROW % 2 == 1
    y_bot = DEC_Y0 + 2.72 * BIAS_ROW              # 79.44 (VDPWR)
    y_top = DEC_Y0 + 2.72 * (BIAS_ROW + 1)        # 82.16 (VGND)
    gy, py = (y_top, y_bot) if flip_bias else (y_bot, y_top)
    yb = y_top + 0.74                             # 82.90
    X = lambda lx: XC + lx

    def to_gnd(x, y):
        via1(x, y); vwire("met2", x, gy, y, 0.3); via1(x, gy)

    def to_vdd(x, y):
        via1(x, y); vwire("met2", x, py, y, 0.3); via1(x, py)

    # 1. Xaux_r (3rd identical aux_ota_p): x = 13.0 .. 30.1, y = 82.90 .. 93.00
    ar = D.aux_ota_p(13.0, yb)
    to_gnd(13.4, ar["gnd_y"])
    # Place to_vdd cleanly right of ar.m5 col 2 (clear of m5 met1 -> 0 met1.2!)
    hwire("met1", ar["m5"]["x1"], ar["m5"]["x1"] + 0.65, ar["vdd_y"], 0.32)
    to_vdd(ar["m5"]["x1"] + 0.50, ar["vdd_y"])

    # 2. XMc_ref (NMOS W=6, L=5, S=D=VGND, G=vg_ref): x = 31.0 .. 36.7, y = 83.2 .. 89.2
    mcr = D.fet("n", 31.0, yb + 0.3, 6.0, 5.0, 1, gate="top")
    for x, _ in mcr["cols"]:
        to_gnd(x, yb + 0.5)
    # 3. XM1_ref (NMOS W=4, L=0.5, S=vs_ref, D=vbsub, G=vg_ref): x = 37.6 .. 38.76, y = 83.2 .. 87.2
    m1r = D.fet("n", 37.6, yb + 0.3, 4.0, 0.5, 1, gate="top")
    D.tap("p", 31.0, yb + 7.4, 38.8, yb + 7.84)   # clear above XMc_ref top gate (89.75 -> 90.30, 0 poly.5!)
    to_gnd(31.4, yb + 7.62)
    # Connect vg_ref: ar["out"] (21.345, 87.30) -> via2 -> met3 at y=87.30 (100% open across x=21..39!) -> met2 up to mcr.G & m1r.G!
    x_aro, y_aro = ar["out"]
    via2(x_aro, y_aro)
    hwire("met3", x_aro - 0.15, m1r["g"][0] + 0.15, y_aro, 0.30)
    for gx_, gy_ in (mcr["g"], m1r["g"]):
        via2(gx_, y_aro)
        vwire("met2", gx_, y_aro - 0.19, gy_ + 0.19, 0.42)
        via1(gx_, gy_)

    # 4. Tail reference RB (2 x 3.65 um) & MB (4 x 2/2) + XMaux_n (1.0/2): x = 40.5 .. 59.5
    lb = 3.65
    (xl_rb, xr_rb), (p0_rb, _) = chain_res("RB", 42.0, y_top + 2.0 + lb / 2 + 2.645, lb, 2, TOP)
    to_vdd(xl_rb, p0_rb + 0.3)
    via1(xr_rb, p0_rb + 1.0); vwire("met2", xr_rb, p0_rb + 1.0, BUS_Y["vbn"], 0.3); via2(xr_rb, BUS_Y["vbn"])

    x_mb = 45.6
    mb = D.fet("n", x_mb, yb + 1.7, 2.0, 2.0, 4, gate="bottom", gx=x_mb + D.END + 2.0 + 0.185)
    xd1, xd3 = mb["cols"][1][0], mb["cols"][3][0]
    rect("met1", xd1 - 0.145, mb["g"][1], xd1 + 0.145, mb["y0"] + 0.1)
    for x, k in mb["cols"]:
        if k == "S":
            to_gnd(x, mb["y0"] + 0.2)
    ym_d = mb["y0"] + 1.8
    via1(xd1, ym_d); via1(xd3, ym_d)
    hwire("met2", xd1, xd3, ym_d, 0.3)
    vwire("met2", xd1, ym_d, BUS_Y["vbn"], 0.3); via2(xd1, BUS_Y["vbn"])
    # XMaux_n (2.0/2) right of MB: gate tied to vbn (mb["g"]), source to VGND, drain to vbp_aux bus!
    man = D.fet("n", mb["x1"] + 0.6, yb + 1.7, 2.0, 2.0, 1, gate="bottom")
    to_gnd(man["cols"][0][0], man["y0"] + 0.2)
    hwire("met1", mb["g"][0], man["g"][0] + 0.16, mb["g"][1], 0.30)
    via1(man["cols"][1][0], man["y0"] + 0.5)
    vwire("met2", man["cols"][1][0], BUS_Y["vbp_aux"], man["y0"] + 0.5, 0.30); via2(man["cols"][1][0], BUS_Y["vbp_aux"])
    tap_y = D.tap("p", mb["x0"], mb["y1"] + 0.6, man["x1"], mb["y1"] + 1.04)
    to_gnd(mb["x0"] + 0.8, tap_y)

    # 5. Vref MOS decoupling cap XMc (2 x 5/10): x = 63.1 .. 84.1, y = 82.9 .. 87.9 (same as V2!)
    mc = D.fet("n", X(-10.5), yb, 5.0, 10.0, 2, gate="top")
    for x, _ in mc["cols"]:
        to_gnd(x, yb + 0.2)
    via1(*mc["g"]); vwire("met2", mc["g"][0], mc["g"][1], BUS_Y["vref"], 0.3); via2(mc["g"][0], BUS_Y["vref"])
    tp = D.tap("p", X(-10.2), mc["g"][1] + 0.85, X(10.2), mc["g"][1] + 1.29)
    to_gnd(X(-9.6), tp)

    # 6. Exact 4:3:1 Vref/Vref_div poly divider RT_DIV (16 strips of L=4.5 um = 72 um total):
    #    Centered at x = 93.0 (spans ~85.1..100.9), y = y_top + 2.0 + 2.25 + 2.645 = 89.055
    rt_xc, rt_ls, rt_nx = 93.0, 4.5, 16
    rt_yc = y_top + 2.0 + rt_ls / 2 + 2.645
    gencell("RT_DIV", RES, f"w 0.35 l {rt_ls} nx {rt_nx} snake 0 guard 1", rt_xc, rt_yc, TOP)
    txs = [rt_xc - 0.415 * (rt_nx - 1) + 0.83 * i for i in range(rt_nx)]
    tyt, tyb = rt_yc + rt_ls / 2 + 1.0, rt_yc - rt_ls / 2 - 1.0
    for i in range(rt_nx - 1):
        y = tyt if i % 2 == 0 else tyb
        rect("met1", txs[i] - 0.125, y - 0.15, txs[i + 1] + 0.125, y + 0.15)
    # Strip 0 bottom -> VDPWR; Strip 15 bottom -> VGND; vref & vd taps -> pull met1 stubs down -1.45 um (84.355, clears 84.755 contact heads -> 0 met1.2!)
    y_rt_tap = tyb - 1.45
    vwire("met1", txs[0], y_rt_tap, tyb + 0.15, 0.25)
    to_vdd(txs[0], y_rt_tap)
    vwire("met1", txs[-1], y_rt_tap, tyb + 0.15, 0.25)
    to_gnd(txs[-1], y_rt_tap)
    x_vref_tap = (txs[7] + txs[8]) / 2
    vwire("met1", x_vref_tap, y_rt_tap, tyb + 0.15, 0.25)
    via1(x_vref_tap, y_rt_tap); vwire("met2", x_vref_tap, y_rt_tap - 0.15, BUS_Y["vref"] + 0.15, 0.3); via2(x_vref_tap, BUS_Y["vref"])
    x_vd_tap = (txs[13] + txs[14]) / 2
    vwire("met1", x_vd_tap, y_rt_tap, tyb + 0.15, 0.25)
    # 7. XMcd (NMOS W=4, L=4 decap on vd): x = 102.0 .. 106.7, y = 82.9 .. 86.9
    mcd = D.fet("n", 102.0, yb, 4.0, 4.0, 1, gate="top")
    for x, _ in mcd["cols"]:
        to_gnd(x, yb + 0.2)
    D.tap("p", 102.0, mcd["g"][1] + 0.6, 106.7, mcd["g"][1] + 1.04)
    to_gnd(102.4, mcd["g"][1] + 0.82)
    # Route vd on met3 at y = 92.60 (clear below vs_ref=93.40 & above rst_n=91.84!)
    y_vd_m3 = 92.60
    via1(x_vd_tap, y_rt_tap); vwire("met2", x_vd_tap, y_rt_tap - 0.15, y_vd_m3 + 0.15, 0.3); via2(x_vd_tap, y_vd_m3)
    via1(*mcd["g"]); vwire("met2", mcd["g"][0], mcd["g"][1], y_vd_m3 + 0.15, 0.3); via2(mcd["g"][0], y_vd_m3)
    hwire("met3", ar["inp"][0] - 0.15, mcd["g"][0] + 0.15, y_vd_m3, 0.3)
    via2(ar["inp"][0], y_vd_m3); vwire("met2", ar["inp"][0], ar["inp"][1], y_vd_m3 + 0.15, 0.3); via1(*ar["inp"])

    # 8. Shared PMOS mirror well (x = 108.0 .. 124.2): XMaux_p (8/2 diode) & XMsubd (8/4 diode)
    map_ = D.fet("p", 108.6, yb + 1.4, 4.0, 2.0, 2, gate="top")
    msd = D.fet("p", map_["x1"] + 0.8, yb + 1.4, 4.0, 4.0, 2, gate="top")
    rect("nwell", map_["x0"] - 0.6, yb + 0.1, msd["x1"] + 0.6, yb + 6.4)
    nt_b = D.tap("n", map_["x0"] - 0.2, yb + 0.4, msd["x1"] + 0.2, yb + 0.84)
    to_vdd(map_["x0"] + 0.2, nt_b); to_vdd(msd["x1"] - 0.2, nt_b)
    for m_ in (map_, msd):
        for x, k in m_["cols"]:
            if k == "S":
                vwire("met1", x, nt_b, yb + 1.5, 0.29)
    vwire("met1", map_["cols"][1][0], yb + 5.2, map_["g"][1] + 0.19, 0.29)
    vwire("met1", msd["cols"][1][0], yb + 5.2, msd["g"][1] + 0.19, 0.29)
    via1(*map_["g"]); vwire("met2", map_["g"][0], BUS_Y["vbp_aux"], map_["g"][1], 0.3); via2(map_["g"][0], BUS_Y["vbp_aux"])
    # Jog ar["vbp_tail"] EAST to x_vt_r=28.50 (clear of m5 y_t end 27.17 & to_vdd 30.19!) before dropping on met2 to vbp_aux bus!
    x_vt_r = 28.50
    via1(*ar["vbp_tail"])
    hwire("met2", ar["vbp_tail"][0] - 0.15, x_vt_r + 0.15, ar["vbp_tail"][1], 0.3)
    vwire("met2", x_vt_r, BUS_Y["vbp_aux"] - 0.15, ar["vbp_tail"][1] + 0.15, 0.3); via2(x_vt_r, BUS_Y["vbp_aux"])
    via1(*msd["g"]); vwire("met2", msd["g"][0], BUS_Y["vbsub"], msd["g"][1], 0.3); via2(msd["g"][0], BUS_Y["vbsub"])
    x_m1rd = m1r["cols"][1][0]
    via1(x_m1rd, yb + 2.0); vwire("met2", x_m1rd, BUS_Y["vbsub"], yb + 2.0, 0.3); via2(x_m1rd, BUS_Y["vbsub"])

    # Connect vs_ref: XM1_ref.S (jog left to 37.0 clear of m1r.G!) -> Xaux_r.inn -> met3 at y=93.40 -> XC!
    x_m1rs = m1r["cols"][0][0]
    y_vsr_m3 = 93.40
    via1(x_m1rs, yb + 1.0)
    hwire("met2", 37.0 - 0.15, x_m1rs + 0.15, yb + 1.0, 0.3)
    vwire("met2", 37.0, yb + 1.0 - 0.15, y_vsr_m3 + 0.15, 0.3); via2(37.0, y_vsr_m3)
    via1(*ar["inn"]); vwire("met2", ar["inn"][0], ar["inn"][1], y_vsr_m3 + 0.15, 0.3); via2(ar["inn"][0], y_vsr_m3)
    hwire("met3", ar["inn"][0] - 0.15, XC + 0.15, y_vsr_m3, 0.3)
    via2(XC, y_vsr_m3)
    vwire("met2", XC, y_vsr_m3 - 0.15, RY + R_BOT, 0.3)

    # ---- reset inverter in BIAS_ROW gap
    yp_inv, ori_inv = (y_top, "v") if flip_bias else (y_bot, "")
    fy_inv = (lambda y: y_top - y) if flip_bias else (lambda y: y_bot + y)
    place("sky130_fd_sc_hd__tapvpwrvgnd_1", INV_GAP[0], yp_inv, "itap0", ori_inv)
    place("sky130_fd_sc_hd__inv_1", INV_GAP[0] + 0.46, yp_inv, "irst", ori_inv)
    place("sky130_fd_sc_hd__tapvpwrvgnd_1", INV_GAP[0] + 1.84, yp_inv, "itap1", ori_inv)
    place("sky130_fd_sc_hd__fill_1", INV_GAP[0] + 2.3, yp_inv, "ifill", ori_inv)
    xa, ya = INV_GAP[0] + 0.46 + 0.485, fy_inv(1.195)
    xy, yy = INV_GAP[0] + 0.46 + 0.885, fy_inv(1.9)
    # Route irst.A (rst_n) jog east to xa_r=80.95 (0.35 um clear of P(RST_X)=80.30, 0.55 um clear of xyr=81.80!)
    # then UP on met2 (ZERO met4 -> NEVER touches uo_out[5] at x=80.50!) to y_rn=91.84 met3!
    pin_pad(xa, ya, h=0.36)
    xa_r = 80.95
    hwire("met2", xa - 0.16, xa_r + 0.15, ya, 0.38)
    xyr = X(8.2)
    pin_pad(xy, yy, h=0.36); hwire("met2", xy - 0.15, xyr + 0.15, yy, 0.3)
    vwire("met2", xyr, yy, BUS_Y["rst"], 0.3); via2(xyr, BUS_Y["rst"])

    # rst_n: pin -> met4 down -> met3 west at y_rn=91.84 -> met2 drop to irst.A AND met4 drop to CIC rst_n pin!
    # Also tap rst_n at y_vrst=YV+4.50 (196.38) onto an unobstructed horizontal met2 bus to both P & N VCO reset switches.
    xr_pin, y_rn = pin_x("rst_n"), 100.0 - DY_SHIFT        # 141.22, 91.84
    met4_stub(xr_pin, y_rn); via3(xr_pin, y_rn)
    hwire("met3", xa_r - 0.15, xr_pin, y_rn, 0.3)
    via2(xa_r, y_rn); vwire("met2", xa_r, ya - 0.15, y_rn + 0.15, 0.3)
    vr_x_local, y_vrst = XV + 4.38 + 0.405, YV + 4.50      # 7.385, 196.38
    via3(xr_pin, y_vrst); via2(xr_pin, y_vrst)
    hwire("met2", N(vr_x_local) - 0.15, xr_pin + 0.15, y_vrst, 0.30)

    # 5 shared met3 bias/reset buses feeding both halves
    hwire("met3", min(N(VBSUB_X), x_m1rd), max(P(VBSUB_X), msd["g"][0]), BUS_Y["vbsub"], 0.3)
    hwire("met3", min(N(VS_X), x_vt_r), max(P(VS_X), map_["g"][0]), BUS_Y["vbp_aux"], 0.3)
    hwire("met3", N(VREF_X), x_vref_tap, BUS_Y["vref"], 0.3)
    hwire("met3", xr_rb, P(VBN_X), BUS_Y["vbn"], 0.3)
    hwire("met3", N(RST_X), xyr, BUS_Y["rst"], 0.3)
    for f in (P, N):
        via2(f(VBSUB_X), BUS_Y["vbsub"])
        via2(f(VS_X), BUS_Y["vbp_aux"])
        via2(f(VREF_X), BUS_Y["vref"])
        via2(f(VBN_X), BUS_Y["vbn"])
        via2(f(RST_X), BUS_Y["rst"])

    # analog inputs: ua[0] -> P riser, ua[1] -> N riser (met4 strictly outside digital CIC!)
    for xu, xt, y in ((UA0_X, P(UA_X), 98.0 - DY_SHIFT), (UA1_X, N(UA_X), 98.8 - DY_SHIFT)):
        vwire("met4", xu, 0.0, y + 0.26, 0.9)
        via3(xu, y); via3(xt, y)
        hwire("met3", min(xu, xt), max(xu, xt), y, 0.4)

    # P side: half-cell rails continue to the P edge stripes (including new V3 V-to-I rails at 95.42 & 99.60!)
    ys = ([Y0 + 2.72 * k for k in range(-3, 5)]
          + [OTA_Y0 + OTA_GND_DY, OTA_Y0 + OTA_VDD_DY]
          + [95.42, 99.60])
    for y in ys:
        k = round((y - Y0) / 2.72) if y > 190 else None
        if k is not None:
            gnd = (k % 2 == 0)
        elif abs(y - (OTA_Y0 + OTA_GND_DY)) < 0.01 or abs(y - 95.42) < 0.01:
            gnd = True
        else:
            gnd = False
        w = 0.48 if k is not None else 0.32
        hwire("met1", P(RAIL_END) - 0.3, 159.8 if gnd else 157.4, y, w)
        stack(159.2 if gnd else 156.8, y, 1, 4)


def draw_uio_oe():
    x_blk = 35.42
    y_k3, y_k2 = Y0 + 2.72 * 3, Y0 + 2.72 * 2
    place("sky130_fd_sc_hd__tapvpwrvgnd_1", x_blk, y_k3 + 2.72, "tap_oe3a", "v")
    place("sky130_fd_sc_hd__fill_1", x_blk + 0.46 + 4 * 1.38, y_k3 + 2.72, "fill_oe3", "v")
    place("sky130_fd_sc_hd__tapvpwrvgnd_1", x_blk + 0.46 + 4 * 1.38 + 0.46, y_k3 + 2.72, "tap_oe3b", "v")
    place("sky130_fd_sc_hd__tapvpwrvgnd_1", x_blk, y_k2, "tap_oe2a")
    place("sky130_fd_sc_hd__fill_1", x_blk + 0.46, y_k2, "fill_oe2")
    place("sky130_fd_sc_hd__tapvpwrvgnd_1", x_blk + 0.46 + 0.46 + 4 * 1.38, y_k2, "tap_oe2b")

    oe_spec = [
        (7, 3, x_blk + 0.46 + 0 * 1.38, 35.60, 221.5),
        (6, 2, x_blk + 0.92 + 0 * 1.38, 36.40, 222.2),
        (5, 3, x_blk + 0.46 + 1 * 1.38, 37.20, 222.9),
        (4, 2, x_blk + 0.92 + 1 * 1.38, 38.00, 223.6),
        (3, 3, x_blk + 0.46 + 2 * 1.38, 38.80, 222.9),
        (2, 2, x_blk + 0.92 + 2 * 1.38, 39.60, 222.2),
        (1, 3, x_blk + 0.46 + 3 * 1.38, 40.40, 221.5),
        (0, 2, x_blk + 0.92 + 3 * 1.38, 41.20, 220.8),
    ]
    for bit, rk, cx, x_v3, y_trk in oe_spec:
        if rk == 3:
            place("sky130_fd_sc_hd__conb_1", cx, y_k3 + 2.72, f"tie_oe{bit}", "v")
            y_hi = y_k3 + 2.72 - 1.0
        else:
            place("sky130_fd_sc_hd__conb_1", cx, y_k2, f"tie_oe{bit}")
            y_hi = y_k2 + 1.0
        x_hi = cx + 0.345
        pin_pad(x_hi, y_hi, h=0.36)
        via2(x_hi, y_hi)
        hwire("met3", min(x_hi, x_v3) - 0.26, max(x_hi, x_v3) + 0.26, y_hi, 0.52)
        via3(x_v3, y_hi)
        vwire("met4", x_v3, y_hi, y_trk + 0.15, 0.30)
        xp = pin_x(f"uio_oe[{bit}]")
        hwire("met4", min(x_v3, xp) - 0.15, max(x_v3, xp) + 0.15, y_trk, 0.30)
        vwire("met4", xp, y_trk - 0.15, DIE_H, 0.30)


def connect_cic_top():
    """Wire all 49 signal pins of hardened vco_cic_decim macro (placed at CIC_X0=6.44, CIC_Y0=6.00)."""
    def cpin(name):
        p = CIC_PINS[name]
        return CIC_X0 + p["x"], CIC_Y0 + p["y"]

    def pin_riser(x, y_pin, y_dst):
        # Match OpenROAD 0.14 um met2 pin width inside ucic (y_pin..76.76), then widen to 0.28 above 76.76 -> 0 met2.2!
        vwire("met2", x, y_pin + 0.10, 76.78, 0.16)
        vwire("met2", x, 76.76, y_dst + 0.15, 0.28)

    # 1. Center 32 pins: 16 muxed outputs (straight met4 UP to DIE_H) + 16 raw inputs (meet half-cell met4 drops!)
    for j in range(8):
        xu, yu = cpin(f"uo_out[{j}]")
        x_col = pin_x(f"uo_out[{j}]")
        y_u = 77.25
        pin_riser(xu, yu, y_u); via2(xu, y_u)
        hwire("met3", min(xu, x_col) - 0.26, max(xu, x_col) + 0.26, y_u, 0.50)
        via3(x_col, y_u)
        vwire("met4", x_col, y_u - 0.26, DIE_H, 0.30)

        xr, yr = cpin(f"raw_p[{j}]")
        x_rcol = x_col + 1.38
        y_r = RAW_BOT_Y
        pin_riser(xr, yr, y_r); via2(xr, y_r)
        hwire("met3", min(xr, x_rcol) - 0.26, max(xr, x_rcol) + 0.26, y_r, 0.50)
        via3(x_rcol, y_r)

        xu, yu = cpin(f"uio_out[{j}]")
        x_col = pin_x(f"uio_out[{j}]")
        pin_riser(xu, yu, y_u); via2(xu, y_u)
        hwire("met3", min(xu, x_col) - 0.26, max(xu, x_col) + 0.26, y_u, 0.50)
        via3(x_col, y_u)
        vwire("met4", x_col, y_u - 0.26, DIE_H, 0.30)

        xr, yr = cpin(f"raw_n[{j}]")
        x_rcol = x_col - 1.38
        pin_riser(xr, yr, y_r); via2(xr, y_r)
        hwire("met3", min(xr, x_rcol) - 0.26, max(xr, x_rcol) + 0.26, y_r, 0.50)
        via3(x_rcol, y_r)

    # 2. Left 7 pins: xor_n[0..6] arrive on met2 at N(XB[r]) down to yt=77.90+0.72*r (0.32 um via2-to-wire gap -> 0 met3.2!)
    #    V3-B capacitance balance: extend each xor_n[r] met3 track rightward to match exact L_P[r] = P(XB[r]) - xp_dst[r]
    #    (~22.1..22.5 um, ending at x<=34.73, >15 um clear of uio_out/raw_n!) so P/N bit lengths & 7-track Miller coupling match!
    for r in range(NST):
        xn_src = N(XB[r])
        xn_dst, yn_dst = cpin(f"xor_n[{r}]")
        xp_dst_r, _ = cpin(f"xor_p[{r}]")
        len_p = P(XB[r]) - xp_dst_r
        xn_end = max(xn_dst, xn_src + len_p)
        yt = 77.90 + 0.72 * r
        vwire("met2", xn_src, yt - 0.15, XOR_BOT_Y + 0.15, 0.30)
        via2(xn_src, yt)
        hwire("met3", min(xn_src, xn_dst) - 0.15, xn_end + 0.15, yt, 0.30)
        via2(xn_dst, yt)
        pin_riser(xn_dst, yn_dst, yt)

    # 3. Right 7 pins: xor_p[0..6] arrive on met2 at P(XB[r]) down to yt=77.90+0.72*r -> via2 -> horizontal met3 into ucic!
    for r in range(NST):
        xp_src = P(XB[r])
        xp_dst, yp_dst = cpin(f"xor_p[{r}]")
        yt = 77.90 + 0.72 * r
        vwire("met2", xp_src, yt - 0.15, XOR_BOT_Y + 0.15, 0.30)
        via2(xp_src, yt)
        hwire("met3", min(xp_src, xp_dst) - 0.15, max(xp_src, xp_dst) + 0.15, yt, 0.30)
        via2(xp_dst, yt)
        pin_riser(xp_dst, yp_dst, yt)

    # 4. Control pins: mode_raw (ui_in[0]), rst_n, clk -> land at y_ctrl = 77.15 (0.37 um above ucic met3=76.52, 0.34 um below xor_p[0]=77.90 -> 0 met3.2!)
    y_ctrl = 77.15
    xm_pin, ym_pin = cpin("mode_raw")
    x_ui0 = pin_x("ui_in[0]")
    y_mr = 92.60
    met4_stub(x_ui0, y_mr); via3(x_ui0, y_mr)
    hwire("met3", xm_pin - 0.15, x_ui0 + 0.26, y_mr, 0.30)
    via3(xm_pin, y_mr); vwire("met4", xm_pin, y_ctrl - 0.26, y_mr + 0.26, 0.30)
    via3(xm_pin, y_ctrl); via2(xm_pin, y_ctrl); pin_riser(xm_pin, ym_pin, y_ctrl)

    xr_cic, yr_cic = cpin("rst_n")
    y_rn = 100.0 - DY_SHIFT
    via3(xr_cic, y_rn); vwire("met4", xr_cic, y_ctrl - 0.26, y_rn + 0.26, 0.30)
    via3(xr_cic, y_ctrl); via2(xr_cic, y_ctrl); pin_riser(xr_cic, yr_cic, y_ctrl)

    xk_cic, yk_cic = cpin("clk")
    x_clk = pin_x("clk")
    y_ck = 93.40
    vwire("met4", x_clk, y_ck - 0.26, CLK_FEED_Y + 0.26, 0.60); via3(x_clk, y_ck)
    hwire("met3", xk_cic - 0.15, x_clk + 0.26, y_ck, 0.30)
    via3(xk_cic, y_ck); vwire("met4", xk_cic, y_ctrl - 0.26, y_ck + 0.26, 0.30)
    via3(xk_cic, y_ctrl); via2(xk_cic, y_ctrl); pin_riser(xk_cic, yk_cic, y_ctrl)


def build_cic(cic_def_path):
    """Build hardened vco_cic_decim.mag in its own Magic session so sky130_fd_sc_hd__nom.tlef
    never alters pin geometry when top.tcl reads tt_analog_1x2.def."""
    L.append("drc off")
    L.append("snap internal")
    L.append("lef read $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef")
    L.append("addpath $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/mag")
    L.append(f"def read {cic_def_path}")
    L.append(f"load {CIC}")
    L.append("select top cell")
    L.append("writeall force")
    L.append("quit -noprompt")


def build_top(template, cells, verilog):
    L.append("drc off")
    L.append("snap internal")
    L.append("addpath $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/mag")
    # Read TT 1x2 template cleanly WITHOUT sky130_fd_sc_hd__nom.tlef so all 29 TT pin rects stay exact!
    L.append(f"def read {template}")
    L.append(f"cellname rename tt_um_template {TOP}")
    L.append(f"load {TOP}")
    place(HALF, XC, 0.0, "halfP")
    place(HALF, XC, 0.0, "halfN", "h")
    place(CIC, CIC_X0, CIC_Y0, "ucic")

    # ---- clock: pin -> met4 -> met3 feed -> shared spine on axis
    xk = pin_x("clk")
    via3(xk, CLK_FEED_Y)
    met4_stub(xk, CLK_FEED_Y)
    hwire("met3", XC - 0.25, xk + 0.26, CLK_FEED_Y, 0.3)
    via2(XC, CLK_FEED_Y)

    # ---- uio_oe[7:0] tie-high cells
    draw_uio_oe()

    # ---- V3 interdigitated 3:3:4 resistor array RARR (12 strips of L=2.7 um: D0 N1 N2 P1 S1 S2 S3 S4 P2 P3 N3 D11)
    L.append(f"box {q(RX)} {q(RY)} {q(RX)} {q(RY)}")
    L.append(f"magic::gencell sky130::sky130_fd_pr__res_xhigh_po_0p35 RARR w 0.35 l {R_LS} nx {R_NX} snake 0 guard 1")
    L.append(f"load {TOP}")
    L.append("select cell RARR")
    L.append("set b [box values]")
    L.append(f"set nx [expr {{round({RX}*200 - ([lindex $b 2]-[lindex $b 0])/2.0)}}]")
    L.append(f"set ny [expr {{round({RY}*200 - ([lindex $b 3]-[lindex $b 1])/2.0)}}]")
    L.append("move to ${nx}i ${ny}i")
    L.append("select cell RARR")
    L.append('puts "RBOX [box values]"')
    L.append("select clear")
    xs = [RX + v for v in R_STRIP]
    yt, yb = RY + R_TOP, RY + R_BOT
    ring_t, ring_b = RY + R_RING_Y, RY - R_RING_Y

    def to_ring(x, yfrom, yring):
        vwire("met1", x, min(yfrom, yring), max(yfrom, yring), 0.25)
        sq("mcon", x, yring, 0.17)
        rect("met1", x - 0.125, yring - 0.205, x + 0.125, yring + 0.205)

    # Dummies (0, 11): both ends to guard ring (VGND)
    for x in (xs[0], xs[11]):
        to_ring(x, yt, ring_t); to_ring(x, yb, ring_b)
    # R_sub (4 center strips 4, 5, 6, 7): vs_ref -> S1(4) bot -> 4-5(top) -> 5-6(bot) -> 6-7(top) -> S4(7) bot to VGND!
    vwire("met1", xs[4], yb - 0.70, yb + 0.15, 0.25); via1(xs[4], yb - 0.70)
    hwire("met2", xs[4] - 0.15, XC + 0.15, yb - 0.70, 0.3)
    hwire("met1", xs[4] - 0.125, xs[5] + 0.125, yt, 0.3)
    hwire("met1", xs[5] - 0.125, xs[6] + 0.125, yb, 0.3)
    hwire("met1", xs[6] - 0.125, xs[7] + 0.125, yt, 0.3)
    to_ring(xs[7], yb, ring_b)
    # R1_P (3 strips: 9, 8, 3): vsP -> P3(9) top -> 9-8(bot) -> P2(8) top -> met2 bridge (yt+0.7) -> P1(3) top -> P1(3) bot to VGND!
    hwire("met1", xs[8] - 0.125, xs[9] + 0.125, yb, 0.3)
    vwire("met1", xs[8], yt - 0.15, yt + 0.70, 0.25); via1(xs[8], yt + 0.70)
    vwire("met1", xs[3], yt - 0.15, yt + 0.70, 0.25); via1(xs[3], yt + 0.70)
    hwire("met2", xs[3], xs[8], yt + 0.70, 0.3)
    to_ring(xs[3], yb, ring_b)
    # R1_N (3 strips: 1, 2, 10): vsN -> N1(1) top -> 1-2(bot) -> N2(2) top -> met2 bridge (yt+1.3) -> N3(10) top -> N3(10) bot to VGND!
    hwire("met1", xs[1] - 0.125, xs[2] + 0.125, yb, 0.3)
    vwire("met1", xs[2], yt - 0.15, yt + 1.30, 0.25); via1(xs[2], yt + 1.30)
    vwire("met1", xs[10], yt - 0.15, yt + 1.30, 0.25); via1(xs[10], yt + 1.30)
    hwire("met2", xs[2], xs[10], yt + 1.30, 0.3)
    to_ring(xs[10], yb, ring_b)
    # vs routes (met1) from each half's M1 source down to RARR top (P -> xs[9], N -> xs[1])
    for f, xr in ((P, xs[9]), (N, xs[1])):
        xsrc = f(VSRC[0])
        hwire("met1", min(xsrc, xr) - 0.15, max(xsrc, xr) + 0.15, VS_ROUTE_Y, 0.3)
        vwire("met1", xr, yt, VS_ROUTE_Y + 0.15, 0.3)
    # RARR guard ring -> VCO guard rings (VGND)
    for f in (P, N):
        rect("li", f(2.0) - 0.085, RY + R_RING_Y, f(2.0) + 0.085, RING[1] + 0.1)

    so_top()
    connect_cic_top()

    # ---- decap rows: rows 0..26 ONLY right of CIC at x=130.64..155.40 (>=1.84 um > 1.27 nwell.2a, 0 subcell abutment!);
    #      row 27 (BIAS_ROW, y=79.44..82.16) full width with irst gap (2.72 um clear above CIC top 76.72!).
    decaps = []

    def fill_segment(r, xa, xb, yp, orient):
        x = xa
        place("sky130_fd_sc_hd__tapvpwrvgnd_1", x, yp, f"dtap{r}_{xa:.0f}", orient)
        x += TAPW
        n_since_tap, c = 0, 0
        while x + 5.52 + TAPW <= xb + 1e-6:
            if n_since_tap == 2:
                place("sky130_fd_sc_hd__tapvpwrvgnd_1", x, yp, f"dtap{r}_{xa:.0f}_{c}", orient)
                x += TAPW
                n_since_tap = 0
                continue
            name = f"dcap{r}_{xa:.0f}_{c}"
            place("sky130_fd_sc_hd__decap_12", x, yp, name, orient)
            decaps.append(name)
            x += 5.52
            c += 1
            n_since_tap += 1
        for cell, w in (("fill_8", 3.68), ("fill_4", 1.84), ("fill_2", 0.92), ("fill_1", 0.46)):
            while x + w + TAPW <= xb + 1e-6:
                place(f"sky130_fd_sc_hd__{cell}", x, yp, f"dfill{r}_{xa:.0f}_{c}", orient)
                x += w
                c += 1
        place("sky130_fd_sc_hd__tapvpwrvgnd_1", x, yp, f"dtap{r}_{xa:.0f}_e", orient)

    def segs(r):
        if r < 0 or r >= DEC_ROWS:
            return []
        # Exact 0.46 um site grid relative to DEC_X0=5.60: 5.60 + 272*0.46 = 130.72 (>=1.92 um right of ucic 128.80!)
        # Split BIAS_ROW at 130.72 so Row 26 and Row 27 align cell-for-cell -> 0 subcell abutment errors!
        if r == BIAS_ROW:
            return [(DEC_X0, INV_GAP[0]), (INV_GAP[1], 130.72), (130.72, DEC_X1)]
        return [(130.72, DEC_X1)]

    for r in range(DEC_ROWS):
        y0 = DEC_Y0 + 2.72 * r
        flip = r % 2 == 1
        yp = y0 + 2.72 if flip else y0
        orient = "v" if flip else ""
        for xa, xb in segs(r):
            fill_segment(r, xa, xb, yp, orient)
    for k in range(N_RAILS):
        y = DEC_Y0 + 2.72 * k
        net = "VGND" if k % 2 == 0 else "VDPWR"
        lo, hi = (1.2, 159.8) if net == "VGND" else (3.6, 157.4)
        hwire("met1", lo, hi, y, 0.48)
        for s_ in STRIPES[net]:
            stack(sum(s_) / 2, y, 1, 4)

    # ---- power stripes
    for name in INNER:
        for (x0, x1) in INNER[name]:
            rect("met4", x0, INNER_Y[0], x1, INNER_Y[1])
    for name in STRIPES:
        for (x0, x1) in STRIPES[name]:
            L.append(f"box {q(x0)} {q(STRIPE_Y[0])} {q(x1)} {q(STRIPE_Y[1])}")
            L.append("paint met4")
            L.append(f"label {name} FreeSans 0.25u -met4")
            L.append("port make")
            L.append(f"port use {'ground' if name == 'VGND' else 'power'}")
            L.append("port class bidirectional")
            L.append("port connections n s e w")

    # ---- top-metal (met4) TOKEN die signature in bottom-left corner over CIC (zero analog overlap)
    def paint_token_logo(ox=13.0, oy=11.0, u=1.40):
        # 100% Manhattan met4 rectangles on 0.1 um grid, >= 1.40 um width/spacing, zero kissing corners
        glyphs = [
            (5, [(0, 6, 5, 7), (2, 0, 3, 6)]),                                                              # T
            (5, [(0, 0, 1, 7), (4, 0, 5, 7), (0, 6, 5, 7), (0, 0, 5, 1)]),                                  # O
            (5, [(0, 0, 1, 7), (1, 3, 3, 4), (2, 4, 4, 5), (3, 5, 5, 7), (2, 2, 4, 3), (3, 0, 5, 2)]),     # K
            (5, [(0, 0, 1, 7), (0, 6, 5, 7), (0, 3, 4, 4), (0, 0, 5, 1)]),                                  # E
            (6, [(0, 0, 1, 7), (5, 0, 6, 7), (0, 6, 2, 7), (0, 5, 3, 6), (2, 3, 4, 5), (3, 2, 6, 3), (4, 0, 6, 2)]),  # N
        ]
        cx = ox
        for w_cells, boxes in glyphs:
            for (a0, b0, a1, b1) in boxes:
                rect("met4", cx + a0 * u, oy + b0 * u, cx + a1 * u, oy + b1 * u)
            cx += (w_cells + 2) * u
        # Clean signature underline bar (1.0 um tall, 1.6 um below letters)
        rect("met4", ox, oy - 2.6, cx - 2 * u, oy - 1.6)

    paint_token_logo()

    L.append("select top cell")
    L.append("writeall force")

    # ---- LVS reference
    with open(verilog, "w") as fv:
        sc = "sky130_fd_sc_hd__"
        pw = ".VGND(VGND), .VNB(VGND), .VPB(VDPWR), .VPWR(VDPWR)"
        fv.write("// LVS reference for tt_um_arcadia1_vco_adc v3 (generated by layout/gen_layout.py)\n")
        fv.write(f"module {TOP} (\n    inout wire VGND, inout wire VDPWR,\n"
                 "    input wire [7:0] ui_in, output wire [7:0] uo_out,\n"
                 "    input wire [7:0] uio_in, output wire [7:0] uio_out, output wire [7:0] uio_oe,\n"
                 "    inout wire [7:0] ua, input wire ena, input wire clk, input wire rst_n);\n")
        fv.write("  wire vsP, vsN, vs_ref, vref, vbn, vbsub, vbp_aux, rst;\n")
        fv.write("  wire [7:0] oe_lo;\n  wire [7:0] raw_p;\n  wire [7:0] raw_n;\n  wire [6:0] bitP;\n  wire [6:0] bitN;\n")
        fv.write("  so_bias xbias (.vref(vref), .vbn(vbn), .vbsub(vbsub), .vbp_aux(vbp_aux), .vs_ref(vs_ref), .vdd(VDPWR), .gnd(VGND));\n")
        fv.write(f"  {sc}inv_1 irst (.A(rst_n), .Y(rst), {pw});\n")
        for bit in range(8):
            fv.write(f"  {sc}conb_1 tie_oe{bit} (.HI(uio_oe[{bit}]), .LO(oe_lo[{bit}]), {pw});\n")
        for h, vin, rbus in (("P", "ua[0]", "raw_p"), ("N", "ua[1]", "raw_n")):
            fv.write(f"  wire vctrl{h}, vgm1{h}, " + ", ".join(f"ph{h}{i}, qi{h}{i}, qq{h}{i}" for i in range(7)) + ";\n")
            fv.write(f"  so_ana xana{h} (.vin({vin}), .vctrl(vctrl{h}), .vg_m1(vgm1{h}), .vs(vs{h}), "
                     + ", ".join(f".b{i}(bit{h}[{i}])" for i in range(7))
                     + ", .vref(vref), .vbn(vbn), .vbsub(vbsub), .vbp_aux(vbp_aux), .rst(rst), .vdd(VDPWR), .gnd(VGND));\n")
            for r in range(7):
                fv.write(f"  {sc}dfxtp_1 dq{h}{r} (.CLK(clk), .D(qi{h}{r}), .Q(qq{h}{r}), {pw});\n")
                fv.write(f"  {sc}xor2_4 xq{h}{r} (.A(qq{h}{r}), .B(qi{h}{r}), .X(bit{h}[{r}]), {pw});\n")
            fv.write(f"  vco_core xvco{h} (.vin(vgm1{h}), .vs(vs{h}), .rst_n(rst_n), "
                     + ", ".join(f".ph{i}(ph{h}{i})" for i in range(7)) + ", .vdd(VDPWR), .gnd(VGND));\n")
            for c in cells:
                ph = PLAN["phase"][c["n"]]
                s_ = PLAN["slot"][c["n"]]
                q_ = f"{rbus}[{7 - s_ if h == 'P' else s_}]"
                if c["n"] == "buf":
                    fv.write(f"  {sc}buf_4 mon{h} (.A(ph{h}{ph}), .X({q_}), {pw});\n")
                else:
                    fv.write(f"  {sc}dfxtp_1 dff{h}{c['n']} (.CLK(clk), .D(ph{h}{ph}), .Q(qi{h}{ph}), {pw});\n")
                    fv.write(f"  {sc}buf_4 obuf{h}{c['n']} (.A(qi{h}{ph}), .X({q_}), {pw});\n")
        fv.write("  rarray xr (.vsp(vsP), .vsn(vsN), .vs_ref(vs_ref), .gnd(VGND));\n")
        fv.write("  vco_cic_decim ucic (.VGND(VGND), .VDPWR(VDPWR), .clk(clk), .rst_n(rst_n), .mode_raw(ui_in[0]),\n    "
                 + ", ".join(f".xor_p_{i}(bitP[{i}])" for i in range(7)) + ",\n    "
                 + ", ".join(f".xor_n_{i}(bitN[{i}])" for i in range(7)) + ",\n    "
                 + ", ".join(f".raw_p_{i}(raw_p[{i}])" for i in range(8)) + ",\n    "
                 + ", ".join(f".raw_n_{i}(raw_n[{i}])" for i in range(8)) + ",\n    "
                 + ", ".join(f".uo_out_{i}(uo_out[{i}])" for i in range(8)) + ",\n    "
                 + ", ".join(f".uio_out_{i}(uio_out[{i}])" for i in range(8)) + ");\n")
        for nme in decaps:
            fv.write(f"  {sc}decap_12 {nme} ({pw});\n")
        fv.write("endmodule\n")
    return len(decaps)


if __name__ == "__main__":
    template, outdir = sys.argv[1], sys.argv[2]
    cic_def = sys.argv[3] if len(sys.argv) > 3 else os.path.join(REPO_DIR, "digital", "macro", "vco_cic_decim.def")
    os.makedirs(outdir, exist_ok=True)
    cells = build_half()
    open(os.path.join(outdir, "half.tcl"), "w").write("\n".join(L) + "\n")
    L.clear()
    build_cic(cic_def)
    open(os.path.join(outdir, "cic.tcl"), "w").write("\n".join(L) + "\n")
    L.clear()
    n = build_top(template, cells, os.path.join(outdir, "lvs_ref.v"))
    open(os.path.join(outdir, "top.tcl"), "w").write("\n".join(L) + "\n")
    print(f"half.tcl, cic.tcl, top.tcl, lvs_ref.v written ({n} decap_12 + vco_cic_decim)")
