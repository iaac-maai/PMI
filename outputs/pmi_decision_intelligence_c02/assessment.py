"""Three assessment modes over the registered multistorey models.

Geometry      geometry_evidence.py: what the IFC solids actually contain.
Preliminary   geometry-derived quantities x values the user declares or adopts from a source. Never approved, never a construction total.
Qualified     only independently qualified inputs may be used; none exist, so it reports its blockers.

All multiplication, summation, bounds and ranking go through the unmodified modules in decision_engine/. Those modules accept a numeric
input only when it is marked HYPOTHETICAL with a 'synthetic:' source. Here that marker means "unqualified scenario input"; the true
origin of every value (record, source, edition, file digest) is kept beside it. See CODEX_COORDINATION.md.

Nothing here schedules anything. Working-hour bounds divide effort by a declared crew: no sequence, curing, dates or critical path."""
from __future__ import annotations

import csv
import io
import json
from decimal import Decimal
from hashlib import sha256
from itertools import product
from math import isfinite
from pathlib import Path
from secrets import token_hex

import decision_constraints
import decision_core as core  # puts decision_engine/ on sys.path
import geometry_evidence as ge
import project_memory as pm
import sources

import carbon_calculation as carbon  # noqa: E402
import cost_calculation as cost  # noqa: E402
import duration_calculation as duration  # noqa: E402
from objectives import Objective  # noqa: E402
from quantities import Input, Result, State  # noqa: E402
from synthetic_alternatives import SyntheticAlternative, evaluate as engine_evaluate  # noqa: E402

Error = pm.MemoryError_
HERE = Path(__file__).resolve().parent
SCOPE_ID = "multistorey-registered"
REGISTRY = HERE / "qualification_registry.json"
COMPONENTS = tuple(ge.COMPONENTS)
TRADES = ("formwork", "rebar", "concrete")
NOTE = "Preliminary scenario. Unqualified inputs applied to geometry-derived quantities. Not an approved estimate, programme or engineering result."
CALCULATION_VERSION = "pmi-preliminary/1"


def _f(field, label, unit, applies="component", kind="number", bases=None, group="", used=True, positive=False):
    return {"field": field, "label": label, "unit": unit, "applies": applies, "type": kind, "bases": bases, "group": group, "used": used, "positive": positive}


RATE_BASES = ["composite (includes labour and listed plant)", "material only (labour added separately)"]
FACTOR_BASES = ["A1-A3", "boundary not stated"]
FIELDS = [
    _f("concrete_rate", "Concrete rate", "EUR/m3", bases=RATE_BASES, group="Rates"),
    _f("rebar_rate", "Reinforcement rate", "EUR/kg", bases=RATE_BASES, group="Rates"),
    _f("formwork_rate", "Formwork rate", "EUR/m2", bases=RATE_BASES, group="Rates"),
    _f("labour_rate", "Labour rate", "EUR/labour.hour", "trade", group="Rates"),
    _f("machinery_rate", "Machinery rate (plant not in the item prices)", "EUR/machine.hour", "global", group="Rates"),
    _f("machinery_hours", "Machinery hours (plant not in the item prices)", "machine.hour", "global", group="Rates"),
    _f("crew_mobilisation_rate", "Crew mobilisation", "EUR/crew", "trade", group="Rates"),
    _f("formwork_set_price", "Formwork panel purchase or hire", "EUR/m2", "global", group="Rates"),
    _f("concrete_factor", "Concrete emission factor", "kgCO2e/m3", bases=FACTOR_BASES, group="Emission factors"),
    _f("rebar_factor", "Reinforcement emission factor", "kgCO2e/kg", bases=FACTOR_BASES, group="Emission factors"),
    _f("formwork_factor", "Formwork emission factor", "kgCO2e/m2", bases=FACTOR_BASES, group="Emission factors"),
    _f("rebar_ratio", "Reinforcement content", "kg/m3", group="Quantities not in the model"),
    _f("concrete_productivity", "Placing concrete: labour", "labour.hour/m3", group="Productivity"),
    _f("rebar_productivity", "Fixing reinforcement: labour", "labour.hour/kg", group="Productivity"),
    _f("formwork_productivity", "Erecting and striking formwork: labour", "labour.hour/m2", group="Productivity"),
    _f("pump_productivity", "Concrete pump time", "machine.hour/m3", group="Productivity"),
    _f("crew_size", "Crew composition: workers per crew", "worker", "trade", "integer", group="Crews, equipment, formwork", positive=True),
    _f("crews_available", "Crews available", "crew", "trade", "integer", group="Crews, equipment, formwork", positive=True),
    _f("pumps_available", "Concrete pumps available", "unit", "global", "integer", group="Crews, equipment, formwork", positive=True),
    _f("formwork_area_available", "Formwork panel area available (sets)", "m2", "global", group="Crews, equipment, formwork", positive=True),
    _f("formwork_max_uses", "Permitted uses per panel", "use", "global", "integer", group="Crews, equipment, formwork", positive=True),
    _f("working_calendar", "Working calendar", "text", "global", "text", group="Programme requirements (recorded; not used until timed planning is authorized)", used=False),
    _f("curing_requirements", "Curing and strength release", "text", "global", "text", group="Programme requirements (recorded; not used until timed planning is authorized)", used=False),
]
BY_FIELD = {f["field"]: f for f in FIELDS}
APPLIES = {"component": ("all", *COMPONENTS), "trade": ("all", *TRADES), "global": ("all",)}
META = ("source", "edition", "location", "price_date", "assumptions")
IMPORT_COLUMNS = ("field", "applies_to", "value", "unit", "basis", *META)
TABLES = {
    "assessment_inputs": "input_id TEXT PRIMARY KEY, scope_id TEXT NOT NULL, seq INTEGER NOT NULL, ts TEXT NOT NULL, actor TEXT NOT NULL, field TEXT NOT NULL, applies_to TEXT NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL",
    "assessment_reviews": "review_id INTEGER PRIMARY KEY AUTOINCREMENT, input_id TEXT NOT NULL, ts TEXT NOT NULL, actor TEXT NOT NULL, outcome TEXT NOT NULL, comment TEXT NOT NULL",
    "assessment_runs": "run_id TEXT PRIMARY KEY, scope_id TEXT NOT NULL, ts TEXT NOT NULL, actor TEXT NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL",
}


