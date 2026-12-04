"""Reproduce the preserved, hypothetical Decision Intelligence checkpoint locally."""
import csv
from decimal import Decimal
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import sys
import tempfile

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.unit

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
COPY = HERE.parent / "pmi_di2_independent_checkpoint_copy_20261203"
RAW = REPO / "data" / "raw"
sys.path.insert(0, str(COPY))

import assessment
import geometry_evidence
import project_memory
import sources

CLASSES = ("IfcFooting", "IfcColumn", "IfcBeam", "IfcSlab")
CONCRETE = ("03HAZ00004", "P4510-13337", "P4537-LWTL", "P45C1-10CRG")
FORMWORK = (None, "P4DH-DQDZ", "P4D6-3UFS", "P4DC-3UXZ")
ENV_ID = "b3fb0ba9-2376-49bf-b21a-7f7a5cd97233"
STEEL_ID = "b14811fa-c9ad-4073-9d8f-68ad1fcd4d1d"
Q = Decimal


def bc3_record(path, code):
    raw = path.read_bytes()
    content = raw.decode("cp1252")
    matches = re.findall(r"(?:^|~)C\|([^|]+)\|([^|]*)\|[^|]*\|([^|]*)\|", content)
    concepts = {key.rstrip("#"): (unit, price.split("\\")[0]) for key, unit, price in matches}
    unit, price = concepts[code]
    body = re.search(r"~D\|" + re.escape(code) + r"#?\|([^|]+)\|", content)[1]
    parts = body.rstrip("\\").split("\\")
    hours = sum((Q(mult or "1") * Q(qty) for child, mult, qty in zip(parts[::3], parts[1::3], parts[2::3])
                 if child.startswith(("A0", "T")) and concepts[child.rstrip("#")][0] == "h"), Q(0))
    return Q(price), hours, unit, sha256(raw).hexdigest()


def source_arithmetic():
    files = {path.stem.split("_")[0]: path for path in (RAW / "BEDEC" / "2026-05").rglob("*.bc3")
             if path.parent.name != "testing"}
    bcca = RAW / "candidates/productivity/bcca_andalucia/extracted/BCCA2023_V02/BCCA2023_V02.bc3"
    records = {}
    for code in (*CONCRETE, *FORMWORK[1:]):
        if code.startswith("03H"):
            path = bcca
        else:
            path = files.get(code) or next(path for path in files.values() if path.name.startswith(code))
        record = bc3_record(path, code)
        candidate = next(entry for entry in sources.library()["entries"].values() if entry["code"] == code)
        assert record[:2] == (Q(str(candidate["price_eur"])), Q(str(candidate["labour_hours_per_unit"])))
        assert record[2:] == (candidate["unit"], candidate["file_sha256"])
        records[code] = record

    obd = RAW / "candidates/environmental/oekobaudat/original/OBD_2024_III_exportCSV.csv"
    with obd.open(encoding="cp1252", newline="") as stream:
        rows = [r for r in csv.DictReader(stream, delimiter=";")
                if r["UUID"] in (ENV_ID, STEEL_ID) and r["Modul"] == "A1-A3"]
    assert len(rows) == 2
    environment = {}
    for row in rows:
        ident = row["UUID"]
        value = row["GWPtotal (A2)"] or row["GWP"]
        factor = Q(value) / Q(row["Bezugsgroesse"])
        entry = sources.library()["entries"]["OEKOBAUDAT:" + ident]
        assert abs(factor - Q(str(entry["co2_kg_per_unit"]))) < Q("0.000000001")
        assert row["Bezugseinheit"] == entry["unit"]
        environment[ident] = (factor, row["Version"], entry["indicator"], row["Bezugseinheit"], entry["file_sha256"])
    return records, environment


def rectangles_union(rectangles):
    """Area of the union of axis-aligned contact rectangles."""
    xs = sorted({x for a, b, _, _ in rectangles for x in (a, b)})
    area = 0.0
    for left, right in zip(xs, xs[1:]):
        spans = sorted((lo, hi) for a, b, lo, hi in rectangles if a <= left and b >= right)
        cover = 0.0
        end = float("-inf")
        for lo, hi in spans:
            cover += max(0.0, hi - max(lo, end))
            end = max(hi, end)
        area += cover * (right - left)
    return area


