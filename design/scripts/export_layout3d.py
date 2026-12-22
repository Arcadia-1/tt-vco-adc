#!/usr/bin/env python3
"""Export site/data/layout3d.json directly from gds/tt_um_arcadia1_vco_adc.gds.

Produces axis-aligned layer rectangles and vias using the exact SKY130 vertical
stackup (in µm) shared with site/js/layout3d.js, omitting unused subcell tables.

Requires: `pip install gdstk`
Usage:
  python3 scripts/export_layout3d.py [--gds gds/tt_um_arcadia1_vco_adc.gds] [--out site/data/layout3d.json]
"""
import argparse
import json
from pathlib import Path
import gdstk

REPO = Path(__file__).resolve().parent.parent.parent

# Canonical SkyWater sky130A BEOL physical vertical Z stackup (µm from silicon surface z = 0).
# Single source of truth: site/js/layout3d.js reads z0/z1 directly from site/data/layout3d.json.
LAYERS = [
    ("nwell", "64/20", 64, 20, 0.000, 0.180),
    ("diff",  "65/20", 65, 20, 0.000, 0.180),
    ("poly",  "66/20", 66, 20, 0.180, 0.360),
    ("li1",   "67/20", 67, 20, 0.936, 1.036),
    ("met1",  "68/20", 68, 20, 1.376, 1.736),
    ("met2",  "69/20", 69, 20, 2.006, 2.366),
    ("met3",  "70/20", 70, 20, 2.786, 3.631),
    ("capm",  "89/44", 89, 44, 3.671, 3.871),
    ("met4",  "71/20", 71, 20, 4.471, 5.316),
]
VIAS = [
    ("licon", "66/44", 66, 44),
    ("mcon",  "67/44", 67, 44),
    ("via",   "68/44", 68, 44),
    ("via2",  "69/44", 69, 44),
    ("via3",  "70/44", 70, 44),
]


def poly_to_rects(poly):
    pts = poly.points
    if len(pts) == 4:
        (x0, y0), (x1, y1) = poly.bounding_box()
        return [(round(x0 * 100), round(y0 * 100), round(x1 * 100), round(y1 * 100))]
    ys = sorted(set(float(p[1]) for p in pts))
    if len(ys) < 2:
        return []
    if len(ys) == 2:
        (x0, y0), (x1, y1) = poly.bounding_box()
        return [(round(x0 * 100), round(y0 * 100), round(x1 * 100), round(y1 * 100))]
    out = []
    for grp in gdstk.slice(poly, ys[1:-1], axis="y"):
        for sp in grp:
            (x0, y0), (x1, y1) = sp.bounding_box()
            b = (round(x0 * 100), round(y0 * 100), round(x1 * 100), round(y1 * 100))
            if b[2] > b[0] and b[3] > b[1]:
                out.append(b)
    return out


def extract_split(gds_path: Path, keep_decap: bool):
    lib = gdstk.read_gds(str(gds_path))
    for c in lib.cells:
        isd = "decap" in c.name.lower() or "fill" in c.name.lower()
        if isd != keep_decap:
            c.remove(*c.polygons)
            c.remove(*c.paths)
    top = next(c for c in lib.top_level() if c.name.startswith("tt_um"))
    layer_res = {}
    for key, _, l, d, _, _ in LAYERS:
        s = set()
        for p in top.get_polygons(layer=l, datatype=d):
            for b in poly_to_rects(p):
                if b[2] > b[0] and b[3] > b[1]:
                    s.add(b)
        layer_res[key] = sorted(s)
    via_res = {}
    for key, _, l, d in VIAS:
        s = set()
        for p in top.get_polygons(layer=l, datatype=d):
            (x0, y0), (x1, y1) = p.bounding_box()
            b = (round(x0 * 100), round(y0 * 100), round(x1 * 100), round(y1 * 100))
            if b[2] > b[0] and b[3] > b[1]:
                s.add(b)
        via_res[key] = sorted(s)
    return layer_res, via_res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gds", type=Path, default=REPO / "gds" / "tt_um_arcadia1_vco_adc.gds")
    ap.add_argument("--out", type=Path, default=REPO / "site" / "data" / "layout3d.json")
    args = ap.parse_args()

    lib0 = gdstk.read_gds(str(args.gds))
    top0 = next(c for c in lib0.top_level() if c.name.startswith("tt_um"))
    pins, seen = [], set()
    for lbl in top0.get_labels():
        if lbl.layer == 71 and lbl.text not in seen:
            seen.add(lbl.text)
            pins.append(dict(
                name=lbl.text,
                x=round(float(lbl.origin[0]), 2),
                y=round(float(lbl.origin[1]), 2),
                layer=f"{lbl.layer}/{lbl.texttype}",
            ))
    pins.sort(key=lambda p: p["name"])

    core_l, core_v = extract_split(args.gds, False)
    dec_l, dec_v = extract_split(args.gds, True)
    layers_out = [
        dict(
            key=key, gds=g, z0=z0, z1=z1,
            core=[v for b in core_l[key] for v in b],
            decap=[v for b in dec_l[key] for v in b],
        )
        for key, g, _, _, z0, z1 in LAYERS
    ]
    vias_out = [
        dict(
            key=key, gds=g,
            core=[v for b in core_v[key] for v in b],
            decap=[v for b in dec_v[key] for v in b],
        )
        for key, g, _, _ in VIAS
    ]
    # Derive die dimensions directly from PR boundary (layer 235/4), falling back to GDS bounding box
    pr_polys = top0.get_polygons(layer=235, datatype=4)
    if pr_polys:
        (x0, y0), (x1, y1) = pr_polys[0].bounding_box()
    else:
        (x0, y0), (x1, y1) = top0.bounding_box()
    width_um = round(float(x1 - x0), 2)
    height_um = round(float(y1 - y0), 2)

    out = dict(
        meta=dict(cell=top0.name, width_um=width_um, height_um=height_um, unit_um=0.01),
        layers=layers_out,
        pins=pins,
        vias=vias_out,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, separators=(",", ":")))
    print(f"Exported {args.out.relative_to(REPO)} ({args.out.stat().st_size:,} bytes, {len(pins)} pins)")


if __name__ == "__main__":
    main()