def ensure(mem):
    with mem.lock:
        for name, columns in TABLES.items():
            mem.db.execute(f"CREATE TABLE IF NOT EXISTS {name}({columns})")
            for op in ("UPDATE", "DELETE"):
                mem.db.execute(f"CREATE TRIGGER IF NOT EXISTS {name}_no_{op.lower()} BEFORE {op} ON {name} BEGIN SELECT RAISE(ABORT, 'append-only: {name} rows are immutable'); END")


def _text(value, name, low, high):
    value = "" if value is None else str(value).strip()
    if not low <= len(value) <= high:
        raise Error(422, "invalid_text", f"{name} needs {low} to {high} characters.")
    return value


def _need_professional(role):
    if role != "professional":
        raise Error(403, "role_not_permitted", "Engineering inputs are entered and reviewed by the professional demonstration role.")


# ---- inputs -------------------------------------------------------------------------------------------------------------------------------
def validate_record(body):
    """Checks one input without writing it. Returns the content to store."""
    spec = BY_FIELD.get(body.get("field"))
    if spec is None:
        raise Error(422, "unknown_field", f"Unknown input '{body.get('field')}'.")
    applies = body.get("applies_to") or "all"
    if applies not in APPLIES[spec["applies"]]:
        raise Error(422, "invalid_applies_to", f"{spec['label']} applies to one of {list(APPLIES[spec['applies']])}.")
    value = body.get("value")
    if value in ("", None):
        value = None
    elif spec["type"] == "text":
        value = _text(value, spec["label"], 1, 400)
    else:
        try:
            number = float(value) if not isinstance(value, bool) else float("nan")
        except (TypeError, ValueError):
            number = float("nan")
        if not isfinite(number) or number < 0 or number > 1e9 or (spec["positive"] and number <= 0) or (spec["type"] == "integer" and (number != int(number) or number > 1000)):
            raise Error(422, "invalid_value", f"{spec['label']}: give {'a whole number' if spec['type'] == 'integer' else 'a number'}{' above zero' if spec['positive'] else ' of zero or more'}.")
        value = int(number) if spec["type"] == "integer" else number
    if value is not None and spec["type"] != "text" and body.get("unit") != spec["unit"]:
        raise Error(422, "unit_mismatch", f"{spec['label']} must be given in {spec['unit']}; received {body.get('unit') or 'no unit'}. No unit is converted.")
    basis = body.get("basis") or None
    if spec["bases"] and value is not None:
        if basis not in spec["bases"]:
            raise Error(422, "invalid_basis", f"{spec['label']}: state the basis, one of {spec['bases']}.")
    else:
        basis = None
    meta = {k: _text(body.get(k), k, 0, 600) for k in META}
    return {"field": spec["field"], "applies_to": applies, "value": value, "unit": spec["unit"], "basis": basis, **meta}


def add_input(mem, body, role, origin="typed", provenance=None):
    ensure(mem)
    _need_professional(role)
    actor = _text(body.get("actor"), "Your name", 2, 80)
    content = validate_record(body)
    if content["value"] is None:
        state = "withdrawn"
    elif origin != "typed":
        state = "source_unqualified"
    else:
        state = "submitted" if content["source"] else "hypothetical"
    content.update(origin=origin, state=state, provenance=provenance)
    text = pm.canon(content)
    with mem.lock:
        seq = mem.db.execute("SELECT COUNT(*) FROM assessment_inputs WHERE scope_id=?", (SCOPE_ID,)).fetchone()[0] + 1
        input_id = f"AI-{seq:05d}-{token_hex(2)}"
        mem.db.execute("INSERT INTO assessment_inputs VALUES(?,?,?,?,?,?,?,?,?)", (input_id, SCOPE_ID, seq, pm.utc(), actor, content["field"], content["applies_to"], text, sha256(text.encode()).hexdigest()))
    return get_input(mem, input_id)


def _qualified_digests():
    if not REGISTRY.exists():
        return set()
    return {row["content_sha256"] for row in json.loads(REGISTRY.read_text("utf-8")).get("qualified_inputs", [])}


def _view(mem, row, qualified):
    content = pm.unjson(row["content_json"])
    reviews = [dict(r) for r in mem.db.execute("SELECT ts,actor,outcome,comment FROM assessment_reviews WHERE input_id=? ORDER BY review_id", (row["input_id"],))]
    state = content["state"]
    if state != "withdrawn" and reviews and reviews[-1]["outcome"] == "reviewed":
        state = "qualified" if row["content_sha256"] in qualified else "reviewed"
    return {**content, "input_id": row["input_id"], "ts": row["ts"], "actor": row["actor"], "state": state, "reviews": reviews, "content_sha256": row["content_sha256"]}


def get_input(mem, input_id):
    ensure(mem)
    row = mem.db.execute("SELECT * FROM assessment_inputs WHERE input_id=?", (input_id,)).fetchone()
    if row is None:
        raise Error(404, "unknown_input", "No such input.")
    return _view(mem, row, _qualified_digests())


def review_input(mem, input_id, body, role):
    _need_professional(role)
    record = get_input(mem, input_id)
    actor = _text(body.get("actor"), "Your name", 2, 80)
    comment = _text(body.get("comment"), "Review comment", 3, 600)
    outcome = body.get("outcome")
    if outcome not in ("reviewed", "returned"):
        raise Error(422, "invalid_outcome", "outcome is 'reviewed' or 'returned'. There is no approval action.")
    if record["state"] in ("withdrawn", "hypothetical"):
        raise Error(409, "not_reviewable", "A value without a source cannot be reviewed.")
    if actor.casefold() == record["actor"].casefold():
        raise Error(409, "self_review", "A value cannot be reviewed by the person who entered it.")
    with mem.lock:
        mem.db.execute("INSERT INTO assessment_reviews(input_id,ts,actor,outcome,comment) VALUES(?,?,?,?,?)", (input_id, pm.utc(), actor, outcome, comment))
    return get_input(mem, input_id)


def current_inputs(mem):
    """Latest record per (field, applies_to); withdrawn ones are dropped."""
    ensure(mem)
    latest = {}
    qualified = _qualified_digests()
    for row in mem.db.execute("SELECT * FROM assessment_inputs WHERE scope_id=? ORDER BY seq", (SCOPE_ID,)):
        latest[(row["field"], row["applies_to"])] = row
    views = [_view(mem, row, qualified) for row in latest.values()]
    return [v for v in views if v["state"] != "withdrawn"]


