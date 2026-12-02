PYTHON ?= python3
PDK_ROOT ?= $(HOME)/.volare
NGSPICE ?= ngspice
RUN_DIR ?= v3_local
PORT ?= 8789

.PHONY: help model test-decode verify-cic sim-tran sim-issue2 layout pex figures report site-assets site-data site-serve ci

help:
	@echo "tt_um_arcadia1_vco_adc — Common Reproducibility Targets"
	@echo "  make model         Run second-order behavioral loop sweep (model/so_model.py)"
	@echo "  make test-decode   Verify off-chip RP2350 phase decoder on a 20 MHz synthetic stream"
	@echo "  make verify-cic    Run Verilator lint + RTL/PnR/Python 0.0 LSB CIC TB + pinout parity"
	@echo "  make sim-tran      Run typical V3 schematic transient in ngspice (requires sky130A PDK)"
	@echo "  make sim-issue2    Run V3 characterization suite (metastability, fs/amp sweep, PSRR)"
	@echo "  make layout        Run Magic layout build, DRC, extract, and Netgen LVS (layout/flow.sh)"
	@echo "  make pex           Run layout flow with C-only PEX extraction (pexc + pexc_core)"
	@echo "  make figures       Regenerate IEEE vector PDF figures (report/gen_figures.py)"
	@echo "  make report        Build figures and compile report/vco_adc_report.pdf (pdflatex)"
	@echo "  make site-data     Regenerate site/data/sim_data.json from report/data/v3/"
	@echo "  make site-assets   Sync canonical PDF/images from docs/ and report/ into site/assets/"
	@echo "  make site-serve    Sync assets and serve site/ locally on http://localhost:$(PORT)"
	@echo "  make ci            Run all lightweight repository, RTL/PnR, & model verification checks"

model:
	$(PYTHON) model/so_model.py

test-decode:
	$(PYTHON) -c "import subprocess, sys, tempfile, numpy as np; sys.path.insert(0, 'model'); from vco_adc_model import ring_phase_word; fs, n = 20e6, 16384; t = np.arange(n)/fs; fin = 11*fs/n; wp = ring_phase_word(np.cumsum((fs/4-1.2e6*np.sin(2*np.pi*fin*t))/fs), 7); wn = ring_phase_word(np.cumsum((fs/4+1.2e6*np.sin(2*np.pi*fin*t))/fs), 7); s16 = (((wp*(1<<np.arange(7))).sum(1).astype(np.uint16))<<8) | (((wn*(1<<np.arange(7))).sum(1)<<1).astype(np.uint16)); w32 = (s16[0::2].astype(np.uint32)<<16) | s16[1::2].astype(np.uint32); f = tempfile.NamedTemporaryFile(suffix='.bin'); w32.tofile(f.name); print(subprocess.check_output([sys.executable, 'test/decode_vco_adc.py', f.name, '--fs', '20e6'], text=True))"

verify-cic:
	$(PYTHON) test/verify_cic.py

sim-tran:
	$(PYTHON) sim/so_tran.py $(PDK_ROOT) sim_out/tt_sch mode=sch corner=tt temp=27 fs=20e6 n=4096 amp=0.15 bins=3 dig=1

sim-issue2:
	$(PYTHON) sim/issue2_char.py $(PDK_ROOT) sim_out/issue2 --ngspice $(NGSPICE) --jobs 4

layout:
	PDK_ROOT=$(PDK_ROOT) bash layout/flow.sh $(RUN_DIR)

pex:
	PDK_ROOT=$(PDK_ROOT) RUN_PEX=all bash layout/flow.sh $(RUN_DIR)

figures:
	$(PYTHON) report/gen_figures.py

report: figures
	cd report && pdflatex -interaction=nonstopmode vco_adc_report.tex && pdflatex -interaction=nonstopmode vco_adc_report.tex

site-data:
	$(PYTHON) scripts/export_site_data.py

site-assets:
	$(PYTHON) scripts/sync_site_assets.py

site-serve: site-assets
	@echo "Serving site/ at http://localhost:$(PORT)/"
	$(PYTHON) -m http.server $(PORT) --directory site

ci: model test-decode verify-cic
	$(PYTHON) scripts/sync_site_assets.py --check
	$(PYTHON) scripts/export_v3_report_data.py --offline-check
	$(PYTHON) scripts/export_site_data.py --check
