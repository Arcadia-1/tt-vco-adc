# VCO ΔΣ ADC on Tiny Tapeout

The purpose of this project is to build a complete second-order, closed-loop VCO-based ΔΣ ADC, from analog input to decimated digital output, inside a single Tiny Tapeout 1×2 analog tile in the open-source SkyWater 130 nm process.

<p align="center">
  <img src="site/assets/fig5_layout.png" width="560" alt="Annotated chip layout: samplers and DAC drivers, ring VCOs, resistor DACs and MIM capacitors, OTAs, V-to-I converters, bias, and the Sinc³ CIC decimator">
  <br>
  <em>Layout of <code>tt_um_arcadia1_vco_adc</code>, 161 × 226 µm²: mirrored analog halves on top, digital decimator below.</em>
</p>

**[Explore in 3D](https://vco-dsm.tokenzhang.com/)** · **[Paper](https://arxiv.org/abs/2612.18739)** · **[Report](report/vco_adc_report.pdf)** · **[Schematic](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)** · **[Datasheet](docs/info.md)** · **[Verification](docs/VERIFICATION.md)**

## At a glance

| | |
| :--- | :--- |
| Bandwidth / clock | 50 kHz / 20 MHz |
| SNDR at −6 dBFS, including noise | 75.0 dB at 14.65 kHz input |
| Dynamic range | 83.5 dB |
| Power, full chip | 484 µW at 1.8 V (estimated) |
| Output | 15-bit PCM at 312.5 kS/s, or raw VCO phases |

These are pre-silicon results, based on post-layout simulation with extracted capacitance only. No silicon has been measured yet.

## Try it

```bash
pip install -r requirements.txt
make model    # simulate the loop in Python, no PDK needed
make help     # list layout, sign-off and report targets
```

## Repository

| Path | Contents |
| :--- | :--- |
| [`design/`](design/) | Layout generator, netlists, RTL, simulation and verification; the folders cited in the paper live here |
| [`gds/`](gds/), [`lef/`](lef/), [`src/`](src/) | Tiny Tapeout deliverables |
| [`docs/`](docs/), [`report/`](report/) | Datasheet, verification record and technical report |
| [`site/`](site/) | Interactive 3D website |

Designed by Zhishuai Zhang for Tiny Tapeout SKY26e. Licensed under [Apache 2.0](LICENSE).