def _source_value(entry, kind):
    if kind == "price":
        return entry.get("price_eur"), RATE_BASES[0]
    if kind == "labour":
        return entry.get("labour_hours_per_unit"), None
    if kind == "pump":
        pump = [p for p in entry.get("plant", []) if "bomba" in p["name"].lower()]
        return (round(sum(p["hours"] for p in pump), 6) if pump else None), None
    value = entry.get("co2_kg_per_unit")
    return (None if value is None else round(value, 6)), "A1-A3" if entry.get("boundary") == "A1-A3" else "boundary not stated"


KIND_UNIT = {"price": "price_eur", "labour": "labour", "pump": "pump", "co2": "co2"}


def adopt(mem, body, role, mapped_by=None):
    """Copies a value from the source library into the inputs, keeping where it came from."""
    entry = sources.library()["entries"].get(body.get("library_id"))
    if entry is None:
        raise Error(404, "unknown_source_item", "No such item in the source library.")
    spec = BY_FIELD.get(body.get("field"))
    kind = {"concrete_rate": "price", "rebar_rate": "price", "formwork_rate": "price", "concrete_productivity": "labour", "rebar_productivity": "labour",
            "formwork_productivity": "labour", "pump_productivity": "pump", "concrete_factor": "co2", "rebar_factor": "co2", "formwork_factor": "co2"}.get(body.get("field"))
    if spec is None or kind is None:
        raise Error(422, "not_adoptable", "This input cannot be taken from the source library.")
    value, basis = _source_value(entry, kind)
    wanted = spec["unit"].split("/")[-1]
    if value is None:
        raise Error(422, "no_source_value", f"{entry['id']} carries no {kind} value.")
    if entry["unit"] != wanted:
        raise Error(422, "unit_mismatch", f"{entry['id']} is per {entry['unit']}; {spec['label']} needs a value per {wanted}.")
    mapping = mapped_by or f"Mapping chosen by {_text(body.get('actor'), 'Your name', 2, 80)}."
    record = {"field": spec["field"], "applies_to": body.get("applies_to") or "all", "value": value, "unit": spec["unit"], "basis": basis, "actor": body.get("actor"),
              "source": f"{entry['id']} — {entry['description']}", "edition": entry["edition"], "location": entry["location"], "price_date": entry["price_date"],
              "assumptions": f"{mapping} {entry.get('price_includes', '')}. {entry.get('note', '')}".strip()}
    provenance = {"library_id": entry["id"], "file": entry["file"], "file_sha256": entry["file_sha256"], "licence": entry["licence"], "taken": kind}
    return add_input(mem, record, role, "adopted", provenance)


def adopt_proposed(mem, body, role):
    """Fills only the gaps from the developer's proposed mapping; never replaces a value someone already entered."""
    _need_professional(role)
    _text(body.get("actor"), "Your name", 2, 80)  # a missing name must be an error, not "0 added"
    have = {(r["field"], r["applies_to"]) for r in current_inputs(mem)}
    made, skipped = [], []
    for field, applies, library_id, _ in sources.PROPOSED_MAPPING:
        if (field, applies) in have or (field, "all") in have:
            continue
        try:
            made.append(adopt(mem, {"library_id": library_id, "field": field, "applies_to": applies, "actor": body.get("actor")}, role,
                              mapped_by="Mapping PROPOSED by the PMI developer, not by an engineer.")["input_id"])
        except Error as exc:
            skipped.append(f"{field} {applies}: {exc}")
    return {"added": len(made), "skipped": skipped}


def parse_table(filename, data):
    """CSV or XLSX in the template columns -> list of rows. Nothing is written."""
    if filename.lower().endswith(".xlsx"):
        import openpyxl

        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        rows = [[("" if v is None else v) for v in r] for r in book.worksheets[0].iter_rows(values_only=True)]
        book.close()
    else:
        text = data.decode("utf-8-sig", "replace")
        delimiter = ";" if text.split("\n", 1)[0].count(";") > text.split("\n", 1)[0].count(",") else ","
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter)]
    rows = [r for r in rows if any(str(v).strip() for v in r)]
    if not rows:
        raise Error(422, "empty_file", "The file has no rows.")
    head = [str(h).strip() for h in rows[0]]
    missing = [c for c in ("field", "applies_to", "value", "unit") if c not in head]
    if missing:
        raise Error(422, "wrong_columns", f"Columns {missing} are missing. Use the template: {', '.join(IMPORT_COLUMNS)}.")
    if len(rows) > 501:
        raise Error(422, "too_many_rows", "At most 500 rows per import.")
    return [{k: v for k, v in zip(head, row) if k in IMPORT_COLUMNS} for row in rows[1:]]


def import_table(mem, filename, data, actor, role):
    """All-or-nothing: if any row is invalid nothing is recorded."""
    _need_professional(role)
    actor = _text(actor, "Your name", 2, 80)
    parsed = [r for r in parse_table(filename, data) if str(r.get("value", "")).strip()]
    errors = []
    for number, row in enumerate(parsed, 2):
        try:
            validate_record(row)
        except Error as exc:
            errors.append(f"Row {number} ({row.get('field')}): {exc}")
    if errors or not parsed:
        raise Error(422, "import_rejected", " ".join(errors[:8]) or "No row has a value.")
    provenance = {"file": filename, "file_sha256": sha256(data).hexdigest()}
    return {"added": [add_input(mem, {**row, "actor": actor}, role, "imported", provenance)["input_id"] for row in parsed], "file_sha256": provenance["file_sha256"]}


def template_csv():
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(IMPORT_COLUMNS)
    for f in FIELDS:
        for applies in (COMPONENTS if f["applies"] == "component" else TRADES if f["applies"] == "trade" else ("all",)):
            writer.writerow([f["field"], applies, "", f["unit"], f["bases"][0] if f["bases"] else "", "", "", "", "", ""])
    return out.getvalue()


def bc3_items(data, query="", limit=200):
    """Preview of an uploaded BC3 file: priced items with what they carry. Nothing is written or stored."""
    bank = sources.read_bc3(data)
    if not bank["concepts"]:
        raise Error(422, "not_bc3", "No FIEBDC-3 concept records were found.")
    words = [w for w in query.lower().split() if w]
    out = []
    for code, concept in bank["concepts"].items():
        if concept["price"] is None or concept["unit"] not in ("m3", "m2", "kg", "h") or not all(w in f"{code} {concept['summary']}".lower() for w in words):
            continue
        labour, plant = sources.breakdown(bank, code)
        out.append({"code": code, "unit": sources.UNIT_NAMES.get(concept["unit"], concept["unit"]), "description": concept["summary"], "price_eur": concept["price"],
                    "labour_hours_per_unit": round(sum(r["hours"] for r in labour), 6) if labour else None, "plant_hours_per_unit": round(sum(r["hours"] for r in plant), 6) if plant else None,
                    "co2_kg_per_unit": bank["info"].get(code, {}).get("eCO2")})
        if len(out) >= limit:
            break
    return {"items": out, "concepts": len(bank["concepts"]), "file_sha256": sha256(data).hexdigest()}


