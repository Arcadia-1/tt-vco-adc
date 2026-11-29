"""Issue #2 supplemental sky130A BSIM4 characterization suite for tt_um_arcadia1_vco_adc.

Runs four targeted ngspice characterizations (using the exact V2_A5 circuit parameters):
  1. dfxtp_1 metastability time-constant (tau) and resolution aperture at TT/27C and SS/85C/1.62V
  2. Clock-frequency sweep (fs = 5..12 MHz) measuring lock point, Vctrl, SNDR, HD3, and clamp margin
  3. Input amplitude / dynamic-range sweep (0.015..0.27 V/side) at 13.02 kHz (HD3 = 39.1 kHz in-band)
  4. Vref AC PSRR + full-transistor closed-loop VDD ripple injection (10 mVpp, matched & 1% mismatch)

Usage:
  python3 sim/issue2_char.py <pdk_root> <outdir> [--ngspice ngspice] [--jobs 8] [--only all|sweeps|meta_psrr]
"""
import argparse
import concurrent.futures
import json
import math
import os
import re
import subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))

V2_PARAMS = dict(
    WI=48, LI=3, WL=16, LL=2, WT=8, LT=2,
    LRIN=8.6, LRD=181.8, WCAP=24, LCAP=25,
    LRB=7.3, LRV=35,
    WS=0.42, LS=8, WLD=0.42, LLD=8, WPD=6, LPD=0.5, WC=4, LC=3,
)


def write_spiceinit(workdir, threads=1, klu=True):
    txt = (
        f"set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\n"
        f"set num_threads={threads}\noption noinit\n"
        + ("option klu\n" if klu else "")
    )
    with open(os.path.join(workdir, ".spiceinit"), "w") as f:
        f.write(txt)


def run_ngspice(ngspice_bin, workdir, sp_name):
    r = subprocess.run(
        [ngspice_bin, "-b", sp_name],
        cwd=workdir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        timeout=900,
    )
    with open(os.path.join(workdir, sp_name + ".log"), "w") as f:
        f.write(r.stdout + "\n" + r.stderr)
    return r.returncode, r.stdout, r.stderr


def score_hann3(y, fs, bins, bw=50e3):
    m = len(y)
    win = np.hanning(m)
    spec = np.abs(np.fft.rfft((y - y.mean()) * win)) ** 2
    k = int(bins)
    kb = int(round(bw / fs * m))
    grp = lambda c: spec[max(1, c - 1):min(len(spec), c + 2)].sum()
    sig = grp(k)
    band = spec[1:kb + 1].sum() - sig
    # When k == 2, 2*k - 1 == 3 overlaps fundamental's Hann sidelobe (k+1=3); evaluate HD2 cleanly at center bin
    hd2_pwr = spec[2 * k] if k == 2 else grp(2 * k)
    hd3_pwr = grp(3 * k)
    harm = (hd2_pwr if 2 * k <= kb else 0.0) + (hd3_pwr if 3 * k + 1 <= kb else 0.0)
    noise = max(band - harm, 1e-30)
    return dict(
        sndr=float(10 * np.log10(sig / max(band, 1e-30))),
        snr=float(10 * np.log10(sig / noise)),
        hd2=float(10 * np.log10(max(hd2_pwr, 1e-30) / sig)) if 2 * k <= kb else float("nan"),
        hd3=float(10 * np.log10(max(hd3_pwr, 1e-30) / sig)) if 3 * k + 1 <= kb else float("nan"),
    )


