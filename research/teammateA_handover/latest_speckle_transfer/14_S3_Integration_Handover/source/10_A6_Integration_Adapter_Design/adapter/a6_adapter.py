"""A6 controlled architectural-to-scheduling integration adapter (isolated prototype).

What this module does
  * Applies ONLY the deterministic transformations that A5 justified (1 DIRECTLY_COMPATIBLE field and
    7 COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION fields of the A5 matrix).
  * Keeps every other A3 field, unchanged, in a provenance sidecar with its A5 classification.
  * Builds a GlobalId-keyed crosswalk between A3 packages and the scheduler's own per-element candidates.
  * Emits a candidate payload that is explicitly NOT authorised for scheduling execution.

What it never does
  * It imports nothing from the scheduler, calls no scheduler entry point, and has no code path that
    produces a normalized optimizer problem. `export_for_scheduler` always raises.
  * It never writes `scope: hypothetical_fixture_only`, fixture exceptions, durations, costs, resource
    capacities, calendars or approved decisions.

Inputs are read-only: the A3 handover and registers, the A4 approval register, the A5 matrix, and the
scheduler's Stage 5.2A construction outputs produced during A5 (scheduler commit d05e284, pending owner
confirmation).
"""
from __future__ import annotations

import copy
import csv
import hashlib
import json
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ADAPTER_VERSION = "a6-adapter/0.1.0"
PAYLOAD_CONTRACT = "pmi-a6-candidate-integration-payload/0.1"
SCHEDULER_COMMIT = "d05e284b2bcdb61dd0dd455c0925d20fe1288504"
SCHEDULER_COMMIT_STATUS = "PENDING_OWNER_CONFIRMATION"
VERSIONS = ("V1", "V2_Columns", "V3_Slab", "V4_Beams")
FAMILY = {"IfcColumn": "COL", "IfcBeam": "BEAM", "IfcSlab": "SLAB"}
TRANSFORMABLE = {"DIRECTLY_COMPATIBLE", "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION"}
NON_TRANSFORMABLE = {"REQUIRES_TEAMMATE_B_ENGINEERING_INPUT", "REQUIRES_ENGINEERING_APPROVAL", "UNSUPPORTED"}
VOLUME_TOLERANCE_M3 = Decimal("0.0005")       # A3 volumes are rounded to 3 decimals
NOT_AUTHORIZED = "NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION"
BLOCKERS = (
    "Scheduler optimizer accepts only scope 'hypothetical_fixture_only' (pmi_core/optimization/engine.py:28); A6 does not set it.",
    "Scheduler estimation and CPM are restricted to the controlled fixture IFC (pmi_core/estimation/engine.py:190-194; pmi_core/scheduling/fixture.py:74).",
    "No engineering approvals are granted (A4 EA-01..EA-05, TX-01..TX-06 PROPOSED_NOT_APPROVED; scheduler register 88 PENDING).",
    "No durations, resources, calendars, crew modes or inter-package dependencies exist (A5_Missing_Engineering_Inputs.csv).",
    f"Scheduler reference commit {SCHEDULER_COMMIT[:7]} is {SCHEDULER_COMMIT_STATUS}.",
)


class SchedulingNotAuthorized(RuntimeError):
    """Raised for every attempt to turn an A6 payload into a scheduler execution input."""


# --------------------------------------------------------------------------- utilities
def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprint(global_ids) -> str:
    """A3 membership fingerprint (07_A3_Work_Package_Mapping/a3_mapping.py:143-144)."""
    return hashlib.sha256("\n".join(sorted(global_ids)).encode()).hexdigest()[:16]


def dec(value) -> Decimal:
    return Decimal(str(value))


