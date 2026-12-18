![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/ci/badge.svg)

# `tt_um_arcadia1_vco_adc` — 1.8-V Second-Order Closed-Loop VCO ΔΣ ADC with On-Chip `Sinc³` CIC (`sky130A`)

**Author:** Zhishuai Zhang · **Shuttle:** Tiny Tapeout SKY26e (`1×2` analog tile, `161.0 × 225.76 µm²`) · **Revision:** `V3 / v3_b`

- **Interactive 3D GDS Showcase:** [vco-dsm.tokenzhang.com](https://vco-dsm.tokenzhang.com/)
- **Preprint (arXiv):** [arXiv:2612.18739](https://arxiv.org/abs/2612.18739)
- **Web Technical Report:** [vco-dsm.tokenzhang.com/report.html](https://vco-dsm.tokenzhang.com/report.html)
- **Technical Report (PDF, 10 pages):** [report/vco_adc_report.pdf](report/vco_adc_report.pdf)
- **Live Interactive Schematic:** [Analog Canvas](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)
- **Datasheet & Verification Record:** [docs/info.md](docs/info.md) · [VERIFICATION.md](VERIFICATION.md)

---

## Overview / 中文摘要

**English:** `tt_um_arcadia1_vco_adc` (V3 / `v3_b`) is a 1.8-V pseudo-differential second-order continuous-time closed-loop VCO ΔΣ ADC in SkyWater 130 nm CMOS (`sky130A`) packed inside a single Tiny Tapeout `1×2` analog tile (`161.0 × 225.76 µm²`, `met1–met4` only). Each mirrored half cascades a common-centroid low-1/f 5T OTA-C integrator (with dual identical `26×19.2 µm²` MIM caps = `2.02 pF` and a zero-static-power 5-FET Miller-compensated anti-latchup clamp `CLAMP_A5`), a **PMOS-input auxiliary-OTA linearized V-to-I** (`aux_ota_p` + `1:4` poly divider + shared interdigitated `3:3:4` resistor array `RARR` + ratio-tracked PMOS subtractor `XMsub`), a 7-stage current-starved ring VCO (`fs = 20 MHz`, `f0 = 5.0 MHz`, `OSR = 200`), isolated two-rank `dfxtp_1` phase sampling, and **length-matched `xor2_4` NRZ resistor DAC drivers**. The bottom decap area houses a hardened **dual-mode 3rd-order `Sinc³` CIC decimation filter** (`vco_cic_decim`, `R = 64`, `312.5 kS/s` 15-bit signed PCM + 50% `DRDY` when `ui_in[0] = 0`; hard clock-gated off via `dlclkp_1` with raw phase bypass when `ui_in[0] = 1`).

**中文摘要：** 本项目（V3 / `v3_b`）在完全不变的 Tiny Tapeout SKY26e `1×2` 模拟 tile（`161.0 × 225.76 µm²`，单 `1.8 V`，仅 `met1–met4`）内，实现了**辅助运放线性化低失真二阶闭环 VCO ΔΣ ADC + 片上双模 3 阶 `Sinc³` CIC 第一级抽取滤波器**。全部数据为流片前 `ngspice-44/47` 后仿（无实测硅片数据），版图提取为纯电容扁平 PEX（`Magic MODE=pexc`，不含走线电阻/商用 IR/EM 工具签核）。在 `fs = 20 MHz` 下，**100% 纯 BSIM4 模拟+反馈核 C-only 扁平 PEX（`1,842` 管，零 XSPICE）** 的 `14.65 kHz`（`N=4096`，`HD3=43.95 kHz` 严格带内）SNDR 为 **`77.2 dB`（CIC 口径，`HD2=-89.6`, `HD3=-79.3 dBc`） / `76.7 dB`（raw_rect） / `75.2 dB`（raw_hann）**；`9.77 kHz`（`N=2048` 单周期窗）为 **`79.5 dB`（CIC，`HD2=-93.9`, `HD3=-82.0 dBc`） / `69.3 dB`（raw）**；独立 `.noise` 全路径 BSIM4 实噪 `23.9 µVrms`（`tt`，全角 `21.1–28.2 µVrms`，名义满量程 `±0.604 V` 下 `85.0 dB` DR；实际 `-1.5 dBFS` MSA 线性满量程下 `83.5 dB` DR），合成后仿 SNDR `75.0–76.2 dB`（`FoM_S = 158.4 dB` / `570 fJ/step`，含片上 CIC 全芯 `156.4 dB` / `917 fJ/step` / `484 µW` 估算）。终版流片 `b3f02de` GDS 实测通过 Magic DRC（全芯与 CIC 宏均 0 错，`magic 8.3.698`）、Netgen LVS（`53/53` 顶层引脚、`9,817` 终版晶体管唯一匹配）、Tiny Tapeout 官方 Precheck（16/16）、3 角宏及顶层联合 OpenRCX+OpenSTA（加可复现全芯片 9,817-FET BSIM4 PEX 瞬态实测 `ff/tt/ss` hold 裕量 `+199.9/+534.3/+1124.0 ps`，见 `digital/macro/pex_hold_report.txt`）、8 角扁平 PEX 模拟核 PVT+VDD 后仿（`dig=1`，`74.3–80.0 dB` CIC / `72.6–77.0 dB` raw_hann）、4/4 防锁死压力测试（`≤14.68 MHz < 0.75·fs = 15 MHz`）及 `20 µs` 全芯片实时 CIC 功能仿真。完整中文验证记录见 [VERIFICATION.md](VERIFICATION.md)。

---

## Key Performance Summary (`V3 / v3_b` vs `V2_A5`, Pre-Silicon C-Only PEX)

> **Sign-off scope note:** All metrics below are **pre-silicon `ngspice-44/47` post-layout simulations** using **C-only flat PEX** (`Magic MODE=pexc`, `cthresh=0.01 fF`, no wire resistance / commercial IR-EM sign-off; analytical hand-calculated IR/EM/antenna/RARR budgets are audited in `scripts/calc_phys_budgets.py`). Dynamic sign-off distinguishes two scopes: nominal `tt` runs (`v3b_bsim4_14k/9k`, `1,842` FETs, `167.3 µA`) are **100% ALL-BSIM4 zero-XSPICE**, while the 8-corner PVT sweep (`corners`, `tt = 117.1 µA`) pairs the flat-PEX analog core with XSPICE behavioral digital (`dig=1`). Transistor counts: **`1,842` FETs** = final analog + feedback-digital core (`MODE=pexc_core`); **`9,395` FETs** = pre-`XMvrst` full-chip CIC snapshot (20 µs live CIC run); **`9,817` FETs** = final taped-out `b3f02de` GDS (`verify/tt_um_arcadia1_vco_adc_pex.spice`, LVS-verified directly on `b3f02de`).

| Metric (`BW = 50 kHz`, `VDD = 1.80 V`, `-6 dBFS = ±0.15 V/side`) | `V2_A5` (previous) | **`V3 / v3_b` (canonical `v3_summary.json`)** | Notes |
| :--- | :---: | :---: | :--- |
| **Technology / Area** | `sky130A` · `161.0 × 225.76 µm²` | **`sky130A` · `161.0 × 225.76 µm²`** | Fixed TT `1×2` tile (`met1–met4`, `132 decap_12` + CIC macro) |
| **Clock / `f0` / OSR** | `10 MHz` / `2.5 MHz` / `100` | **`20 MHz` / `5.0 MHz` / `200`** | On-chip CIC `R=64` (`312.5 kS/s` PCM; host LPF + `-1.11 dB @ 50 kHz` droop comp.; `-44.3 dB` first-alias rejection @ `262.5 kHz`) |
| **ALL-BSIM4 C-Only PEX (`14.65 kHz`, `N=4096`)** | `70.1 dB` (`-77.8 / -71.9 dBc`) | **`77.2 dB` CIC / `76.7 dB` raw_rect / `75.2 dB` raw_hann** | `HD2 = -89.6 / -87.6 dBc`, `HD3 = -79.3 / -80.1 dBc` (`1,842`-FET zero-XSPICE core PEX) |
| **ALL-BSIM4 C-Only PEX (`9.77 kHz`, `N=2048` 1-cycle)** | `~71.5 dB` (`~-74 dBc`) | **`79.5 dB` CIC (`-93.9 / -82.0 dBc`) / `69.3 dB` raw (`-76.3 / -75.4 dBc`)** | Short 1-cycle window (`bins=1`); reproduced by `scripts/export_v3_report_data.py` |
| **8-Corner PVT + `VDD ± 10%` PEX (`14.65 kHz`, `dig=1`)** | `69.0–70.6 dB` (6 nom) / `63.4 dB` (`1.62 V` sch) | **`76.6–80.0 dB` (6 nom) · `76.5 / 74.3 dB` (`1.62 / 1.98 V`)** | Flat-PEX analog core + XSPICE behavioral digital (`raw_hann`: **`72.6–77.0 dB`**); zero limit cycling across all 8 corners |
| **BSIM4 Input-Referred Noise (`100 Hz–50 kHz`)** | `22.9 µVrms` (`79.3 dB` / `85.3 dB` DR) | **`23.9 µVrms` `tt` (`21.1–28.2 µVrms` PVT; `79.0 dB` @ `-6 dBFS`)** | Worst `ss/85°C/1.62V` = `28.2 µVrms` (`77.5 dB`); nom. FS DR = **`85.0 dB`**, MSA (`-1.5 dBFS`) DR = **`83.5 dB`** |
| **Combined Post-Layout SNDR (PEX + BSIM4 noise)** | `69.6 dB` (`11.27 ENOB`) | **`75.0 dB` (`14.65 k`) / `76.2 dB` (`9.77 k` CIC)** | Power-sum of C-only flat-PEX + independent `.noise` floor at `-6 dBFS` |
| **Power (`1.80 V`)** | `173.5 µW` core / `312.3 µW` raw PEX | **`210.8 µW` analog / `301.1 µW` ADC+DFF+XOR4 / `484.2 µW` est. full chip+CIC** | Reconciled analog core `114.87 + 2.19 = 117.06 µA`; full-chip CIC (`268.9 µA`) saves `97 µW` vs raw (`323.0 µA`) |
| **Schreier `FoM_S` / Walden `FoM_W` (post-layout)** | `151.7 dB` / `1,264 fJ/step` | **`158.4 dB` (`570 fJ/step`) ADC · `156.4 dB` (`917 fJ/step`) w/ CIC** | Analog core `160.0 dB` (`399 fJ/step`); DR-FoM `167.2 dB` nom. / **`165.7 dB`** MSA (`165.1 dB` w/ CIC) |
| **Anti-Latchup Clamp (`CLAMP_A5`)** | `4/4 PASS` (`≤ 6.66 MHz < 7.5 MHz`) | **`4/4 PASS` (`≤ 14.68 MHz < 15.0 MHz`)** | Monotonic XOR peak at `fs/2 = 10 MHz`; net-feedback polarity inversion at `0.75·fs = 15 MHz` |
| **Physical & Digital Sign-Off (`b3f02de` GDS)** | `0` DRC · Unique LVS · `16/16` Precheck | **`0` DRC (`magic 8.3.698`) · Unique LVS (`53/53` pins, `9,817` FETs) · `16/16` Precheck · 3-Corner OpenSTA + BSIM4 Hold** | Setup `+29.2/+23.9 ns` (`ss`), internal hold `+0.11 ns` (`ff`); top+macro `ff` hold `+0.023 ns` nom (`-0.077 ns` w/ `100 ps` unc under conservative PDK OpenRCX); verified positive on silicon by 9,817-FET BSIM4 PEX (`digital/macro/pex_hold_report.txt`) |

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

# Regenerate V3 layout, GDS/LEF, Magic DRC (top + CIC macro), extraction, PEX (`RUN_PEX=all`), and Netgen LVS
# Add SYNC_TO_REPO=1 to overwrite committed gds/lef/mag/verify/macro DRC artifacts (default checks SHA256 parity):
CONTAINER_ENGINE=docker LAYOUT_IMAGE=ghcr.io/tinytapeout/tt-precheck:ttsky26e \
  RUN_PEX=all SYNC_TO_REPO=0 WORK_DIR=$PWD/runs PDK_ROOT=~/.volare bash layout/flow.sh v3_check

# Regenerate 3-corner OpenRCX+OpenSTA reports (sta_report.txt + sta_top_report.txt) and 8-corner analog sign-off:
make sta PDK_ROOT=/pdk
make analog-signoff PDK_ROOT=/pdk

# Preview showcase site locally
make site-serve PORT=8789
```

### 3. Hardware Bring-Up (Tiny Tapeout RP2350 Demo Board)

- **`ui_in[0]` (`MODE_RAW`) is an unsynchronized static configuration strap:** change it only while `rst_n = 0` (or `clk = 0`). Toggling `ui_in[0]` asynchronously while `clk` runs can trigger `sky130_fd_sc_hd__dlclkp_1` clock-gating runt glitches/skew, combinational glitches on the 16 `mux2_4` outputs, and 3 stale CIC frames (`~9.6 µs`); held static before `rst_n` release, `dlclkp_1` is glitch-free.
- **Default on-chip CIC mode (`ui_in[0] = 0`, `clk = 20 MHz`):** Sample `{uio_out[6:0], uo_out[7:0]}` as a 15-bit signed two's-complement word on every `posedge uio_out[7]` (`DRDY = 312.5 kHz`, 50% duty).
- **Raw phase debug mode (`ui_in[0] = 1`, `clk = 20 MHz`):** CIC clocks are hard-gated off; capture all 16 raw outputs with `test/capture_vco_adc.py` (sets `tt.ui_in = 1` and clocks PIO at `20 MHz`) and decode via `python3 test/decode_vco_adc.py vco_adc.bin --fs 20e6 --bw 50e3`.

---

## Repository Structure & Single-Source Policy

| Path | Role | Source-of-Truth / Generated Note |
| :--- | :--- | :--- |
| `layout/gen_layout.py`, `devlib.py`, `plan_ff.py`, `flow.sh` | Procedural sky130A layout generator (OTA, `aux_ota_p`, `CLAMP_A5`, `RARR`, `xor2_4` DAC, CIC integration) and DRC/LVS script | **Canonical layout source.** Always edit here and regenerate rather than hand-editing `.mag`/`.gds`. |
| `digital/vco_cic_decim.v`, `digital/macro/` | Dual-mode 3rd-order `Sinc³` CIC RTL (`R=64`, 15-bit PCM + `DRDY`, `dlclkp_1` clock-gating) and hardened DEF/SPICE/pins | **Canonical digital macro source.** Integrated into `layout/gen_layout.py`. |
| `gds/`, `lef/`, `mag/` | Final V3 tapeout layout (`tt_um_arcadia1_vco_adc.gds`, `.lef`, `.mag`) | **Generated from `layout/gen_layout.py`.** Committed because Tiny Tapeout's `custom_gds` CI requires pre-built `gds/` and `lef/`. |
| `netlist/so_core.spice`, `vco_core.spice` | Parametrized V3 OTA-C loop, `aux_ota_p` V-to-I, clamp, bias, and 7-stage VCO netlists | **Canonical schematic simulation netlists.** |
| `canvas/ws/project.icproj.json` | Analog Canvas schematic project (`canvas/act/mk*.py` helper scripts) | **Canonical schematic drawing source** (published to [Analog Canvas](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)). |
| `verify/` | LVS reference netlists, full flat-extracted PEX netlist (`2.2 MB`, `9,817` FETs, `0` negative caps), Magic/Netgen/Precheck sign-off reports | Sign-off evidence verified directly on `b3f02de` `gds/tt_um_arcadia1_vco_adc.gds`. |
| `sim/` | `ngspice` characterization harnesses (`so_tran.py`, `fsweep.py`, `vco_lin.py`, `issue2_char.py`) | Reproducible V3 SPICE benches for PVT, PEX, metastability, `fs`, DR, and PSRR. |
| `model/` | Behavioral second-order VCO ΔΣ loop model (`so_model.py`, `vco_adc_model.py`) & canonical FFT/CIC module (`fft_metrics.py`) | Fast Python model smoke-tested in GitHub Actions (`ci.yaml`). |
| `test/` | MicroPython RP2350 `20 MHz` PIO+DMA capture (`capture_vco_adc.py`), decoder (`decode_vco_adc.py`), & CIC RTL/PnR TB (`verify_cic.py`) | Decoder roundtrip, Verilator lint, and 0.0 LSB RTL/PnR/Python CIC parity verified in CI (`ci.yaml`). |
| `docs/info.md`, `docs/img/core_layout.jpg` | Tiny Tapeout datasheet (V3 architecture, dual-mode pinout, bring-up) & V3 layout image | **`core_layout.jpg` single source** synced to `site/assets/` by `scripts/sync_site_assets.py`. |
| `VERIFICATION.md` | Detailed Chinese V3 sign-off record | Covers `b3f02de` LVS/DRC/OpenSTA, `1,842`-FET ALL-BSIM4 flat-PEX, 8-corner PVT+VDD, 4/4 anti-latchup, mismatch MC, noise & FoM. |
| `report/`, `site/`, `scripts/` | 10-page LaTeX technical report, static showcase site (3D GDS explorer, live model), and asset/data sync scripts | Enforced by GitHub Actions (`ci.yaml`, `gds.yaml`). |
| `src/project.v`, `info.yaml` | Tiny Tapeout blackbox Verilog stub & project metadata (`ttsky26e`, `clock_hz: 20000000`) | Required by Tiny Tapeout `gds` and `docs` workflows. |
