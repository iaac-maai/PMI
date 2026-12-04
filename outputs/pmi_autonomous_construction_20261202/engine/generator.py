"""Orchestrates the autonomous construction generation pipeline (lead-owned).

IFC bytes -> understanding -> phases -> WBS -> activities -> dependencies -> phase graph -> untimed sequence -> readiness.
Every output is bound to the model's SHA-256, the rule-library version and the generation version. Nothing here produces a
duration, a calendar date or a cost. Engineering evidence is attached ONLY when a registered-project `binding` is supplied
(byte-exact S4 pair, resolved by the server); any other model gets geometry-derived previews and explicit missing inputs.
"""

from collections import Counter, defaultdict
import hashlib
import json

from engine.activities import generate_activities
from engine.dependencies import infer
from engine.ifc_understanding import understand
from engine.knowledge_library import LIBRARY_VERSION
from engine.phase_graph import derive
from engine.phases import generate_phases
from engine.sequence import generate as generate_sequence
from engine.wbs import attach_activities, build_wbs

GENERATION_VERSION = "pmi-construction-generation/1"
QUALIFICATION = "untimed_preview_requires_engineering_review"


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def readiness(und, activities, edges_result, binding):
    """What is missing before anything TIMED could be considered. Timed scheduling is always blocked here."""
    missing = defaultdict(lambda: {"activities": 0, "types": set(), "description": ""})
    for a in activities:
        for item in a.get("required_inputs", []):
            if item.get("status") == "missing":
                m = missing[item["code"]]
                m["activities"] += 1
                m["types"].add(a["type"])
                m["description"] = item.get("description", "")
    rows = [{"code": c, "activities": v["activities"], "activity_types": sorted(v["types"]), "description": v["description"]}
            for c, v in sorted(missing.items())]
    statuses = Counter(e["status"] for e in edges_result["edges"])
    reasons = ["No durations, productivities or calendars are declared for the generated activities.",
               "Dependency relationships are rule-derived candidates until an engineer confirms them.",
               "D13 is active and all 88 engineering approvals are pending; real-project scheduling is not authorized."]
    if not binding:
        reasons.insert(0, "No qualified engineering evidence is attached to this model; only geometry-derived previews exist.")
    if und.get("unsupported"):
        reasons.append(f"{len(und['unsupported'])} element(s) are outside the supported reinforced-concrete scope and are not scheduled.")
    return {
        "untimed_preview_available": True,
        "timed_schedule_eligible": False,
        "timed_schedule_blocked_reasons": reasons,
        "missing_inputs": rows,
        "engineering_evidence_bound": bool(binding),
        "engineering_binding": {k: binding[k] for k in ("registered", "revision", "engineering_status") if k in binding} if binding else None,
        "dependency_status_counts": dict(statuses),
        "qualification_status": QUALIFICATION,
    }


def generate_from_ifc(path, name=None, binding=None):
    """Return {'data': full generation (without meshes), 'meshes': {gid: {vertices, faces}}}."""
    und = understand(path, name)
    meshes = {}
    for el in und["elements"]:
        mesh = (el.get("geometry") or {}).get("mesh")
        if mesh:
            meshes[el["global_id"]] = mesh
    slim = json.loads(canonical(und))                     # deep copy
    for el in slim["elements"]:
        (el.get("geometry") or {}).pop("mesh", None)

    phases = generate_phases(und)
    wbs = build_wbs(und, phases)
    activities = generate_activities(und, phases, wbs, binding)
    deps = infer(und, phases, activities, binding)
    phases = derive(phases, activities, deps["edges"])
    wbs = attach_activities(wbs, activities)
    sequence = generate_sequence(phases, activities, deps["edges"], und)
    ready = readiness(und, activities, deps, binding)

    sha = und["model"]["sha256"]
    data = {
        "binding": {
            "model_sha256": sha,
            "model_name": und["model"]["name"],
            "project": binding["registered"] if binding else "external",
            "revision": binding.get("revision") if binding else None,
            "rule_library_version": LIBRARY_VERSION,
            "generation_version": GENERATION_VERSION,
            "qualification_status": QUALIFICATION,
            "engineering_evidence_bound": bool(binding),
            "scope": "hypothetical_fixture_only",
            "real_project_eligible": False,
        },
        "model": und["model"],
        "storeys": und["storeys"],
        "elements": slim["elements"],
        "unsupported": und["unsupported"],
        "levels": und["levels"],
        "foundation_present": und["foundation_present"],
        "contacts": und["contacts"],
        "support_candidates": und["support_candidates"],
        "continuity": und["continuity"],
        "diagnostics": und.get("diagnostics", []),
        "phases": phases,
        "wbs": wbs,
        "activities": activities,
        "dependencies": deps,
        "sequence": sequence,
        "readiness": ready,
        "unresolved_relationships": deps.get("unresolved", []),
    }
    data["binding"]["output_sha256"] = hashlib.sha256(canonical({k: v for k, v in data.items() if k != "binding"}).encode()).hexdigest()
    return {"data": data, "meshes": meshes}
