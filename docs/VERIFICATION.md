# tt_um_arcadia1_vco_adc 验证记录（2026-12-02，V3 终版 `v3_b`）

电路：伪差分二阶闭环 VCO ΔΣ ADC，sky130A（Tiny Tapeout SKY26e `1×2` 模拟 tile，`161.0 × 225.76 µm²`，单电源 `VDPWR = 1.8 V`，仅 `met1–met4`），2 个模拟输入引脚 `ua[0:1]`、模式选择 `ui_in[0]` 与异步复位 `rst_n`。

### 相比 V2（`V2_A5`）的四项核心架构升级
1. **辅助运放线性化 V-to-I + 比例跟踪减法器（压制 VCO 三次失真）**：`vctrl` 经 `1:4` 高阻多晶分压（`162 µm : 54 µm`）送入 PMOS 输入 5T 辅助运放 `aux_ota_p`（`XMaux_n 2/2` 提供 `~4 µA` 尾电流，`XMcaux 4/3`，经 `scripts/run_analog_signoff.py` 在全部 8 个签核角实测 `A0 = 33.8–36.4 dB`、`UGB = 14.4–20.4 MHz`、`PM = 56.5°–60.8°`，`tt = 58.5°`），强迫 `v_s = vctrl / 4` 落在共用叉指 `3:3:4` 电阻阵列 `RARR`（`12` 条 `L = 2.7 µm`：`D0 N1 N2 P1 S1 S2 S3 S4 P2 P3 N3 D11`，由 `scripts/calc_phys_budgets.py` 算得一阶梯度残差 `31.9 ppm`，远小于 `0.3–0.5%` Pelgrom 随机失配）上，并由同阵列匹配基准支路（`VDD/8`）驱动 PMOS 减法管 `XMsub` 精确扣除静态偏置电流（`I(M1)` 与 `vctrl − 0.375 VDD` 成线性关系）。当 `vctrl < 0.375 VDD` 时 `XM1` 截止、`aux_ota_p` 饱和开环且环振停振，由**主 ΔΣ 负反馈环路**（`y = 0` 拉升 `vctrl`）负责无锁死恢复。`vco_core` 环振负载电容 `XMc` 协同版图实测寄生（`~14.5 fF/级`）缩至 `W=1.4, L=0.20 µm`，恢复后仿 `Kvco ≈ 26 MHz/V`；积分电容采用双对称 MIM（`2 × 26×19.2 µm² = 2.02 pF`），采样时钟翻倍至 `fs = 20 MHz`（`OSR = 200`，中心频 `5.0 MHz`）。
2. **`xor2_4` 强驱动 + 左右等长配平 NRZ DAC（压制纯 BSIM4 `HD2`）**：将 14 路 NRZ 电阻 DAC 驱动由 `xor2_1` 升级为 `sky130_fd_sc_hd__xor2_4`（在 V3 实测 `53.8 fF` PEX 线容 + `106 µm` 反馈电阻负载下，经 `scripts/run_analog_signoff.py` 实测传播延迟偏斜 `|t_pLH − t_pHL|` 由 `612.9 ps` 降至 `125.3 ps`，缩小 `4.9×`；`|t_r − t_f|` 由 `1398.5 ps` 降至 `370.2 ps`，缩小 `3.8×`；注：早先轻载估算为 `372.9 / 49.1 ps`，统一按真实 `53.8 fF` PEX 负载口径更新且 `4.9×` 缩减比保持一致），并将 `xor_n[0:6]` 下引至 CIC 的 `met3` 横向走线延展至与 `xor_p[0:6]` 等长（`22.1–22.5 µm`），将纯 BSIM4 扁平后仿左右单端 `HD2` 从 `-46.1 / -46.8 dBc`（`Δ = 0.64 dB`）改善至 **`-55.3 / -55.2 dBc`**（`9.77 kHz` 残差 `0.11 dB`；`14.65 kHz` 为 `-53.3 / -53.6 dBc`，残差 `0.29 dB`），整芯纯 BSIM4 差分 CIC `HD2` 压至 **`-89.6 至 -93.9 dBc`**。
3. **砖墙主动钳位 `CLAMP_A5` 适配 `20 MHz`**：传感管调至 `LS = 1.8 µm`（`tt @ 1.06 V` 漏电仅 `31.9 nA`，`0.00 dB` 噪声与失真代价）。注意两个物理边界的区分：7 级环振 XOR 汉明距离的单调区峰值在 `fs/2 = 10 MHz`（超过后增量斜率变负，但 10–15 MHz 间码值仍在 3.5–7，净反馈仍拉低 `vctrl`），真正净反馈极性相对 3.5 平衡点反转并导致锁死的边界在 `0.75·fs = 15 MHz`。4/4 无复位与满幅过载后仿均被钳位在 **`≤ 14.68 MHz < 15 MHz`**（`ovl_ss162` 峰值 `14.68 MHz`，`ovl_fsll198` 峰值 `9.52 MHz`）并自动回锁 `~5.0 MHz`。
4. **片上双模硬化 3 阶 `Sinc³` CIC 第一级抽取滤波器（`vco_cic_decim`）**：利用底部去耦区集成 `122.36 × 70.72 µm`（26 行、`met1–met3`、467 单元、0 DRC、Unique LVS、与门级网表及 Python 位精确模型 `0.0 LSB` 比特一致，由 `test/verify_cic.py` 每日 CI 校验）的 3 阶 `Sinc³` CIC（`R = 64`，`312.5 kS/s` 15-bit 有符号 PCM + 50% 占空比 `DRDY`）。经 `test/verify_cic.py` 实测截断误差分解：全带宽 AC 为 `0.781 LSB rms`（含 `-0.25 LSB` 向下截断直流偏置总计 `0.820 LSB rms`），`0–50 kHz` 带内总计 **`0.141 LSB rms`**（名义满幅 `±14,336` 下数字 SQNR = **`97.2 dB`**，`-6 dBFS` 下 `91.2 dB`）；其中带内误差由**未整形的输出端 `sub_y[15:1]` 舍弃最低位主导（`0.135 LSB rms`）**，而 Hogenauer `i2/i3` 级间截断经梳状滤波器高通整形后带内仅剩 **`0.048 LSB rms`**（两者方差比 **`7.8×`**，呈弱负相关 `ρ = −0.053` 故非严格 RMS 可加）。由静默 `decap_12` 隔离行与模拟输入/偏置隔离；`ui_in[0]`（`mode_raw`）为**无同步器的静态配置引脚**（仅可在 `rst_n = 0` 或停钟期间切换）：运行时异步拨动 `ui_in[0]` 可能导致 5 个 `sky130_fd_sc_hd__dlclkp_1` ICG 门控产生毛刺/分支偏斜、16 个 `mux2_4` 组合毛刺，并在切回 CIC 时残留 3 帧脏数据（`~9.6 µs`）；在 `rst_n = 0`（或 `clk = 0`）下保持静态配置时 `dlclkp_1` 无毛刺工作。`ui_in[0] = 0`（默认）输出第一级抽取后的 15-bit PCM + `DRDY`（上位机补一级轻量数字低通与 **`-1.11 dB @ 50 kHz`** sinc³ droop 补偿即可达到 50 kHz 规格带宽；首折叠混叠带 `262.5 kHz` 抑制 **`-44.3 dB`**，对总 SNDR 影响 `< 0.01 dB`）；`ui_in[0] = 1` 硬关断全部 CIC 时钟并直出原始相位与监视信号。