def bc3_adopt(mem, filename, data, body, role):
    """Takes one value of one item from an uploaded BC3 file. The professional makes the mapping and states edition and location."""
    _need_professional(role)
    bank = sources.read_bc3(data)
    code, field = str(body.get("code") or ""), body.get("field")
    concept, spec = bank["concepts"].get(code), BY_FIELD.get(field)
    if concept is None or spec is None:
        raise Error(404, "unknown_source_item", "Choose an item of this file and the input it should fill.")
    labour, plant = sources.breakdown(bank, code)
    if field.endswith("_rate") and field in ("concrete_rate", "rebar_rate", "formwork_rate"):
        value, basis = concept["price"], RATE_BASES[0]
    elif field in ("concrete_productivity", "rebar_productivity", "formwork_productivity"):
        value, basis = (round(sum(r["hours"] for r in labour), 6) if labour else None), None
    elif field in ("concrete_factor", "rebar_factor", "formwork_factor"):
        value, basis = bank["info"].get(code, {}).get("eCO2"), FACTOR_BASES[1]
    else:
        raise Error(422, "not_adoptable", "Only rates, productivities and emission factors can be taken from a BC3 item.")
    unit = sources.UNIT_NAMES.get(concept["unit"], concept["unit"])
    if value is None:
        raise Error(422, "no_source_value", f"Item {code} carries no value for this input.")
    if unit != spec["unit"].split("/")[-1]:
        raise Error(422, "unit_mismatch", f"Item {code} is per {unit}; {spec['label']} needs a value per {spec['unit'].split('/')[-1]}.")
    record = {"field": field, "applies_to": body.get("applies_to") or "all", "value": value, "unit": spec["unit"], "basis": basis, "actor": body.get("actor"), "source": f"{filename}: {code} {concept['summary']}",
              "edition": body.get("edition"), "location": body.get("location"), "price_date": body.get("price_date"), "assumptions": f"Mapping chosen by {body.get('actor')}. Imported composite item."}
    return add_input(mem, record, role, "imported", {"file": filename, "file_sha256": sha256(data).hexdigest(), "code": code})


# ---- calculation --------------------------------------------------------------------------------------------------------------------------
def resolver(records):
    table = {(r["field"], r["applies_to"]): r for r in records}
    return lambda field, applies="all": table.get((field, applies)) or table.get((field, "all"))


def _input(record, unit, label):
    """A declared input in the Codex module's form. See the module note on the 'synthetic:' marker."""
    if record is None:
        return Input(None, unit, f"synthetic:missing {label}", State.MISSING)
    return Input(Decimal(str(record["value"])), unit, f"synthetic:preliminary-scenario:{record['input_id']}")


def _quantity(value, unit, label):
    return Input(Decimal(str(round(value, 6))), unit, f"synthetic:preliminary-scenario:geometry:{label}")


def _float(result):
    return None if result.value is None else float(result.value)


def groups(model):
    """Geometry-derived quantities per storey and component."""
    out = []
    for storey in model["by_storey"]:
        for component, total in storey["by_component"].items():
            if total["elements"]:
                out.append({"storey": storey["storey"], "component": component, "concrete_m3": total["net_m3"], "formwork_exposed_m2": total["formable_exposed_m2"],
                            "formwork_gross_m2": total["formable_gross_m2"], "elements": total["elements"]})
    return out


