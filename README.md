# VCO ΔΣ ADC on Tiny Tapeout

The purpose of this project is to build a complete second-order, closed-loop VCO-based ΔΣ ADC, from analog input to decimated digital output, inside a single Tiny Tapeout 1×2 analog tile in the open-source SkyWater 130 nm process.

<p align="center">
  <img src="site/assets/fig5_layout.png" width="560" alt="Annotated chip layout: samplers and DAC drivers, ring VCOs, resistor DACs and MIM capacitors, OTAs, V-to-I converters, bias, and the Sinc³ CIC decimator">
  <br>
  <em>Layout of <code>tt_um_arcadia1_vco_adc</code>, 161 × 226 µm²: mirrored analog halves on top, digital decimator below.</em>
</p>

**[Explore in 3D](https://vco-dsm.tokenzhang.com/)** · **[Paper](https://arxiv.org/abs/2612.18739)** · **[Report](report/vco_adc_report.pdf)** · **[Schematic](https://analog-canvas.tokenzhang.com/g/xjr6hy5ce5)** · **[Datasheet](docs/info.md)** · **[Verification](docs/VERIFICATION.md)**

## Post-layout performance

| | |
| :--- | :--- |
| Bandwidth | 50 kHz |
| Clock | 20 MHz |
| SNDR | 75.0 dB |
| Dynamic range | 83.5 dB |
| ADC power | 301 µW at 1.8 V |
| Output | 15-bit PCM at 312.5 kS/s |

## Try it

```bash
pip install -r requirements.txt
make model    # simulate the loop in Python
make help     # list all targets
```

## Repository

| Path | Contents |
| :--- | :--- |
| [`design/`](design/) | Layout generator, netlists, RTL, simulation and verification |
| [`gds/`](gds/), [`lef/`](lef/), [`src/`](src/) | Tiny Tapeout deliverables |
| [`docs/`](docs/), [`report/`](report/) | Datasheet and technical report |
| [`site/`](site/) | Interactive 3D website |

Designed by Zhishuai Zhang for Tiny Tapeout SKY26e. Licensed under [Apache 2.0](LICENSE).
