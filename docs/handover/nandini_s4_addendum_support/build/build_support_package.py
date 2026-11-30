"""Build Nandini's S4 engineering-addendum support package from pinned repository evidence.

Run from the repository root with the IFC environment:

    .venv/Scripts/python.exe -B docs/handover/nandini_s4_addendum_support/build/build_support_package.py registers
    .venv/Scripts/python.exe -B docs/handover/nandini_s4_addendum_support/build/build_support_package.py dryrun
    .venv/Scripts/python.exe -B docs/handover/nandini_s4_addendum_support/build/build_support_package.py finalize

The builder reads only. It never edits the base candidates, the contracts, the workbook or the IFC sources.
The dry run applies an illustrative response to a detached in-memory copy of the pinned candidates.
"""

import csv
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from pmi_core.construction.engineering_addendum import VERSION, apply_addendum, document_digest  # noqa: E402

PACKAGE = ROOT / "docs/handover/nandini_s4_addendum_support"
OUT_DIR = ROOT / "outputs/nandini_s4_addendum_support"
ZIP_NAME = "PMI_S4_addendum_support_package_20261130.zip"
BASE = ROOT / "outputs/pmi_s4_v5_phase2/intake_report.json"
BASE_SHA256 = "20f74a9d766261223bd350d1ca8b36d49b532913d3280ad6f1de2b46c1826d96"
CROSSWALK = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/reports/S4_Identity_Crosswalk.csv"
CONTRACTS = ("docs/contracts/s4_engineering_addendum_response.md",
             "docs/contracts/s4_engineering_addendum_response_template.json",
             "docs/contracts/s4_engineering_addendum_template.json")
LINK_KEYS = ("predecessor_global_id", "predecessor_event", "successor_global_id", "successor_event")

# Joint_Treatment rows of the v5 workbook (sha256 26d4bf43...). Each row names which side is cast later.
JOINT_TREATMENT = {
    ("BEAM", "SLAB", "horizontal"): ("Beam top / slab soffit", "Joint_Treatment!A2:E2", "SLAB"),
    ("COL", "SLAB", "horizontal"): ("Column top / slab", "Joint_Treatment!A3:E3", "SLAB"),
    ("BEAM", "COL", "vertical"): ("Beam end / column face", "Joint_Treatment!A4:E4", "BEAM"),
    ("COL", "SLAB", "vertical"): ("V2 cap inner face / slab edge", "Joint_Treatment!A5:E5", "SLAB"),
}
ROLE_MEANING = {
    "support": "Declared support: the predecessor must be RELEASEd before the supported element's FORM starts.",
    "resource_retention": "Declared retention: beam soffit forms and props stay until the slab STRIP finishes.",
    "stop_end_removal": "V2 only: column STRIP (including removal of its bundled temporary stop-end) "
                        "finishes before slab FORM starts.",
}


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def load_base():
    data = BASE.read_bytes()
    if sha256(data).hexdigest() != BASE_SHA256:
        raise SystemExit("Pinned base candidate report digest mismatch")
    return json.loads(data)


def crosswalk():
    rows = list(csv.DictReader(io.StringIO(CROSSWALK.read_text(encoding="utf-8-sig"))))
    table = {}
    for row in rows:
        table[(row["version_label"], row["ifc_global_id_computational"])] = row
    return table


