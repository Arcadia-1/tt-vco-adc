## How it works

This tile is a **1.8 V pseudo-differential, second-order closed-loop VCO delta-sigma ADC** in SkyWater 130 nm CMOS (`sky130A`, Tiny Tapeout SKY26e `1×2` analog tile, `161.0 × 225.76 µm²`) with an **auxiliary-OTA linearized V-to-I** and a **dual-mode on-chip 3rd-order `Sinc³` CIC decimation filter** (`R = 64`, `312.5 kS/s` 15-bit signed PCM + `DRDY`).

![Core layout](img/core_layout.jpg)

**Loop of one half (hand-drawn, sky130A 1.8 V devices)**

- **Low-noise OTA-C integrator:** The input (`ua[0]` = VINP, `ua[1]` = VINN) drives a `49.7 kΩ` xhigh-poly resistor into the virtual ground of a common-centroid 5-transistor OTA (interdigitated `A A B B B B A A` NMOS input pair `48 µm / 3 µm` and PMOS active load `16 µm / 2 µm`, tail `8 µm / 2 µm` at ~`23 µA`, DC gain `47.8 dB`, BSIM4 input-referred 1/f + thermal noise `23.9 µVrms` full analog path over `100 Hz–50 kHz`, corresponding to a `79.0 dB` SNR ceiling at `−6 dBFS`, `85.0 dB` nominal FS DR, and `83.5 dB` linear MSA DR at `−1.5 dBFS`). Two identical parallel `26 µm × 19.2 µm` MIM capacitors (`2.02 pF` total) form the integrator; an NMOS switch clears them when `rst_n` is low.
- **Brick-wall active anti-latchup clamp (`CLAMP_A5`):** A zero-static-power 5-transistor Miller-compensated clamp (`XMsns 0.42/1.8 µm`, `XMld1/2 2× 0.42/8 µm`, `XMpd 6/0.5 µm`, `XMc 4/3 µm`) sits on `vctrl`. In normal swing (`≤ 1.06 V` at TT) it leaks only `31.9 nA` (`0.00 dB` noise/HD3 penalty), while hard-clamping rail-overload VCO frequency to `≤ 14.68 MHz` (`< 0.75·fs = 15 MHz`, the net-feedback polarity-inversion latch-up boundary; monotonic XOR peak is `fs/2 = 10 MHz`) across PVT and `VDD ± 10%` corners so the loop recovers cleanly.
- **Auxiliary-OTA linearized V-to-I & ratio-tracked subtractor:** Rather than driving the ring VCO directly from `vctrl` through a raw NMOS transconductor (which limited V2 to `HD3 = −71.9 dBc`), `vctrl` passes through a `1:4` xhigh-poly divider (`162 µm : 54 µm`) into a fast PMOS-input 5T auxiliary OTA (`aux_ota_p`, `~4 µA` tail via `XMaux_n 2/2`, `XMcaux 4/3`, `UGB = 7.2–13.4 MHz`, `PM = 80.9°–84.1°` across PVT with post-layout parasitics). The auxiliary loop forces `v_s = vctrl / 4` across a shared common-centroid 3:3:4 xhigh-poly array (`RARR`, `12` strips of `L = 2.7 µm`: `D0 N1 N2 P1 S1 S2 S3 S4 P2 P3 N3 D11`, giving `R1_P = R1_N = 3 × 2.7 µm` and `R_sub = 4 × 2.7 µm`). A ratio-tracked PMOS current subtractor (`XMsub`, mirrored from a matched reference branch biased at `VDD/8`) removes the quiescent pedestal so the ring VCO current scales linearly with `vctrl − VDD/2` with `> 35 dB` local linearization loop gain.
- **7-stage current-starved ring VCO & matched `xor2_4` NRZ DAC:** Each ring runs at `fs/4 = 5.0 MHz` at mid-scale (`fs = 20 MHz`, `OSR = 200`), with load capacitors (`XMc W=1.4, L=0.20 µm`) co-sized with extracted ring parasitics (`~14.5 fF/stage`) to maintain post-layout `Kvco ≈ 26 MHz/V`. Two-rank `dfxtp_1` flip-flops sample all 7 phases on `posedge clk` (isolated from output pins by `buf_4` buffers), while strong `sky130_fd_sc_hd__xor2_4` gates (`7.6×` lower `|t_r − t_f|` asymmetry than `xor2_1`, with length-matched `met3` routing to the CIC macro) drive the intrinsically barrel-shifted 7-element NRZ resistor DAC (`1.04 MΩ` per element).
- **Hardened dual-mode on-chip `Sinc³` CIC decimator (`vco_cic_decim`):** Placed in the bottom decap region (`122.36 × 70.72 µm`, 26 rows, `met1–met3`, 467 cells, `+36.755 ns` STA slack at `20 MHz`, isolated from analog inputs `ua[0:1]` and analog bias by quiet `decap_12` rows). It sums the 7+7 on-chip XOR pulses (`y_diff = yN − yP ∈ [−7, +7]`), applies a Hogenauer-pruned 3-stage integrator (`22b / 22b / 19b`) and time-shared 16-bit 3-stage comb (`R = 64`), and outputs a **15-bit signed two's-complement PCM word at `312.5 kS/s`** (`91.6 dB` digital SQNR floor) with a 50%-duty `DRDY` clock (`1.5 µs` setup, `1.7 µs` hold around `posedge DRDY`). When `ui_in[0] = 1` (`MODE_RAW`), integrated clock-gating cells (`sky130_fd_sc_hd__dlclkp_1`) hard-gate all CIC clocks off with zero digital switching activity and `mux2_4` pad drivers bypass the raw sampled phases and unsampled monitors directly to the pins.

