#!/usr/bin/env python3
"""Sync canonical design assets into site/assets/ (single source of truth).

Canonical sources kept in git:
  - docs/img/core_layout.jpg    -> site/assets/core_layout.jpg
  - report/vco_adc_report.pdf   -> site/assets/vco_adc_report.pdf
  - report/figs/sch_*.png       -> site/assets/sch_*.png
  - report/figs/fig*.pdf        -> site/assets/fig*.png (via --render / pdftoppm)

Usage:
  python3 scripts/sync_site_assets.py --render    # copy canonical assets and rasterize fig*.pdf -> PNG
  python3 scripts/sync_site_assets.py --check     # verify sources AND destination parity/freshness (CI)
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
SITE_ASSETS = REPO / "site" / "assets"
FIG_MANIFEST = SITE_ASSETS / "fig_hashes.json"

ASSET_MAP = [
    (REPO / "docs" / "img" / "core_layout.jpg", SITE_ASSETS / "core_layout.jpg"),
    (REPO / "report" / "vco_adc_report.pdf", SITE_ASSETS / "vco_adc_report.pdf"),
    (REPO / "report" / "figs" / "sch_loop.png", SITE_ASSETS / "sch_loop.png"),
    (REPO / "report" / "figs" / "sch_ota5t.png", SITE_ASSETS / "sch_ota5t.png"),
    (REPO / "report" / "figs" / "sch_vco.png", SITE_ASSETS / "sch_vco.png"),
]

FIG_PDFS = [
    "fig1_arch",
    "fig_schematics",
    "fig2_stb_noise",
    "fig3_clamp_cic",
    "fig4_spectra_pvt",
    "fig5_layout",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify canonical sources, rendered PNGs, and any synced destination parity")
    ap.add_argument("--require-synced", action="store_true", help="with --check, also require gitignored synced copies to exist")
    ap.add_argument("--render", action="store_true", help="also render report/figs/fig*.pdf -> site/assets/*.png via pdftoppm")
    args = ap.parse_args()

    missing = [str(src.relative_to(REPO)) for src, _ in ASSET_MAP if not src.is_file()]
    for name in FIG_PDFS:
        pdf = REPO / "report" / "figs" / f"{name}.pdf"
        if not pdf.is_file():
            missing.append(str(pdf.relative_to(REPO)))
    if missing:
        print("ERROR: missing canonical source asset(s):", ", ".join(missing), file=sys.stderr)
        sys.exit(1)

    if args.check:
        errors = []
        synced_checked = 0
        for src, dst in ASSET_MAP:
            if not dst.is_file():
                if args.require_synced:
                    errors.append(f"missing destination {dst.relative_to(REPO)}")
            elif sha256(src) != sha256(dst):
                errors.append(f"stale destination {dst.relative_to(REPO)} != {src.relative_to(REPO)}")
            else:
                synced_checked += 1
        manifest = json.loads(FIG_MANIFEST.read_text()) if FIG_MANIFEST.is_file() else None
        if manifest is None:
            errors.append(f"missing figure render manifest {FIG_MANIFEST.relative_to(REPO)} (run --render)")
        for name in FIG_PDFS:
            pdf = REPO / "report" / "figs" / f"{name}.pdf"
            png = SITE_ASSETS / f"{name}.png"
            if not png.is_file() or png.stat().st_size < 1024 or not png.read_bytes().startswith(b"\x89PNG"):
                errors.append(f"missing or invalid rendered figure {png.relative_to(REPO)}")
            elif manifest is not None:
                rec = manifest.get(name, {})
                if rec.get("pdf_sha256") != sha256(pdf):
                    errors.append(
                        f"stale rendered figure {png.relative_to(REPO)}: {pdf.relative_to(REPO)} changed since --render"
                    )
                if rec.get("png_sha256") != sha256(png):
                    errors.append(
                        f"modified rendered figure {png.relative_to(REPO)} does not match fig_hashes.json"
                    )
        if errors:
            print("ERROR: site asset parity check failed:\n  - " + "\n  - ".join(errors), file=sys.stderr)
            sys.exit(1)
        print(
            f"OK: {len(ASSET_MAP)} canonical sources, {synced_checked}/{len(ASSET_MAP)} synced copies (SHA256 exact), "
            f"and {len(FIG_PDFS)} rendered figure PNGs verified against fig_hashes.json."
        )
        return

    SITE_ASSETS.mkdir(parents=True, exist_ok=True)
    for src, dst in ASSET_MAP:
        shutil.copy2(src, dst)
        print(f"synced {src.relative_to(REPO)} -> {dst.relative_to(REPO)}")

    if args.render:
        if shutil.which("pdftoppm") is None:
            print("ERROR: pdftoppm is required for --render (install poppler / poppler-utils).", file=sys.stderr)
            sys.exit(1)
        manifest = {}
        for name in FIG_PDFS:
            pdf = REPO / "report" / "figs" / f"{name}.pdf"
            out_prefix = SITE_ASSETS / name
            subprocess.run(
                ["pdftoppm", "-png", "-r", "240", "-singlefile", str(pdf), str(out_prefix)],
                check=True,
            )
            png = SITE_ASSETS / f"{name}.png"
            manifest[name] = {"pdf_sha256": sha256(pdf), "png_sha256": sha256(png)}
            print(f"rendered {pdf.relative_to(REPO)} -> site/assets/{name}.png")
        FIG_MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        print(f"wrote {FIG_MANIFEST.relative_to(REPO)}")


if __name__ == "__main__":
    main()