def element_info(base, version, ids):
    section = base["candidates"][version]["configuration"]["versions"][version]
    storeys = {s["storey_global_id"]: s["name"] for s in section["storeys"]}
    info = {}
    for gid, element in section["elements"].items():
        row = ids[(version, gid)]
        info[gid] = {"pmi_id": row["pmi_element_id"], "family": element["family"],
                     "ifc_class": row["ifc_entity_class"], "storey": storeys[element["storey_global_id"]]}
    return info


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, document):
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def joint_rows(base, version, info):
    candidate = base["candidates"][version]
    intake = candidate["intake"]
    section = candidate["configuration"]["versions"][version]
    links = intake["dependency_candidates"]
    contacts = section["contact_evidence"]
    records = []
    for row in intake["joint_preparation"]["interfaces"]:
        a, b = row["element_global_ids"]
        pair = {a, b}
        families = tuple(sorted((info[a]["family"], info[b]["family"])))
        mapped = JOINT_TREATMENT.get((*families, row["orientation"]))
        horizontal = row["orientation"] == "horizontal"
        contact = [(i, c) for i, c in enumerate(contacts) if {c["element_a"], c["element_b"]} == pair
                   and c["plane"].startswith("Z") == horizontal
                   and abs(c["area_m2"] - row["quantity"]["value"]) < 1e-9]
        later = None
        if mapped:
            later = next(g for g in (a, b) if info[g]["family"] == mapped[2])
        related = [l for l in links if {l["predecessor_global_id"], l["successor_global_id"]} == pair]
        prov = row["provenance"]
        records.append({
            "version": version,
            "interface_id": row["interface_id"],
            "orientation": row["orientation"],
            "element_a_global_id": a, "element_a_pmi_id": info[a]["pmi_id"],
            "element_a_family": info[a]["family"], "element_a_storey": info[a]["storey"],
            "element_b_global_id": b, "element_b_pmi_id": info[b]["pmi_id"],
            "element_b_family": info[b]["family"], "element_b_storey": info[b]["storey"],
            "interface_type_v5": mapped[0] if mapped else "UNMAPPED",
            "area_value": row["quantity"]["value"], "area_unit": row["quantity"]["unit"],
            "source_contact_ref": ";".join(f"contact_evidence[{i}] plane {c['plane']} area {c['area_m2']} m2"
                                           for i, c in contact) or "NONE_FOUND",
            "contact_binding": "UNIQUE" if len(contact) == 1 else
            ("AMBIGUOUS: candidate records no plane; equal-area faces of the same pair" if contact else "NONE"),
            "contact_is_geometric_only": ";".join(str(c["geometric_contact_only"]).lower() for _, c in contact),
            "contact_status": ";".join(c["status"] for _, c in contact),
            "requirement_source": row["requirement_source"],
            "requirement_evidence_ref": prov["evidence_ref"],
            "joint_treatment_row": mapped[1] if mapped else "",
            "workbook_indicated_cast_later_pmi_id": info[later]["pmi_id"] if later else "",
            "workbook_indicated_cast_later_global_id": later or "",
            "owner_element_global_id": row.get("owner_element_global_id") or "",
            "owner_status": "UNDECLARED: declare owner_element_global_id = the 'before' element",
            "bounding_after_endpoint": "" if row["dependencies"] is None else json.dumps(row["dependencies"]["after"]),
            "bounding_before_endpoint": "" if row["dependencies"] is None else json.dumps(row["dependencies"]["before"]),
            "allowed_after_events": "POUR|RELEASE|STRIP (earlier-cast element)",
            "allowed_before_events": "FORM|POUR (later-cast element = owner)",
            "preparation_activity": "JOINT-PREPARATION in owner package (created only when the row is complete)",
            "inspection_activity": "JOINT-INSPECTION in owner package, after preparation, before the 'before' event",
            "method": row["method"] or "", "effort": "" if row["effort"] is None else json.dumps(row["effort"]),
            "inspection": "" if row["inspection"] is None else json.dumps(row["inspection"]),
            "related_dependency_candidates": ";".join(
                f"{info[l['predecessor_global_id']]['pmi_id']}:{l['predecessor_event']}->"
                f"{info[l['successor_global_id']]['pmi_id']}:{l['successor_event']} ({l['role']})" for l in related),
            "engineering_applicability": "DECLARED_REQUIREMENT (v5 Joint_Treatment) - geometric contact alone is not a joint",
            "confirmation_status": "INCOMPLETE: method, effort, inspection, dependencies, owner and resources undeclared",
            "declared_by": prov["declared_by"], "declared_on": prov["declared_on"],
            "input_state": prov["input_state"], "approval_state": prov["approval_state"],
        })
    return records


