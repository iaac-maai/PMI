"""One-off builder: runs the existing UNTIMED revision-impact engine on V1->V2 and V1->V3 and stores activity and dependency counts.

No durations, dates or resources are produced. Rerun only if the models or the engine change:  python -B build_graph_evidence.py"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

import geometry_evidence as ge
import impact_server
import project_memory as pm

HERE = Path(__file__).resolve().parent
OUT = HERE / "evidence_models" / "graph_evidence.json"


def summarise(data, side):
    generation = data["generations"][side]["generation"]
    activities = generation["activities"]
    graph = generation.get("dependencies") or {}
    edges = graph if isinstance(graph, list) else next((graph[k] for k in ("edges", "dependencies", "rows", "records") if isinstance(graph.get(k), list)), None)
    kind = lambda a: str(a.get("activity_type") or a.get("type") or a.get("operation") or a.get("kind") or "unclassified")  # noqa: E731
    return {"activities": len(activities), "dependencies": None if edges is None else len(edges), "activities_by_type": dict(sorted(Counter(map(kind, activities)).items())),
            "activity_keys": sorted(activities[0]) if activities else [], "dependency_container": sorted(graph) if isinstance(graph, dict) else "list",
            "generation_keys": sorted(generation), "dependency_keys": sorted(edges[0]) if edges else []}


def main():
    result = {"note": "Untimed activity graph from the existing autonomous generation and impact rules. Not a programme.", "pairs": {}}
    for target in ("V2", "V3"):
        with tempfile.TemporaryDirectory() as work:
            paths = []
            for version in ("V1", target):
                path = Path(work) / ge.MODELS[version]["file"]
                shutil.copyfile(ge.MODEL_DIR / ge.MODELS[version]["file"], path)
                paths.append(path)
            digests = [sha256(p.read_bytes()).hexdigest() for p in paths]
            response = impact_server.compute(paths, [p.name for p in paths], digests, os.urandom(16).hex(), os.urandom(16).hex())
        payload = response[0] if isinstance(response, (list, tuple)) else response
        data = payload["data"]
        counts = data.get("counts") or {}
        # impact rows name their side; count dependencies of the revised graph that touch an affected activity
        affected = {aid for row in data.get("impacts", []) if row["revision"] != "original" for aid in row["activity_ids"]}
        edges = data["generations"]["revised"]["generation"]["dependencies"]["edges"]
        changes = data.get("graph_changes", {}).get("dependencies", {})
        result["pairs"][f"V1:{target}"] = {
            "dependency_changes": {k: len(v) for k, v in changes.items() if isinstance(v, (list, dict))},
            "dependencies_touching_affected_activities": sum(1 for e in edges if {e["predecessor"], e["successor"]} & affected),
            "model_sha256": digests, "rule_version": data.get("rule_version"), "baseline": summarise(data, "baseline"), "revised": summarise(data, "revised"),
            "affected_activities": counts.get("unique_affected_activities"), "counts": counts,
            "phases_affected": [p.get("name") or p.get("id") for p in data.get("phases", []) if p.get("status") != "NO_IDENTIFIED_IMPACT"],
            "data_keys": sorted(data), "engine_fingerprint": pm.engine_fingerprint() if hasattr(pm, "engine_fingerprint") else None}
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    for key, pair in result["pairs"].items():
        print(key, pair["affected_activities"], pair["dependency_changes"], pair["dependencies_touching_affected_activities"],
              pair["baseline"]["activities"], pair["baseline"]["dependencies"], pair["revised"]["activities"], pair["revised"]["dependencies"])


if __name__ == "__main__":
    main()
