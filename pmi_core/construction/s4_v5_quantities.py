"""Independent checks of the S4 v5 quantity workbook against the pinned IFC evidence."""

import csv
import math
from collections import Counter, defaultdict
from hashlib import sha256

from pmi_core.construction.workbook_v4 import QuantityFormulas

FACE_REGISTER_SHA = "4fecf1774a155c44d65375e9419bd57bb7ba2eb2d7f688d1402eeb361e7153d1"
CONTACT_REGISTER_SHA = "b9382b7b1bd347a6fc3786579e9d55a5a582edeb7f852391573dede7263a1d1f"
AREA_TOLERANCE = 1e-9


def _register(path, checksum):
    data = path.read_bytes()
    if sha256(data).hexdigest() != checksum:
        raise ValueError(f"Unexpected S4 evidence digest: {path.name}")
    return list(csv.DictReader(data.decode("utf-8-sig").splitlines()))


def _category(version, element, orientation, neighbour, kind):
    family = element[0]
    if kind == "EXTERNAL":
        if orientation == "+Z":
            return "NF-TOP"
        if orientation == "-Z":
            return {"B": "FB-BEAM-SOFFIT", "C": "NF-BASE", "S": "FB-SLAB-SOFFIT"}[family]
        return {"B": "FB-BEAM-SIDE", "C": "FB-COL-VERT", "S": "FB-SLAB-EDGE"}[family]
    if kind == "CONTACT":
        if orientation == "+Z" and family in "BC" and neighbour == "S01":
            return "NF-JOINT-H-LOWER"
        if orientation == "-Z" and family == "S" and neighbour[0] in "BC":
            return "NF-JOINT-H-SLABSIDE"
        if orientation[-1] in "XY":
            if family == "C" and neighbour.startswith("B"):
                return "ADD-COL-PANEL"
            if family == "B" and neighbour.startswith("C"):
                return "NF-JOINT-V-BEAMSIDE"
            if version == "V2" and family == "C" and neighbour == "S01":
                return "ADD-STOPEND"
            if version == "V2" and family == "S" and neighbour.startswith("C"):
                return "NF-JOINT-V-SLABSIDE"
    raise ValueError(f"Unclassified face: {version} {element} {orientation} {neighbour} {kind}")


def _interface(version, a, b, axis, plane, area):
    return version, *sorted((a, b)), axis, round(float(plane), 9), round(float(area), 9)


def verify_faces(workbook, register_dir):
    """Match all oriented faces and exactly two reciprocal rows per contact patch."""
    original = _register(register_dir / "S4_Face_Register.csv", FACE_REGISTER_SHA)
    contacts = _register(register_dir / "S4_Contact_Surface_Register.csv", CONTACT_REGISTER_SHA)
    by_id = {r["face_id"]: r for r in original}
    patches, categories, elements, source_cells = defaultdict(list), defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    seen = set()
    for i, row in enumerate(workbook["Face_Category"].values, 1):
        if i == 1:
            continue
        fid, version, element, direction, neighbour, kind, area, category = row
        if fid in seen or fid not in by_id:
            raise ValueError(f"Duplicate or unknown face: {fid}")
        seen.add(fid)
        raw = by_id[fid]
        keys = ("version", "element", "orientation", "neighbour", "kind")
        if (tuple(raw[k] for k in keys) != (version, element, direction, neighbour, kind)
                or not math.isclose(area, float(raw["area_m2"]), rel_tol=0, abs_tol=AREA_TOLERANCE)
                or category != _category(version, element, direction, neighbour, kind)):
            raise ValueError(f"Face allocation mismatch at Face_Category!A{i}:H{i}")
        categories[version][category] += area
        elements[version, element][category] += area
        source_cells[version, element, category].append(f"Face_Category!G{i}:H{i}")
        if kind == "CONTACT":
            key = _interface(version, element, neighbour, raw["normal_axis"], raw["plane_coordinate_m"], area)
            patches[key].append((element, direction, category))
    if seen != set(by_id) or len(seen) != 168:
        raise ValueError("Incomplete face allocation")
    expected = Counter()
    for row in contacts:
        axis, plane = row["contact_plane"].split(" = ")
        key = _interface(row["version"], row["element_a"], row["element_b"], axis, plane, row["contact_area_m2"])
        expected[key] += 1
    if set(patches) != set(expected) or any(count != 1 for count in expected.values()):
        raise ValueError("Contact interface coverage differs from the S4 register")
    for key, sides in patches.items():
        if (len(sides) != 2 or {s[0] for s in sides} != set(key[1:3])
                or {s[1] for s in sides} != {"+" + key[3], "-" + key[3]}
                or sum(s[2].startswith(("FB-", "ADD-")) for s in sides) > 1):
            raise ValueError(f"Missing reciprocal face or double-counted contact: {key}")

    totals = {}
    for version, areas in categories.items():
        base = math.fsum(v for k, v in areas.items() if k.startswith("FB-"))
        panel, stop = areas["ADD-COL-PANEL"], areas["ADD-STOPEND"]
        totals[version] = {
            "fb_base_m2": round(base, 9), "fa_base_m2": round(base - areas["FB-SLAB-EDGE"], 9),
            "column_panel_m2": round(panel, 9), "temporary_stop_end_m2": round(stop, 9),
            "fb_staged_m2": round(base + panel + stop, 9),
            "joint_interface_m2": round(areas["NF-JOINT-H-LOWER"] + areas["NF-JOINT-V-BEAMSIDE"] + stop, 9),
            "face_count": sum(r["version"] == version for r in original),
            "contact_patch_count": sum(k[0] == version for k in patches),
            "categories_m2": {k: round(v, 9) for k, v in sorted(areas.items())},
        }
    return totals, elements, source_cells


