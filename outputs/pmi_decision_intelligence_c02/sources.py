"""Source library: values read directly from the BEDEC, BCCA and OEKOBAUDAT files already in data/raw. Nothing is copied or edited.

Every entry keeps its file digest, edition, location and what its price includes. None of these values is qualified for this project;
mapping an item to a building component is a professional decision."""
from __future__ import annotations

import csv
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[1] / "data" / "raw"
BCCA_FILE = RAW / "candidates/productivity/bcca_andalucia/extracted/BCCA2023_V02/BCCA2023_V02.bc3"
BEDEC_DIR = RAW / "BEDEC/2026-05"
OBD_FILE = RAW / "candidates/environmental/oekobaudat/original/OBD_2024_III_exportCSV.csv"
BCCA_ITEMS = ("03HAZ00004", "03HAZ00002", "05HHP00103", "05HHP00003", "05HHL00103", "05HHL00003", "05HAC00015", "05HAC00010", "05HEM00001", "05HEM00051", "05HEM00101", "05HED00001")
BCCA_BASIC = ("TO00400", "TO00600", "TO02100", "TP00100", "MV00100")
UNIT_NAMES = {"m3": "m3", "m2": "m2", "kg": "kg", "h": "hour", "u": "unit"}


def read_bc3(data):
    """Parses FIEBDC-3 concept (~C), decomposition (~D) and technical-information (~X) records."""
    text = data.decode("cp1252", "replace")
    concepts, parts, info = {}, {}, {}
    for record in text.split("~")[1:]:
        fields = record.rstrip("\r\n").split("|")
        if len(fields) < 2 or fields[0] not in ("C", "D", "X"):
            continue
        code = fields[1].split("\\")[0].rstrip("#")
        if fields[0] == "C" and len(fields) > 4:
            try:
                price = float(fields[4].split("\\")[0] or "nan")
            except ValueError:
                price = float("nan")
            concepts[code] = {"code": code, "unit": fields[2].strip(), "summary": fields[3].strip(), "price": None if price != price else price}
        elif fields[0] == "D" and len(fields) > 2:
            tokens = fields[2].split("\\")
            parts[code] = []
            for i in range(0, len(tokens) - 2, 3):
                try:
                    factor, quantity = float(tokens[i + 1] or 1), float(tokens[i + 2] or 0)
                except ValueError:
                    continue
                parts[code].append((tokens[i].rstrip("#"), factor * quantity))
        elif fields[0] == "X" and len(fields) > 2:
            tokens = fields[2].split("\\")
            values = {}
            for i in range(0, len(tokens) - 1, 2):
                try:
                    values[tokens[i]] = float(tokens[i + 1])
                except ValueError:
                    pass
            info[code] = values
    return {"concepts": concepts, "parts": parts, "info": info}


def breakdown(bank, code):
    """Labour hours and plant hours per unit of an item, from its own decomposition."""
    labour, plant = [], []
    for child, quantity in bank["parts"].get(code, []):
        item = bank["concepts"].get(child)
        if not item or item["unit"] != "h":
            continue
        row = {"code": child, "name": item["summary"], "hours": quantity, "rate": item["price"]}
        # labour codes: BCCA T*, BEDEC A0*; plant codes: BCCA M*, BEDEC C*
        (labour if child.startswith(("T", "A0")) else plant).append(row)
    return labour, plant


def _item(bank, code, catalogue):
    concept = bank["concepts"][code]
    labour, plant = breakdown(bank, code)
    return {"code": code, "description": concept["summary"], "unit": UNIT_NAMES.get(concept["unit"], concept["unit"]), "price_eur": concept["price"],
            "labour_hours_per_unit": round(sum(r["hours"] for r in labour), 6) if labour else None, "labour": labour,
            "plant_hours_per_unit": round(sum(r["hours"] for r in plant), 6) if plant else None, "plant": plant,
            "co2_kg_per_unit": bank["info"].get(code, {}).get("eCO2"), **catalogue}