> **口径与限制说明**：本文件全部性能指标均为**流片前 `ngspice-44/47` 后仿数据**（尚无实测硅片数据）；版图寄生提取为 **C-only 纯电容扁平 PEX**（`Magic MODE=pexc`，`cthresh=0.01 fF`，不含走线电阻 / 商用工具 IR drop / EM 签核）。两种动态仿真口径严格区分：① **第 2 节标称 `tt` 动态线性度签核（`v3b_bsim4_14k / 9k`，`1,842` 管，`167.3 µA`）为 100% 纯 BSIM4 扁平 PEX、零 XSPICE**；② **第 3 节 8 角 PVT+VDD 扫角（`corners`，含 `tt_27_1v80 = 117.1 µA`）采用扁平 PEX 模拟核 + XSPICE 行为数字门（`sim/so_tran.py mode=pex dig=1`，数字供电电流为 0 且零偏斜）**，用于高效评估全工艺角模拟环路稳定性与三阶失真。三种晶体管数口径分别为：`1,842` 管 = 终版模拟+反馈数字核（`MODE=pexc_core`）；`9,395` 管 = 未加 `XMvrst` 前的全芯片 CIC 实时功能仿真快照；`9,817` 管 = 终版流片 `b3f02de` GDS 的 `verify/tt_um_arcadia1_vco_adc_pex.spice`。