def char_metastability_one(pdk, outdir, ngspice_bin, label, corner, temp, vdd):
    wdir = os.path.join(outdir, f"meta_{label}")
    os.makedirs(wdir, exist_ok=True)
    write_spiceinit(wdir, threads=1, klu=True)
    tclk2 = 5.0e-9

    def eval_td(td_s, tag):
        sp = f"""* dfxtp_1 metastability {label} {tag}
.lib {pdk}/sky130A/libs.tech/ngspice/sky130.lib.spice {corner}
.include {pdk}/sky130A/libs.ref/sky130_fd_sc_hd/spice/sky130_fd_sc_hd.spice
Vdd vdd 0 {vdd}
Vclk clk 0 pulse(0 {vdd} 1.0n 80p 80p 2.0n 4.0n)
Vd d 0 pwl(0 0 {td_s:.15e} 0 {td_s + 150e-12:.15e} {vdd})
Xd1 clk d 0 0 vdd vdd q1 sky130_fd_sc_hd__dfxtp_1
Xd2 clk q1 0 0 vdd vdd q2 sky130_fd_sc_hd__dfxtp_1
Xx  q1 q2 0 0 vdd vdd xo sky130_fd_sc_hd__xor2_1
Xb  q1 0 0 vdd vdd qpad sky130_fd_sc_hd__buf_4
Cpad qpad 0 1p
.option temp={temp} method=gear reltol=1e-4
.tran 5p 8.5n 0 5p
.control
run
meas tran vq_end find v(q1) at=8.4n
meas tran tq_rise when v(q1)={0.5*vdd} rise=1 td=5.0n
.endc
.end
"""
        fn = f"m_{tag}.sp"
        open(os.path.join(wdir, fn), "w").write(sp)
        _, stdout, _ = run_ngspice(ngspice_bin, wdir, fn)
        mv = re.search(r"vq_end\s*=\s*(\S+)", stdout)
        mr = re.search(r"tq_rise\s*=\s*(\S+)", stdout)
        vq = float(mv.group(1)) if mv else float("nan")
        tq = float(mr.group(1)) - tclk2 if mr else float("nan")
        return vq, tq

    lo, hi = tclk2 - 0.6e-9, tclk2 + 0.4e-9
    for it in range(22):
        mid = 0.5 * (lo + hi)
        vq, _ = eval_td(mid, f"b{it}")
        if vq > 0.5 * vdd:
            lo = mid
        else:
            hi = mid
    t_crit = 0.5 * (lo + hi)

    offsets_ps = [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 50.0, 200.0]
    curve = []
    for idx, dt_ps in enumerate(offsets_ps):
        vq, tq = eval_td(t_crit - dt_ps * 1e-12, f"p{idx}")
        if math.isfinite(tq):
            curve.append(dict(dt_ps=dt_ps, t_cq_ps=tq * 1e12, vq_end=vq))

    fit_pts = [p for p in curve if p["dt_ps"] <= 3.0]
    if len(fit_pts) >= 3:
        xs = np.array([math.log(p["dt_ps"]) for p in fit_pts])
        ys = np.array([p["t_cq_ps"] for p in fit_pts])
        slope, _ = np.polyfit(xs, ys, 1)
        tau_ps = float(-slope)
    else:
        tau_ps = float("nan")

    t_nom = next((p["t_cq_ps"] for p in curve if p["dt_ps"] == 200.0), float("nan"))
    return label, dict(
        corner=corner, temp=temp, vdd=vdd,
        setup_crit_ps=(tclk2 - t_crit) * 1e12,
        t_cq_nom_ps=t_nom,
        tau_ps=tau_ps,
        curve=curve,
    )


