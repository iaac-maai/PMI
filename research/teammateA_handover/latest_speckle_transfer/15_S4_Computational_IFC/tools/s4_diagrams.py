"""S4 - interface diagrams (SVG) generated from reports/S4_Geometry_Transformation_Data.json.

    <venv>/python -I -B tools/s4_diagrams.py      -> nandini/diagrams/*.svg
"""
import json
from pathlib import Path

S4 = Path(__file__).resolve().parent.parent
T = json.loads((S4 / "reports" / "S4_Geometry_Transformation_Data.json").read_text(encoding="utf-8"))
OUT = S4 / "nandini" / "diagrams"
COL = {"COLUMN": "#c0504d", "BEAM": "#d99a2b", "SLAB": "#6a8fbf"}
CLS = {"IfcColumn": "COLUMN", "IfcBeam": "BEAM", "IfcSlab": "SLAB"}
FONT = 'font-family="Segoe UI, Arial, sans-serif"'


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" {FONT}>'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/><text x="16" y="26" font-size="16" font-weight="600" fill="#222">{title}</text>'
            + body + "</svg>\n")


def txt(x, y, s, size=11, fill="#333", anchor="start", weight="400"):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def section_corner(lab, ox, oy, sc):
    """Vertical section on grid line y = 0 near C01 (x -0.4..1.0, z 2.7..3.6), computational solids."""
    els = T[lab]["elements"]
    b = []
    x0, x1, z0, z1 = -0.45, 1.05, 2.75, 3.62
    X = lambda x: ox + (x - x0) * sc
    Z = lambda z: oy + (z1 - z) * sc
    b.append(f'<rect x="{X(x0)}" y="{Z(z1)}" width="{(x1-x0)*sc}" height="{(z1-z0)*sc}" fill="#f7f7f7" stroke="#ddd"/>')
    for pid in ("S01", "C01", "B01"):
        e = els[pid]
        lo, hi = e["computational_lo"], e["computational_hi"]
        if lo[1] > 0 or hi[1] < 0:
            continue
        c = COL[CLS[e["ifc_class"]]]
        if e["is_box"]:
            rects = [(lo[0], lo[2], hi[0], hi[2])]
        else:  # V2 column: shaft to 3.3 + cap outside the slab edge (section at y=0 cuts the cap only for x<-0.2)
            s = els["S01"]["computational_lo"]
            rects = [(lo[0], lo[2], hi[0], s[2]), (lo[0], s[2], s[0], hi[2])]
        for (a, za, bb, zb) in rects:
            ra, rb = max(a, x0), min(bb, x1)
            if rb <= ra:
                continue
            b.append(f'<rect x="{X(ra):.1f}" y="{Z(min(zb, z1)):.1f}" width="{(rb-ra)*sc:.1f}" height="{(min(zb, z1)-max(za, z0))*sc:.1f}" '
                     f'fill="{c}" fill-opacity="0.85" stroke="#222" stroke-width="1"/>')
    # original outlines (dashed)
    for pid in ("C01", "B01"):
        e = els[pid]
        lo, hi = e["original_lo"], e["original_hi"]
        ra, rb = max(lo[0], x0), min(hi[0], x1)
        b.append(f'<rect x="{X(ra):.1f}" y="{Z(min(hi[2], z1)):.1f}" width="{(rb-ra)*sc:.1f}" height="{(min(hi[2], z1)-max(lo[2], z0))*sc:.1f}" '
                 f'fill="none" stroke="#000" stroke-dasharray="4 3" stroke-width="1"/>')
    for z in (3.0, 3.3, 3.5):
        b.append(f'<line x1="{X(x1)+4}" y1="{Z(z)}" x2="{X(x1)+18}" y2="{Z(z)}" stroke="#555"/>' + txt(X(x1) + 22, Z(z) + 4, f"z {z:.1f}"))
    c01 = els["C01"]
    b.append(txt(X(-0.15), Z(2.85), "C01", 12, "#fff", weight="600"))
    b.append(txt(X(0.55), Z(3.13), "B01", 12, "#222", weight="600"))
    b.append(txt(X(0.55), Z(3.43), "S01", 12, "#fff", weight="600"))
    b.append(txt(ox, oy + (z1 - z0) * sc + 18, f"{lab}: section on grid line y = 0 (looking +Y). Dashed = original solids.", 11))
    b.append(txt(ox, oy + (z1 - z0) * sc + 33,
                 f"C01 {c01['original_gross_m3']:.4f} -> {c01['computational_m3']:.4f} m3; B01 {els['B01']['original_gross_m3']:.3f} -> {els['B01']['computational_m3']:.3f} m3", 11))
    return "".join(b)