---

## 1. 物理签核与时序/全芯片提取（基于 `b3f02de` GDS `SHA256: 5d5f693b...` 实测复核）

| 签核项目 | 结果 | 报告 / 复现脚本 |
| :--- | :--- | :--- |
| **Magic DRC（全芯片 + CIC 宏）** | **`0 errors` / `0 errors`**（`drc(full)` euclidean，`magic 8.3.698`，`sky130A ciel 0536d02d`，含 GDS SHA256 与工具版本头） | [verify/reports/magic_drc.txt](verify/reports/magic_drc.txt) · [digital/macro/drc3.rpt](digital/macro/drc3.rpt) · [layout/flow.sh](layout/flow.sh) |
| **Netgen LVS** | **`Circuits match uniquely.`（`0` 属性误差，全部 `53/53` 顶层引脚与 `53/53` 模拟 PFET 含 `XMvrst` 唯一匹配）** | [verify/reports/lvs_report.txt](verify/reports/lvs_report.txt) |
| **Tiny Tapeout 官方 Precheck** | **16 / 16 全部 PASS**（Magic DRC + KLayout FEOL/BEOL/offgrid/pin/zero-area + Pin/Boundary/Power/Layer/Cell/urpm/hvtp/Analog/Verilog 黑盒接口检查） | [verify/reports/precheck_results.md](verify/reports/precheck_results.md) |
| **全芯片扁平 PEX（`MODE=pexc`）** | `9,817` 个 BSIM4 晶体管（含 2 颗 `XMvrst`）、`4` 颗 MIM 电容、`146` 条高阻多晶电阻，**`0` 负电容** | [verify/tt_um_arcadia1_vco_adc_pex.spice](verify/tt_um_arcadia1_vco_adc_pex.spice) |
| **硬化 CIC 宏独立 OpenSTA（`vco_cic_decim`）** | 3 角 OpenRCX+OpenSTA（`rules.openrcx.sky130A.nom.magic`）：setup **`+29.21 ns`** @ `ss/100°C/1.60V`，宏内寄存器间 hold **`+0.11 ns`** @ `ff/-40°C/1.95V`（独立输入口在 `ss` 因固定 `set_input_delay -min 0.5 ns` 报 `-0.17 ns`，实际 `ss` 到达时间为 `1.31 ns`，见下行顶层联合签核） | [digital/macro/sta_report.txt](digital/macro/sta_report.txt) · [digital/macro/run_sta.tcl](digital/macro/run_sta.tcl) · [digital/macro/run_all_sta.sh](digital/macro/run_all_sta.sh) |
| **顶层+宏边界联合时序 + 9,817-FET BSIM4 PEX 实测** | 联合 OpenSTA（[top_boundary.v](digital/macro/top_boundary.v) + 宏 OpenRCX SPEF + 顶层 Magic PEX 线容）：setup **`+23.92 ns`** (`ss`)；模拟→CIC 边界（`dffP6 → xqP4 → ucic/_620_`）hold：`tt` **`+0.050 ns` MET**、`ss` **`+0.270 ns` MET**、`ff` 标称 **`+0.023 ns` MET**（保守 PDK 规则提取 `38 fF` 叶子电容叠加 `100 ps` uncertainty 报 `-0.077 ns`；ORFS 规则下 `+0.045 ns` MET）。**直接全芯片 9,817-FET BSIM4 PEX 瞬态实测（`b3f02de` GDS）**确认 3 角 `t_D − t_CLK` 硅片 hold 裕量全为正：**`+199.9 ps`（`ff/-40°C/1.95V`，10 翻转边）、`+534.3 ps`（`tt/25°C/1.80V`，8 边）、`+1124.0 ps`（`ss/100°C/1.60V`，11 边）**（可复现 800 ns `±0.20 V` 签核报告见 [pex_hold_report.txt](digital/macro/pex_hold_report.txt)，由 [run_pex_hold_check.py](scripts/run_pex_hold_check.py) 生成并在 CI 校验 `≥ 100 ps` 裕量下限与 GDS/PEX SHA256；替代早先未入库的 550 ns `±0.15 V` 探索运行 `+184.1/+524.6/+578.3 ps`）。 | [digital/macro/sta_top_report.txt](digital/macro/sta_top_report.txt) · [digital/macro/run_sta_top.tcl](digital/macro/run_sta_top.tcl) · [digital/macro/pex_hold_report.txt](digital/macro/pex_hold_report.txt) · [scripts/run_pex_hold_check.py](scripts/run_pex_hold_check.py) |
| **解析物理预算（手算核查，非商用 RC/EM 工具）** | 经 [scripts/calc_phys_budgets.py](scripts/calc_phys_budgets.py) 基于绘制几何与 SKY130A 方块电阻核算：模拟电源最差压降 **`≤ 2.36 mV`**（`0.13% VDD`，P/N 差 `0.35 mV`）、`met1`（`0.40 µm`）EM 裕量 **`13.5×`**（`23.8 µA` vs `320 µA`）；`vg_m1` / `vs` 天线比 **`2.5` / `1.8`**（`≪ 400`，均有扩散层放电保护）；`RARR` 12 条叉指梯度失配 **`31.9 ppm`**。 | [scripts/calc_phys_budgets.py](scripts/calc_phys_budgets.py) |