def link_rows(base, version, info):
    rows = []
    for link in base["candidates"][version]["intake"]["dependency_candidates"]:
        prov = link["provenance"]
        proposed = link.get("proposed_lag") or {}
        p, s = link["predecessor_global_id"], link["successor_global_id"]
        rows.append({
            "version": version,
            "link_key": "|".join(link[k] for k in LINK_KEYS),
            "predecessor_global_id": p, "predecessor_pmi_id": info[p]["pmi_id"],
            "predecessor_event": link["predecessor_event"],
            "successor_global_id": s, "successor_pmi_id": info[s]["pmi_id"],
            "successor_event": link["successor_event"],
            "relation": link["relation"],
            "timing_semantics": f"{link['predecessor_event']} finish -> {link['successor_event']} start (FS)",
            "role": link["role"], "role_meaning": ROLE_MEANING[link["role"]],
            "v2_only_stop_end_link": str(link["role"] == "stop_end_removal").lower(),
            "lag_minutes": "" if link["lag_minutes"] is None else link["lag_minutes"],
            "lag_basis": link["lag_basis"] or "",
            "lag_unit": "min",
            "calendar_basis": "elapsed = continuous clock minutes; working = minutes inside the hypothetical "
                              "Europe/Madrid MON-FRI 08:00-16:00 calendar (positive working lags are refused "
                              "by the current production path)",
            "proposed_lag_minutes": proposed.get("lag_minutes", ""),
            "proposed_lag_basis": proposed.get("lag_basis", ""),
            "proposed_lag_status": proposed.get("status", ""),
            "proposed_lag_by": proposed.get("provenance", {}).get("declared_by", ""),
            "confirmation_status": "UNCONFIRMED (no confirmed_declaration)",
            "declared_by": prov["declared_by"], "declared_on": prov["declared_on"],
            "evidence_ref": prov["evidence_ref"], "approval_ids": ";".join(prov.get("approval_ids", [])),
            "input_state": prov["input_state"], "approval_state": prov["approval_state"],
        })
    return rows


def registers():
    base = load_base()
    ids = crosswalk()
    summary = {}
    for version in ("V1", "V2"):
        info = element_info(base, version, ids)
        joints = joint_rows(base, version, info)
        links = link_rows(base, version, info)
        meta = {"source": "outputs/pmi_s4_v5_phase2/intake_report.json", "source_sha256": BASE_SHA256,
                "version": version,
                "candidate_sha256": document_digest(base["candidates"][version]["configuration"]),
                "ifc_source_sha256": base["candidates"][version]["configuration"]["versions"][version]["source_sha256"],
                "workbook_sha256": base["workbook_sha256"],
                "scope": "hypothetical_fixture_only", "real_project_eligible": False,
                "execution_authorized": False, "approval_state": "PENDING"}
        write_csv(PACKAGE / f"joint_interfaces_{version}.csv", joints)
        write_json(PACKAGE / f"joint_interfaces_{version}.json", {**meta, "count": len(joints), "interfaces": joints})
        write_csv(PACKAGE / f"dependency_links_{version}.csv", links)
        write_json(PACKAGE / f"dependency_links_{version}.json", {**meta, "count": len(links), "links": links})
        summary[version] = {"interfaces": len(joints), "links": len(links),
                            "stop_end_links": sum(r["v2_only_stop_end_link"] == "true" for r in links),
                            "unmapped_interfaces": [r["interface_id"] for r in joints if r["interface_type_v5"] == "UNMAPPED"],
                            "contact_ambiguous": [r["interface_id"] for r in joints if r["source_contact_ref"].count(";")]}
    pinned = PACKAGE / "pinned_contracts"
    pinned.mkdir(exist_ok=True)
    for relative in CONTRACTS:
        target = pinned / Path(relative).name
        shutil.copyfile(ROOT / relative, target)
        if sha(target) != sha(ROOT / relative):
            raise SystemExit(f"Contract copy differs: {relative}")
    print(json.dumps(summary, indent=2))


def _prov(evidence):
    return {"declared_by": "PMI importer dry run (illustrative; not an engineering declaration)",
            "declared_on": "2026-11-30", "evidence_ref": evidence,
            "input_state": "hypothetical_fixture", "approval_state": "PENDING", "approval_ids": []}