def calculate(version, records, options=None):
    """Quantity cost, embodied carbon, labour effort and resource bounds for one registered model."""
    options = options or {}
    surface = options.get("formwork_surface", "exposed")
    if surface not in ("exposed", "gross"):
        raise Error(422, "invalid_option", "formwork_surface is 'exposed' or 'gross'.")
    model = ge.load(version)
    get = resolver(records)
    cost_lines, carbon_lines, indicator_lines, effort, missing, used = [], [], [], [], [], set()
    built_up = options.get("formwork_area")  # alternative strategy: buy panels and pay labour instead of the composite rate

    def note_missing(component, item, field, objective, reason):
        key = (component, item, field, objective)
        if not any((m["component"], m["item"], m["field"], m["objective"]) == key for m in missing):
            missing.append({"component": component, "item": item, "field": field, "objective": objective, "reason": reason})

    def use(record):
        if record is not None:
            used.add(record["input_id"])
        return record

    def money(group, item, quantity, unit, rate):
        line = cost.CostLine(f"{group['storey']}|{group['component']}|{item}", _quantity(quantity, unit, version), rate)
        result = cost.calculate([line], "EUR", "preliminary line")
        if result.value is None:
            return None
        cost_lines.append({"storey": group["storey"], "component": group["component"], "item": item, "quantity": round(quantity, 4), "unit": unit, "rate": float(rate.value),
                           "value": float(result.value), "line": line})
        return result.value

    for group in groups(model):
        component = group["component"]
        ratio = use(get("rebar_ratio", component))
        formwork_area = group["formwork_exposed_m2" if surface == "exposed" else "formwork_gross_m2"]
        quantities = {"concrete": (group["concrete_m3"], "m3"), "formwork": (formwork_area, "m2"), "rebar": (None if ratio is None else group["concrete_m3"] * ratio["value"], "kg")}
        for material, (quantity, unit) in quantities.items():
            if quantity is None:
                for objective in ("cost", "environment", "labour"):
                    note_missing(component, "reinforcement", "rebar_ratio", objective, "No reinforcement is modelled and no content (kg/m3) is declared.")
                continue
            trade = material
            productivity = use(get(f"{material}_productivity", component))
            hours = None
            if productivity is not None:
                hours = float(Decimal(str(quantity)) * Decimal(str(productivity["value"])))
                effort.append({"storey": group["storey"], "component": component, "trade": trade, "quantity": round(quantity, 4), "unit": unit, "per_unit": productivity["value"], "hours": hours,
                               "input_id": productivity["input_id"]})
            else:
                note_missing(component, material, f"{material}_productivity", "labour", "No labour productivity.")
            # cost
            if material == "formwork" and built_up:
                if hours is None or get("labour_rate", "formwork") is None:
                    note_missing(component, "formwork labour", "labour_rate", "cost", "Panel strategy needs formwork productivity and a labour rate.")
                else:
                    money(group, "formwork labour", hours, "labour.hour", _input(use(get("labour_rate", "formwork")), "EUR/labour.hour", "labour rate"))
            else:
                rate = use(get(f"{material}_rate", component))
                if rate is None:
                    note_missing(component, material, f"{material}_rate", "cost", "No rate.")
                else:
                    money(group, material, quantity, unit, _input(rate, f"EUR/{unit}", f"{material} rate"))
                    if rate["basis"] == RATE_BASES[1]:
                        labour = use(get("labour_rate", trade))
                        if labour is None or hours is None:
                            note_missing(component, f"{material} labour", "labour_rate" if hours is not None else f"{material}_productivity", "cost", "The rate is material only, so labour is added separately.")
                        else:
                            money(group, f"{material} labour", hours, "labour.hour", _input(labour, "EUR/labour.hour", "labour rate"))
            # carbon
            factor = use(get(f"{material}_factor", component))
            if factor is None:
                note_missing(component, material, f"{material}_factor", "environment", "No emission factor.")
            else:
                entry = {"storey": group["storey"], "component": component, "item": material, "quantity": round(quantity, 4), "unit": unit, "factor": factor["value"], "boundary": factor["basis"], "input_id": factor["input_id"]}
                line = carbon.CarbonLine(f"{group['storey']}|{component}|{material}", "A1-A3", _quantity(quantity, unit, version), _input(factor, f"kgCO2e/{unit}", f"{material} factor"), Decimal(1))
                entry["value"] = _float(carbon.calculate([line], {"A1-A3"}, "preliminary line"))
                if factor["basis"] == "A1-A3":
                    carbon_lines.append({**entry, "line": line})
                else:
                    indicator_lines.append(entry)  # kept apart: its life-cycle boundary is unknown
        pump = use(get("pump_productivity", component))
        if pump is not None:
            effort.append({"storey": group["storey"], "component": component, "trade": "pump", "quantity": group["concrete_m3"], "unit": "m3", "per_unit": pump["value"],
                           "hours": float(Decimal(str(group["concrete_m3"])) * Decimal(str(pump["value"]))), "input_id": pump["input_id"]})

    # whole-model lines
    extras = {"storey": "Whole model", "component": "Plant and mobilisation"}
    machine_rate, machine_hours = get("machinery_rate"), get("machinery_hours")
    if machine_rate and machine_hours:
        money(extras, "machinery", use(machine_hours)["value"], "machine.hour", _input(use(machine_rate), "EUR/machine.hour", "machinery rate"))
    for trade in TRADES:
        mobilisation = get("crew_mobilisation_rate", trade)
        crews = options.get("crews", {}).get(trade) or (get("crews_available", trade) or {}).get("value")
        if mobilisation and crews:
            money(extras, f"{trade} crew mobilisation", crews, "crew", _input(use(mobilisation), "EUR/crew", "mobilisation"))
    reuse = None
    area_total = sum(g["formwork_exposed_m2" if surface == "exposed" else "formwork_gross_m2"] for g in groups(model))
    available = built_up or (get("formwork_area_available") or {}).get("value")
    if available:
        limit = get("formwork_max_uses")
        uses = area_total / available
        reuse = {"panel_area_m2": available, "formed_area_m2": round(area_total, 3), "uses_required": round(uses, 3), "uses_permitted": limit["value"] if limit else None,
                 "within_limit": None if limit is None else uses <= limit["value"] + 1e-9,
                 "note": "Average uses if every panel is reused evenly. Whether the programme allows it depends on sequence and striking times, which are not assessed."}
        if limit:
            used.add(limit["input_id"])
    if built_up:
        price = use(get("formwork_set_price"))
        if price is None:
            note_missing("All", "formwork panels", "formwork_set_price", "cost", "Panel strategy needs a panel price.")
        else:
            money(extras, "formwork panels", built_up, "m2", _input(price, "EUR/m2", "panel price"))

    cost_total = cost.calculate([row["line"] for row in cost_lines], "EUR", "preliminary scope")
    carbon_total = carbon.calculate([row["line"] for row in carbon_lines], {"A1-A3"}, "A1-A3, listed lines") if carbon_lines else None
    resources, bounds = [], {}
    for trade in (*TRADES, "pump"):
        hours = sum(e["hours"] for e in effort if e["trade"] == trade)
        if not hours:
            continue
        if trade == "pump":
            record = get("pumps_available")
            capacity = options.get("pumps") or (record or {}).get("value")
            if record:
                used.add(record["input_id"])
        else:
            size, crews = get("crew_size", trade), get("crews_available", trade)
            count = options.get("crews", {}).get(trade) or (crews or {}).get("value")
            capacity = None if size is None or count is None else size["value"] * count
            used.update(r["input_id"] for r in (size, crews) if r)
        if capacity is None:
            note_missing("All", f"{trade} resource", "pumps_available" if trade == "pump" else "crew_size / crews_available", "time", "No capacity declared for this resource.")
            bounds[trade] = {"effort_hours": round(hours, 2), "capacity": None, "working_hours": None}
            continue
        resource = duration.Resource(trade, _quantity(hours, f"{trade}.hour", version), Input(Decimal(str(capacity)), f"{trade}.unit", "synthetic:preliminary-scenario:declared capacity"))
        resources.append(resource)
        single = duration.calculate([resource], Input(Decimal(0), "working_hour", "synthetic:preliminary-scenario:no process floor"), "single resource bound")
        bounds[trade] = {"effort_hours": round(hours, 2), "capacity": capacity, "working_hours": round(float(single.value), 2)}
    overall = None
    complete_trades = {t for t in TRADES if t in bounds and bounds[t]["working_hours"] is not None}
    if resources:
        overall = duration.calculate(resources, Input(Decimal(0), "working_hour", "synthetic:preliminary-scenario:no process floor"), "simultaneous resources, no sequence or curing")

    def status(objective, have):
        gaps = [m for m in missing if m["objective"] == objective]
        return "not_calculated" if not have else ("partial" if gaps else "complete_for_listed_items")

    def total(rows, key):
        out = {}
        for row in rows:
            out[row[key]] = out.get(row[key], 0) + row["value"]
        return {k: round(v, 2) for k, v in out.items()}

    strip = lambda rows: [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k != "line"} for r in rows]  # noqa: E731
    labour_hours = round(sum(e["hours"] for e in effort if e["trade"] in TRADES), 2)
    return {
        "version": version, "model_sha256": model["sha256"], "formwork_surface": surface,
        "cost": {"currency": "EUR", "status": status("cost", cost_lines), "total": None if cost_total.value is None else round(float(cost_total.value), 2), "by_item": total(cost_lines, "item"),
                 "by_component": total(cost_lines, "component"), "by_storey": total(cost_lines, "storey"), "lines": strip(cost_lines)},
        "carbon": {"unit": "kgCO2e", "status": status("environment", carbon_lines), "boundary": "A1-A3", "total": None if carbon_total is None else round(float(carbon_total.value), 2),
                   "by_item": total(carbon_lines, "item"), "by_component": total(carbon_lines, "component"), "by_storey": total(carbon_lines, "storey"), "lines": strip(carbon_lines),
                   "outside_boundary": {"total": round(sum(r["value"] for r in indicator_lines), 2) if indicator_lines else None, "by_item": total(indicator_lines, "item"), "lines": strip(indicator_lines),
                                        "note": "Source does not state which life-cycle modules these cover, so they are not added to the A1-A3 total."}},
        "labour": {"status": status("labour", effort), "person_hours": labour_hours if effort else None, "by_trade": {t: round(sum(e["hours"] for e in effort if e["trade"] == t), 2) for t in TRADES if any(e["trade"] == t for e in effort)},
                   "lines": strip(effort)},
        "hours": {"bounds": bounds, "overall_working_hours": None if overall is None or overall.value is None else round(float(overall.value), 2), "trades_included": sorted(complete_trades),
                  "status": "not_calculated" if overall is None else ("partial" if any(m["objective"] in ("labour", "time") for m in missing) else "complete_for_listed_items"),
                  "note": "Lower bound: effort divided by the declared crews, resources working at once. No sequence, curing, striking, access or calendar. Not a duration or a programme."},
        "reuse": reuse, "missing": missing, "used_inputs": sorted(used),
    }