---

## 2. 100% 纯 BSIM4 扁平 PEX 签核（零 XSPICE，`1,842` 终版核管，精确 V2 同频同精度）

**仿真设置**：从 `v3_b` GDS 扁平提取的全部非 CIC 晶体管（模拟+反馈数字核：双半通道 OTA + 钳位 + `aux_ota_p` + VCO + 28 个 `dfxtp_1` + 14 个 `xor2_4` + 16 个 `buf_4` + 132 个 `decap_12` + 偏置，零 XSPICE 理想门）叠加版图寄生电容，`ngspice-47`（KLU + OpenMP），Gear 积分，`tmax = 0.5 ns`，`fs = 20 MHz`，单边 `±0.15 V`（差分 `±0.30 V`，`-6.0 dBFS`），`tt / 27°C / 1.80 V`。

| 100% 纯 BSIM4 C-only 扁平 PEX（`tt / 27°C / 1.80 V`，`v3_summary.json` 唯一口径） | `Idd` (µA) | `vctrl` 摆幅 (V) | **`SNDR` (dB)** | **`SNR` (dB)** | **`HD2` (dBc)** | **`HD3` (dBc)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| V2 终版（`10 MHz`，`14.65 kHz`，`1,248` 管） | `173.5` | `0.66–1.11` | `70.1` | `77.7` | `-77.8` | `-71.9` |
| **V3 `v3_b`（`14.65 kHz`，`N=4096`，raw_rect）** | **`167.3`** | **`0.71–1.02`** | **`76.7`** | **`80.0`** | **`-87.6`** | **`-80.1`** |
| **V3 `v3_b`（`14.65 kHz`，`N=4096`，raw_hann）** | **`167.3`** | **`0.71–1.02`** | **`75.2`** | **`81.4`** | **`-82.1`** | **`-77.7`** |
| **V3 `v3_b`（`14.65 kHz`，`N=4096`，CIC `R=64`）** | **`167.3`** | **`0.71–1.02`** | **`77.2`** | **`82.0`** | **`-89.6`** | **`-79.3`** |
| **V3 `v3_b`（`9.77 kHz`，`N=2048` 单周期，raw）** | **`167.6`** | **`0.76–1.03`** | **`69.3`** | **`71.9`** | **`-76.3`** | **`-75.4`** |
| **V3 `v3_b`（`9.77 kHz`，`N=2048` 单周期，CIC `R=64`）** | **`167.6`** | **`0.76–1.03`** | **`79.5`** | **`83.5`** | **`-93.9`** | **`-82.0`** |

