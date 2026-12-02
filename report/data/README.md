# Sign-Off Data Provenance (`report/data/`)

All active sign-off datasets live under [`v3/`](v3/) and correspond to the taped-out **V3** design (`fs = 20 MHz`, `BW = 50 kHz`, `R = 64` Sinc³ CIC, `2× 26×19.2 µm` MIM `C_fb = 2.02 pF`, `xor2_4` DAC drivers, `XMvrst` anti-latchup PFETs).

> Historical V2-era datasets (`p2/`, `p3/`, `p4/`, `pex_flat/`, `stb/`, `report_sim_data.json`) were removed from `main` to prevent stale/invalid-JSON confusion and remain preserved in git history (`69998f2`, `b3f02de`).

## File Inventory (`v3/`)

| File(s) | Format / Origin | Verified By |
| :--- | :--- | :--- |
| `v3b_bsim4_14k_y.npy` | `float32 (4096,)`, ALL-BSIM4 flat PEX (`tt/27°C/1.8V`, `fin = 14.65 kHz`, `bins = 3`, `xor2_4`) | `scripts/export_v3_report_data.py --offline-check` |
| `v3b_bsim4_9k_y.npy` | `float32 (2048,)`, ALL-BSIM4 flat PEX (`tt/27°C/1.8V`, `fin = 9.77 kHz`, `bins = 1`, `xor2_4`) | `scripts/export_v3_report_data.py --offline-check` |
| `v3fin_bsim4_9k_y.npy` | `float32 (2048,)`, ALL-BSIM4 flat PEX `1× XOR` (`xor2_1`) A/B baseline (`fin = 9.77 kHz`) | `scripts/export_v3_report_data.py --offline-check` |
| `corner_*_y.npy` (8 files) | `float32 (4096,)`, post-layout flat PEX across 8 PVT + VDD ±10% + `fs_ll` corners (`fin = 14.65 kHz`) | `scripts/export_v3_report_data.py --offline-check` |
| `v3_summary.json` | Aggregated `cic`, `raw_rect`, `raw_hann`, `se_p`, `se_n`, `area_diff`, `stress` (4/4 anti-latchup), and `cic_live` waveform metrics | `scripts/export_v3_report_data.py --offline-check` |
| `v3_ac_noise.json` | 7-corner `aux_stb` & `ota_stb` Bode/PM data, 3-corner input-referred thermal+1/f `noise`, `noise_breakdown`, and `power_dc` block currents | `scripts/export_v3_report_data.py --offline-check` |
| `v3_amp_sweep.json` | Calibrated closed-loop input amplitude / dynamic-range sweep (`-78` to `0 dBFS`, `MSA = -1.5 dBFS`, linear `DR = 83.5 dB`) | `scripts/run_amp_sweep.py` |
| `v3_mismatch.json` | 24-seed SKY130 BSIM4 Pelgrom mismatch Monte Carlo on V3 differential V-to-I & `R_in` (`gm` spread `1.71%`, median diff HD2 `-111.2 dBc`, p95 `-101.3 dBc`) | `scripts/export_v3_report_data.py --offline-check` |
