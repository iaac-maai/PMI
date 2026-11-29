"""S2 Task 4 - validate Nandini's engineering configuration against the S1/S2 identifiers.

Drop the file at data/engineering/nandini_configuration.json. Until it exists the demo reports NOT_RECEIVED.
Whatever the file says, its values are displayed as HYPOTHETICAL / NOT_APPROVED; nothing is passed on.

Identifier fields searched (anywhere in the JSON): project_id / projectId, model_id / modelId,
version_id / versionId (or a "versions" mapping), pmi_element_id / pmi_id, application_id / applicationId.
"""
import json
from pathlib import Path

S2 = Path(__file__).resolve().parent.parent
CONFIG = S2 / "data" / "engineering" / "nandini_configuration.json"
KEYS = {"project": ("project_id", "projectId"), "model": ("model_id", "modelId"), "version": ("version_id", "versionId"),
        "element": ("pmi_element_id", "pmi_id", "PMI_ID"), "application": ("application_id", "applicationId")}


def collect(node, found):
    if isinstance(node, dict):
        for k, v in node.items():
            for kind, names in KEYS.items():
                if k in names and isinstance(v, str):
                    found[kind].add(v)
            if k == "versions" and isinstance(v, dict):
                for x in v.values():
                    if isinstance(x, str):
                        found["version"].add(x)
            collect(v, found)
    elif isinstance(node, list):
        for x in node:
            collect(x, found)
    return found


def validate(config, dataset):
    found = collect(config, {k: set() for k in KEYS})
    exp = {"project": {dataset["source"]["project_id"]}, "model": {dataset["source"]["model_id"]},
           "version": {v["version_id"] for v in dataset["versions"].values()},
           "element": {e["pmi_element_id"] for v in dataset["versions"].values() for e in v["elements"]},
           "application": {e["application_id"] for v in dataset["versions"].values() for e in v["elements"]}}
    checks = {}
    for kind in KEYS:
        if not found[kind]:
            checks[kind] = {"status": "ABSENT"}
        else:
            unknown = sorted(found[kind] - exp[kind])
            checks[kind] = {"status": "MATCH" if not unknown else "MISMATCH", "found": sorted(found[kind]),
                            "unknown": unknown, "missing": sorted(exp[kind] - found[kind]) if kind in ("element",) else []}
    ok = all(c["status"] != "MISMATCH" for c in checks.values()) and checks["project"]["status"] == "MATCH" \
        and checks["model"]["status"] == "MATCH" and checks["element"]["status"] == "MATCH"
    return {"identifiers_valid": ok, "checks": checks}


def report(dataset, path=CONFIG):
    if not path.exists():
        return {"status": "NOT_RECEIVED", "display": "HYPOTHETICAL_NOT_APPROVED",
                "message": f"Nandini's engineering configuration has not been provided "
                           f"({path.relative_to(S2).as_posix() if path.is_relative_to(S2) else path.name})."}
    config = json.loads(path.read_text(encoding="utf-8"))
    return {"status": "RECEIVED", "display": "HYPOTHETICAL_NOT_APPROVED", "file": path.name,
            "validation": validate(config, dataset), "configuration": config}
