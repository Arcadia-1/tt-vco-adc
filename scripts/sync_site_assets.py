#!/usr/bin/env python3
"""Sync canonical design assets into site/assets/ (single source of truth).

Canonical sources kept in git:
  - docs/img/core_layout.jpg    -> site/assets/core_layout.jpg
  - report/vco_adc_report.pdf   -> site/assets/vco_adc_report.pdf
  - report/figs/sch_*.png       -> site/assets/sch_*.png

Usage:
  python3 scripts/sync_site_assets.py             # copy canonical sources into site/assets/
  python3 scripts/sync_site_assets.py --check     # verify canonical sources exist (used in CI)
  python3 scripts/sync_site_assets.py --render    # also rasterize report/figs/fig*.pdf -> PNG via pdftoppm
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE_ASSETS = REPO / "site" / "assets"

ASSET_MAP = [
    (REPO / "docs" / "img" / "core_layout.jpg", SITE_ASSETS / "core_layout.jpg"),
    (REPO / "report" / "vco_adc_report.pdf", SITE_ASSETS / "vco_adc_report.pdf"),
    (REPO / "report" / "figs" / "sch_loop.png", SITE_ASSETS / "sch_loop.png"),
    (REPO / "report" / "figs" / "sch_ota5t.png", SITE_ASSETS / "sch_ota5t.png"),
    (REPO / "report" / "figs" / "sch_vco.png", SITE_ASSETS / "sch_vco.png"),
]

FIG_PDFS = [
    "fig1_arch",
    "fig2_stb_noise",
    "fig3_clamp_cic",
    "fig4_spectra_pvt",
    "fig5_layout",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify canonical sources exist without copying")
    ap.add_argument("--render", action="store_true", help="also render report/figs/fig*.pdf -> site/assets/*.png via pdftoppm")
    args = ap.parse_args()

    missing = [str(src.relative_to(REPO)) for src, _ in ASSET_MAP if not src.is_file()]
    for name in FIG_PDFS:
        pdf = REPO / "report" / "figs" / f"{name}.pdf"
        if not pdf.is_file():
            missing.append(str(pdf.relative_to(REPO)))
    if missing:
        print("ERROR: missing canonical asset(s):", ", ".join(missing), file=sys.stderr)
        sys.exit(1)

    if args.check:
        print(f"OK: {len(ASSET_MAP)} canonical synced assets and {len(FIG_PDFS)} figure PDFs verified.")
        return

    SITE_ASSETS.mkdir(parents=True, exist_ok=True)
    for src, dst in ASSET_MAP:
        shutil.copy2(src, dst)
        print(f"synced {src.relative_to(REPO)} -> {dst.relative_to(REPO)}")

    if args.render:
        if shutil.which("pdftoppm") is None:
            print("WARNING: pdftoppm not found; skipping PDF->PNG figure rasterization.", file=sys.stderr)
            return
        for name in FIG_PDFS:
            pdf = REPO / "report" / "figs" / f"{name}.pdf"
            out_prefix = SITE_ASSETS / name
            subprocess.run(
                ["pdftoppm", "-png", "-r", "240", "-singlefile", str(pdf), str(out_prefix)],
                check=True,
            )
            print(f"rendered {pdf.relative_to(REPO)} -> site/assets/{name}.png")


if __name__ == "__main__":
    main()