EXCLUDED = ["Excavation, blinding and formation (no terrain or formation levels)", "Footing formwork unless a footing formwork rate is entered", "Construction joints and their preparation",
            "Curing materials, testing and inspection", "Cranes and site setup unless entered as machinery hours", "Site overheads, contingency, profit and VAT", "Reinforcement waste, laps and accessories beyond the item prices",
            "Environmental modules A4, A5 and later"]


def _digest(records):
    return core.digest({r["input_id"]: r["content_sha256"] for r in records})


def _code_digest():
    names = ("assessment.py", "geometry_evidence.py", "sources.py", "decision_constraints.py")
    return core.digest({n: sha256((HERE / n).read_bytes()).hexdigest() for n in names} | {"engine": core.engine_provenance()["files"]})


def preliminary(mem, options=None):
    """All three registered models with the same inputs, plus the differences the revisions cause."""
    records = current_inputs(mem)
    results = {v: calculate(v, records, options) for v in ge.MODELS}
    differences = {}
    for target in ("V2", "V3"):
        a, b = results["V1"], results[target]
        change = {}
        for key, field in (("cost", "total"), ("carbon", "total"), ("labour", "person_hours")):
            x, y = a[key][field], b[key][field]
            change[key] = None if x is None or y is None else {"from": x, "to": y, "change": round(y - x, 2), "percent": round((y - x) / x * 100, 2) if x else None, "status": b[key]["status"]}
        for key in ("cost", "carbon"):
            names = sorted(set(a[key]["by_component"]) | set(b[key]["by_component"]))
            change[f"{key}_by_component"] = {n: round(b[key]["by_component"].get(n, 0) - a[key]["by_component"].get(n, 0), 2) for n in names}
        change["quantities"] = ge.difference("V1", target)["change"]
        differences[f"V1:{target}"] = change
    used = {i for r in results.values() for i in r["used_inputs"]}
    states = {}
    for r in records:
        if r["input_id"] in used:
            states[r["state"]] = states.get(r["state"], 0) + 1
    return {"mode": "preliminary", "calculation_version": CALCULATION_VERSION, "note": NOTE, "scope": "hypothetical_fixture_only", "real_project_eligible": False,
            "models": results, "differences": differences, "inputs": [r for r in records if r["input_id"] in used], "input_states": states, "inputs_digest": _digest([r for r in records if r["input_id"] in used]),
            "code_digest": _code_digest(), "excluded": EXCLUDED, "engine": core.engine_provenance()}


def save_run(mem, body, role):
    ensure(mem)
    if role not in ("professional", "project_manager"):
        raise Error(403, "role_not_permitted", "Only the internal demonstration roles save calculations.")
    actor = _text(body.get("actor"), "Your name", 2, 80)
    result = preliminary(mem, body.get("options"))
    text = pm.canon(result)
    run_id = f"PRE-{token_hex(5)}"
    with mem.lock:
        mem.db.execute("INSERT INTO assessment_runs VALUES(?,?,?,?,?,?)", (run_id, SCOPE_ID, pm.utc(), actor, text, sha256(text.encode()).hexdigest()))
    return {"run_id": run_id, "content_sha256": sha256(text.encode()).hexdigest()}


def runs(mem):
    ensure(mem)
    out = []
    for r in mem.db.execute("SELECT * FROM assessment_runs WHERE scope_id=? ORDER BY rowid DESC", (SCOPE_ID,)):
        data = pm.unjson(r["content_json"])
        out.append({"run_id": r["run_id"], "ts": r["ts"], "actor": r["actor"], "content_sha256": r["content_sha256"], "inputs_digest": data["inputs_digest"],
                    "totals": {v: {"cost_eur": m["cost"]["total"], "carbon_kg": m["carbon"]["total"], "person_hours": m["labour"]["person_hours"]} for v, m in data["models"].items()}})
    return out


# ---- alternatives -------------------------------------------------------------------------------------------------------------------------
OBJECTIVES = ("cost", "environment", "time")
UNITS = {"cost": "EUR", "environment": "kgCO2e", "time": "working_hour"}
BASES = {"cost": "preliminary quantity cost, identical item scope", "environment": "preliminary A1-A3 listed lines", "time": "simultaneous-resource working-hour bound"}
CONSTRAINTS = {
    "max_budget": {"label": "Maximum preliminary cost (EUR)", "type": "number", "objective": "cost"},
    "max_carbon": {"label": "Maximum A1-A3 carbon (kgCO2e)", "type": "number", "objective": "environment"},
    "max_working_hours": {"label": "Maximum working-hour bound", "type": "number", "objective": "time"},
    "locked": {"label": "Requirements that cannot change", "type": "set"},
}
REQUIREMENTS = {"same_concrete": "Concrete product basis stays as declared", "same_formwork_method": "Formwork strategy stays as declared"}
MAX_ALTERNATIVES = 600
POLICIES = {"cost": "Lowest cost", "environment": "Lowest carbon", "time": "Fewest working hours", "balanced": "Balanced", "custom": "Custom priorities"}


