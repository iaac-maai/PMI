"""Read the pinned Nandini v4 delivery into non-executable engineering candidates."""

import ast
import json
import math
import operator
import re
from datetime import date
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from pmi_core.construction import engineering_input as engineering
from pmi_core.construction.multistorey import read_source

WORKBOOK_SHA256 = "9957438f4fb19434449dd92d038a396cc802b6d3c09088ba1e7ea28bbd7a7fd3"
REGISTRY = Path(__file__).resolve().parents[2] / "docs/contracts/s4_source_registration.json"
REFERENCE = re.compile(r"(?:(Formwork_Options|Rebar_BOQ|Rebar_Params)!)?\$?([A-Z]+)\$?([1-9][0-9]*)$")
OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
             ast.Div: operator.truediv, ast.Pow: operator.pow}
FUNCTIONS = {"PI": math.pi, "INT": math.floor, "MIN": min}
QUANTITY_COLUMNS = {"Formwork_Options": "CDGH", "Rebar_BOQ": "FGIJKL", "Rebar_Params": "B"}


class QuantityFormulas:
    """Numeric subset used by the selected v4 quantity cells, with no workbook execution."""

    def __init__(self, workbook):
        self.rows = {sheet: list(workbook[sheet].values) for sheet in QUANTITY_COLUMNS}
        self.values = {}
        self.active = set()

    def number(self, sheet, cell):
        key = sheet, cell
        if key in self.values:
            return self.values[key]
        if key in self.active:
            raise ValueError(f"Cyclic quantity formula: {sheet}!{cell}")
        match = REFERENCE.fullmatch(cell)
        if not match or match[1] or len(match[2]) != 1 or match[2] not in QUANTITY_COLUMNS.get(sheet, ""):
            raise ValueError(f"Unsupported quantity reference: {sheet}!{cell}")
        try:
            raw = self.rows[sheet][int(match[3]) - 1][ord(match[2]) - ord("A")]
        except IndexError as exc:
            raise ValueError(f"Missing quantity cell: {sheet}!{cell}") from exc
        self.active.add(key)
        try:
            value = self._formula(sheet, raw) if isinstance(raw, str) and raw.startswith("=") else raw
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"Missing or invalid numeric quantity: {sheet}!{cell}")
            self.values[key] = value
            return value
        finally:
            self.active.remove(key)

    def _formula(self, sheet, formula):
        from openpyxl.formula import Tokenizer

        parts = []
        references = {}
        for token in Tokenizer(formula).items:
            if token.type == "OPERAND" and token.subtype == "RANGE":
                match = REFERENCE.fullmatch(token.value)
                if match is None:
                    raise ValueError(f"Unsupported quantity reference: {token.value}")
                name = f"ref{len(references)}"
                references[name] = (match[1] or sheet, match[2] + match[3])
                parts.append(name)
            else:
                parts.append("**" if token.value == "^" else token.value)
        expression = ast.parse("".join(parts).strip(), mode="eval")
        return self._evaluate(expression.body, references)

    def _evaluate(self, node, references):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name) and node.id in references:
            return self.number(*references[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](self._evaluate(node.left, references),
                                            self._evaluate(node.right, references))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = self._evaluate(node.operand, references)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            args = [self._evaluate(arg, references) for arg in node.args]
            if node.func.id == "PI" and not args:
                return FUNCTIONS["PI"]
            if (node.func.id == "INT" and len(args) == 1) or (node.func.id == "MIN" and len(args) >= 2):
                return FUNCTIONS[node.func.id](*args)
        raise ValueError("Unsupported quantity formula expression")


def _provenance(evidence, *, author="Nandini, v4 workbook delivery", approvals=()):
    return {"declared_by": author, "declared_on": "2026-11-30", "evidence_ref": evidence,
            "input_state": engineering.INPUT_STATE, "approval_state": "PENDING", "approval_ids": list(approvals)}


def _value(value, evidence, label="HYPOTHETICAL", **provenance):
    return {"state": "PROVIDED", "value": value, "label": label,
            "provenance": _provenance(evidence, **provenance)}


def _missing(reason):
    return {"state": "MISSING", "reason": reason}


def _quantities(workbook, issues):
    formulas = QuantityFormulas(workbook)
    formwork, reinforcement = {}, {}
    for i, row in enumerate(formulas.rows["Formwork_Options"][1:], 2):
        key = row[0]
        if not isinstance(key, str) or not re.fullmatch(r"V[12]-[BCS]\d{2}", key):
            continue
        if key in formwork:
            raise ValueError(f"Duplicate formwork quantity key: {key}")
        formwork[key] = {}
        for scenario, column in (("F-A", "G"), ("F-B", "H")):
            cell = f"{column}{i}"
            ref = f"Formwork_Options!{cell} (m2, recalculated)"
            try:
                area = formulas.number("Formwork_Options", cell)
                standard = _value(area, ref)
            except (ArithmeticError, ValueError, SyntaxError) as exc:
                standard = _missing(str(exc))
                issues.append({"code": "FORMULA_UNRESOLVED", "source": ref, "message": str(exc)})
            formwork[key][scenario] = {"standard_formwork_m2": standard,
                                       "temporary_stop_end_m2": _missing("Temporary allocation pending review")}
    for i, row in enumerate(formulas.rows["Rebar_BOQ"][1:], 2):
        version, name, gid, mark = row[:4]
        if version not in engineering.VERSION_LABELS:
            continue
        key = version, name, gid
        bars, refs = reinforcement.setdefault(key, ([], []))
        if not isinstance(mark, str) or any(bar["mark"] == mark for bar in bars):
            raise ValueError(f"Invalid or duplicate BOQ bar mark: Rebar_BOQ!D{i}")
        ref = f"Rebar_BOQ!L{i}"
        refs.append(ref)
        try:
            bars.append({"mark": mark, "mass_kg": formulas.number("Rebar_BOQ", f"L{i}")})
        except (ArithmeticError, ValueError, SyntaxError) as exc:
            issues.append({"code": "FORMULA_UNRESOLVED", "source": ref, "message": str(exc)})
    return formwork, reinforcement


def _version(workbook, version, source, sha, formwork, reinforcement):
    storeys, source_elements = read_source(source, sha)
    elements, names, holds, contacts = {}, {}, [], []
    for i, row in enumerate(workbook["Element_Config"].values, 1):
        if row[0] != version:
            continue
        _, _, name, gid, entity, storey, material = row[:7]
        if gid in elements or name in names or gid not in source_elements:
            raise ValueError(f"Missing or duplicate source element at Element_Config!A{i}:G{i}")
        actual = source_elements[gid]
        family = actual["family"]
        expected_class = {"COL": "IfcColumn", "BEAM": "IfcBeam", "SLAB": "IfcSlab"}.get(family)
        if (name != actual["name"] or entity != expected_class
                or storey != storeys[actual["storey_global_id"]]["name"]
                or not isinstance(material, str) or material.split(" (", 1)[0] != actual["material_name"]):
            raise ValueError(f"Workbook and IFC identities differ at Element_Config!A{i}:G{i}")
        names[name] = gid
        element = {key: actual[key] for key in ("storey_global_id", "family", "material_name")}
        element["construction_method"] = _value("cast_in_place", "Chloe_Decisions!C2:D2",
                                                 author="Chloe", approvals=("AP-CR06",))
        element["package_sequence"] = _value("cage_first" if family == "COL" else "formwork_first",
                                              "Sequencing_Resources!B4")
        element["support_boundary"] = (_value("ground_assumed_not_modelled", "Support_vs_Contact!C6")
                                       if family == "COL" else _missing("Support declarations pending"))
        element["requires_props"] = (_value(True, "Sequencing_Resources!B6; beam props retained")
                                     if family == "BEAM" else _missing("Confirm element prop requirement"))
        element["formwork"] = formwork.get(f"{version}-{name}", {})
        bars, refs = reinforcement.get((version, name, gid), ([], []))
        if bars and len(bars) == len(refs):
            ref = ", ".join(refs)
            element["reinforcement"] = {"total_kg": _value(math.fsum(b["mass_kg"] for b in bars),
                                                           ref, "SYNTHETIC_FIXTURE"),
                                        "boq_ref": ref, "items": bars, "synthetic_fixture": True}
        elements[gid] = element
        holds.extend([
            {"hold_id": f"{name}-inspection", "hold_type": "inspection", "element_global_id": gid,
             "after_event": "FORM", "before_event": "POUR",
             "duration_hours": _value(0, "Sequencing_Resources!B9", "PLACEHOLDER"),
             "hours_basis": _missing("Confirm typed hours basis"), "criterion": _missing("Confirm condition")},
            {"hold_id": f"{name}-release", "hold_type": "elapsed_time_placeholder", "element_global_id": gid,
             "after_event": "POUR", "before_event": "RELEASE",
             "duration_hours": _value(24, "Sequencing_Resources!B7", "PLACEHOLDER")},
            {"hold_id": f"{name}-strip", "hold_type": "strip", "element_global_id": gid,
             "after_event": "POUR", "before_event": "STRIP",
             "duration_hours": _value(24 if family == "COL" else 168, "Sequencing_Resources!B8", "PLACEHOLDER")},
        ])
    if set(elements) != set(source_elements):
        raise ValueError(f"Workbook does not cover every {version} IFC element")
    for i, row in enumerate(workbook["Contact_Inputs"].values, 1):
        if row[0] != version:
            continue
        _, a, b, plane, area, geometric_only = row[:6]
        if a not in names or b not in names or str(geometric_only).lower() != "true":
            raise ValueError(f"Invalid geometric contact at Contact_Inputs!A{i}:F{i}")
        contacts.append({"element_a": names[a], "element_b": names[b], "plane": plane, "area_m2": area,
                         "geometric_contact_only": True, "status": "NOT_A_SUPPORT_LINK"})
    resources = [
        {"pool_id": pool, "category": "formwork_sets",
         "capacity": {"state": "FINITE", "count": count, "label": "HYPOTHETICAL",
                      "provenance": _provenance("Sequencing_Resources!B13")}}
        for pool, count in (("COLUMN-FORMS", 2), ("BEAM-FORMS", 2), ("SLAB-FORMS", 1))
    ]
    resources.extend([
        {"pool_id": "PROPS", "category": "props", "capacity": _missing("Sequencing_Resources!B14")},
        {"pool_id": "READY-MIX", "category": "concrete_delivery",
         "capacity": {"state": "UNCONSTRAINED", "provenance": _provenance("Sequencing_Resources!B12")}},
    ])
    return {"source_sha256": sha, "storeys": list(storeys.values()), "elements": elements, "holds": holds,
            "contact_evidence": contacts, "support_relationships": [], "resources": resources}


def adapt_v4(path):
    """Return separate V1/V2 candidates with diagnostics. The pinned workbook is opened from bytes."""
    from openpyxl import load_workbook

    data = Path(path).read_bytes()
    workbook_sha = sha256(data).hexdigest()
    if workbook_sha != WORKBOOK_SHA256:
        raise ValueError("WORKBOOK_SHA_MISMATCH: expected the original v4 workbook")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    root = REGISTRY.parents[2]
    issues = []
    workbook = load_workbook(BytesIO(data), read_only=True)
    candidates = {}
    try:
        intake = workbook["Read_me"]["A4"].value
        project_id = re.search(r"Speckle project ([0-9a-f]+),", intake)[1]
        formwork, rebar = _quantities(workbook, issues)
        for version, info in registry["sources"].items():
            if f"{version} {info['sha256']}" not in workbook["Read_me"]["A6"].value:
                raise ValueError(f"Workbook source digest disagrees with the registry for {version}")
            source = _version(workbook, version, root / info["path"], info["sha256"], formwork, rebar)
            spec = {field: _missing("Unresolved in the v4 intake") for field in engineering.CONCRETE_REQUIRED_FIELDS}
            spec.update(strength_designation="C30/37", catalogue_selection=_missing("HA-30 candidate only"))
            # A concrete specification identity is mandatory as soon as the specification is supplied.
            # The workbook declares no identifier, so track the evidence in the report instead.
            candidate = {
                "contract_version": engineering.CONTRACT_VERSION, "scope": engineering.SCOPE,
                "input_state": engineering.INPUT_STATE, "real_project_eligible": False, "project_id": project_id,
                "calendar": {
                    "timezone": "Europe/Madrid", "start_date": date(2027, 1, 4).isoformat(),
                    "working_days": ["MON", "TUE", "WED", "THU", "FRI"],
                    "working_windows": [{"start": "08:00", "end": "16:00"}], "holidays": [],
                    "hypothetical": True, "provenance": _provenance("Chloe_Decisions!C7:D7", author="Chloe"),
                },
                "sequence_mode": _value("staged_pours", "Sequencing_Resources!B5"),
                "formwork_scenarios": [{"scenario_id": "F-A", "primary": False},
                                       {"scenario_id": "F-B", "primary": True}],
                "versions": {version: source},
            }
            candidates[version] = {"configuration": candidate,
                                   "assessment": engineering.assess(candidate).to_dict(),
                                   "execution_authorized": False,
                                   "unmapped_concrete_evidence": {
                                       **spec, "candidate_code": "05HHP00103", "candidate_designation": "HA-30",
                                       "equivalence_to_strength_designation": "NOT_ASSUMED",
                                       "evidence_ref": "Concrete_Spec!A2:D7",
                                   }}
    finally:
        workbook.close()
    return {"workbook_sha256": workbook_sha, "scope": engineering.SCOPE, "execution_authorized": False,
            "candidates": candidates, "quantity_issues": issues,
            "intake_gates": ["See the 21 mandatory inputs in engineering_workbook_v4_mapping.md",
                             "Confirm dated per-link provenance, event and lag declarations",
                             "Resolve beam-set count, retention, prop capacity and staged formwork allocation"]}