def measure(path):
    model = ifcopenshell.open(str(path))
    assert ifcopenshell.util.unit.calculate_unit_scale(model) == 1
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    boxes = {}
    for cls in CLASSES:
        for element in model.by_type(cls):
            shape = ifcopenshell.geom.create_shape(settings, element)
            vertices = shape.geometry.verts
            bounds = tuple((min(vertices[i::3]), max(vertices[i::3])) for i in range(3))
            assert len({tuple(round(v, 7) for v in vertices[i:i+3]) for i in range(0, len(vertices), 3)}) == 8
            quantities = [q.VolumeValue for relation in element.IsDefinedBy if relation.is_a("IfcRelDefinesByProperties")
                          and relation.RelatingPropertyDefinition.is_a("IfcElementQuantity")
                          for q in relation.RelatingPropertyDefinition.Quantities
                          if q.is_a("IfcQuantityVolume") and q.Name == "NetVolume"]
            assert len(quantities) == 1
            boxes[element.GlobalId] = (cls, bounds, quantities[0])

    links = {gid: set() for gid in boxes}
    for rel in model.by_type("IfcRelConnectsElements"):
        a = rel.RelatingElement.GlobalId
        b = rel.RelatedElement.GlobalId
        links[a].add(b)
        links[b].add(a)
    totals = {cls: {"count": 0, "net_m3": 0.0, "formed_m2": 0.0} for cls in CLASSES}
    for gid, (cls, bounds, volume) in boxes.items():
        length = tuple(hi - lo for lo, hi in bounds)
        assert abs(length[0] * length[1] * length[2] - volume) < 1e-4
        sides = [(0, 0), (0, 1), (1, 0), (1, 1)]
        if cls == "IfcSlab":
            sides.append((2, 0))
        if cls == "IfcBeam":
            narrow = 1 if length[0] >= length[1] else 0
            sides = [(2, 0), (narrow, 0), (narrow, 1)]
        area = 0.0
        for axis, sign in sides:
            u, v = [k for k in range(3) if k != axis]
            contact = []
            for other in links[gid]:
                edge = boxes[other][1]
                if abs(bounds[axis][sign] - edge[axis][1 - sign]) > 1e-6:
                    continue
                a, b = max(bounds[u][0], edge[u][0]), min(bounds[u][1], edge[u][1])
                c, d = max(bounds[v][0], edge[v][0]), min(bounds[v][1], edge[v][1])
                if b > a and d > c:
                    contact.append((a, b, c, d))
            area += length[u] * length[v] - rectangles_union(contact)
        totals[cls]["count"] += 1
        totals[cls]["net_m3"] += volume
        totals[cls]["formed_m2"] += area
    return totals, len(model.by_type("IfcReinforcingBar"))


def compare(model, rates, environment, actual):
    spec = geometry_evidence.MODELS[model]
    path = COPY / "evidence_models" / spec["file"]
    assert sha256(path.read_bytes()).hexdigest() == spec["sha256"]
    grouped, bars = measure(path)
    assert bars == 0
    cost = carbon = labour = Q(0)
    factor = environment[ENV_ID][0]
    for component, concrete, formwork in zip(CLASSES, CONCRETE, FORMWORK, strict=True):
        quantities = grouped[component]
        vol = Q(str(quantities["net_m3"]))
        area = Q(str(quantities["formed_m2"]))
        cost += vol * rates[concrete][0]
        carbon += vol * factor
        labour += vol * rates[concrete][1]
        if formwork:
            cost += area * rates[formwork][0]
            labour += area * rates[formwork][1]
    actual_values = (actual["cost"]["total"], actual["carbon"]["total"], actual["labour"]["person_hours"])
    independent = (float(cost), float(carbon), float(labour))
    for left, right in zip(actual_values, independent, strict=True):
        assert abs(left - right) < .02, (model, left, right)
    assert {actual[k]["status"] for k in ("cost", "carbon", "labour")} == {"partial"}
    assert actual["hours"]["overall_working_hours"] is None
    absent = {(m["field"], m["component"]) for m in actual["missing"]}
    assert all(("rebar_ratio", cls) in absent for cls in CLASSES)
    assert all((name, "IfcFooting") in absent for name in ("formwork_factor", "formwork_rate", "formwork_productivity"))
    assert actual["carbon"]["outside_boundary"]["total"] > 0
    return {"by_component": grouped, "reinforcing_bars": bars, "cost_eur": actual_values[0],
            "a1_a3_kgco2e": actual_values[1], "person_hours": actual_values[2], "hours_bound": None,
            "independent_arithmetic": independent}