def run_closed_loop(pdk, outdir, ngspice_bin, tag, *,
                    fs=10e6, n=1536, bins=2, amp=0.15, corner="tt", temp=27,
                    vdd=1.80, vdd_rip_amp=0.0, vdd_rip_freq=0.0,
                    rin_mismatch_pct=0.0, dig=1, tmax="0.5n", skip=60):
    wdir = os.path.join(outdir, tag)
    os.makedirs(wdir, exist_ok=True)
    write_spiceinit(wdir, threads=1, klu=True)
    fin = bins * fs / n

    core_txt = open(os.path.join(REPO, "netlist/so_core.spice")).read()
    for c in ("XC1", "XC2"):
        core_txt = core_txt.replace(
            f"{c} vg vctrl sky130_fd_pr__cap_mim_m3_1 W={{WCAP}} L={{LCAP}}",
            f"{c[1:]} vg vctrl {{2e-15*WCAP*LCAP + 0.38e-15*(WCAP+LCAP)}}",
        )
    core_txt = core_txt.replace(
        ".subckt so_loop vin vctrl b0 b1 b2 b3 b4 b5 b6 vref vbn rst vdd gnd",
        ".subckt so_loop vin vctrl b0 b1 b2 b3 b4 b5 b6 vref vbn rst vdd gnd LRIN_H={LRIN}",
    )
    core_txt = core_txt.replace("L={LRIN}", "L={LRIN_H}")
    core_path = os.path.join(wdir, "so_core_mod.spice")
    open(core_path, "w").write(core_txt)

    vcof = os.path.join(REPO, "verify/vco_core_lvs.spice")
    sc = "sky130_fd_sc_hd__"
    lrin_p = V2_PARAMS["LRIN"] * (1.0 + 0.5 * rin_mismatch_pct / 100.0)
    lrin_n = V2_PARAMS["LRIN"] * (1.0 - 0.5 * rin_mismatch_pct / 100.0)

    if dig == 1:
        ph = [f"p{i}" for i in range(7)] + [f"m{i}" for i in range(7)]
        dq = [f"q{i}" for i in range(7)] + [f"n{i + 1}" for i in range(7)]
        bits = [f"bp{i}" for i in range(7)] + [f"bn{i}" for i in range(7)]
        L_ = [
            f".include {vcof}",
            f".include {core_path}",
            f".param {' '.join(f'{k}={v}' for k, v in V2_PARAMS.items())}",
            "XvcoP vcp vsp p0 p1 p2 p3 p4 p5 p6 vdd 0 vco_core",
            "XvcoN vcn vsn m0 m1 m2 m3 m4 m5 m6 vdd 0 vco_core",
            "Xr vsp vsn 0 rarray",
            f"XlP ua0 vcp bp0 bp1 bp2 bp3 bp4 bp5 bp6 vref vbn rst vdd 0 so_loop LRIN_H={lrin_p:.5f}",
            f"XlN ua1 vcn bn0 bn1 bn2 bn3 bn4 bn5 bn6 vref vbn rst vdd 0 so_loop LRIN_H={lrin_n:.5f}",
            "Xbias vref vbn vdd 0 so_bias",
            f"Brst rst 0 V={vdd}-V(rst_n)",
            f".model a2d adc_bridge(in_low={0.5*vdd} in_high={0.5*vdd})",
            f".model d2a dac_bridge(out_low=0 out_high={vdd} t_rise=0.3n t_fall=0.3n)",
            ".model dff d_dff(clk_delay=0.3n set_delay=0.3n reset_delay=0.3n)",
            ".model dxor d_xor(rise_delay=0.1n fall_delay=0.1n)",
            "Aclk [clk] [dclk] a2d",
            "Amon [p0 m0] [dp0 dm0] a2d",
            "Amo [dp0 dm0] [q7 n0] d2a",
        ]
        L_ += [f"Cph{p} {p} 0 3f" for p in ph]
        L_.append(f"Aph [{' '.join(ph)}] [{' '.join('d' + p for p in ph)}] a2d")
        L_ += [f"Ad1{i} d{ph[i]} dclk null null d{dq[i]} nul1{i} dff" for i in range(14)]
        L_.append(f"Aq [{' '.join('d' + q for q in dq)}] [{' '.join(dq)}] d2a")
        L_ += [f"Ad2{i} d{dq[i]} dclk null null dd{dq[i]} nul2{i} dff\nAx{i} [d{dq[i]} dd{dq[i]}] dx{i} dxor" for i in range(14)]
        if vdd_rip_amp > 0:
            # Physically couple DAC bits to rippled VDD/GND via linear SPICE switches (fast + exact ratiometric coupling)
            L_ += [
                f".model sw_hi sw(vt={0.5*vdd} vh=0.05 ron=200 roff=100meg)",
                f".model sw_lo sw(vt={0.5*vdd} vh=0.05 ron=100meg roff=200)",
                f"Ab [{' '.join(f'dx{i}' for i in range(14))}] [{' '.join(b + 'c' for b in bits)}] d2a",
            ]
            L_ += [f"S_{b}_h {b} vdd {b}c 0 sw_hi\nS_{b}_l {b} 0 {b}c 0 sw_lo" for b in bits]
        else:
            L_.append(f"Ab [{' '.join(f'dx{i}' for i in range(14))}] [{' '.join(bits)}] d2a")
        dut = "\n".join(L_) + "\n"
    else:
        dff_lines = "\n".join(
            f"XdP{i} clk p{i} 0 0 vdd vdd qiP{i} {sc}dfxtp_1\nXbP{i} qiP{i} 0 0 vdd vdd q{i} {sc}buf_4\n"
            f"XdN{i} clk m{i} 0 0 vdd vdd qiN{i} {sc}dfxtp_1\nXbN{i} qiN{i} 0 0 vdd vdd n{i + 1} {sc}buf_4\n"
            f"XeP{i} clk qiP{i} 0 0 vdd vdd qq{i} {sc}dfxtp_1\nXeN{i} clk qiN{i} 0 0 vdd vdd nn{i} {sc}dfxtp_1\n"
            f"XxP{i} qiP{i} qq{i} 0 0 vdd vdd bp{i} {sc}xor2_1\nXxN{i} qiN{i} nn{i} 0 0 vdd vdd bn{i} {sc}xor2_1"
            for i in range(7)
        )
        dut = f"""
.include {vcof}
.include {pdk}/sky130A/libs.ref/sky130_fd_sc_hd/spice/sky130_fd_sc_hd.spice
.include {core_path}
.param {' '.join(f'{k}={v}' for k, v in V2_PARAMS.items())}
XvcoP vcp vsp p0 p1 p2 p3 p4 p5 p6 vdd 0 vco_core
XvcoN vcn vsn m0 m1 m2 m3 m4 m5 m6 vdd 0 vco_core
Xr vsp vsn 0 rarray
XlP ua0 vcp bp0 bp1 bp2 bp3 bp4 bp5 bp6 vref vbn rst vdd 0 so_loop LRIN_H={lrin_p:.5f}
XlN ua1 vcn bn0 bn1 bn2 bn3 bn4 bn5 bn6 vref vbn rst vdd 0 so_loop LRIN_H={lrin_n:.5f}
Xbias vref vbn vdd 0 so_bias
Xrst rst_n 0 0 vdd vdd rst {sc}inv_1
{dff_lines}
XmonP p0 0 0 vdd vdd q7 {sc}buf_4
XmonN m0 0 0 vdd vdd n0 {sc}buf_4
"""

    tstop = (n + skip + 8) / fs
    outs = [f"q{i}" for i in range(8)] + [f"n{i}" for i in range(8)]
    vdd_src = (
        f"Vdd vdd 0 sin({vdd} {vdd_rip_amp} {vdd_rip_freq} {4/fs})"
        if vdd_rip_amp > 0 else f"Vdd vdd 0 {vdd}"
    )
    vinp_src = f"Vinp ua0 0 sin(0.9 {amp} {fin} {4/fs})" if amp > 0 else "Vinp ua0 0 0.9"
    vinn_src = f"Vinn ua1 0 sin(0.9 {-amp} {fin} {4/fs})" if amp > 0 else "Vinn ua1 0 0.9"
    sv = ["v(clk)"] + [f"v({o})" for o in outs] + ["v(vcp)", "v(vcn)", "v(vref)", "i(vdd)"]

    net = f"""* {tag}
.lib {pdk}/sky130A/libs.tech/ngspice/sky130.lib.spice {corner}
{dut}
{vdd_src}
{vinp_src}
{vinn_src}
Vrst rst_n 0 pwl(0 0 {skip/3/fs} 0 {skip/3/fs + 1e-9} {vdd})
Vclk clk 0 pulse(0 {vdd} {0.5/fs} 1n 1n {0.5/fs - 1e-9} {1/fs})
""" + "\n".join(f"Cl_{o} {o} 0 1p" for o in outs) + f"""
.option temp={temp} method=gear reltol=1e-4
.save {' '.join(sv)}
.tran 1n {tstop} 0 {tmax}
.control
run
meas tran idd avg i(vdd) from={20/fs} to={tstop}
meas tran vcp_avg avg v(vcp) from={skip/fs} to={tstop}
meas tran vcp_max max v(vcp) from={skip/fs} to={tstop}
meas tran vcp_min min v(vcp) from={skip/fs} to={tstop}
wrdata out.dat v(clk) {' '.join(f'v({o})' for o in outs)}
.endc
.end
"""
    open(os.path.join(wdir, "tb.sp"), "w").write(net)
    _, stdout, _ = run_ngspice(ngspice_bin, wdir, "tb.sp")

    def getm(name):
        m = re.search(rf"{name}\s*=\s*(\S+)", stdout)
        return float(m.group(1)) if m else float("nan")

    d = np.loadtxt(os.path.join(wdir, "out.dat"))
    t = d[:, 0]
    v = d[:, 3::2]
    edges = (1.0 / fs) * (np.arange(n + skip + 6) + 0.5) + 0.4 / fs
    idx = np.searchsorted(t, edges)
    idx = idx[idx < len(t)]

    def code(cols):
        word = (v[idx][:, cols] > 0.5 * vdd).astype(int)
        yy = np.sum(word[1:] ^ word[:-1], axis=1)
        return yy[skip:skip + n].astype(float)

    yp = code(list(range(7)))
    yn = code(list(range(9, 16)))
    y = yn - yp

    out_d = dict(
        tag=tag, fs_mhz=fs / 1e6, n=n, amp_side=amp, fin_hz=fin, dig=dig,
        vdd=vdd, vdd_rip_amp=vdd_rip_amp, vdd_rip_freq=vdd_rip_freq,
        rin_mismatch_pct=rin_mismatch_pct,
        idd_ua=-getm("idd") * 1e6,
        vcp_avg=getm("vcp_avg"), vcp_min=getm("vcp_min"), vcp_max=getm("vcp_max"),
        fP_mhz=float(yp.mean() * fs / 14 / 1e6),
        fN_mhz=float(yn.mean() * fs / 14 / 1e6),
        yP_min=int(yp.min()), yP_max=int(yp.max()),
        yN_min=int(yn.min()), yN_max=int(yn.max()),
    )
    if amp > 0:
        r50 = score_hann3(y, fs, bins, bw=50e3)
        r20 = score_hann3(y, fs, bins, bw=20e3)
        rp = score_hann3(-yp, fs, bins, bw=50e3)
        out_d.update(
            sndr_50k=r50["sndr"], snr_50k=r50["snr"], hd2=r50["hd2"], hd3=r50["hd3"],
            sndr_20k=r20["sndr"], sndr_p_50k=rp["sndr"], hd2_p=rp["hd2"],
        )
    if vdd_rip_amp > 0:
        k_rip = int(round(vdd_rip_freq / fs * n))
        win = np.hanning(n)

        def tone_peak(sig):
            sp = np.abs(np.fft.rfft((sig - sig.mean()) * win))
            pwr = np.sum(sp[max(1, k_rip - 1):k_rip + 2] ** 2)
            return float(np.sqrt(pwr / (0.25 * np.sum(win ** 2))))

        g_code_per_v = 7.0 / 0.604
        pk_p = tone_peak(yp)
        pk_n = tone_peak(yn)
        pk_d = tone_peak(y)
        out_d.update(
            k_rip=k_rip,
            rip_pk_p_lsb=pk_p, rip_pk_n_lsb=pk_n, rip_pk_diff_lsb=pk_d,
            psrr_se_db=float(20 * np.log10(vdd_rip_amp / max(pk_p / g_code_per_v, 1e-12))),
            psrr_diff_db=float(20 * np.log10(vdd_rip_amp / max(pk_d / g_code_per_v, 1e-12))),
        )
        if amp > 0:
            k_sig = int(bins)
            sp = np.abs(np.fft.rfft((y - y.mean()) * win)) ** 2
            sig_p = sp[max(1, k_sig - 1):k_sig + 2].sum()
            sb_hi = sp[max(1, k_sig + k_rip - 1):k_sig + k_rip + 2].sum()
            sb_lo = sp[max(1, abs(k_rip - k_sig) - 1):abs(k_rip - k_sig) + 2].sum()
            out_d["im_sideband_hi_dbc"] = float(10 * np.log10(max(sb_hi, 1e-30) / sig_p))
            out_d["im_sideband_lo_dbc"] = float(10 * np.log10(max(sb_lo, 1e-30) / sig_p))
    try:
        os.remove(os.path.join(wdir, "out.dat"))
    except OSError:
        pass
    return out_d