* 完整离线校验脚本见 `scripts/export_v3_report_data.py --offline-check`（覆检全部 17/17 提交 `.npy` 波形，含单端 `_yp`/`_yn` 与 `se_p`/`se_n` 逐项比对）。注意受全晶体管 PEX 算力限制，`14.65 kHz` 为 `N=4096`（50 kHz 带内 10 个 bin），`9.77 kHz` 为 `N=2048`（仅 1 个周期、带内 5 个 bin，`cic` 列来自完整预稳态 ngspice 原始流），因此噪声底由独立 `.noise` AC 分析交叉签核，幅度线性边界（MSA）由 `scripts/run_amp_sweep.py`（`N=65536`）补充标定并由 CI 实时复核。

---

## 3. 扁平 PEX 模拟核 8 角 PVT+VDD（`dig=1` 行为数字）与 4/4 防锁死签核（`v3_b`，`14.65 kHz`）

> **口径披露（`#85`）**：本节 8 角扫角采用 `sim/so_tran.py mode=pex dig=1`（**扁平 C-only PEX 模拟核 + XSPICE 理想行为数字门**），故所测 `Idd` 仅包含模拟核电流（`tt = 117.1 µA`，比第 2 节全 BSIM4 核低 `50.2 µA` 反馈数字电流），且理想零偏斜 DAC 门会压低 `HD2`；真实晶体管级 `HD2` 与动态功耗以第 2 节 100% 纯 BSIM4（`dig=0`）结果为准。

### 3.1 8 角单音签核（`N = 4096`，`fin = 14.648 kHz`，`HD3 = 43.95 kHz` 严格带内，`-6 dBFS`，`v3_summary.json`）

| 后仿角 | `vctrl` 摆幅 (V) | 模拟核 `Idd` (µA) | RAW(Hann) `SNDR` (dB) | **CIC(Rect) `SNDR / SNR` (dB)** | **CIC `HD2 / HD3` (dBc)** |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`tt_27_1v80`** | `0.76–1.06` | `117.1` | `74.8` | **`77.7 / 91.1`** | **`-112.8 / -77.9`** |
| **`ff_m20_1v80`** | `0.77–1.09` | `111.6` | `75.6` | **`76.6 / 82.3`** | **`-101.1 / -78.0`** |
| **`ss_85_1v80`** | `0.74–1.04` | `122.8` | `73.9` | **`80.0 / 87.7`** | **`-94.8 / -81.0`** |
| **`sf_27_1v80`** | `0.75–1.06` | `120.6` | `72.6` | **`76.7 / 87.6`** | **`-99.2 / -77.1`** |
| **`fs_27_1v80`** | `0.76–1.06` | `113.5` | `74.3` | **`76.7 / 87.4`** | **`-88.1 / -77.5`** |
| **`fs_ll_27_1v80`** | `0.70–1.07` | `120.7` | `77.0` | **`80.0 / 85.8`** | **`-99.2 / -81.3`** |
| **`ss_85_1v62`**（`-10% VDD`） | `0.63–0.94` | `101.7` | `73.3` | **`76.5 / 84.0`** | **`-118.7 / -77.4`** |
| **`ff_m20_1v98`**（`+10% VDD`） | `0.85–1.19` | `129.6` | `73.2` | **`74.3 / 84.2`** | **`-101.4 / -74.7`** |

* 全部 8 个工艺/电压角均**零振铃、零锁死**，6 标称角 `CIC SNDR = 76.6–80.0 dB`（全部 8 角 `RAW Hann = 72.6–77.0 dB`，已由 `scripts/export_v3_report_data.py --offline-check` 逐文件复算核验）；极端 `-10% / +10% VDD` 分别保持 `76.5 / 74.3 dB` CIC SNDR。
* **低压下边界裕量说明（`#92`）**：在最差低压角 `ss_85_1v62`（`0.375 VDD = 0.6075 V`），`-6 dBFS` 时 `vctrl` 最低摆至 `0.633 V`（距低端截止点余量 **`25.5 mV`**；因闭环锁定在 `5 MHz`，`I_sub` 与 `aux_ota_p Vos` 失配会同步平移 `vctrl` 中点与截止点而不吃掉该裕量，但 `1.62 V` 下超过 `-6 dBFS` 的大信号会早于 `1.80 V` 进入低端截止，无锁死风险，由主环路恢复）。