def rank_control():
    # Algorithm control uses synthetic numbers, independent of the catalogue replay.
    values = {"A": (10, 30, 2), "B": (30, 10, 2), "C": (25, 30, 4), "D": (1, 1, 1)}
    feasible = tuple(key for key in values if key != "D")
    keys = ("cost", "environment", "time")
    weights = (Q(".75"), Q(".15"), Q(".10"))
    cards = [{"id": name, "values": dict(zip(keys, vector)), "feasibility": "feasible" if name in feasible else "infeasible",
              "changes": []} for name, vector in values.items()]
    def dominates(a, b):
        return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))
    front = {a for a in feasible if not any(dominates(values[b], values[a]) for b in feasible)}
    columns = list(zip(*(values[k] for k in feasible)))
    scores = {a: sum(w * Q(x - min(c)) / Q(max(c) - min(c))
                     for x, c, w in zip(values[a], columns, weights, strict=True)) for a in feasible}
    ranked = assessment._rank(cards, dict(zip(keys, weights)), {}, "custom")
    assert set(ranked["pareto"]) == front == {"A", "B"}
    assert ranked["leaders"] == ["A"] == [min(scores, key=scores.get)]
    for row in ranked["alternatives"]:
        if row["id"] in feasible:
            assert abs(float(scores[row["id"]]) - row["score"]) < 1e-10
        else:
            assert row["score"] is None
    return {"front": sorted(front), "leaders": ranked["leaders"], "scores": {k: str(v) for k, v in scores.items()}}


def main():
    rates, environment = source_arithmetic()
    with tempfile.TemporaryDirectory(prefix="pmi-di2-review-") as directory:
        mem = project_memory.Memory(Path(directory))
        try:
            adopted = assessment.adopt_proposed(mem, {"actor": "Independent assessor"}, "professional")
            assert not adopted["skipped"]
            first = assessment.preliminary(mem)
            assert first == assessment.preliminary(mem)
            result = {v: compare(v, rates, environment, actual) for v, actual in first["models"].items()}
            assert assessment.qualified(mem)["qualified_inputs"] == 0
            alternatives = assessment.alternatives(mem, "V1", {"formwork_areas": [50]}, policy="cost")
            options = list(product(*alternatives["variables"].values()))
            assert len(options) == alternatives["combinations"] == 2
            rejected = [card for card in alternatives["alternatives"] if card["feasibility"] == "infeasible"]
            assert len(rejected) == 1 and rejected[0]["id"] not in alternatives["leaders"]
            balanced = assessment.alternatives(mem, "V1", policy="balanced")
            assert not balanced["leaders"] and "time" not in balanced["evaluated_objectives"]
            library = sources.library()["entries"]
            concrete_indicators = sorted({entry["indicator"] for entry in library.values()
                                          if entry["catalogue"] == "OEKOBAUDAT" and entry["group"] == "concrete"})
        finally:
            mem.close()
    data = {"fixture_scenarios": result, "source_file_sha256s": sorted({r[3] for r in rates.values()}),
            "carbon_source": {key: {"dataset_version": value[1], "indicator": value[2], "unit": value[3], "file_sha256": value[4]}
                              for key, value in environment.items()},
            "inputs_digest": first["inputs_digest"], "code_digest": first["code_digest"],
            "concrete_indicators_accepted_by_library": concrete_indicators,
            "alternatives": {"count": len(options), "rejected": rejected[0]["status"], "balanced_leaders": balanced["leaders"]},
            "independent_rank_control": rank_control()}
    (HERE / "independent_reproduction.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps({v: {k: record[k] for k in ("cost_eur", "a1_a3_kgco2e", "person_hours")}
                      for v, record in result.items()}, indent=2))


if __name__ == "__main__":
    main()