def _bcca():
    data = BCCA_FILE.read_bytes()
    bank = read_bc3(data)
    meta = {"catalogue": "BCCA", "edition": "BCCA2023_V02", "location": "Andalusia, Spain", "price_date": "2023-10",
            "price_includes": "composite item price: listed labour, materials and small plant; no overheads, profit or VAT",
            "file": BCCA_FILE.name, "file_sha256": sha256(data).hexdigest(), "licence": "Junta de Andalucia public cost database; check terms before redistribution"}
    out = [_item(bank, code, meta) for code in BCCA_ITEMS if code in bank["concepts"]]
    out += [_item(bank, code, {**meta, "price_includes": "basic resource rate"}) for code in BCCA_BASIC if code in bank["concepts"]]
    return out


def _bedec():
    out = []
    for path in sorted(BEDEC_DIR.rglob("*.bc3")):
        data = path.read_bytes()
        bank = read_bc3(data)
        code = next((c for c in bank["parts"] if c.startswith(path.stem[:8])), None)
        if code is None or code not in bank["concepts"] or path.parent.name == "testing":
            continue
        out.append(_item(bank, code, {"catalogue": "BEDEC", "edition": "BEDEC 2026-05 (ITeC)", "location": "Spain, BEDEC price area E as exported", "price_date": "2026-05",
                                      "price_includes": "composite item price: listed labour, materials, plant and auxiliaries; no overheads, profit or VAT", "group": path.parent.name,
                                      "file": f"BEDEC/2026-05/{path.parent.name}/{path.name}", "file_sha256": sha256(data).hexdigest(), "licence": "ITeC BEDEC licence: local use; do not redistribute"}))
    return out


def _environment():
    data = OBD_FILE.read_bytes()
    digest = sha256(data).hexdigest()
    out = []
    rows = csv.reader(data.decode("cp1252", "replace").splitlines(), delimiter=";")
    head = next(rows)
    col = {name: i for i, name in enumerate(head)}
    for row in rows:
        if len(row) <= col["GWPtotal (A2)"] or row[col["Modul"]] != "A1-A3":
            continue
        name = row[col["Name (en)"]]
        german = row[col["Name (de)"]]
        concrete = ("C30/37" in german or "C30/37" in name) and row[col["Bezugseinheit"]] == "m3"
        steel = name == "Reinforcing Steel Coils & Bars"
        if not (concrete or steel):
            continue
        a2 = row[col["GWPtotal (A2)"]]
        value = a2 or row[col["GWP"]]
        if not value:
            continue
        amount = float(row[col["Bezugsgroesse"]] or 1)
        kind = row[col["Typ"]]
        out.append({"code": row[col["UUID"]], "version": row[col["Version"]], "description": name if concrete or steel else german, "catalogue": "OEKOBAUDAT", "group": "concrete" if concrete else "reinforcement",
                    "unit": "m3" if concrete else "kg", "co2_kg_per_unit": float(value) / amount, "indicator": "GWP-total (EN 15804+A2)" if a2 else "GWP (EN 15804+A1)", "boundary": "A1-A3",
                    "dataset_type": kind, "edition": "OBD 2024-III", "location": row[col["Laenderkennung"]], "price_date": row[col["Referenzjahr"]], "valid_until": row[col["Gueltig bis"]],
                    "price_includes": "environmental factor only", "price_eur": None, "labour_hours_per_unit": None, "plant_hours_per_unit": None, "labour": [], "plant": [],
                    "file": OBD_FILE.name, "file_sha256": digest, "licence": "OEKOBAUDAT open data; cite dataset and version",
                    "note": "Product-specific EPD: choosing it is a material/procurement decision needing professional qualification." if kind == "specific dataset" else "Not specific to this project's supplier."})
    return out