def dry_run_response(base):
    example = json.loads((PACKAGE / "concrete_specification_example.json").read_text(encoding="utf-8"))
    bindings = {v: {"source_sha256": row["configuration"]["versions"][v]["source_sha256"],
                    "candidate_sha256": document_digest(row["configuration"])}
                for v, row in sorted(base["candidates"].items())}
    spec_id = example["value"]["specification_id"]
    stop_end = [{k: l[k] for k in LINK_KEYS} for l in base["candidates"]["V2"]["intake"]["dependency_candidates"]
                if l["role"] == "stop_end_removal"]
    supply = {"value": {"state": "UNCONSTRAINED"},
              "provenance": _prov("Dry run of Nandini's proposed software-test hypothesis; not a supplier fact")}
    return {
        "contract_version": VERSION, "workbook_sha256": base["workbook_sha256"], "bindings": bindings,
        "shared_specification": example,
        "element_declarations": [{"versions": ["V1", "V2"], "selector": {"family": family},
                                  "fields": {"specification_id": spec_id},
                                  "provenance": _prov("Dry run: specification applicability by family")}
                                 for family in ("COL", "BEAM", "SLAB")],
        "links": {}, "joints": {},
        "operating_inputs": {v: {"supply": supply, "staged_supply": None, "curing_conditions": None,
                                 "release_criterion": None} for v in ("V1", "V2")},
        "link_rules": [{"targets": {"V2": stop_end},
                        "fields": {"lag_minutes": 0, "lag_basis": "elapsed"},
                        "provenance": _prov("Dry run of Nandini's proposed zero additional elapsed minutes after "
                                            "completed stop-end removal; Release_vs_Strip!A8:E8")}],
    }


def _refused(base, response, mutate):
    attempt = deepcopy(response)
    mutate(attempt)
    try:
        apply_addendum(base, attempt)
    except ValueError as error:
        return {"refused": True, "message": str(error)}
    return {"refused": False, "message": "ACCEPTED (unexpected)"}


