"""S1 Task 2 - controlled demonstration model definition and independent reference register.

    python -I scripts/s1_reference_model.py

Writes (deterministic, no timestamps):
  model/PMI-Speckle-Structural-Test-01_definition.json   single source of truth for authoring (V1, V2)
  reference/S1_Reference_Inventory.csv                   one row per element per version
  reference/S1_Reference_Quantity_Register.csv           gross vs net volumes, overlaps, allocation
  reference/S1_Reference_Intersections.csv               every pairwise solid intersection

Hypothetical research inputs, not an approved structural design.
All geometry is axis-aligned boxes, so every volume below is computed exactly with rational arithmetic
(coordinate compression), independently of Rhino, Speckle or any mesher.
"""
import csv
import json
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MODEL_NAME = "PMI-Speckle-Structural-Test-01"
MATERIAL = "C30/37"

COORDINATES = {
    "units": "metres",
    "handedness": "right-handed, Z up",
    "origin": "centre of column C01 at Level 00 (z = 0)",
    "x_axis": "from C01 towards C02 (grid A -> B)",
    "y_axis": "from C01 towards C04 (grid 1 -> 2)",
    "levels": {"Level 00": 0.0, "Level 01": 3.5},
    "grid": {"A": "x = 0", "B": "x = 6", "1": "y = 0", "2": "y = 6"},
    "geo_reference": "none (local project coordinates)",
}

CONVENTIONS = {
    "column": "Vertical prism centred on the grid intersection, from Level 00 (z=0) to Level 01 (z=3.5), i.e. through the slab to its top face.",
    "beam": "Horizontal prism on the grid line between the two column centres (6.0 m solid length), top face flush with Level 01 (z 3.0-3.5), centred on the grid line.",
    "slab": "Prism with top face at Level 01 (z 3.3-3.5), plan edges flush with the outer faces of the V1 400x400 columns: x,y in [-0.2, 6.2]. Unchanged in V2.",
    "gross_volume": "Volume of each authored solid on its own. Overlapping solids are counted in every element, so the gross total exceeds the built concrete volume.",
    "net_volume": "Union of all solids, each overlapping region allocated to exactly one element by priority SLAB > COLUMN > BEAM (hypothetical PMI convention, analogous to but NOT claimed to reproduce Revit join behaviour). Sum of net volumes = volume of the union.",
    "beam_beam_overlap": "Beam ends overlap each other only inside the column cores; with COLUMN priority this region belongs to the column.",
    "v2_revision": "Only the four column sections change (400x400 -> 500x500), same centres and heights. Beams and slab are not edited; their net volumes change indirectly through the allocation rule.",
}


def element_specs(column_size):
    c = column_size / 2
    cols = {"C01": (0, 0), "C02": (6, 0), "C03": (6, 6), "C04": (0, 6)}
    elements = []
    for pid, (x, y) in cols.items():
        elements.append({"pmi_id": pid, "structural_class": "COLUMN", "storey": "Level 00",
                         "section_mm": f"{int(column_size*1000)}x{int(column_size*1000)}",
                         "axis_start": [x, y, 0.0], "axis_end": [x, y, 3.5],
                         "box_min": [x - c, y - c, 0.0], "box_max": [x + c, y + c, 3.5]})
    beams = {"B01": ("C01", "C02"), "B02": ("C02", "C03"), "B03": ("C03", "C04"), "B04": ("C04", "C01")}
    for pid, (a, b) in beams.items():
        (x0, y0), (x1, y1) = cols[a], cols[b]
        lo, hi = (min(x0, x1), min(y0, y1)), (max(x0, x1), max(y0, y1))
        if y0 == y1:   # along x
            bmin, bmax = [lo[0], y0 - 0.15, 3.0], [hi[0], y0 + 0.15, 3.5]
        else:          # along y
            bmin, bmax = [x0 - 0.15, lo[1], 3.0], [x0 + 0.15, hi[1], 3.5]
        elements.append({"pmi_id": pid, "structural_class": "BEAM", "storey": "Level 01",
                         "section_mm": "300x500", "supports": [a, b],
                         "axis_start": [x0, y0, 3.25], "axis_end": [x1, y1, 3.25],
                         "axis_convention": "centroid line of the section (top of beam at 3.5)",
                         "box_min": bmin, "box_max": bmax})
    elements.append({"pmi_id": "S01", "structural_class": "SLAB", "storey": "Level 01", "thickness_mm": 200,
                     "outline": [[-0.2, -0.2, 3.5], [6.2, -0.2, 3.5], [6.2, 6.2, 3.5], [-0.2, 6.2, 3.5]],
                     "box_min": [-0.2, -0.2, 3.3], "box_max": [6.2, 6.2, 3.5]})
    for e in elements:
        e["material"] = MATERIAL
    return elements


VERSIONS = {"V1": element_specs(0.4), "V2": element_specs(0.5)}
PRIORITY = {"SLAB": 0, "COLUMN": 1, "BEAM": 2}


def box(e):
    return tuple(F(str(v)) for v in e["box_min"]), tuple(F(str(v)) for v in e["box_max"])


def vol(b):
    (x0, y0, z0), (x1, y1, z1) = b
    return max(F(0), x1 - x0) * max(F(0), y1 - y0) * max(F(0), z1 - z0)