**Operating range, power, and pre-silicon verification highlights (V3 / `v3_b`, C-only flat PEX)**

- **Full-transistor C-only flat-PEX sign-off (`1,840`-FET analog+feedback core, zero-XSPICE `gear` transient, `tt / 27 °C / 1.80 V`, `−6 dBFS = ±0.15 V/side`; no wire resistance/IR/EM):**
  - At `fin = 14.65 kHz` (`N = 4096`, `HD3 = 43.95 kHz` strictly inside `50 kHz`): **`SNDR = 77.2 dB` (CIC) / `76.7 dB` (raw_rect) / `75.2 dB` (raw_hann)**, **`HD2 = −89.6 dBc` (CIC) / `−87.6 dBc` (raw_rect)**, **`HD3 = −79.3 dBc` (CIC) / `−80.1 dBc` (raw_rect)**.
  - At `fin = 9.77 kHz` (`N = 2048`, 1-cycle window): **`SNDR = 79.5 dB` (CIC, `HD2 = −93.9`, `HD3 = −82.0 dBc`) / `69.3 dB` (raw, `HD2 = −76.3`, `HD3 = −75.4 dBc`)**.
  - Combined with BSIM4 thermal + 1/f noise (`23.9 µVrms` / `79.0 dB` ceiling @ `−6 dBFS`), combined post-layout SNDR reaches **`75.0–76.2 dB`** (`85.0 dB` nominal FS DR / `83.5 dB` MSA DR).