def dry_run():
    base = load_base()
    pristine = deepcopy(base)
    response = dry_run_response(base)
    result = apply_addendum(base, response)
    if base != pristine or sha(BASE) != BASE_SHA256:
        raise SystemExit("Base candidates changed during the dry run")
    blockers = {}
    for version, candidate in sorted(result["candidates"].items()):
        before = {(b["code"]) for b in pristine["candidates"][version]["assessment"]["blockers"]} \
            if "blockers" in pristine["candidates"][version]["assessment"] else None
        after = candidate["assessment"].get("blockers", [])
        codes = {}
        for row in after:
            codes[row["code"]] = codes.get(row["code"], 0) + 1
        added = candidate["intake"]["accepted_addendum_inputs"]
        blockers[version] = {
            "core_blocker_codes_after": codes,
            "accepted_operating_inputs": sorted(k for k in ("curing_conditions", "release_criterion", "supply",
                                                             "staged_supply") if k in added),
            "missing_operating_inputs": sorted({"curing_conditions", "release_criterion", "supply",
                                                "staged_supply"} - added.keys()),
            "confirmed_links": sum(1 for l in candidate["intake"]["dependency_candidates"]
                                   if l.get("confirmed_declaration")),
            "unconfirmed_links": sum(1 for l in candidate["intake"]["dependency_candidates"]
                                     if not l.get("confirmed_declaration")),
            "execution_authorized": candidate["execution_authorized"],
        }
    v2_links = base["candidates"]["V2"]["intake"]["dependency_candidates"]
    unknown = {k: v2_links[0][k] for k in LINK_KEYS}
    unknown["successor_event"] = "POUR"
    negatives = {
        "ha25_catalogue_code": _refused(base, response, lambda r: r["shared_specification"]["value"]
                                        ["catalogue_selection"]["value"].__setitem__("COL", "05HHP00003")),
        "unknown_link_identity": _refused(base, response, lambda r: r["links"].__setitem__(
            "V2", [{**unknown, "lag_minutes": 0, "lag_basis": "elapsed", "provenance": _prov("negative")}])),
        "zero_hour_inspection_duration": _refused(base, response, lambda r: r["element_declarations"].append(
            {"versions": ["V1"], "selector": {"family": "COL"},
             "fields": {"inspection": {"duration": {"value": 0, "unit": "h"}}}, "provenance": _prov("negative")})),
        "unconstrained_supply_with_throughput": _refused(base, response, lambda r: r["operating_inputs"]["V1"]
                                                         .__setitem__("supply", {"value": {"state": "UNCONSTRAINED",
                                                                      "throughput": {"value": 5, "unit": "m3/h"}},
                                                                                 "provenance": _prov("negative")})),
        "strip_productivity_wrong_unit": _refused(base, response, lambda r: r["element_declarations"].append(
            {"versions": ["V1"], "selector": {"family": "COL"},
             "fields": {"strip": {"productivity": {"value": 5, "unit": "m2/h"}}}, "provenance": _prov("negative")})),
        "approved_state_in_provenance": _refused(base, response, lambda r: r["shared_specification"]["provenance"]
                                                 .__setitem__("approval_state", "APPROVED")),
        "candidate_digest_mismatch": _refused(base, response, lambda r: r["bindings"]["V1"]
                                              .__setitem__("candidate_sha256", "0" * 64)),
    }
    from pmi_core.construction import engineering_addendum as importer
    provenance_checks = {}
    examples = json.loads((PACKAGE / "provenance_example.json").read_text(encoding="utf-8"))["examples"]
    for name, example in examples.items():
        try:
            importer._provenance(example)
            provenance_checks[name] = "ACCEPTED"
        except ValueError as error:
            provenance_checks[name] = f"REFUSED: {error}"
    # Structural probe only: the contract accepts a STRIP productivity object with these keys and unit.
    # The value 1 is a type probe, not a productivity; no S4 duration is derived anywhere in this builder.
    probe = deepcopy(response)
    probe["element_declarations"].append(
        {"versions": ["V2"], "selector": {"family": "COL"},
         "fields": {"strip": {"productivity": {"value": 1, "unit": "m2/crew_h", "area_basis": "standard_and_bundled",
                                               "crew_pool_id": "HYP-FORM"}}},
         "provenance": _prov("Type probe only")})
    probed = apply_addendum(base, probe)
    strip_probe = {"accepted": True, "stored_at": "intake.accepted_addendum_inputs.strip_productivity.<GlobalId>",
                   "stored_keys": sorted(next(iter(probed["candidates"]["V2"]["intake"]["accepted_addendum_inputs"]
                                                   ["strip_productivity"].values())))}
    if base != pristine:
        raise SystemExit("Base candidates changed during the probe")
    report = {
        "purpose": "Importer dry run on a detached in-memory copy; no candidate file was written or changed.",
        "provenance_examples": provenance_checks, "strip_productivity_type_probe": strip_probe,
        "importer": "pmi_core.construction.engineering_addendum.apply_addendum",
        "importer_sha256_lf": sha256((ROOT / "pmi_core/construction/engineering_addendum.py")
                                     .read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "base_report_sha256": BASE_SHA256, "base_unchanged": True,
        "response_sha256": document_digest(response), "ledger_changes": len(result["changes"]),
        "ledger_paths": [f"{c['version']}:{c['path']}" for c in result["changes"]],
        "per_version": blockers, "negative_controls": negatives,
        "real_project_eligible": result["real_project_eligible"],
        "execution_authorized": result["execution_authorized"],
    }
    folder = PACKAGE / "importer_dry_run"
    folder.mkdir(exist_ok=True)
    write_json(folder / "dry_run_response_NOT_A_DECLARATION.json", response)
    write_json(folder / "dry_run_result.json", report)
    print(json.dumps({k: report[k] for k in ("ledger_changes", "per_version", "negative_controls")}, indent=2))


def finalize():
    files = sorted(p for p in PACKAGE.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256"
                   and "__pycache__" not in p.parts)
    lines = [f"{sha(p)}  {p.relative_to(PACKAGE).as_posix()}" for p in files]
    (PACKAGE / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUT_DIR / ZIP_NAME
    if target.exists():
        raise SystemExit(f"Refusing to overwrite {target}")
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in files + [PACKAGE / "MANIFEST.sha256"]:
            info = zipfile.ZipInfo("nandini_s4_addendum_support/" + path.relative_to(PACKAGE).as_posix(),
                                   date_time=(2026, 11, 30, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    print(target, sha(target), len(files) + 1)


if __name__ == "__main__":
    {"registers": registers, "dryrun": dry_run, "finalize": finalize}[sys.argv[1]]()
