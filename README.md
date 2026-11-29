![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/ci/badge.svg)

# `tt_um_arcadia1_vco_adc` — 1.8-V Second-Order Closed-Loop VCO ΔΣ ADC (`sky130A`)

**Author:** Zhishuai Zhang · **Shuttle:** Tiny Tapeout SKY26e (`1×2` analog tile, `161.0 × 225.76 µm²`) · **Revision:** `V2_A5 / V2_03`

- **Interactive 3D GDS Showcase:** [vco-dsm.tokenzhang.com](https://vco-dsm.tokenzhang.com/)
- **Web Technical Report:** [vco-dsm.tokenzhang.com/report.html](https://vco-dsm.tokenzhang.com/report.html)
- **6-Page IEEE Technical Report (PDF):** [report/vco_adc_report.pdf](report/vco_adc_report.pdf)
- **Live Interactive Schematic:** [Analog Canvas](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)
- **Datasheet & Verification Record:** [docs/info.md](docs/info.md) · [VERIFICATION.md](VERIFICATION.md)

---

## Overview / 中文摘要

**English:** `tt_um_arcadia1_vco_adc` is a 1.8-V pseudo-differential second-order continuous-time closed-loop VCO ΔΣ ADC in SkyWater 130 nm CMOS (`sky130A`). Each mirrored half cascades a common-centroid low-1/f 5T OTA-C integrator (protected by a zero-static-power 5-FET Miller-compensated brick-wall active clamp `CLAMP_A5`) with a 7-stage current-starved ring VCO quantizer, two-rank `dfxtp_1` phase sampling isolated from external pins by dedicated `buf_4` buffers, on-chip `xor2_1` phase differentiation, and an intrinsically barrel-shifted 7-element NRZ resistor DAC. Off-chip DSP computes `yP[n] = popcount(PHP[n] ^ PHP[n-1])`, `yN[n]` identically, and differential output `y[n] = yN[n] − yP[n]`.

**中文摘要：** 本项目是基于 `sky130A` 工艺（Tiny Tapeout SKY26e `1×2` 模拟 tile，`161.0 × 225.76 µm²`）的 1.8 V 伪差分二阶闭环 VCO ΔΣ ADC。每半通道级联共质心低 1/f 噪声 5T OTA-C 积分器（内置零静态功耗 5 管米勒补偿砖墙主动钳位 `CLAMP_A5`）、7 级饿电流环形压控振荡器、经独立 `buf_4` 引脚缓冲隔离的两级 `dfxtp_1` 相位采样与片上 `xor2_1` 差分器，以及自带一阶固有 DEM 的 7 元 NRZ 电阻 DAC。全晶体管扁平 PEX 六角真带内（`14.65 kHz`，`HD3 = 43.95 kHz` 严格带内）签核达到 `69.0–70.6 dB` SNDR，计入 BSIM4 实噪后的总 SNDR 峰值位于单边 `±0.125 V`（`72.2 dB`，推荐线性输入 `±0.10–±0.20 V/side`），并完整通过 Magic DRC（0 错）、Netgen LVS（54/54 引脚唯一匹配）与 Tiny Tapeout Precheck（16/16）。完整中文验证记录见 [VERIFICATION.md](VERIFICATION.md)。

---

## Key Performance Summary

| Metric | Value (`V2_A5 / V2_03`) | Conditions / Notes |
| :--- | :--- | :--- |
| **Technology / Area** | `sky130A` · `161.0 × 225.76 µm²` | Tiny Tapeout `1×2` tile (`699 × decap_12`) |
| **Supply / Clock / BW / OSR** | `1.80 V ± 10%` · `10 MHz` · `50 kHz` · `100` | PVT-safe clock window `9.0–11.5 MHz` (`8–12 MHz` @ TT) |
| **Full-Scale / Recommended Input** | `±0.30 V/side` FS (`±0.60 V` diff @ `0.90 V` CM) | Recommended linear swing **`±0.10–±0.20 V/side`** (`±0.20–±0.40 V` diff) |
| **Peak SNDR (incl. BSIM4 noise)** | **`72.2 dB` @ `±0.125 V/side` (`-7.7 dBFS`)** | `74.3 dB` noiseless @ `±0.10 V/side`; `71.8 dB` sch. @ `±0.15 V/side` (`-6 dBFS`) |
| **Full-Transistor Flat-PEX SNDR** | **`70.1 dB` TT (`69.0–70.6 dB` across 6/6 PVT)** | `fin = 14.65 kHz`, `HD3 = 43.95 kHz` in-band, `16 × 1 pF` pin loads, `2,443` PEX caps |
| **Flat-PEX SNR / HD2 / HD3** | `77.7–81.9 dB` / `-76.8..-77.8 dBc` / `-70.4..-72.5 dBc` | All 6 flat-PEX corners (`tt`, `ss_85`, `ff_m20`, `sf`, `fs`, `fs_ll`) |
| **BSIM4 Input-Referred Noise** | `22.9 µVrms` (`100 Hz–50 kHz`) | `79.3 dB` SNR ceiling @ `-6 dBFS` · **`85.3 dB` FS DR** (`0.00 dB` clamp penalty) |
| **21-Corner PVT+R/C & 16-Seed MC** | `68.5–73.4 dB` (`1.8/1.98 V`) · `71.1 dB` MC median | `21/21` lock; MC `σ = 1.17 dB`, diff. DC offset `σ = 0.016 LSB` |
| **Anti-Latchup Clamp (`CLAMP_A5`)** | `f_VCO ≤ 6.66 MHz` (`< 0.75 fs = 7.5 MHz`) | `10/10` schematic + `4/4` flat-PEX stress PASS (`0.0%` static power) |
| **Power Consumption (`1.80 V`)** | **`173.4 µW` core** (`312.3 µW` flat-PEX w/ `16 × 1 pF`) | `96.4 µA` core (`173.5 µA` total PEX TT) |
| **Physical Sign-Off** | **0 DRC · Unique LVS (`54/54`) · 16/16 Precheck** | `195/195` devices, `144/144` nets, `0` port warnings |

---

## Quick Start & Reproducibility

### 1. Tool Versions & Dependencies

Sign-off was performed with:
- **PDK:** `sky130A` (`open_pdks 0536d02d`, installed via `volare` under `$PDK_ROOT/sky130A`)
- **Circuit simulator:** `ngspice-46` / `ngspice-47` built with KLU + OpenMP
- **Layout / DRC / Extraction / LVS:** `magic 8.3.685`, `netgen 1.5.324`, Tiny Tapeout `tt-support-tools` (`ttsky26e`)
- **Python (≥ 3.10):**

```bash
pip install -r requirements.txt
```

### 2. Common Commands (`Makefile`)

Run `make help` to see all targets:

```bash
# Behavioral second-order loop sweep + RP2350 decoder smoke test + repo integrity checks (no PDK required)
make ci

# Behavioral model sweep only (model/so_model.py)
make model

# Typical sky130A schematic transient (requires ngspice + PDK_ROOT/sky130A)
make sim-tran PDK_ROOT=~/.volare

# Supplemental Issue #2 characterization (dfxtp_1 metastability, fs=5..12 MHz, amplitude DR, VDD PSRR)
make sim-issue2 PDK_ROOT=~/.volare

# Regenerate layout, GDS/LEF, Magic DRC, extraction, and Netgen LVS
# Supports native host tools (CONTAINER_ENGINE=none, default) or podman/docker:
PDK_ROOT=~/.volare TT_TOOLS_DIR=/path/to/tt-support-tools make layout RUN_DIR=v2_check
# Example using a container image:
CONTAINER_ENGINE=podman LAYOUT_IMAGE=ghcr.io/tinytapeout/tt-precheck:latest \
  WORK_DIR=$PWD/runs PDK_ROOT=~/.volare bash layout/flow.sh v2_check

# Regenerate IEEE vector PDF figures (report/figs/*.pdf) and web JSON (site/data/sim_data.json)
make figures
make site-data

# Sync canonical assets (docs/img/core_layout.jpg, report PDF & schematics) into site/assets/ and preview locally
make site-serve PORT=8789
```

### 3. Direct Script Usage

- **VCO tuning / linearity sweeps:** `python3 sim/fsweep.py <pdk_root> <outdir>` and `python3 sim/vco_lin.py <pdk_root> <outdir>`
- **Full-tile schematic or PEX transient:** `python3 sim/so_tran.py <pdk_root> <outdir> mode=sch|pex corner=tt temp=27 fs=10e6 n=2048 amp=0.15 bins=3 dig=0`
- **Hardware capture & decode (Tiny Tapeout RP2350 demo board):**
  ```bash
  pip install -r test/requirements.txt
  mpremote run test/capture_vco_adc.py
  mpremote cp :vco_adc.bin .
  python3 test/decode_vco_adc.py vco_adc.bin --fs 10e6 --bw 50e3
  ```

---

## Repository Structure & Single-Source Policy

| Path | Role | Source-of-Truth / Generated Note |
| :--- | :--- | :--- |
| `layout/gen_layout.py`, `devlib.py`, `plan_ff.py`, `flow.sh` | Procedural sky130A layout generator, hand-drawn OTA/VCO/clamp/RDAC primitives, FF placement search, and build/DRC/LVS script | **Canonical layout source.** Always edit here and regenerate rather than hand-editing `.mag`/`.gds`. |
| `gds/`, `lef/`, `mag/` | Final tapeout layout (`tt_um_arcadia1_vco_adc.gds`, `.lef`, `.mag`) | **Generated from `layout/gen_layout.py`.** Committed because Tiny Tapeout's `custom_gds` CI requires pre-built `gds/` and `lef/`. |
| `netlist/so_core.spice`, `vco_core.spice` | Parametrized V2 OTA-C loop, clamp, bias, and 7-stage VCO netlists | **Canonical schematic simulation netlists.** |
| `canvas/ws/project.icproj.json` | Analog Canvas schematic project (`canvas/act/mk*.py` helper scripts) | **Canonical schematic drawing source** (published to [Analog Canvas](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)). Scratch JSON/PNG drafts are git-ignored. |
| `verify/` | LVS reference netlists, flat extracted PEX netlist (`234 KB`), Magic/Netgen/Precheck sign-off reports, KLayout render scripts | Sign-off evidence matching `gds/tt_um_arcadia1_vco_adc.gds`. |
| `sim/` | `ngspice` characterization harnesses (`so_tran.py`, `fsweep.py`, `vco_lin.py`, `issue2_char.py`) | Reproducible SPICE benches for PVT, PEX, metastability, `fs`, DR, and PSRR. |
| `model/` | Behavioral second-order VCO ΔΣ loop model (`so_model.py`, `vco_adc_model.py`) | Fast Python model smoke-tested in GitHub Actions (`ci.yaml`). |
| `test/` | MicroPython RP2350 PIO+DMA capture script (`capture_vco_adc.py`) and off-chip decoder (`decode_vco_adc.py`) | Decoder roundtrip verified in GitHub Actions (`ci.yaml`). |
| `docs/info.md`, `docs/img/core_layout.jpg` | Tiny Tapeout datasheet (theory, bring-up, drive requirements, edge cases) & layout image | **`core_layout.jpg` single source** synced to `site/assets/` by `scripts/sync_site_assets.py`. |
| `VERIFICATION.md` | Detailed Chinese sign-off & supplemental verification record | Covers physical sign-off, 6/6 flat-PEX, 21 PVT, 16 MC, metastability, `fs` sweep, DR, and PSRR. |
| `report/` | 6-page IEEE LaTeX report (`vco_adc_report.tex`, `vco_adc_report.pdf`), vector figures (`gen_figures.py`), and locked simulation data (`report/data/`, ~2.2 MB) | **`report/data/`** is committed so `gen_figures.py` and `scripts/export_site_data.py` reproduce all report figures and `site/data/sim_data.json` deterministically without multi-hour PEX re-runs. |
| `site/` | Static showcase site (`index.html`, `report.html`, WebGL 3D GDS explorer, live ADC model, interactive charts) | Duplicate PDF/images are **not tracked** in `site/assets/`; `scripts/sync_site_assets.py` copies them from `docs/` and `report/` during local builds and GitHub Pages CI. `site/vendor/` bundles Three.js locally for offline/CDN-free reliability. |
| `scripts/` | `sync_site_assets.py` and `export_site_data.py` | Enforces single-source asset & JSON synchronization. |
| `src/project.v`, `info.yaml` | Tiny Tapeout blackbox Verilog stub & project metadata (`ttsky26e`) | Required by Tiny Tapeout `gds` and `docs` workflows. |