def inter(a, b):
    lo = tuple(max(p, q) for p, q in zip(a[0], b[0]))
    hi = tuple(min(p, q) for p, q in zip(a[1], b[1]))
    return (lo, hi) if all(l < h for l, h in zip(lo, hi)) else None


def allocate(elements):
    """Exact union with priority allocation via coordinate compression."""
    boxes = {e["pmi_id"]: box(e) for e in elements}
    axes = [sorted({b[k][i] for b in boxes.values() for k in (0, 1)}) for i in range(3)]
    order = sorted(elements, key=lambda e: (PRIORITY[e["structural_class"]], e["pmi_id"]))
    net = {e["pmi_id"]: F(0) for e in elements}
    union = F(0)
    for i in range(len(axes[0]) - 1):
        for j in range(len(axes[1]) - 1):
            for k in range(len(axes[2]) - 1):
                cell = ((axes[0][i], axes[1][j], axes[2][k]), (axes[0][i + 1], axes[1][j + 1], axes[2][k + 1]))
                centre = tuple((a + b) / 2 for a, b in zip(*cell))
                owner = next((e["pmi_id"] for e in order
                              if all(boxes[e["pmi_id"]][0][d] < centre[d] < boxes[e["pmi_id"]][1][d] for d in range(3))), None)
                if owner:
                    v = vol(cell)
                    net[owner] += v
                    union += v
    return net, union


def fmt(x):
    return f"{float(x):.6f}"


def main():
    out_model = HERE / "model" / f"{MODEL_NAME}_definition.json"
    definition = {"model_name": MODEL_NAME, "status": "HYPOTHETICAL_RESEARCH_INPUT_NOT_APPROVED_DESIGN",
                  "coordinate_system": COORDINATES, "conventions": CONVENTIONS, "material": MATERIAL,
                  "versions": VERSIONS,
                  "intended_v2_change": "C01-C04 section 400x400 -> 500x500 only"}
    out_model.parent.mkdir(exist_ok=True)
    out_model.write_text(json.dumps(definition, indent=2) + "\n", encoding="utf-8")

    inv, qty, ints = [], [], []
    for v, elements in VERSIONS.items():
        net, union = allocate(elements)
        boxes = {e["pmi_id"]: box(e) for e in elements}
        gross_total = sum(vol(b) for b in boxes.values())
        assert sum(net.values()) == union
        for e in elements:
            b = boxes[e["pmi_id"]]
            dims = [float(b[1][d] - b[0][d]) for d in range(3)]
            inv.append({"version": v, "pmi_id": e["pmi_id"], "structural_class": e["structural_class"],
                        "storey": e["storey"], "section_or_thickness": e.get("section_mm") or f"{e['thickness_mm']} mm",
                        "material": e["material"], "box_min": json.dumps(e["box_min"]), "box_max": json.dumps(e["box_max"]),
                        "dx_m": f"{dims[0]:.3f}", "dy_m": f"{dims[1]:.3f}", "dz_m": f"{dims[2]:.3f}",
                        "axis_start": json.dumps(e.get("axis_start", "")), "axis_end": json.dumps(e.get("axis_end", ""))})
            overlaps = {o: vol(inter(b, boxes[o])) for o in boxes if o != e["pmi_id"] and inter(b, boxes[o])}
            qty.append({"version": v, "pmi_id": e["pmi_id"], "structural_class": e["structural_class"],
                        "gross_volume_m3": fmt(vol(b)), "net_volume_m3": fmt(net[e["pmi_id"]]),
                        "gross_minus_net_m3": fmt(vol(b) - net[e["pmi_id"]]),
                        "overlapping_elements": "|".join(f"{o}:{fmt(x)}" for o, x in sorted(overlaps.items())),
                        "allocation_rule": "priority SLAB > COLUMN > BEAM"})
        qty.append({"version": v, "pmi_id": "TOTAL", "structural_class": "",
                    "gross_volume_m3": fmt(gross_total), "net_volume_m3": fmt(union),
                    "gross_minus_net_m3": fmt(gross_total - union), "overlapping_elements": "",
                    "allocation_rule": "net total = exact union volume"})
        for a, b in combinations(sorted(boxes), 2):
            i = inter(boxes[a], boxes[b])
            if i:
                ints.append({"version": v, "element_a": a, "element_b": b, "intersection_volume_m3": fmt(vol(i)),
                             "intersection_box_min": json.dumps([float(x) for x in i[0]]),
                             "intersection_box_max": json.dumps([float(x) for x in i[1]]),
                             "owner_under_rule": min((a, b), key=lambda p: (PRIORITY[next(e for e in elements if e["pmi_id"] == p)["structural_class"]], p))})
    ref = HERE / "reference"
    ref.mkdir(exist_ok=True)
    for name, rows in (("S1_Reference_Inventory.csv", inv), ("S1_Reference_Quantity_Register.csv", qty),
                       ("S1_Reference_Intersections.csv", ints)):
        with (ref / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    for r in qty:
        print(r["version"], r["pmi_id"], r["gross_volume_m3"], r["net_volume_m3"])


if __name__ == "__main__":
    main()