### 3.2 防锁死压力测试（4 / 4 PASS，`v3_summary.json`）

| 压力场景（`v3_b` PEX） | 初始/激励条件 | 峰值频率 / 稳态回锁 | 结果 |
| :--- | :--- | :--- | :---: |
| `stress_norst_fsll198` | `fs_ll / 27°C / 1.98 V`，无复位启动（`rst_n=1`，`vctrl=VDD`） | 峰值 `9.88 MHz` → 回锁 `4.98 MHz` | **PASS** |
| `stress_norst_ss162` | `ss_ll / 85°C / 1.62 V`，无复位启动（`rst_n=1`，`vctrl=VDD`） | 峰值 `7.12 MHz` → 回锁 `4.93 MHz` | **PASS** |
| `stress_ovl_fsll198` | `fs_ll / 27°C / 1.98 V`，`12 µs` 电源轨满幅过载 | 峰值 **`9.52 MHz < 15 MHz`** → 回锁 `4.96 MHz` | **PASS** |
| `stress_ovl_ss162` | `ss_ll / 85°C / 1.62 V`，`12 µs` 电源轨满幅过载（`vctrl` 最低跌至 `0.059 V` 低端截止） | 峰值 **`14.68 MHz < 15 MHz`** → 主环回锁 `4.97 MHz` | **PASS** |

---

## 4. 全芯片实时 CIC 功能验证、BSIM4 实噪、功耗分解、稳定性与 FoM

* **全芯片未删减 GDS 实时 CIC 功能验证（20 µs / 6 个 PCM 采样点，非长窗 SNDR 签核）**：对包含全部模拟 + 完整硬化 `vco_cic_decim`（20 MHz 实时运行）+ `16 × 1 pF` 输出引脚负载的未删减扁平 PEX 网表（加 `XMvrst` 前为 `9,395` 管，终版 `b3f02de` 为 `9,817` 管）实跑 `19.95 µs`（399 步）：
  * `mode_raw = 0`（片上 CIC 开启）：精确每 `3.20 µs`（`312.5 kS/s`）在 `uio_out[7]` 产生 `DRDY` 上升沿，并沿 `uo_out[7:0]` + `uio_out[6:0]` 输出 15-bit 有符号 PCM 正弦采样（`0 → 162 → 1572 → 3558 → 5115 → 6211`），整芯估算总电流 **`268.9 µA / 484.2 µW`**（由 `1× XOR` 全芯片 gold 实测电流叠加 `+6.77 µA` `xor2_4` 实测增量推算，`v3_ac_noise.json:power_dc`）。
  * `mode_raw = 1`（`dlclkp_1` 硬门控关断 CIC，直出原始相位）：估算总电流升至 `323.0 µA`（`581.4 µW`，同为 `gold + 6.77 µA` 口径）；开启片上 CIC 为系统节省 `~54 µA`（`97 µW`）。