@lru_cache(maxsize=1)
def library():
    """{id: entry}. Missing source files give an empty section and a note, never an invented value."""
    entries, problems = {}, []
    for label, loader in (("BEDEC", _bedec), ("BCCA", _bcca), ("OEKOBAUDAT", _environment)):
        try:
            rows = loader()
            if not rows:
                problems.append(f"{label}: no usable items found.")
        except (OSError, ValueError, KeyError) as exc:
            rows = []
            problems.append(f"{label}: source file unavailable ({type(exc).__name__}).")
        for row in rows:
            entries[f"{row['catalogue']}:{row['code']}"] = {"id": f"{row['catalogue']}:{row['code']}", **row}
    return {"entries": entries, "problems": problems}


# Proposed by the PMI developer so a first preliminary calculation can run. It is NOT a professional mapping.
# (field, applies_to, library id, what the value is taken from)
PROPOSED_MAPPING = [
    ("concrete_rate", "IfcFooting", "BCCA:03HAZ00004", "price"), ("concrete_rate", "IfcColumn", "BEDEC:P4510-13337", "price"),
    ("concrete_rate", "IfcBeam", "BEDEC:P4537-LWTL", "price"), ("concrete_rate", "IfcSlab", "BEDEC:P45C1-10CRG", "price"),
    ("formwork_rate", "IfcColumn", "BEDEC:P4DH-DQDZ", "price"), ("formwork_rate", "IfcBeam", "BEDEC:P4D6-3UFS", "price"), ("formwork_rate", "IfcSlab", "BEDEC:P4DC-3UXZ", "price"),
    ("rebar_rate", "IfcFooting", "BCCA:05HAC00015", "price"), ("rebar_rate", "IfcColumn", "BEDEC:P4BE-FIVO", "price"), ("rebar_rate", "IfcBeam", "BEDEC:P4B3-FJX5", "price"), ("rebar_rate", "IfcSlab", "BEDEC:P4B8-D6QK", "price"),
    ("concrete_productivity", "IfcFooting", "BCCA:03HAZ00004", "labour"), ("concrete_productivity", "IfcColumn", "BEDEC:P4510-13337", "labour"),
    ("concrete_productivity", "IfcBeam", "BEDEC:P4537-LWTL", "labour"), ("concrete_productivity", "IfcSlab", "BEDEC:P45C1-10CRG", "labour"),
    ("formwork_productivity", "IfcColumn", "BEDEC:P4DH-DQDZ", "labour"), ("formwork_productivity", "IfcBeam", "BEDEC:P4D6-3UFS", "labour"), ("formwork_productivity", "IfcSlab", "BEDEC:P4DC-3UXZ", "labour"),
    ("rebar_productivity", "IfcFooting", "BCCA:05HAC00015", "labour"), ("rebar_productivity", "IfcColumn", "BEDEC:P4BE-FIVO", "labour"), ("rebar_productivity", "IfcBeam", "BEDEC:P4B3-FJX5", "labour"), ("rebar_productivity", "IfcSlab", "BEDEC:P4B8-D6QK", "labour"),
    ("pump_productivity", "IfcColumn", "BEDEC:P4510-13337", "pump"), ("pump_productivity", "IfcBeam", "BEDEC:P4537-LWTL", "pump"), ("pump_productivity", "IfcSlab", "BEDEC:P45C1-10CRG", "pump"),
    ("concrete_factor", "all", "OEKOBAUDAT:b3fb0ba9-2376-49bf-b21a-7f7a5cd97233", "co2"), ("rebar_factor", "all", "OEKOBAUDAT:b14811fa-c9ad-4073-9d8f-68ad1fcd4d1d", "co2"),
    ("formwork_factor", "IfcColumn", "BEDEC:P4DH-DQDZ", "co2"), ("formwork_factor", "IfcBeam", "BEDEC:P4D6-3UFS", "co2"), ("formwork_factor", "IfcSlab", "BEDEC:P4DC-3UXZ", "co2"),
]
