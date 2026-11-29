"""A5 read-only contract probes against the Stage 5.4B optimizer at d05e284.

Runs inside an isolated scratch snapshot. Mutates only in-memory copies of the
frozen R0 controlled fixture. Creates no durations, costs or approvals: probes
that would need them stop at the validator before any value is consumed.
"""
import copy, json, sys
from pathlib import Path

snapshot, a3_path, out = map(Path, sys.argv[1:4])
sys.path.insert(0, str(snapshot))
from research.implementation.stage5_4b.fixtures import frozen_r0, approvals
from research.implementation.stage5_4b.controlled_metadata import registry as controlled_registry
from pmi_core.optimization import engine
from pmi_core.optimization.registry import ControlledRegistry
from pmi_core.schedule_result import schedule_result

a3 = json.loads(a3_path.read_text(encoding="utf-8"))
v1 = a3["versions"]["V1"]["work_packages"]
reg = controlled_registry()
base = frozen_r0(5)
records = []

def run(probe_id, purpose, problem, expect, registry=reg, time_limit=30.0):
    result = engine.solve(problem, registry=registry, time_limit=time_limit)
    got = result.get("status"), (result.get("diagnostic") or {}).get("code")
    ok = (got[0] == expect[0]) and (expect[1] is None or got[1] == expect[1])
    records.append({"probe_id": probe_id, "purpose": purpose, "expected_status": expect[0],
                    "expected_code": expect[1], "observed_status": got[0], "observed_code": got[1],
                    "message": (result.get("diagnostic") or {}).get("message"),
                    "as_expected": ok})
    return result

# P00 positive control: unchanged frozen R0 (IFC-derived controlled fixture).
positive = run("P00", "Positive control: frozen R0 5-minute fixture solves unchanged", copy.deepcopy(base), ("OPTIMAL", None))
records[-1]["objective_minutes"] = positive.get("objective_minutes")
records[-1]["echoed_activity_fields"] = sorted(positive["activities"][0])

p = copy.deepcopy(base); p["scope"] = "real_project"
run("P01", "Real-project scope is refused (A3 IFCs are a real-model handover)", p, ("MODEL_INVALID", "MODEL_INVALID"))

for pid, field, value in (("P02", "work_package_id", v1[0]["work_package_id"]),
                          ("P03", "ifc_global_ids", v1[0]["verified_ifc_facts"]["element_global_ids"]),
                          ("P04", "membership_fingerprint", v1[0]["membership_fingerprint"])):
    p = copy.deepcopy(base); p["activities"][0][field] = value
    run(pid, f"A3 field '{field}' on a normalized activity", p, ("MODEL_INVALID", "UNSUPPORTED_CONSTRAINT"))

p = copy.deepcopy(base); p["source_ifc_sha256"] = a3["inputs"]["V1"]
run("P05", "Top-level 'source_ifc_sha256' on the normalized problem", p, ("MODEL_INVALID", "UNSUPPORTED_CONSTRAINT"))

p = copy.deepcopy(base); p["activities"][0]["input_state"] = "engineer_approved"
run("P06", "Activity input_state 'engineer_approved' (no verification path exists)", p, ("MODEL_INVALID", "UNVERIFIED_APPROVAL"))

p = copy.deepcopy(base); p["activities"][0]["input_state"] = "user_provided_project"; p["activities"][0].pop("evidence_ref", None)
run("P07", "Activity 'user_provided_project' without evidence_ref", p, ("MODEL_INVALID", "MISSING_INPUT"))

p = copy.deepcopy(base); p["dependencies"][0]["relation"] = "SS"
run("P08", "Start-to-start dependency relation", p, ("MODEL_INVALID", "UNSUPPORTED_RELATION"))

p = copy.deepcopy(base); p["activities"][0].pop("duration_minutes")
run("P09", "Activity without duration_minutes", p, ("MODEL_INVALID", "MISSING_INPUT"))

rows = approvals(); rows[0] = {**rows[0], "status": "APPROVED"}
run("P10", "Registry holding one APPROVED engineering decision", copy.deepcopy(base),
    ("MODEL_INVALID", "UNVERIFIED_APPROVAL"), registry=ControlledRegistry(pending_approvals=tuple(rows)))

# P11a: reference_id is the fixture-exception alias key in R0 (controlled_metadata.fixture_metadata_allowed).
p = copy.deepcopy(base)
for task, wp in zip(p["activities"], v1):
    task["reference_id"] = wp["work_package_id"]
run("P11a", "A3 package id written to reference_id on R0 (fixture exceptions bind reference_id aliases)", p,
    ("MODEL_INVALID", "UNVERIFIED_FIXTURE_EXCEPTION"))