* **模拟核分模块功耗对账（`tt/27°C/1.80V`，`scripts/run_analog_signoff.py`）**：共享偏置 `42.57 µA` + 双半通道（主 OTA `23.76` + 辅助 OTA `5.05` + 减法管 `3.60` + VCO `M1/Mpd` `1.14` + 二次镜像 `Mp2/Mnd` `1.15` + 7 级振荡环 `1.45` = `36.15 µA`/半通道）= **`114.87 µA`** 原理图静态+环振电流，叠加 **`+2.19 µA`** 扁平 PEX 闭环瞬态寄生增量 = **`117.06 µA`（`210.8 µW`）**（来自 `tt_27_1v80` `14.65 kHz` 扁平 PEX 模拟核）；再叠加 `50.27 µA`（`90.3 µW`）20 MHz 采样器与 `4× XOR` 反馈数字功耗 = **`167.33 µA`（`301.1 µW`）**（`v3b_bsim4_14k` 纯 BSIM4 核）。
* **BSIM4 差分等效输入噪声与动态范围（`100 Hz–50 kHz`，`v3_ac_noise.json`）**：`tt / 27°C / 1.80 V` 集成噪声 **`23.9 µVrms`**（`-6 dBFS` 下热/闪烁噪声 SNR 天花板 `79.0 dB`；名义满量程 `±0.604 V` 下 DR = **`85.0 dB`**；经 `scripts/run_amp_sweep.py` 标定实际最大稳定幅度 MSA = **`-1.5 dBFS / ±0.508 V`**，线性 MSA DR = **`83.5 dB`**，峰值行为 SNDR `82.67 dB @ -2.0 dBFS`）；全角跨度 `21.1 µVrms`（`ff/-20°C/1.98V`）至最差角 **`28.2 µVrms`**（`ss/85°C/1.62V`，对应 `-6 dBFS` SNR 天花板 `77.5 dB`）。
* **8 签核角双环路稳定性（全部由 `scripts/run_analog_signoff.py` 实跑生成，`v3_ac_noise.json`）**：
  * `aux_ota_p` 辅助环路（精确 8 个签核角）：`A0 = 33.8–36.4 dB`（`tt = 35.4 dB`）、`UGB = 14.4–20.4 MHz`（`tt = 17.5 MHz`）、`PM = 56.5°–60.8°`（`tt = 58.5°`）。
  * 主 5T OTA 带完整 V3 负载（`2.02 pF` MIM + `1:4` 分压 + 钳位，精确同 8 个签核角）：`A0 = 40.1–43.3 dB`（`tt = 42.0 dB`）、`UGB = 9.6–15.7 MHz`（`tt = 12.8 MHz`）、`PM = 76.1°–78.1°`（`tt = 77.2°`）。
* **V3 失配蒙特卡洛评估（24 种子，`scripts/run_analog_signoff.py --out-mc` → `report/data/v3/v3_mismatch.json`）**：按 SKY130 Pelgrom 失配（`R_in 0.3%`, `R1 0.5%`, `Rdiv 0.4%`, `aux_ota_p Vos 3 mV`）实跑 24 组 BSIM4 蒙特卡洛：`gm` 失配标准差 `1.714%`，静态偏置失配 `0.123 µA`，对应差分残留 `HD2` 中位数 **`-111.2 dBc`**（95% 分位 **`-101.3 dBc`**），低于带内热噪与 HD3 底噪 `>20 dB`。

### 综合性能优值（`BW = 50 kHz`，`VDD = 1.80 V`，`model/fft_metrics.py:compute_fom()` 唯一口径）

| 评估口径 | 实噪合成 `SNDR` (`ENOB`) | 功耗 `P` (`Idd`) | Schreier `FoM_S` | Walden `FoM_W` |
| :--- | :---: | :---: | :---: | :---: |
| **V2（`14.65 kHz`，模拟+裸输出 `16×1pF`）** | `69.6 dB` (`11.27 b`) | `312.3 µW` (`173.5 µA`) | `151.7 dB` | `1,264 fJ/step` |
| **V3 `v3_b` 模拟+反馈数字核（`14.65 kHz` CIC / raw）** | **`75.0 / 74.8 dB`** (`12.17 / 12.13 b`) | **`301.1 µW`** (`167.3 µA`) | **`157.2 / 157.0 dB`** | **`657 / 673 fJ/step`** |
| **V3 `v3_b` 模拟+反馈数字核（`9.77 kHz` CIC SNDR + `14.65 kHz` 核功耗）** | **`76.2 dB`** (`12.37 b`) | **`301.1 µW`** (`167.3 µA`) | **`158.4 dB`**（DR `167.2` nom / **`165.7`** MSA） | **`570 fJ/step`** |
| **V3 `v3_b` 纯模拟核口径（`9.77 kHz` CIC SNDR + `14.65 kHz` `tt` 模拟核功耗）** | **`76.2 dB`** (`12.37 b`) | **`210.8 µW`** (`117.1 µA`) | **`160.0 dB`**（DR `168.7` nom / **`167.3`** MSA） | **`399 fJ/step`** |
| **V3 `v3_b` 全芯片含片上 `Sinc³` CIC + `16×1pF` 负载（`9.77 kHz` CIC）** | **`76.2 dB`** (`12.37 b`) | **`484.2 µW` est.** (`268.9 µA`) | **`156.4 dB`**（DR `165.1` nom / **`163.7`** MSA） | **`917 fJ/step`** |