def _variables(get, request):
    """Declared construction variables. Counts can never exceed what is entered as available."""
    request = request or {}
    allowed = {"crews", "pumps", "concrete_products", "formwork_areas"}
    if set(request) - allowed:
        raise Error(422, "invalid_variables", f"Variables are {sorted(allowed)}.")
    axes = {}
    for trade in TRADES:
        record = get("crews_available", trade)
        top = record["value"] if record else None
        wanted = (request.get("crews") or {}).get(trade, top)
        if top is None:
            continue
        if isinstance(wanted, bool) or not isinstance(wanted, int) or not 1 <= wanted <= top:
            raise Error(422, "beyond_availability", f"{trade} crews must be 1 to the {top} entered as available.")
        axes[f"crews_{trade}"] = list(range(1, wanted + 1))
    pumps = get("pumps_available")
    if pumps:
        axes["pumps"] = list(range(1, pumps["value"] + 1)) if request.get("pumps", True) else [pumps["value"]]
    library = sources.library()["entries"]
    products = ["declared"]
    for ident in request.get("concrete_products") or []:
        entry = library.get(ident)
        if not entry or entry.get("group") != "concrete" or entry.get("catalogue") != "OEKOBAUDAT":
            raise Error(422, "invalid_variables", "concrete_products must be OEKOBAUDAT C30/37 concrete datasets.")
        products.append(ident)
    axes["concrete_product"] = products
    areas = request.get("formwork_areas") or []
    if areas:
        if any(isinstance(a, bool) or not isinstance(a, (int, float)) or not 1 <= a <= 1e6 for a in areas) or len(areas) > 6:
            raise Error(422, "invalid_variables", "formwork_areas is a list of up to six panel areas in m2.")
        axes["formwork"] = ["item rate", *sorted({float(a) for a in areas})]
    return axes


def alternatives(mem, version, request=None, policy="balanced", weights=None, constraints=None, surface="exposed"):
    """Every combination of the declared variables for one model, calculated, then ranked by the comparison module."""
    records = current_inputs(mem)
    get = resolver(records)
    axes = _variables(get, request)
    names = list(axes)
    size = 1
    for values in axes.values():
        size *= len(values)
    if size > MAX_ALTERNATIVES:
        raise Error(422, "grid_size", f"{size} combinations requested; narrow the variables to at most {MAX_ALTERNATIVES}.")
    constraints = _clean(constraints)
    weight = _weights(policy, weights)
    library = sources.library()["entries"]
    cards = []
    for index, combo in enumerate(product(*axes.values()), 1):
        choice = dict(zip(names, combo))
        use = records
        options = {"formwork_surface": surface, "crews": {t: choice[f"crews_{t}"] for t in TRADES if f"crews_{t}" in choice}, "pumps": choice.get("pumps")}
        if choice.get("formwork") not in (None, "item rate"):
            options["formwork_area"] = choice["formwork"]
        product_id = choice.get("concrete_product", "declared")
        if product_id != "declared":
            entry = library[product_id]
            swap = {"field": "concrete_factor", "applies_to": "all", "value": round(entry["co2_kg_per_unit"], 6), "basis": "A1-A3", "unit": "kgCO2e/m3", "input_id": product_id, "content_sha256": entry["file_sha256"], "state": "source_unqualified"}
            use = [r for r in records if r["field"] != "concrete_factor"] + [swap]
        result = calculate(version, use, options)
        reuse = result["reuse"]
        infeasible = []
        if options.get("formwork_area") and (reuse is None or reuse["within_limit"] is None):
            infeasible.append("No permitted number of panel uses is entered, so this strategy cannot be checked.")
        elif reuse and reuse["within_limit"] is False:
            infeasible.append(f"Needs {reuse['uses_required']} uses per panel; {reuse['uses_permitted']} are permitted.")
        values = {"cost": result["cost"]["total"], "environment": result["carbon"]["total"], "time": result["hours"]["overall_working_hours"]}
        changes = (["same_concrete"] if product_id != "declared" else []) + (["same_formwork_method"] if options.get("formwork_area") else [])
        notes = []
        if product_id != "declared":
            notes.append("Concrete product changes carbon only: no supplier price is available, so the declared concrete rate is assumed. Requires professional qualification of the product.")
        if options.get("formwork_area"):
            notes.append("Panel strategy: panel purchase or hire plus formwork labour replaces the composite formwork rate.")
        cards.append({"id": f"A{index:03d}", "choice": choice, "title": _title(choice, library), "values": values, "feasibility": "infeasible" if infeasible else "feasible", "reasons": infeasible,
                      "changes": changes, "notes": notes, "status_by_objective": {"cost": result["cost"]["status"], "environment": result["carbon"]["status"], "time": result["hours"]["status"]},
                      "breakdown": {"cost": result["cost"]["by_item"], "environment": result["carbon"]["by_item"], "time": {k: v["working_hours"] for k, v in result["hours"]["bounds"].items()}}})
    return _rank(cards, weight, constraints, policy) | {"version": version, "variables": axes, "combinations": len(cards), "inputs_digest": _digest(records), "note": NOTE,
                                                        "scope": "hypothetical_fixture_only", "real_project_eligible": False}


def _title(choice, library):
    parts = []
    crews = [f"{choice[f'crews_{t}']} {t}" for t in TRADES if f"crews_{t}" in choice]
    if crews:
        parts.append("crews " + " / ".join(crews))
    if "pumps" in choice:
        parts.append(f"{choice['pumps']} pump(s)")
    if choice.get("concrete_product", "declared") != "declared":
        entry = library[choice["concrete_product"]]  # many EPD names differ only at the end, so the dataset code is shown too
        parts.append(f"concrete: {entry['co2_kg_per_unit']:g} kg/m3 dataset {entry['code'][:8]}")
    if choice.get("formwork") not in (None, "item rate"):
        parts.append(f"{choice['formwork']:g} m2 panels")
    return "; ".join(parts) or "declared inputs"


def _clean(raw):
    try:
        return decision_constraints.clean(raw, CONSTRAINTS, REQUIREMENTS)
    except decision_constraints.ConstraintError as exc:
        raise Error(exc.status, exc.code, str(exc)) from None


