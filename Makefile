PYTHON ?= python3
PDK_ROOT ?= $(HOME)/.volare
NGSPICE ?= ngspice
RUN_DIR ?= v3_local
PORT ?= 8789

.PHONY: help model test-decode verify-cic sim-tran sim-issue2 analog-signoff sta layout pex figures report site-assets site-data site-serve check-artifacts ci

help:
	@echo "tt_um_arcadia1_vco_adc — Common Reproducibility Targets"
	@echo "  make model           Run second-order behavioral loop sweep (model/so_model.py)"
	@echo "  make test-decode     Verify off-chip RP2350 phase decoder on a 20 MHz synthetic stream"
	@echo "  make verify-cic      Run Verilator lint + RTL/PnR/Python 0.0 LSB CIC TB + 16-pin parity"
	@echo "  make sim-tran        Run typical V3 schematic transient in ngspice (requires sky130A PDK)"
	@echo "  make sim-issue2      Run V3 characterization suite (metastability, fs/amp sweep, PSRR)"
	@echo "  make analog-signoff  Run 8-corner aux_stb/ota_stb, power_dc, xor_skew & 24-seed MC"
	@echo "  make sta             Run 3-corner macro + top-boundary OpenRCX/OpenSTA (digital/macro/run_all_sta.sh)"
	@echo "  make layout          Run Magic layout build, DRC (top+macro), extract, and Netgen LVS (layout/flow.sh)"
	@echo "  make pex             Run layout flow with C-only PEX extraction (RUN_PEX=all; add SYNC_TO_REPO=1 to sync)"
	@echo "  make figures         Regenerate IEEE vector PDF figures (report/gen_figures.py)"
	@echo "  make report          Build figures and compile report/vco_adc_report.pdf (pdflatex)"
	@echo "  make site-data       Regenerate site/data/sim_data.json from report/data/v3/"
	@echo "  make site-assets     Sync canonical PDF/images and render fig*.pdf -> site/assets/fig*.png"
	@echo "  make site-serve      Sync assets and serve site/ locally on http://localhost:$(PORT)"
	@echo "  make check-artifacts Verify GDS SHA256, PEX FET count, LEF pins, mag/ tree & layout3d stackup"
	@echo "  make ci              Run all repository, RTL/PnR, model, JS, and sign-off integrity checks"

model:
	$(PYTHON) model/so_model.py

test-decode:
	$(PYTHON) -c "import subprocess, sys, tempfile, numpy as np; sys.path.insert(0, 'model'); from vco_adc_model import ring_phase_word; fs, n = 20e6, 16384; t = np.arange(n)/fs; fin = 11*fs/n; wp = ring_phase_word(np.cumsum((fs/4-1.2e6*np.sin(2*np.pi*fin*t))/fs), 7); wn = ring_phase_word(np.cumsum((fs/4+1.2e6*np.sin(2*np.pi*fin*t))/fs), 7); s16 = (((wp*(1<<np.arange(7))).sum(1).astype(np.uint16))<<8) | (((wn*(1<<np.arange(7))).sum(1)<<1).astype(np.uint16)); w32 = (s16[0::2].astype(np.uint32)<<16) | s16[1::2].astype(np.uint32); f = tempfile.NamedTemporaryFile(suffix='.bin'); w32.tofile(f.name); out = subprocess.check_output([sys.executable, 'test/decode_vco_adc.py', f.name, '--fs', '20e6', '--bw', '50e3'], text=True); print(out); assert 'WARNING:' not in out and 'N - P:' in out"

verify-cic:
	$(PYTHON) test/verify_cic.py

sim-tran:
	$(PYTHON) sim/so_tran.py $(PDK_ROOT) sim_out/tt_sch mode=sch corner=tt temp=27 fs=20e6 n=4096 amp=0.15 bins=3 dig=1

sim-issue2:
	$(PYTHON) sim/issue2_char.py $(PDK_ROOT) sim_out/issue2 --ngspice $(NGSPICE) --jobs 4

analog-signoff:
	$(PYTHON) scripts/run_analog_signoff.py --pdk $(PDK_ROOT)/sky130A --ngspice $(NGSPICE) --out report/data/v3/v3_ac_noise.json --out-mc report/data/v3/v3_mismatch.json

sta:
	PDK_ROOT=$(PDK_ROOT) bash digital/macro/run_all_sta.sh

layout:
	PDK_ROOT=$(PDK_ROOT) bash layout/flow.sh $(RUN_DIR)

pex:
	PDK_ROOT=$(PDK_ROOT) RUN_PEX=all CHECK_DIFF=1 bash layout/flow.sh $(RUN_DIR)

figures:
	$(PYTHON) report/gen_figures.py

report: figures
	cd report && pdflatex -interaction=nonstopmode vco_adc_report.tex && pdflatex -interaction=nonstopmode vco_adc_report.tex

site-data:
	$(PYTHON) scripts/export_site_data.py

site-assets:
	$(PYTHON) scripts/sync_site_assets.py --render

site-serve: site-assets
	@echo "Serving site/ at http://localhost:$(PORT)/"
	$(PYTHON) -m http.server $(PORT) --directory site

check-artifacts:
	$(PYTHON) scripts/check_signoff_artifacts.py

ci: model test-decode verify-cic check-artifacts
	$(PYTHON) scripts/sync_site_assets.py --check
	$(PYTHON) scripts/sync_site_assets.py
	$(PYTHON) scripts/sync_site_assets.py --check --require-synced
	$(PYTHON) scripts/run_amp_sweep.py --check
	$(PYTHON) scripts/export_v3_report_data.py --offline-check
	$(PYTHON) scripts/export_site_data.py --check
	$(PYTHON) scripts/calc_phys_budgets.py >/dev/null
	$(PYTHON) -c "import json; d=json.load(open('canvas/ws/project.icproj.json')); assert 'documents' in d"
	for f in site/js/*.js worker/src/*.js; do node --check "$$f"; done
	node scripts/check_site_js_runtime.mjs