- **8-corner PVT + `VDD ± 10%` & 4/4 anti-latchup PEX sign-off:** Zero limit cycling across all 8 extracted corners (`CIC SNDR = 74.3–80.0 dB`, `raw_hann = 73.7–78.8 dB`) and `4/4` unreset/rail-overload anti-latchup stress PASS (`f_peak ≤ 14.68 MHz < 15 MHz`).
- **Power & FoM (`1.80 V`, `BW = 50 kHz`):** Analog core draws `117.1 µA` (`210.8 µW`); analog + DFF + `xor2_4` draws `167.3 µA` (`301.1 µW`); full-chip live CIC functional run (`9,395` FETs pre-`XMvrst`, `9,815` FETs in final `b3f02de` GDS) + `16 × 1 pF` output loads draws **`~269 µA` (`484.2 µW`)** — saving `54 µA` (`97 µW`) vs. raw bypass (`~323 µA`). Resulting post-layout Schreier FoM (incl. `23.9 µVrms` BSIM4 noise): **`158.4 dB`** (`167.2 dB` nom. DR / `165.2 dB` MSA DR, `571 fJ/step`) for ADC + feedback digital, and **`156.3 dB`** (`918 fJ/step`) full-chip with on-chip `Sinc³` CIC + pad loads.
- **`uio_oe`, `ena`, and `rst_n`:** All 8 `uio` lines are dedicated outputs (`uio_oe[7:0]` permanently tied high via 8 `conb_1` cells; isolated by Tiny Tapeout's chip-level mux when unselected). Holding `rst_n = 0` resets both analog integrators (`vg = vctrl`) and asynchronously clears all CIC registers (`cnt`, `i1..i3`, `d1..d3`, `pcm_reg`).

**Dual-mode output pinout (`ui_in[0]` = `MODE_RAW`)**

- **`ui_in[0] = 0` (default — on-chip `Sinc³` CIC PCM mode):**
  - `uo_out[7:0]` = `PCM[7:0]` (lower 8 bits of 15-bit signed two's-complement sample)
  - `uio_out[6:0]` = `PCM[14:8]` (`uio_out[6]` = sign MSB; code range `−16384..+16383`)
  - `uio_out[7]` = `DRDY` (`fs / 64 = 312.5 kHz`, 50% duty; latch `{uio_out[6:0], uo_out[7:0]}` on `posedge DRDY`, with `1.5 µs` setup and `1.7 µs` hold!)
- **`ui_in[0] = 1` (debug raw phase bypass, CIC clock-gated off):**
  - `uo_out[6:0]` = sampled P phases `PHP`, `uo_out[7]` = unsampled P monitor `MONP` (`≈ 5.0 MHz` at mid-scale)
  - `uio_out[7:1]` = sampled N phases `PHN`, `uio_out[0]` = unsampled N monitor `MONN` (`≈ 5.0 MHz` at mid-scale)
  - Off-chip decode: `yP[n] = popcount(PHP[n] xor PHP[n-1])`, `yN[n]` likewise, `y[n] = yN[n] − yP[n]`.

## How to test

Required: a differential source for `ua[0]`/`ua[1]` around `0.90 V`, a `20 MHz` clock (`clk`), and either any standard `312.5 kS/s` MCU/PIO/logic analyzer (`ui_in[0] = 0`) or a `20 MHz` 16-bit capture (`ui_in[0] = 1`).

1. Configure RP2350 `UIO[7:0]` pins as inputs, select `tt_um_arcadia1_vco_adc`, and supply a `20 MHz` clock (`clk`). Hold `rst_n` low for `≥ 2 µs` (e.g. `10 µs`), release it, and wait `≥ 50 µs` (`~16` CIC frames) for both analog loops and the 3-stage CIC pipeline to settle.
2. **Default PCM mode (`ui_in[0] = 0`, planned bench bring-up — no silicon measurements yet):** Trigger capture on `posedge uio_out[7]` (`DRDY`, `312.5 kHz`) and read the 15-bit signed word `pcm = sign_extend_15({uio_out[6:0], uo_out[7:0]})`. With `ua[0] = ua[1] = 0.90 V`, `pcm` sits near `0`. With `VINP = 0.90 + 0.15·sin(2π·fin·t)`, `VINN = 0.90 − 0.15·sin(2π·fin·t)` (`fin = 1–15 kHz`), `pcm` outputs a first-stage `R = 64` decimated 15-bit stream at `312.5 kS/s`; apply a lightweight host digital low-pass filter (cutoff `50 kHz`) and `sinc⁻³` droop compensation (`~1.06 dB` at `50 kHz`) to reject `50–156.25 kHz` shaped quantization noise and meet the full `50 kHz` bandwidth spec.
3. **Raw debug mode (`ui_in[0] = 1`):** Confirm `uo_out[7]` (`MONP`) and `uio_out[0]` (`MONN`) oscillate at `≈ fs/4 = 5.0 MHz` at mid-scale. Capture all 16 outputs at `20 MHz` (`test/capture_vco_adc.py`) and decode with `python3 test/decode_vco_adc.py vco_adc.bin --fs 20e6 --bw 50e3`.

## External hardware

- **Recommended differential driver (`ua[0]` / `ua[1]`):** Each input sees `Rin ≈ 49.7 kΩ` to the `0.90 V` virtual ground, so keep driver source impedance `R_src ≪ 1 kΩ` and common mode at `0.90 V`:
  - *Option A (FDA):* **THS4551** or **ADA4940-1** with `VOCM = 0.90 V` and a matched 1st-order RC anti-aliasing filter (e.g. `100 Ω + 1 nF`, `fc ≈ 1.6 MHz`).
  - *Option B (dual RRIO op-amp buffers):* **OPA2320** or **AD8656** unity-gain buffers biased around `0.90 V`.
- **Power supply decoupling:** Because the 7-element NRZ DAC swings rail-to-rail, full-scale gain is ratiometric to `VDPWR`. Power `VDPWR = 1.80 V` from a clean LDO with local `100 nF + 10 µF` ceramic decoupling.
- **Optional:** oscilloscope or frequency counter on `uio_out[7]` (`312.5 kHz DRDY` when `ui_in[0] = 0`) or `uo_out[7]` / `uio_out[0]` (`5.0 MHz MONP/MONN` when `ui_in[0] = 1`).