def _bar_geometry(p, version):
    cover, density, hook = p[2], p[3], p[6]
    beam_span, column_width = (p[26], p[28]) if version == "V1" else (p[27], p[29])
    col_stirrup = 4 * (column_width - 2 * cover) + 2 * hook * p[9] / 1000
    beam_stirrup = 2 * (p[18] + p[19] - 4 * cover) + 2 * hook * p[16] / 1000
    anchored = beam_span + 2 * min(40 * p[15] / 1000, column_width - cover)
    slab_length = p[25] - 2 * cover

    def linear(diameter, count, length):
        return diameter, count, length, count * length * (math.pi * (diameter / 1000) ** 2 / 4) * density

    groups = {
        "COL-LONG": linear(p[8], p[7], p[12] - 2 * cover),
        "COL-STIR": linear(p[9], math.floor((p[11] - 2 * cover) / p[10]) + 1, col_stirrup),
        "BEAM-BOT": linear(p[15], p[13], anchored),
        "BEAM-TOP": linear(p[15], p[14], anchored),
        "BEAM-STIR": linear(p[16], math.floor((beam_span - 2 * cover) / p[17]) + 1, beam_stirrup),
    }
    for direction in ("X", "Y"):
        for layer, diameter, spacing in (("BOT", p[21], p[22]), ("TOP", p[23], p[24])):
            groups[f"SLAB-{layer}-{direction}"] = linear(diameter, math.floor(slab_length / spacing) + 1, slab_length)
    return groups


def verify_rebar(workbook):
    """Derive all physical quantities from parameter cells, then compare BOQ formula output."""
    formulas = QuantityFormulas(workbook)
    parameters = {i: row[1] for i, row in enumerate(workbook["Rebar_Params"].values, 1) if i > 1}
    groups = {version: _bar_geometry(parameters, version) for version in ("V1", "V2")}
    results = defaultdict(list)
    seen = set()
    for i, row in enumerate(formulas.rows["Rebar_BOQ"][1:], 2):
        version, name, gid, mark = row[:4]
        key = version, name, gid
        if (key, mark) in seen or mark.split("-")[0] != {"B": "BEAM", "C": "COL", "S": "SLAB"}[name[0]]:
            raise ValueError(f"Duplicate or invalid bar group at Rebar_BOQ!D{i}")
        seen.add((key, mark))
        independent = groups[version][mark]
        computed = [formulas.number("Rebar_BOQ", f"{column}{i}") for column in ("F", "G", "I", "L")]
        if not all(math.isclose(a, b, rel_tol=0, abs_tol=1e-9) for a, b in zip(independent, computed)):
            raise ValueError(f"Reinforcement arithmetic mismatch at Rebar_BOQ!F{i}:L{i}")
        d, count, length, kg = independent
        results[key].append({"mark": mark, "diameter_mm": d, "count": count, "length_each_m": length,
                             "mass_kg": kg, "evidence_ref": f"Rebar_BOQ!D{i}:L{i}; Rebar_Params!B2:B29"})
    if len(results) != 18 or len(seen) != 48:
        raise ValueError("Incomplete reinforcement register")
    for (_, name, _), entries in results.items():
        expected = {"B": 3, "C": 2, "S": 4}[name[0]]
        if len(entries) != expected:
            raise ValueError(f"Incomplete reinforcement group set for {name}")
    return results