def q3(value) -> Decimal:
    return dec(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def canonical_json(data) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def revision_class(a2_status: str) -> str:
    head, _, detail = a2_status.partition(":")
    if head == "REFERENCE":
        return "REFERENCE"
    if head == "UNCHANGED":
        return "UNCHANGED"
    if head == "MODIFIED" and detail.startswith("DIRECT"):
        return "DIRECT"
    if head == "MODIFIED" and detail.startswith("INDIRECT"):
        return "INDIRECT"
    raise ValueError(f"Unknown A2 revision status: {a2_status!r}")


# --------------------------------------------------------------------------- inputs
class Inputs:
    """Read-only view of all adapter inputs."""

    def __init__(self, validation_root, construction_root):
        root = Path(validation_root)
        self.root = root
        self.a3_dir = root / "07_A3_Work_Package_Mapping"
        self.handover = json.loads((self.a3_dir / "A3_Scheduling_Handover.json").read_text(encoding="utf-8"))
        self.element_map = _csv(self.a3_dir / "A3_Element_to_Work_Package_Map.csv")
        self.spatial = _csv(self.a3_dir / "A3_Element_Spatial_Register.csv")
        self.package_register = _csv(self.a3_dir / "A3_Work_Package_Register.csv")
        self.revision_register = _csv(self.a3_dir / "A3_Revision_Impact_Register.csv")
        self.a3_manifest = json.loads((self.a3_dir / "A3_Input_Manifest.json").read_text(encoding="utf-8"))
        self.a4_approvals = _csv(root / "08_A4_Engineering_Handover/A4_Engineering_Approval_Register.csv")
        a5 = root / "09_A5_Scheduler_Contract_Compatibility"
        self.a5_matrix = _csv(a5 / "A5_Scheduler_Contract_Compatibility.csv")
        self.a5_missing = _csv(a5 / "A5_Missing_Engineering_Inputs.csv")
        self.scheduler = {}
        for version in VERSIONS:
            d = Path(construction_root) / version
            self.scheduler[version] = {
                "import": json.loads((d / "import.json").read_text(encoding="utf-8-sig")),
                "construction": json.loads((d / "construction.json").read_text(encoding="utf-8-sig")),
            }
        self.classes = {row["a3_field"]: row["compatibility_class"] for row in self.a5_matrix}

    # ---- A3 indices
    def packages(self, version):
        return sorted(self.handover["versions"][version]["work_packages"], key=lambda p: p["work_package_id"])

    def element_rows(self, version):
        return sorted((r for r in self.element_map if r["version"] == version), key=lambda r: r["global_id"])

    def spatial_row(self, version, gid):
        return next(r for r in self.spatial if r["version"] == version and r["global_id"] == gid)

    # ---- scheduler indices (version scoped)
    def sched_index(self, version):
        imp, con = self.scheduler[version]["import"], self.scheduler[version]["construction"]
        elements = {e["global_id"]: e for e in imp["elements"]}
        spatial = {s["global_id"]: s for s in imp["spatial_elements"]}
        package_by_element = {p["element_ids"][0]: p for p in con["packages"]}
        activities = defaultdict(list)
        for a in con["activities"]:
            activities[a["package_id"]].append(a)
        net_volume = {}
        for q in imp["quantities"]:
            if q["basis"] == "net_volume" and q["method"] == "ifc_quantity" and q["status"] == "accepted":
                net_volume[q["element_id"]] = q
        requirements = defaultdict(list)
        for r in con["quantity_requirements"]:
            requirements[r["element_id"]].append(r)
        return {"model_version": imp["model_version"], "elements": elements, "spatial": spatial,
                "package_by_element": package_by_element, "activities": activities, "net_volume": net_volume,
                "requirements": requirements, "construction": con, "import": imp}


# --------------------------------------------------------------------------- field transformations
def check_matrix(inputs: Inputs):
    """The adapter's transformer set must equal the A5 matrix's transformable set, exactly."""
    transformable = {f for f, c in inputs.classes.items() if c in TRANSFORMABLE}
    if transformable != set(TRANSFORMERS):
        raise ValueError(f"A5 matrix and adapter disagree: {sorted(transformable ^ set(TRANSFORMERS))}")
    unknown = {c for c in inputs.classes.values()} - TRANSFORMABLE - NON_TRANSFORMABLE
    if unknown:
        raise ValueError(f"Unknown A5 classes: {sorted(unknown)}")
    return sorted(transformable)


def _t_source_ifc_sha256(inputs, version, wp, ix):
    value = inputs.handover["inputs"][version]
    return {"value": value, "target": "pmi-schedule/1 source_ifc_sha256 (schedule_result.py:53)",
            "verified_equal_to_scheduler_import_sha256": ix["model_version"]["sha256"] == value}


def _t_work_package_id(inputs, version, wp, ix):
    wid, fp = wp["work_package_id"], wp["membership_fingerprint"]
    return {"value": wid, "evidence_ref": f"A3:{wid}@{fp}",
            "target": "activities[].evidence_ref (string) and schedule_result(activity_metadata={activity_id: {package_id}})",
            "note": "Annotation of the scheduler's existing per-element activities; no package-level activity is created (AM-01 undecided)."}


def _t_membership_fingerprint(inputs, version, wp, ix):
    gids = wp["verified_ifc_facts"]["element_global_ids"]
    return {"value": wp["membership_fingerprint"], "recomputed": fingerprint(gids),
            "verified": fingerprint(gids) == wp["membership_fingerprint"],
            "target": "inside evidence_ref 'A3:<id>@<fingerprint>'; verbatim in schedule_result baseline.packages[]"}


def _t_model_version(inputs, version, wp, ix):
    return {"a3_label": version, "scheduler_model_version_id": ix["model_version"]["id"],
            "join_key": "source_ifc_sha256",
            "scheduler_import_project_id": ix["model_version"]["project_id"],
            "note": "Scheduler id = stable_id(project_id, namespace, IFC checksum) (pmi_core/adapters/ifc.py:105): version- and project_id-scoped."}


def _t_ifc_class(inputs, version, wp, ix):
    cls = wp["verified_ifc_facts"]["ifc_class"]
    families = {ix["package_by_element"][ix["elements"][g]["id"]]["family"]
                for g in wp["verified_ifc_facts"]["element_global_ids"]}
    return {"a3_value": cls, "scheduler_family": FAMILY[cls], "scheduler_families_observed": sorted(families),
            "verified": families == {FAMILY[cls]}}


def _t_storey_global_id(inputs, version, wp, ix):
    gid = wp["verified_ifc_facts"]["storey_global_id"]
    sid = ix["spatial"][gid]["id"] if gid in ix["spatial"] else None
    observed = {ix["package_by_element"][ix["elements"][g]["id"]]["storey_id"]
                for g in wp["verified_ifc_facts"]["element_global_ids"]}
    return {"a3_value": gid, "scheduler_storey_id": sid, "scheduler_storey_ids_observed": sorted(observed),
            "verified": sid is not None and observed == {sid}}


def _t_element_global_ids(inputs, version, wp, ix):
    gids = sorted(wp["verified_ifc_facts"]["element_global_ids"])
    return {"value": gids, "count": len(gids),
            "scheduler_element_id_by_global_id": {g: ix["elements"][g]["id"] for g in gids},
            "scheduler_package_id_by_global_id": {g: ix["package_by_element"][ix["elements"][g]["id"]]["id"] for g in gids},
            "verified_all_present": all(g in ix["elements"] for g in gids),
            "note": "Per-element 1:1 with scheduler packages. pmi-schedule/1 activities[].ifc_global_id holds one id; the package list travels only in baseline.packages[]."}


def _t_quantity_source(inputs, version, wp, ix):
    gids = sorted(wp["verified_ifc_facts"]["element_global_ids"])
    records = {g: ix["net_volume"].get(ix["elements"][g]["id"], {}).get("id") for g in gids}
    return {"a3_value": wp["verified_ifc_facts"]["quantity_source"],
            "scheduler_method": "ifc_quantity", "scheduler_basis": "net_volume", "scheduler_unit": "m3",
            "scheduler_quantity_id_by_global_id": records, "verified_all_present": all(records.values()),
            "note": "Source correspondence only. Scheduler accepts net_volume for placement on single-material elements only (A5: 1/123); acceptance is NOT implied."}


TRANSFORMERS = {
    "source_ifc_sha256": _t_source_ifc_sha256,
    "work_package_id": _t_work_package_id,
    "membership_fingerprint": _t_membership_fingerprint,
    "model_version": _t_model_version,
    "ifc_class": _t_ifc_class,
    "storey_global_id": _t_storey_global_id,
    "element_global_ids": _t_element_global_ids,
    "quantity_source": _t_quantity_source,
}


# --------------------------------------------------------------------------- sidecar (non-transformed fields)
def _sidecar_value(inputs, version, wp, field):
    f, g = wp["verified_ifc_facts"], wp["proposed_grouping"]
    simple = {
        "id_status": ("work_packages[].id_status", wp["id_status"]),
        "storey_name": ("verified_ifc_facts.storey_name", f["storey_name"]),
        "element_tags": ("verified_ifc_facts.element_tags", f["element_tags"]),
        "element_type_names": ("verified_ifc_facts.element_type_names", f["element_type_names"]),
        "material_names": ("verified_ifc_facts.material_names", f["material_names"]),
        "net_volume_m3": ("verified_ifc_facts.net_volume_m3", f["net_volume_m3"]),
        "grid_refs": ("derived_geometry.grid_refs", wp["derived_geometry"]["grid_refs"]),
        "bbox_min_m / bbox_max_m": ("derived_geometry.{bbox_min_m,bbox_max_m,coordinate_system}",
                                    {k: wp["derived_geometry"][k] for k in ("bbox_min_m", "bbox_max_m", "coordinate_system")}),
        "trade": ("proposed_grouping.trade", g["trade"]),
        "phase": ("proposed_grouping.{phase,phase_name}", {"phase": g["phase"], "phase_name": g["phase_name"]}),
        "storey_code": ("proposed_grouping.storey_code", g["storey_code"]),
        "zone_id": ("proposed_grouping.zone_id", g["zone_id"]),
        "candidate_activity_categories": ("proposed_grouping.candidate_activity_categories", g["candidate_activity_categories"]),
        "engineering_assumptions": ("work_packages[].engineering_assumptions", wp["engineering_assumptions"]),
        "engineering_approval_status": ("work_packages[].engineering_approval_status", wp["engineering_approval_status"]),
        "validation_warnings": ("work_packages[].validation_warnings", wp["validation_warnings"]),
        "unsupported_or_missing": ("work_packages[].unsupported_or_missing", wp["unsupported_or_missing"]),
    }
    if field == "revision_impact_type":
        rows = [r for r in inputs.handover["revision_impacts"]
                if r["level"] == "package" and r["id"] == wp["work_package_id"]
                and r["comparison"] == f"V1->{version}"]
        return "revision_impacts[] (level=package, comparison=V1-><version>)", copy.deepcopy(rows)
    location, value = simple[field]
    return location, copy.deepcopy(value)


def build_sidecar(inputs: Inputs):
    fields = sorted(f for f, c in inputs.classes.items() if c in NON_TRANSFORMABLE)
    out = {"sidecar_contract": "pmi-a6-provenance-sidecar/0.1", "adapter_version": ADAPTER_VERSION,
           "purpose": "Lossless preservation of A3 fields that the scheduler contract cannot consume (A5 classes REQUIRES_TEAMMATE_B_ENGINEERING_INPUT, REQUIRES_ENGINEERING_APPROVAL, UNSUPPORTED). Values are copied verbatim from A3; none is transformed, inferred or approved.",
           "a3_handover_sha256": sha256_file(inputs.a3_dir / "A3_Scheduling_Handover.json"),
           "fields": {f: inputs.classes[f] for f in fields}, "versions": {}}
    for version in VERSIONS:
        out["versions"][version] = {}
        for wp in inputs.packages(version):
            entry = {}
            for f in fields:
                location, value = _sidecar_value(inputs, version, wp, f)
                entry[f] = {"a5_class": inputs.classes[f], "a3_location": location, "a3_value": value}
            out["versions"][version][wp["work_package_id"]] = entry
    return out


# --------------------------------------------------------------------------- crosswalk and identity register
def build_crosswalk(inputs: Inputs):
    rows = []
    for version in VERSIONS:
        ix = inputs.sched_index(version)
        wp_by_id = {p["work_package_id"]: p for p in inputs.packages(version)}
        for r in inputs.element_rows(version):
            gid, wid = r["global_id"], r["work_package_id"]
            wp = wp_by_id[wid]
            el = ix["elements"][gid]
            pkg = ix["package_by_element"][el["id"]]
            acts = sorted(ix["activities"][pkg["id"]], key=lambda a: a["work_item"])
            rows.append({
                "version": version,
                "source_ifc_sha256": inputs.handover["inputs"][version],
                "global_id": gid,
                "ifc_class": r["ifc_class"],
                "a3_work_package_id": wid,
                "a3_membership_fingerprint": wp["membership_fingerprint"],
                "a3_package_element_count": len(wp["verified_ifc_facts"]["element_global_ids"]),
                "a3_grouping": "ARCHITECTURAL_MANY_TO_ONE (proposed, not approved; not supported by scheduler construction)",
                "scheduler_model_version_id": ix["model_version"]["id"],
                "scheduler_element_id": el["id"],
                "scheduler_package_id": pkg["id"],
                "scheduler_package_family": pkg["family"],
                "scheduler_package_element_count": len(pkg["element_ids"]),
                "scheduler_grouping": "SCHEDULER_ONE_TO_ONE (one element per package; pmi_core/construction/engine.py:146-154)",
                "scheduler_activity_ids": "|".join(f"{a['work_item']}={a['id']}" for a in acts),
                "scheduler_activity_count": len(acts),
                "scheduler_activities_schedulable": sum(bool(a["schedulable"]) for a in acts),
                "scheduler_id_scope": f"VERSION_AND_PROJECT_ID_SPECIFIC (project_id={ix['model_version']['project_id']}); not a cross-version identity",
                "evidence_ref_annotation": f"A3:{wid}@{wp['membership_fingerprint']}",
            })
    return rows


def build_identity_register(inputs: Inputs):
    """Volumes use the A3 spatial register (fact_net_volume_m3, 6 dp; a3_mapping.py:131). The element map's
    net_volume_m3 is rounded to 3 dp and would not sum to A3 package totals."""
    def volumes(version):
        return {r["global_id"]: dec(r["fact_net_volume_m3"]) for r in inputs.spatial if r["version"] == version}
    base = {r["global_id"]: r for r in inputs.element_rows("V1")}
    v1_vol = volumes("V1")
    rows = []
    for version in VERSIONS:
        ix = inputs.sched_index(version)
        vol_of = volumes(version)
        fp = {p["work_package_id"]: p["membership_fingerprint"] for p in inputs.packages(version)}
        for r in inputs.element_rows(version):
            gid = r["global_id"]
            el = ix["elements"][gid]
            sched_q = ix["net_volume"].get(el["id"])
            vol = vol_of[gid]
            v1 = v1_vol.get(gid)
            rows.append({
                "identity_key": gid,
                "identity_key_type": "IFC GlobalId (stable across V1-V4)",
                "a3_work_package_id": r["work_package_id"],
                "a3_work_package_id_stable_vs_v1": (base[gid]["work_package_id"] == r["work_package_id"]) if gid in base else "",
                "a3_membership_fingerprint": fp[r["work_package_id"]],
                "version": version,
                "source_ifc_sha256": inputs.handover["inputs"][version],
                "scheduler_model_version_id": ix["model_version"]["id"],
                "scheduler_element_id": el["id"],
                "scheduler_package_id": ix["package_by_element"][el["id"]]["id"],
                "scheduler_id_permanence": "VERSION_SPECIFIC_NOT_PERMANENT",
                "a2_revision_status": r["a2_revision_status"],
                "revision_class": revision_class(r["a2_revision_status"]),
                "verified_net_volume_m3": f"{vol}",
                "net_volume_source": "A3_Element_Spatial_Register.csv fact_net_volume_m3 (IFC Qto NetVolume, 6 dp)",
                "scheduler_net_volume_m3": "" if sched_q is None else repr(sched_q["value"]),
                "volume_reconciled_with_scheduler_import": "" if sched_q is None else
                    abs(dec(sched_q["value"]) - vol) <= Decimal("0.000001"),
                "v1_net_volume_m3": "" if v1 is None else f"{v1}",
                "quantity_delta_vs_v1_m3": "" if v1 is None else f"{vol - v1}",
            })
    return rows


# --------------------------------------------------------------------------- engineering input template
TEMPLATE_COLUMNS = (
    "row_id", "section", "input_id", "version", "a3_work_package_id", "global_id", "scheduler_element_id",
    "scheduler_activity_or_package_id", "contract_target", "unit", "allowed_values_or_format",
    "reference_ifc_fact_not_accepted", "value", "input_state", "evidence_ref", "quantity_provenance",
    "approval_ref", "approval_status", "provided_by", "notes",
)
INPUT_STATES = "user_provided_project | independently_measured  (missing/hypothetical_fixture not admissible for a real project; engineer_approved is rejected by the scheduler)"
TX = (("TX-02", "reinforcement", "REBAR"), ("TX-01", "formwork", "FORM"), ("TX-03", "inspection", None),
      ("TX-04", "concreting", "CONC"), ("TX-05", "curing", "CURE"), ("TX-06", "stripping", "FRM-STRIP"))
QUANTITY_INPUT = {"reinforcement_mass": "UI09", "formwork_contact_area": "UI10", "material_concrete_volume": "SC-11"}


def build_template(inputs: Inputs):
    rows = []

    def add(**kw):
        row = {c: "" for c in TEMPLATE_COLUMNS}
        row.update({k: ("" if v is None else v) for k, v in kw.items()})
        row["approval_status"] = row["approval_status"] or "NOT_GRANTED"
        rows.append(row)

    # Q: element quantities - exactly the scheduler requirements that are not available, deduplicated by basis.
    for version in VERSIONS:
        ix = inputs.sched_index(version)
        gid_of = {e["id"]: g for g, e in ix["elements"].items()}
        wp_of = {r["global_id"]: r for r in inputs.element_rows(version)}
        seen = set()
        for req in sorted(ix["construction"]["quantity_requirements"], key=lambda r: (gid_of[r["element_id"]], r["work_item"])):
            if req["status"] in ("available", "not_required") or (req["element_id"], req["basis"]) in seen:
                continue
            seen.add((req["element_id"], req["basis"]))
            gid = gid_of[req["element_id"]]
            ref = ""
            if req["basis"] == "material_concrete_volume":
                ref = f"IFC NetVolume {wp_of[gid]['net_volume_m3']} m3 (A3 verified fact; scheduler status '{req['status']}')"
            add(section="Q_ELEMENT_QUANTITY", input_id=QUANTITY_INPUT.get(req["basis"], req["basis"]), version=version,
                a3_work_package_id=wp_of[gid]["work_package_id"], global_id=gid, scheduler_element_id=req["element_id"],
                scheduler_activity_or_package_id=req["activity_id"],
                contract_target=f"construction provided_quantities: basis={req['basis']}, method=user_provided, status=accepted, evidence_ids non-empty (pmi_core/construction/engine.py:110-117)",
                unit=req["unit"], allowed_values_or_format="positive finite number", reference_ifc_fact_not_accepted=ref,
                input_state=None, quantity_provenance=None,
                notes=f"Scheduler requirement status: {req['status']} (work item {req['work_item']}).")

    # D: design decisions per proposed element group (A3 package; grouping itself pending EA-01..05)
    decisions = [("UI06", "Construction method per element group", "enum: cast_in_place | precast | composite", None),
                 ("UI08", "Concrete class and consistency", "BCCA-consistent class, e.g. as specified by the engineer", None),
                 ("UI11", "Exposed/architectural finish requirement", "bool", None),
                 ("UI12", "Curing method and duration / strength criterion", "days or MPa criterion", None),
                 ("UI13", "Formwork striking criterion (sides, soffits, props)", "days or MPa criterion", None),
                 ("UI16", "Work zone definition (DR11); A3 proposes one zone per storey (EA-01)", "zone ids", None),
                 ("UI17", "Inspection hold before pour", "days or event criterion", None),
                 ("UI21", "Slab-on-grade identification", "bool", "SLAB"),
                 ("UI22", "Column height measurement rule at joints", "enum: clear | through", "COL")]
    for version in VERSIONS:
        for wp in inputs.packages(version):
            fam = FAMILY[wp["verified_ifc_facts"]["ifc_class"]]
            for uid, label, fmt, only in decisions:
                if only and only != fam:
                    continue
                add(section="D_DESIGN_DECISION", input_id=uid, version=version, a3_work_package_id=wp["work_package_id"],
                    contract_target=f"{label} (required_user_inputs.csv {uid})", allowed_values_or_format=fmt,
                    approval_ref="EA-01..EA-05 (grouping)", notes="Group = proposed A3 package; may be re-grouped by engineering.")

    # S: element sequence choices resolving the scheduler's DR05 SS options (columns)
    for version in VERSIONS:
        ix = inputs.sched_index(version)
        wp_of = {r["global_id"]: r["work_package_id"] for r in inputs.element_rows(version)}
        for gid, el in sorted(ix["elements"].items()):
            if ix["package_by_element"][el["id"]]["family"] != "COL":
                continue
            add(section="S_SEQUENCE_CHOICE", input_id="SC-08", version=version, a3_work_package_id=wp_of[gid], global_id=gid,
                scheduler_element_id=el["id"], scheduler_activity_or_package_id=ix["package_by_element"][el["id"]]["id"],
                contract_target="construction sequences{element_id: method} (pmi_core/construction/engine.py:118-120)",
                allowed_values_or_format="cage_first | overlap | formwork_first",
                notes="Required so that no SS (start-to-start) edge reaches the FS-only optimizer.")

    # P: productivity / duration per A3 package x proposed category (granularity AM-01 undecided)
    for version in VERSIONS:
        for wp in inputs.packages(version):
            fam = FAMILY[wp["verified_ifc_facts"]["ifc_class"]]
            for tx, cat, item in TX:
                work_item = None if item is None else (item if item in ("CURE", "FRM-STRIP") else f"{fam}-{item}")
                add(section="P_PRODUCTIVITY_DURATION", input_id="SC-03/UI14", version=version,
                    a3_work_package_id=wp["work_package_id"],
                    contract_target=f"activities[].duration_minutes, kind, crew_mode, positive_capacity, demand_hours; category '{cat}' -> scheduler work item {work_item or 'none (optimizer kind inspection only)'}",
                    unit="minutes (duration) / unit per hour (productivity)", allowed_values_or_format="non-negative; milestone only if 0",
                    approval_ref=tx, notes="AM-01 granularity decision pending; values must come from engineering estimation, not from A6.")

    # L: inter-package dependency candidates from the scheduler's rule library (not approved, no lags)
    for version in VERSIONS:
        by = {(FAMILY[p["verified_ifc_facts"]["ifc_class"]], p["proposed_grouping"]["storey_code"]): p["work_package_id"]
              for p in inputs.packages(version)}
        storeys = sorted({s for _, s in by})
        pairs = []
        for i, s in enumerate(storeys[:-1]):
            above = storeys[i + 1]
            for succ in ("BEAM", "SLAB"):
                if ("COL", s) in by and (succ, above) in by:
                    pairs.append(("DR09", by[("COL", s)], by[(succ, above)], "COL-CONC (+cure criterion) -> BEAM/SLAB-FORM of storey above"))
        for s in storeys:
            if ("BEAM", s) in by and ("SLAB", s) in by:
                pairs.append(("EA-03", by[("BEAM", s)], by[("SLAB", s)], "Beam/slab relation: separate packages vs monolithic pour (EA-03)"))
        for i, s in enumerate(storeys[:-1]):
            pairs.append(("DR10", f"storey {s} structure", f"storey {storeys[i + 1]} structure", "Storey n -> storey n+1"))
        for rule, a, b, text in pairs:
            add(section="L_DEPENDENCY", input_id="SC-07", version=version, a3_work_package_id=f"{a} -> {b}",
                contract_target="dependencies[] {predecessor, successor, relation=FS, lag_minutes>=0, lag_basis=elapsed, rule_id} (preparation.py:75-82)",
                allowed_values_or_format="relation FS only; lag_minutes >= 0",
                approval_ref=rule, notes=f"CANDIDATE_FROM_RULE_LIBRARY_NOT_APPROVED: {text}. Relation and lag left empty.")

    # R: resource declarations (contract fields only; no resource is invented)
    for kind, extra in (("labour_trade", "one per trade (UI14); crew modes per activity"),
                        ("equipment", "explicit_none=true with capacity 0 where unused"),
                        ("reusable_asset", "calendar 'continuous'; unit set|piece|panel; reservations with release_condition"),
                        ("supply_source", "unit m3/h; max_volume_per_day_m3; one per pour with planned_placed_volume_m3"),
                        ("inspector", "for inspection activities and pass events")):
        add(section="R_RESOURCE", input_id="SC-04/SC-05/SC-06", contract_target=f"resources[id] kind={kind}: resource_id, display_name, unit, capacity (integer), calendar, input_state, evidence_ref",
            allowed_values_or_format="resource_id matches [A-Z0-9_][A-Z0-9_.-]*", notes=extra)

    # C: calendar
    for field, fmt in (("timezone", "IANA zone, equal to problem timezone"), ("working_windows", "[{weekday, start, end}]"),
                       ("date_exceptions", "list of ISO dates, no duplicates"), ("date_overrides", "{ISO date: [{start, end}]}"),
                       ("project_start / horizon_end / tick_minutes", "ISO local datetime; tick divides 60")):
        add(section="C_CALENDAR", input_id="UI15/SC-09", contract_target=f"project_calendar.{field}", allowed_values_or_format=fmt)

    # A: approvals referenced (status copied, never changed)
    for r in inputs.a4_approvals:
        add(section="A_APPROVAL", input_id=r["id"], contract_target=r["affects"], approval_ref=r["id"],
            approval_status=r["status"], notes=r["title"])
    sched_ids = sorted({a for v in VERSIONS for x in inputs.scheduler[v]["construction"]["activities"] for a in x["pending_approval_ids"]})
    register = {r["approval_id"]: r for r in inputs.scheduler["V1"]["construction"]["approval_register"]}
    for aid in sched_ids:
        r = register.get(aid, {})
        add(section="A_APPROVAL", input_id=aid, contract_target=f"scheduler approval register item: {r.get('item', '')}",
            approval_ref=aid, approval_status=r.get("status", "PENDING") or "PENDING",
            notes=(r.get("description") or r.get("decision_needed") or "")[:200])
    for i, row in enumerate(rows, 1):
        row["row_id"] = f"A6-IN-{i:05d}"
    return rows


# --------------------------------------------------------------------------- payload
def build_payload(inputs: Inputs, sidecar_sha256: str):
    fields = check_matrix(inputs)
    versions = {}
    for version in VERSIONS:
        ix = inputs.sched_index(version)
        packages = []
        for wp in inputs.packages(version):
            transformed = {f: TRANSFORMERS[f](inputs, version, wp, ix) for f in fields}
            gids = wp["verified_ifc_facts"]["element_global_ids"]
            activity_metadata = {}
            for g in sorted(gids):
                pkg = ix["package_by_element"][ix["elements"][g]["id"]]
                for a in ix["activities"][pkg["id"]]:
                    activity_metadata[a["id"]] = {"package_id": wp["work_package_id"],
                                                  "evidence_ref": f"A3:{wp['work_package_id']}@{wp['membership_fingerprint']}",
                                                  "global_id": g, "work_item": a["work_item"]}
            packages.append({
                "a3_work_package_id": wp["work_package_id"],
                "transformed_fields": transformed,
                "scheduler_candidates": {
                    "element_package_ids": sorted(transformed["element_global_ids"]["scheduler_package_id_by_global_id"].values()),
                    "activity_count": len(activity_metadata),
                    "schedulable_activity_count": sum(bool(a["schedulable"]) for g in gids
                                                      for a in ix["activities"][ix["package_by_element"][ix["elements"][g]["id"]]["id"]]),
                    "activity_metadata": dict(sorted(activity_metadata.items())),
                },
                "fields_requiring_teammate_b_input": sorted(f for f, c in inputs.classes.items() if c == "REQUIRES_TEAMMATE_B_ENGINEERING_INPUT"),
                "fields_requiring_engineering_approval": sorted(f for f, c in inputs.classes.items() if c == "REQUIRES_ENGINEERING_APPROVAL"),
                "unsupported_fields": sorted(f for f, c in inputs.classes.items() if c == "UNSUPPORTED"),
                "sidecar_ref": f"A6_Unsupported_Field_Sidecar.json#/versions/{version}/{wp['work_package_id']}",
                "engineering_approval_status": wp["engineering_approval_status"],
            })
        versions[version] = {
            "source_ifc_sha256": inputs.handover["inputs"][version],
            "scheduler_model_version_id": ix["model_version"]["id"],
            "scheduler_import_project_id": ix["model_version"]["project_id"],
            "scheduler_release_status": ix["construction"]["release_status"],
            "work_packages": packages,
        }
    pending = [{"approval_id": r["id"], "status": r["status"], "source": "A4_Engineering_Approval_Register.csv"}
               for r in inputs.a4_approvals]
    return {
        "payload_contract": PAYLOAD_CONTRACT,
        "adapter_version": ADAPTER_VERSION,
        "authorization": {
            "status": NOT_AUTHORIZED,
            "scheduling_execution_authorized": False,
            "real_project_eligible": False,
            "fixture_scope_requested": False,
            "blockers": list(BLOCKERS),
            "scheduler_reference": {"repository": "iaac-maai/PMI", "commit": SCHEDULER_COMMIT,
                                    "commit_status": SCHEDULER_COMMIT_STATUS},
        },
        "payload_scope": "architectural_identity_and_provenance_candidate",
        "not_a_scheduler_contract": "This document is not a pmi-optimization-result/2 problem nor a pmi-schedule/1 result and must not be passed to scheduler entry points.",
        "a5_matrix_fields_transformed": fields,
        "sidecar": {"file": "A6_Unsupported_Field_Sidecar.json", "sha256": sidecar_sha256},
        "pending_approvals": pending,
        "versions": versions,
    }


def export_for_scheduler(payload):
    """The only door towards scheduler inputs. It is closed by design in A6."""
    auth = payload.get("authorization", {})
    raise SchedulingNotAuthorized(
        f"{auth.get('status', NOT_AUTHORIZED)}: A6 payloads cannot be converted into scheduler execution inputs. "
        + " ".join(auth.get("blockers", BLOCKERS)))