def char_ac_psrr(pdk, outdir, ngspice_bin):
    wdir = os.path.join(outdir, "ac_psrr")
    os.makedirs(wdir, exist_ok=True)
    write_spiceinit(wdir, threads=1, klu=True)
    core_path = os.path.join(REPO, "netlist/so_core.spice")
    sp = f"""* AC PSRR of Vref and 5T OTA
.lib {pdk}/sky130A/libs.tech/ngspice/sky130.lib.spice tt
.include {core_path}
.param {' '.join(f'{k}={v}' for k, v in V2_PARAMS.items())}
Vdd vdd 0 dc 1.8 ac 1
Xbias vref vbn vdd 0 so_bias
Xota vref vg vctrl vbn vdd 0 ota5t
Rfb vctrl vg 1e9
Cfb vctrl vg 2.432p
.option temp=27
.ac dec 20 10 100meg
.control
run
wrdata ac_psrr.dat vdb(vref) vdb(vbn) vdb(vctrl)
.endc
.end
"""
    open(os.path.join(wdir, "tb.sp"), "w").write(sp)
    run_ngspice(ngspice_bin, wdir, "tb.sp")
    d = np.loadtxt(os.path.join(wdir, "ac_psrr.dat"))
    f, vref_db, vbn_db, vctrl_db = d[:, 0], d[:, 1], d[:, 3], d[:, 5]
    idx_3db = np.where(vref_db <= vref_db[0] - 3.0)[0]
    f_pole_vref = float(f[idx_3db[0]]) if len(idx_3db) else float("nan")
    pts = {}
    for fq in (100, 1e3, 10e3, 50e3, 100e3, 1e6, 10e6):
        i = int(np.argmin(np.abs(f - fq)))
        pts[f"{int(fq)}Hz"] = dict(
            f_hz=float(f[i]), vref_db=float(vref_db[i]),
            vbn_db=float(vbn_db[i]), vctrl_db=float(vctrl_db[i]),
        )
    return dict(f_pole_vref_hz=f_pole_vref, points=pts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdk_root")
    ap.add_argument("outdir")
    ap.add_argument("--ngspice", default="ngspice")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--only", choices=["all", "sweeps", "meta_psrr"], default="all")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    summary = {}
    if args.only in ("all", "meta_psrr"):
        print("[meta_psrr] Running AC PSRR, dfxtp_1 metastability, and 3 full-transistor VDD ripple tests...", flush=True)
        ac_psrr = char_ac_psrr(args.pdk_root, args.outdir, args.ngspice)
        print(f"  AC Vref -3 dB pole: {ac_psrr['f_pole_vref_hz']/1e6:.2f} MHz", flush=True)
        meta = {}
        psrr_tran = {}
        f_rip = 2 * 10e6 / 1024  # 19.53 kHz (bin 2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(args.jobs, 5)) as ex:
            mfuts = [
                ex.submit(char_metastability_one, args.pdk_root, args.outdir, args.ngspice, "tt_27_1v8", "tt", 27, 1.80),
                ex.submit(char_metastability_one, args.pdk_root, args.outdir, args.ngspice, "ss_85_1v62", "ss", 85, 1.62),
            ]
            pfuts = {
                ex.submit(run_closed_loop, args.pdk_root, args.outdir, args.ngspice, "psrr_dc_match",
                          fs=10e6, n=1024, bins=2, amp=0.0, vdd_rip_amp=0.005, vdd_rip_freq=f_rip, rin_mismatch_pct=0.0, dig=1): "psrr_dc_match",
                ex.submit(run_closed_loop, args.pdk_root, args.outdir, args.ngspice, "psrr_dc_mm1pct",
                          fs=10e6, n=1024, bins=2, amp=0.0, vdd_rip_amp=0.005, vdd_rip_freq=f_rip, rin_mismatch_pct=1.0, dig=1): "psrr_dc_mm1pct",
                ex.submit(run_closed_loop, args.pdk_root, args.outdir, args.ngspice, "psrr_tone_im",
                          fs=10e6, n=1024, bins=2, amp=0.15, vdd_rip_amp=0.005, vdd_rip_freq=5 * 10e6 / 1024, rin_mismatch_pct=0.0, dig=1): "psrr_tone_im",
            }
            for f in concurrent.futures.as_completed(mfuts):
                k, v = f.result()
                meta[k] = v
                print(f"  DONE meta {k}: tau={v['tau_ps']:.2f} ps, t_cq_nom={v['t_cq_nom_ps']:.1f} ps, setup_crit={v['setup_crit_ps']:.1f} ps", flush=True)
            for f in concurrent.futures.as_completed(pfuts):
                tag = pfuts[f]
                res = f.result()
                psrr_tran[tag] = res
                print(f"  DONE {tag}: PSRR_SE={res['psrr_se_db']:.1f} dB, PSRR_DIFF={res['psrr_diff_db']:.1f} dB, IM_hi={res.get('im_sideband_hi_dbc', float('nan')):.1f} dBc", flush=True)
        summary["ac_psrr"] = ac_psrr
        summary["metastability"] = meta
        summary["psrr_tran"] = psrr_tran

    if args.only in ("all", "sweeps"):
        fs_list = [5.0, 6.0, 8.0, 9.0, 10.0, 11.0, 12.0]
        amp_list = [0.015, 0.05, 0.10, 0.125, 0.175, 0.20, 0.24, 0.27]
        jobs = []
        for fs_mhz in fs_list:
            n_pts = 1024 if fs_mhz < 8.0 else 1536
            jobs.append((f"fs_{fs_mhz:.1f}M", dict(fs=fs_mhz * 1e6, n=n_pts, bins=2, amp=0.15, dig=1)))
        for amp in amp_list:
            jobs.append((f"amp_{int(round(amp*1000)):03d}mV", dict(fs=10e6, n=1536, bins=2, amp=amp, dig=1)))

        print(f"[sweeps] Launching {len(jobs)} sky130A transient jobs across {args.jobs} workers...", flush=True)
        tran_results = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
            futs = {
                ex.submit(run_closed_loop, args.pdk_root, args.outdir, args.ngspice, tag, **kw): tag
                for tag, kw in jobs
            }
            for fut in concurrent.futures.as_completed(futs):
                tag = futs[fut]
                res = fut.result()
                tran_results[tag] = res
                print(f"  DONE {tag:14s}: fP={res['fP_mhz']:.2f}M vcp=[{res['vcp_min']:.2f},{res['vcp_max']:.2f}] SNDR={res['sndr_50k']:.1f} HD2={res['hd2']:.1f} HD3={res['hd3']:.1f}", flush=True)
        summary["fs_sweep"] = [tran_results[f"fs_{m:.1f}M"] for m in fs_list]
        # Include 0.15 V/side from fs_10.0M in sorted amp_sweep
        all_amps = sorted(amp_list + [0.15])
        summary["amp_sweep"] = [
            tran_results["fs_10.0M"] if abs(a - 0.15) < 1e-6 else tran_results[f"amp_{int(round(a*1000)):03d}mV"]
            for a in all_amps
        ]

    out_json = os.path.join(args.outdir, f"issue2_{args.only}.json")
    with open(out_json, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Saved {out_json}", flush=True)


if __name__ == "__main__":
    main()