def _weights(policy, sliders):
    try:
        return core.weights_for(policy, sliders)
    except core.DecisionError as exc:
        raise Error(exc.status, exc.code, str(exc)) from None


def _undominated(selected, front):
    """An alternative that ties on the weighted objectives but is beaten elsewhere never leads. Its dominator ties too, so one always remains."""
    return [i for i in selected if i in front] or list(selected)


def _rank(cards, weights, constraints, policy):
    labels = {"cost": ("Cost", "EUR"), "environment": ("Carbon", "kgCO2e"), "time": ("Working-hour bound", "h")}
    for card in cards:
        facts = {"values": card["values"], "resources": {}, "changes": card["changes"], "completion": None}
        card["checks"] = decision_constraints.check(facts, constraints, CONSTRAINTS, REQUIREMENTS, labels)
    # compare on the objectives every feasible alternative actually has; never substitute a value for a missing one
    feasible = [c for c in cards if c["feasibility"] == "feasible"]
    comparable = [k for k in OBJECTIVES if feasible and all(c["values"][k] is not None for c in feasible)]
    blocked = {c["id"] for c in cards if any(x["mode"] == "hard" and x["state"] != "satisfied" for x in c["checks"])}
    pool = [c for c in feasible if c["id"] not in blocked]
    result = {"evaluated_objectives": [], "pareto": [], "leaders": [], "not_ranked_reason": None, "sensitivity": None, "policy": policy, "weights": {k: float(v) for k, v in weights.items()}, "constraints": constraints, "units": UNITS}
    wanted = [k for k in weights if k in comparable]
    if not pool:
        result["not_ranked_reason"] = "No alternative is feasible and within the hard limits."
    elif len(comparable) < 2:
        result["not_ranked_reason"] = "A trade-off needs at least two objectives calculated for every alternative."
    anchors = {}
    for key in comparable:
        found = [c["values"][key] for c in feasible]
        anchors[key] = (Decimal(str(min(found))), Decimal(str(max(found) if max(found) > min(found) else min(found) + 1)))

    def run(rows, use_weights, keys):
        data = [SyntheticAlternative(c["id"], core.digest("preliminary"), "feasible",
                                     {Objective(k): Result(Decimal(str(c["values"][k])), UNITS[k], BASES[k], State.HYPOTHETICAL, (f"synthetic:preliminary-scenario:{c['id']}",)) for k in keys}) for c in rows]
        criteria = {Objective(k): (BASES[k], UNITS[k]) for k in keys}
        if use_weights is None or len(keys) == 1:
            return engine_evaluate(data, criteria)
        return engine_evaluate(data, criteria, {Objective(k): v for k, v in use_weights.items()}, {Objective(k): anchors[k] for k in keys})

    scores = {}
    if pool and len(comparable) >= 2:
        result["evaluated_objectives"] = comparable
        result["pareto"] = run(pool, None, comparable)["pareto"]
        if wanted and len(wanted) == len(weights):
            ranked = run(pool, weights, wanted)
            result["leaders"] = _undominated(ranked["selected"], result["pareto"])
            if len(wanted) == 1:
                scores = {k: float(v[Objective(wanted[0])]) for k, v in ranked["hypothetical_vectors"].items()}
            else:
                scores = {k: float(v) for k, v in ranked["weighted_scores"].items()}
            if len(comparable) == 3:
                front = result["pareto"]
                result["sensitivity"] = decision_constraints.sensitivity(lambda rows, w: {"selected": _undominated(run(rows, w, list(w))["selected"], front)}, pool, OBJECTIVES, steps=5)
        else:
            result["not_ranked_reason"] = f"The chosen priorities use an objective that is not calculated: {sorted(set(weights) - set(comparable))}."
    order = sorted(scores, key=lambda i: (scores[i], i not in result["pareto"], i))
    for card in cards:
        ident = card["id"]
        card["score"] = scores.get(ident)
        card["rank"] = order.index(ident) + 1 if ident in scores else None
        card["pareto"] = None if not result["evaluated_objectives"] or ident in blocked or card["feasibility"] != "feasible" else ident in result["pareto"]
        card["status"] = ("not_feasible" if card["feasibility"] != "feasible" else "excluded_by_limit" if ident in blocked else "leads" if ident in result["leaders"] else "eligible")
    result["alternatives"] = sorted(cards, key=lambda c: (c["rank"] is None, c["rank"] or 0, c["id"]))
    return result


def qualified(mem):
    """The qualified assessment calculates nothing until qualification exists; it says precisely what stands in the way."""
    records = current_inputs(mem)
    counts = {}
    for r in records:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    needed = [f for f in FIELDS if f["used"]]
    return {"mode": "qualified", "eligible": False, "input_states": counts, "qualified_inputs": counts.get("qualified", 0),
            "blockers": [f"{counts.get('qualified', 0)} of the entered values are qualified; no qualification authority or registry entry exists.",
                         "No measurement convention has been approved, so geometry-derived quantities are not construction quantities.",
                         "88 engineering approvals are pending.", "D13: timed scheduling of these models is not authorized.",
                         "The Codex calculation modules provide no path for qualified inputs."],
            "fields_needing_qualification": [f["label"] for f in needed]}


def readiness(records):
    """Which objectives can be calculated, per component, and what is still absent."""
    get = resolver(records)
    needs = {"Cost": ["concrete_rate", "rebar_rate", "formwork_rate", "rebar_ratio"], "Carbon": ["concrete_factor", "rebar_factor", "formwork_factor", "rebar_ratio"],
             "Labour effort": ["concrete_productivity", "rebar_productivity", "formwork_productivity", "rebar_ratio"]}
    out = []
    for name, fields in needs.items():
        cells = [(f, c) for f in fields for c in COMPONENTS]
        have = sum(1 for f, c in cells if get(f, c))
        out.append({"objective": name, "have": have, "needed": len(cells), "missing": sorted({f"{BY_FIELD[f]['label']} ({ge.COMPONENTS[c].lower()})" for f, c in cells if not get(f, c)})})
    cells = [(f, t) for f in ("crew_size", "crews_available") for t in TRADES]
    cells.append(("pumps_available", "all"))  # pumping time is part of the bound whenever an item declares pump time
    out.append({"objective": "Working-hour bound", "have": sum(1 for f, t in cells if get(f, t)), "needed": len(cells), "missing": sorted({BY_FIELD[f]["label"] + ("" if t == "all" else f" ({t})") for f, t in cells if not get(f, t)})})
    return out
