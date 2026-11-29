![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/ci/badge.svg)

# `tt_um_arcadia1_vco_adc` — 1.8-V Second-Order Closed-Loop VCO ΔΣ ADC with On-Chip `Sinc³` CIC (`sky130A`)

**Author:** Zhishuai Zhang · **Shuttle:** Tiny Tapeout SKY26e (`1×2` analog tile, `161.0 × 225.76 µm²`) · **Revision:** `V3 / v3_b`

- **Interactive 3D GDS Showcase:** [vco-dsm.tokenzhang.com](https://vco-dsm.tokenzhang.com/)
- **Web Technical Report:** [vco-dsm.tokenzhang.com/report.html](https://vco-dsm.tokenzhang.com/report.html)
- **6-Page IEEE Technical Report (PDF):** [report/vco_adc_report.pdf](report/vco_adc_report.pdf)
- **Live Interactive Schematic:** [Analog Canvas](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)
- **Datasheet & Verification Record:** [docs/info.md](docs/info.md) · [VERIFICATION.md](VERIFICATION.md)

---

## Overview / 中文摘要

**English:** `tt_um_arcadia1_vco_adc` (V3 / `v3_b`) is a 1.8-V pseudo-differential second-order continuous-time closed-loop VCO ΔΣ ADC in SkyWater 130 nm CMOS (`sky130A`) packed inside a single Tiny Tapeout `1×2` analog tile (`161.0 × 225.76 µm²`, `met1–met4` only). Each mirrored half cascades a common-centroid low-1/f 5T OTA-C integrator (with dual identical `26×19.2 µm²` MIM caps = `2.02 pF` and a zero-static-power 5-FET Miller-compensated anti-latchup clamp `CLAMP_A5`), a **PMOS-input auxiliary-OTA linearized V-to-I** (`aux_ota_p` + `1:4` poly divider + shared `3:3:4` common-centroid resistor array `RARR` + ratio-tracked PMOS subtractor `XMsub`), a 7-stage current-starved ring VCO (`fs = 20 MHz`, `f0 = 5.0 MHz`, `OSR = 200`), isolated two-rank `dfxtp_1` phase sampling, and **length-matched `xor2_4` NRZ resistor DAC drivers**. The bottom decap area houses a hardened **dual-mode 3rd-order `Sinc³` CIC decimation filter** (`vco_cic_decim`, `R = 64`, `312.5 kS/s` 15-bit signed PCM + 50% `DRDY` when `ui_in[0] = 0`; hard clock-gated off via `dlclkp_1` with raw phase bypass when `ui_in[0] = 1`).

**中文摘要：** 本项目（V3 / `v3_b`）在完全不变的 Tiny Tapeout SKY26e `1×2` 模拟 tile（`161.0 × 225.76 µm²`，单 `1.8 V`，仅 `met1–met4`）内，实现了**辅助运放线性化低失真二阶闭环 VCO ΔΣ ADC + 片上双模 3 阶 `Sinc³` CIC 抽取滤波器**。相比 V2，V3 通过 `aux_ota_p` + `3:3:4` 共质心电阻阵列 `RARR` + 比例跟踪减法器压制 VCO 三次失真，并升级 `xor2_4` 强驱动与等长 `met3` 配平压制纯 BSIM4 偶次失真，在 `fs = 20 MHz` 下将 **100% 纯 BSIM4 扁平 PEX（1,840 管，零 XSPICE）** 的 `14.65 kHz`（`HD3 = 43.95 kHz` 严格带内）SNDR 从 V2 的 `70.1 dB` 提升至 **`77.5 dB`**（`HD2 = -89.9 / -93.3 dBc`，`HD3 = -79.3 dBc`），`9.77 kHz` 达 **`79.7 dB`（`HD2 = -89.2 dBc`, `HD3 = -83.0 dBc`）**；叠加 `21.9 µVrms` BSIM4 实噪后实芯 SNDR 达 `75.5–76.7 dB`（`FoM_S = 157.7–158.9 dB`，含片上 CIC 全芯 `156.8 dB` / `484 µW`）。同时完整通过 Magic DRC（0 错）、Netgen LVS（0 属性误差唯一匹配）、Tiny Tapeout 官方 Precheck（16/16）、8 角 PVT+VDD 后仿、4/4 防锁死压力测试及全芯 9,395+ 管实时 CIC 仿真。完整中文验证记录见 [VERIFICATION.md](VERIFICATION.md)。

---

## Key Performance Summary (`V3 / v3_b` vs `V2_A5`)

| Metric (`BW = 50 kHz`, `VDD = 1.80 V`, `-6 dBFS = ±0.15 V/side`) | `V2_A5` (previous) | **`V3 / v3_b` (current)** | Notes |
| :--- | :---: | :---: | :--- |
| **Technology / Area** | `sky130A` · `161.0 × 225.76 µm²` | **`sky130A` · `161.0 × 225.76 µm²`** | Fixed TT `1×2` tile (`met1–met4`, `132 decap_12` + CIC macro) |
| **Clock / `f0` / OSR** | `10 MHz` / `2.5 MHz` / `100` | **`20 MHz` / `5.0 MHz` / `200`** | `ui_in[0]=0`: `312.5 kS/s` 15-bit PCM + `DRDY`; `=1`: raw bypass |
| **ALL-BSIM4 Flat-PEX (`14.65 kHz`, `HD3=43.95 kHz`)** | `70.1 dB` (`-77.8 / -71.9 dBc`) | **`77.5 dB` CIC / `77.6 dB` RAW (`-89.9 / -79.3 dBc`)** | Zero-XSPICE `1,840`-FET flat-PEX (`gear / 0.5 ns`) |
| **ALL-BSIM4 Flat-PEX (`9.77 kHz`, `HD3=29.30 kHz`)** | `~71.5 dB` (`~-74 dBc`) | **`79.7 dB` (`SNR=83.4`, `HD2=-89.2`, `HD3=-83.0 dBc`)** | Zero-XSPICE `1,840`-FET flat-PEX (`gear / 1e-4 / 0.5 ns`) |
| **8-Corner PVT + `VDD ± 10%` PEX (`14.65 kHz`)** | `69.0–70.6 dB` (6 nom) / `63.4 dB` (`1.62 V` sch) | **`75.7–79.5 dB` (6 nom) · `76.9 / 74.0 dB` (`1.62 / 1.98 V`)** | Zero limit cycling across all 8 extracted corners |
| **BSIM4 Input-Referred Noise (`100 Hz–50 kHz`)** | `22.9 µVrms` (`79.3 dB` / `85.3 dB` DR) | **`21.39 µVrms` FE / `~21.9 µVrms` full (`79.7 dB` / `85.7 dB` DR)** | V3 moves from distortion-limited to noise-floor-limited |
| **Real-Silicon Combined SNDR (PEX + BSIM4 noise)** | `69.6 dB` (`11.27 ENOB`) | **`75.5 dB` (`14.65 k`) / `76.7 dB` (`9.77 k`, `12.45 ENOB`)** | Power-sum of flat-PEX + thermal/1/f noise at `-6 dBFS` |
| **Power (`1.80 V`)** | `173.5 µW` core / `312.3 µW` raw PEX | **`210.8 µW` analog / `301.1 µW` ADC+DFF+XOR4 / `484 µW` full chip+CIC** | CIC mode (`~269 µA`) uses **`54 µA` less** than raw mode (`~323 µA`) |
| **Schreier `FoM_S` (real+noise / DR)** | `151.7 dB` / `167.3 dB` | **`158.9 dB` (`160.4 dB` analog) / `167.9 dB` DR (`156.8 dB` w/ CIC)** | Walden `FoM_W`: **`540 fJ/step`** ADC (`867 fJ/step` w/ CIC) |
| **Anti-Latchup Clamp (`CLAMP_A5`)** | `4/4 PASS` (`≤ 6.66 MHz < 7.5 MHz`) | **`4/4 PASS` (`≤ 13.16 MHz < 15.0 MHz`)** | `LS = 1.8 µm`; `31.9 nA` leakage @ `1.06 V` |
| **Physical Sign-Off** | `0` DRC · Unique LVS · `16/16` Precheck | **`0` DRC · Unique LVS (`0` prop err) · `16/16` Precheck** | `9,815` FETs, `26,926` PEX caps, `0` negative caps |

---

## Quick Start & Reproducibility

### 1. Tool Versions & Dependencies

Sign-off was performed with:
- **PDK:** `sky130A` (`open_pdks 0536d02d`, installed via `volare` under `$PDK_ROOT/sky130A`)
- **Circuit simulator:** `ngspice-46` / `ngspice-47` built with KLU + OpenMP
- **Layout / DRC / Extraction / LVS:** `magic 8.3`, `netgen 1.5`, OpenROAD/Yosys (for `vco_cic_decim`), Tiny Tapeout `tt-support-tools` (`ttsky26e`)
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

# Regenerate V3 layout, GDS/LEF, Magic DRC, extraction, and Netgen LVS
CONTAINER_ENGINE=podman LAYOUT_IMAGE=localhost/ldo-layout:dev \
  PRECHECK_IMAGE=localhost/tt-precheck:sky26b \
  WORK_DIR=$PWD/runs PDK_ROOT=~/.volare bash layout/flow.sh v3_check

# Preview showcase site locally
make site-serve PORT=8789
```

### 3. Hardware Bring-Up (Tiny Tapeout RP2350 Demo Board)

- **Default on-chip CIC mode (`ui_in[0] = 0`, `clk = 20 MHz`):** Sample `{uio_out[6:0], uo_out[7:0]}` as a 15-bit signed two's-complement word on every `posedge uio_out[7]` (`DRDY = 312.5 kHz`, 50% duty).
- **Raw phase debug mode (`ui_in[0] = 1`, `clk = 20 MHz`):** CIC clocks are hard-gated off; capture all 16 raw outputs with `test/capture_vco_adc.py` and decode via `python3 test/decode_vco_adc.py vco_adc.bin --fs 20e6 --bw 50e3`.

---

## Repository Structure & Single-Source Policy

| Path | Role | Source-of-Truth / Generated Note |
| :--- | :--- | :--- |
| `layout/gen_layout.py`, `devlib.py`, `plan_ff.py`, `flow.sh` | Procedural sky130A layout generator (OTA, `aux_ota_p`, `CLAMP_A5`, `RARR`, `xor2_4` DAC, CIC integration) and DRC/LVS script | **Canonical layout source.** Always edit here and regenerate rather than hand-editing `.mag`/`.gds`. |
| `digital/vco_cic_decim.v`, `digital/macro/` | Dual-mode 3rd-order `Sinc³` CIC RTL (`R=64`, 15-bit PCM + `DRDY`, `dlclkp_1` clock-gating) and hardened DEF/SPICE/pins | **Canonical digital macro source.** Integrated into `layout/gen_layout.py`. |
| `gds/`, `lef/`, `mag/` | Final V3 tapeout layout (`tt_um_arcadia1_vco_adc.gds`, `.lef`, `.mag`) | **Generated from `layout/gen_layout.py`.** Committed because Tiny Tapeout's `custom_gds` CI requires pre-built `gds/` and `lef/`. |
| `netlist/so_core.spice`, `vco_core.spice` | Parametrized V3 OTA-C loop, `aux_ota_p` V-to-I, clamp, bias, and 7-stage VCO netlists | **Canonical schematic simulation netlists.** |
| `canvas/ws/project.icproj.json` | Analog Canvas schematic project (`canvas/act/mk*.py` helper scripts) | **Canonical schematic drawing source** (published to [Analog Canvas](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)). |
| `verify/` | LVS reference netlists, full flat-extracted PEX netlist (`2.2 MB`, `9,815` FETs, `0` negative caps), Magic/Netgen/Precheck sign-off reports | Sign-off evidence matching `gds/tt_um_arcadia1_vco_adc.gds`. |
| `sim/` | `ngspice` characterization harnesses (`so_tran.py`, `fsweep.py`, `vco_lin.py`, `issue2_char.py`) | Reproducible SPICE benches for PVT, PEX, metastability, `fs`, DR, and PSRR. |
| `model/` | Behavioral second-order VCO ΔΣ loop model (`so_model.py`, `vco_adc_model.py`) | Fast Python model smoke-tested in GitHub Actions (`ci.yaml`). |
| `test/` | MicroPython RP2350 PIO+DMA capture script (`capture_vco_adc.py`) and off-chip decoder (`decode_vco_adc.py`) | Decoder roundtrip verified in GitHub Actions (`ci.yaml`). |
| `docs/info.md`, `docs/img/core_layout.jpg` | Tiny Tapeout datasheet (V3 architecture, dual-mode pinout, bring-up) & V3 layout image | **`core_layout.jpg` single source** synced to `site/assets/` by `scripts/sync_site_assets.py`. |
| `VERIFICATION.md` | Detailed Chinese V3 sign-off record | Covers physical sign-off, 1,840-FET ALL-BSIM4 flat-PEX, 8-corner PVT+VDD, 4/4 anti-latchup, 9k-FET live CIC, noise & FoM. |
| `report/`, `site/`, `scripts/` | 6-page IEEE LaTeX report, static showcase site (3D GDS explorer, live model), and asset/data sync scripts | Enforced by GitHub Actions (`ci.yaml`, `gds.yaml`). |
| `src/project.v`, `info.yaml` | Tiny Tapeout blackbox Verilog stub & project metadata (`ttsky26e`, `clock_hz: 20000000`) | Required by Tiny Tapeout `gds` and `docs` workflows. |