# P11: A3 identity carried in evidence_ref (supported string field) - no scheduler change.
p = copy.deepcopy(base); tag = {}
for task, wp in zip(p["activities"], v1):
    task["evidence_ref"] = f"A3:{wp['work_package_id']}@{wp['membership_fingerprint']}"
    tag[task["id"]] = task["evidence_ref"]
res = run("P11", "A3 package id/fingerprint in evidence_ref (supported string field) on R0", p, ("OPTIMAL", None))
echoed = {a["id"]: a.get("evidence_ref") for a in res.get("activities", [])}
records[-1]["identity_round_trip"] = all(echoed.get(k) == v for k, v in tag.items())
records[-1]["tagged_activities"] = len(tag); records[-1]["r0_activities"] = len(p["activities"])
records[-1]["objective_minutes"] = res.get("objective_minutes")
records[-1]["objective_unchanged"] = res.get("objective_minutes") == positive.get("objective_minutes")
joined = schedule_result(optimized=res, baseline={"packages": [v1[0]], "source_sha256": a3["inputs"]["V1"],
                                                  "model_version_id": "A3:V1"},
                         activity_metadata={k: {"package_id": v.split("@")[0][3:]} for k, v in tag.items()})
records[-1]["schedule_result_package_passthrough_verbatim"] = joined["work_packages"][0] == v1[0]
records[-1]["schedule_result_source_ifc_sha256"] = joined["source_ifc_sha256"]
records[-1]["schedule_result_work_package_id_joined"] = all(a["work_package_id"] for a in joined["activities"] if a["activity_id"] in tag)
records[-1]["schedule_result_ifc_global_id_is_scalar"] = all(not isinstance(a["ifc_global_id"], list) for a in joined["activities"])
records[-1]["schedule_result_evidence_ref_kept"] = all((a["evidence_ref"] or "").startswith("A3:") for a in joined["activities"] if a["activity_id"] in tag)
records[-1]["real_project_eligible"] = joined["real_project_eligible"]

# P11b: reference_id carries A3 identity on a controlled reference case without fixture exceptions.
from research.implementation.stage5_4b.fixtures import reference_cases, normalize_reference
def _candidates():
    for key, case in sorted(reference_cases().items()):
        if key.startswith("R0"):
            continue
        try:
            problem = normalize_reference(case)
        except ValueError:
            continue
        if not problem.get("fixture_exceptions") and engine.solve(copy.deepcopy(problem), registry=reg, time_limit=10.0)["status"] == "OPTIMAL":
            yield key, problem
small_key, small = next(_candidates())
ref_case = copy.deepcopy(small)
for task, wp in zip(ref_case["activities"], v1):
    task["reference_id"] = wp["work_package_id"]
res = run("P11b", "A3 package id in reference_id on a reference case without fixture exceptions", ref_case, ("OPTIMAL", None))
records[-1]["reference_case"] = small_key
records[-1]["identity_round_trip"] = all(a.get("reference_id", "").startswith("A3-WP-") for a in res.get("activities", [])[:len(v1)])

# P12: nine A3 packages as activities, no durations supplied (A3 provides none).
p = copy.deepcopy(base)
p["activities"] = [{"id": wp["work_package_id"], "reference_id": wp["work_package_id"], "kind": "productive",
                    "resources": {}, "input_state": "hypothetical_fixture"} for wp in v1]
p["dependencies"] = []; p["fixture_exceptions"] = []; p.pop("cost", None); p.pop("cpm_baseline_minutes", None)
run("P12", "Nine A3 packages as activity IDs with only A3-supplied data (no durations, resources, dependencies)", p, ("MODEL_INVALID", "MISSING_INPUT"))

# P13: A3/A4 engineering assumption IDs as pending approvals (registry is fixed at 88 Stage 5.x approvals).
p = copy.deepcopy(base); p["activities"][0]["pending_approval_ids"] = list(p["activities"][0].get("pending_approval_ids", [])) + ["EA-01"]
run("P13", "A3 engineering assumption ID (EA-01) listed as a pending approval on an activity", p, ("MODEL_INVALID", "UNVERIFIED_APPROVAL"))

out.write_text(json.dumps({"snapshot_commit": "d05e284b2bcdb61dd0dd455c0925d20fe1288504", "probes": records}, indent=2) + "\n", encoding="utf-8")
for r in records:
    print(r["probe_id"], "OK " if r["as_expected"] else "UNEXPECTED", r["observed_status"], r["observed_code"], "|", (r["message"] or "")[:110])
print({k: v for k, v in next(r for r in records if r["probe_id"] == "P11").items() if k.startswith(("identity", "objective_unch", "schedule_result", "real"))})