def plan_corner(lab, ox, oy, sc):
    """Plan near C01 at slab level, computational column footprint vs slab edge."""
    els = T[lab]["elements"]
    x0, x1, y0, y1 = -0.45, 1.05, -0.45, 1.05
    X = lambda x: ox + (x - x0) * sc
    Y = lambda y: oy + (y1 - y) * sc
    b = [f'<rect x="{X(x0)}" y="{Y(y1)}" width="{(x1-x0)*sc}" height="{(y1-y0)*sc}" fill="#f7f7f7" stroke="#ddd"/>']
    s = els["S01"]["computational_lo"]
    b.append(f'<rect x="{X(s[0]):.1f}" y="{Y(y1):.1f}" width="{(x1-s[0])*sc:.1f}" height="{(y1-s[1])*sc:.1f}" fill="{COL["SLAB"]}" fill-opacity="0.35" stroke="#2b4f80"/>')
    c = els["C01"]
    lo, hi = c["computational_lo"], c["computational_hi"]
    b.append(f'<rect x="{X(lo[0]):.1f}" y="{Y(hi[1]):.1f}" width="{(hi[0]-lo[0])*sc:.1f}" height="{(hi[1]-lo[1])*sc:.1f}" fill="none" stroke="{COL["COLUMN"]}" stroke-width="2"/>')
    if not c["is_box"]:
        # L-shaped cap at z 3.3-3.5: column footprint minus slab region
        pts = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], s[1]), (s[0], s[1]), (s[0], hi[1]), (lo[0], hi[1])]
        b.append('<polygon points="' + " ".join(f"{X(px):.1f},{Y(py):.1f}" for px, py in pts) + f'" fill="{COL["COLUMN"]}" fill-opacity="0.85" stroke="#222"/>')
        b.append(txt(X(lo[0]) - 2, Y(lo[1]) + 16, "C01 cap z 3.3-3.5 (outside slab edge, 0.05 m strip)", 10, "#7a1f1c"))
    else:
        b.append(txt(X(lo[0]), Y(lo[1]) + 16, "C01 stops at z 3.3 under the slab (fully covered)", 10, "#7a1f1c"))
    b.append(txt(X(0.3), Y(0.6), "S01 (z 3.3-3.5)", 11, "#2b4f80", weight="600"))
    b.append(txt(ox, oy + (y1 - y0) * sc + 18, f"{lab}: plan at slab level near C01.", 11))
    b.append(txt(ox, oy + (y1 - y0) * sc + 33, "Red outline = column footprint (z 0-3.3).", 11))
    return "".join(b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sc = 260
    body = section_corner("V1", 20, 50, sc) + section_corner("V2", 470, 50, sc)
    (OUT / "S4_Interface_Section_C01_B01_S01.svg").write_text(svg(920, 345, body,
        "Column / beam / slab interface (computational, HYPOTHETICAL SLAB > COLUMN > BEAM)"), encoding="utf-8")
    sc = 200
    body = plan_corner("V1", 20, 50, sc) + plan_corner("V2", 360, 50, sc)
    (OUT / "S4_Interface_Plan_C01_slab_edge.svg").write_text(svg(700, 410, body,
        "Slab edge at C01: V1 column fully under the slab; V2 column cap remains outside"), encoding="utf-8")
    # full plan V1/V2: footprints
    for lab in ("V1", "V2"):
        els = T[lab]["elements"]
        sc2, o = 70, 40
        X = lambda x: o + (x + 0.5) * sc2
        Y = lambda y: o + 20 + (6.5 - y) * sc2
        b = []
        for pid in ("S01", *[f"B0{i}" for i in range(1, 5)], *[f"C0{i}" for i in range(1, 5)]):
            e = els[pid]
            lo, hi = e["computational_lo"], e["computational_hi"]
            c = COL[CLS[e["ifc_class"]]]
            b.append(f'<rect x="{X(lo[0]):.1f}" y="{Y(hi[1]):.1f}" width="{(hi[0]-lo[0])*sc2:.1f}" height="{(hi[1]-lo[1])*sc2:.1f}" '
                     f'fill="{c}" fill-opacity="{0.25 if pid == "S01" else 0.85}" stroke="#222"/>')
            cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
            if pid != "S01":
                b.append(txt(X(cx), Y(cy) + 4 if pid[0] == "B" else Y(cy) + 26, pid, 11, "#111", "middle", "600"))
        b.append(txt(o, 7.3 * sc2 + 40, f"{lab}: plan of computational solids (bounding footprints). Beams span between column faces.", 11))
        (OUT / f"S4_Plan_{lab}.svg").write_text(svg(560, 560, "".join(b), f"{lab} computational plan (z = 0 to 3.5)"), encoding="utf-8")
    print(sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
