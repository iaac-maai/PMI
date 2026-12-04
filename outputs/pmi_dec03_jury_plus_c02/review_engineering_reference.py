"""Compare Nandini's checked reference with the three preserved S4 diagnostics."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
CLAUDE = OUT / "pmi_autonomous_construction_20261202/engineering_validation_export/autonomous"
PRODUCTION = OUT / "dec03_codex_recovery_20261201/followup_v2/support_edge_inventory.json"
ISOLATED = OUT / "pmi_integrated_development_20261202/engineering/dependency_preview.json"
GRAPH = "02_EXPECTED_DEPENDENCY_GRAPH.json"
CASES = "04_ENGINEERING_ACCEPTANCE_CASES.md"


def load_reference(path):
    with ZipFile(path) as archive:
        failing_member = archive.testzip()
        if failing_member:
            raise ValueError(f"Reference ZIP CRC failed for {failing_member}.")
        manifest_path = next(name for name in archive.namelist() if name.endswith("/SHA256_MANIFEST.txt"))
        prefix = manifest_path.rsplit("/", 1)[0] + "/"
        manifest = {name.strip(): digest for digest, name in
                    (row.split(None, 1) for row in archive.read(manifest_path).decode("utf-8-sig").splitlines() if row.strip())}
        for name, digest in manifest.items():
            if sha256(archive.read(prefix + name)).hexdigest() != digest:
                raise ValueError(f"Reference member digest failed for {name}.")
        if not {GRAPH, CASES} <= manifest.keys():
            raise ValueError("The expected graph and acceptance cases must both be fingerprinted.")
        expected = json.loads(archive.read(prefix + GRAPH))
    return expected, manifest


def compare(reference, manifest):
    production = {x["version"]: x for x in json.loads(PRODUCTION.read_bytes())["results"]}
    isolated = json.loads(ISOLATED.read_bytes())["versions"]
    cases = {node["interface_id"]: node for node in reference["joint_classification"]}
    versions = {}
    for version in ("V1", "V2"):
        source = json.loads((CLAUDE / version / "14_interface_predicate_comparison.json").read_bytes())
        generation = json.loads((CLAUDE / version / "99_full_generation_output_unflattened.json").read_bytes())
        generated_edges = {(row["predecessor"], row["successor"]) for row in generation["dependencies"]["edges"]}
        actual = {row["interface_id"]: row for row in source["interfaces"]}
        isolated_joint = {row["interface_id"]: row for row in isolated[version]["joint_obligations"]}
        a = {row["interface_id"]: row for row in production[version]["comparison"]}
        b = {row["interface_id"]: row for row in isolated[version]["horizontal_reachability"]}
        nodes = {row["id"]: row for row in reference["nodes"] if row["version"] == version}
        edges = [row for row in reference["edges"] if row["version"] == version]
        expected_ids = {row["interface_id"] for row in reference["interfaces"] if row["version"] == version}
        if expected_ids != actual.keys() or expected_ids != isolated_joint.keys():
            raise ValueError(f"Interface evidence is missing or mismatched in {version}.")
        rows = []
        for interface_id in sorted(expected_ids):
            row = actual[interface_id]
            needed = [edge for edge in edges if edge.get("interface_id") == interface_id]
            join = [nodes[f"{interface_id}:{kind}"] for kind in ("JOINT_PREPARATION", "JOINT_INSPECTION")]
            owner = join[0]["element"]
            pred, succ = (f"{version}:{bound.replace('.', ':')}" for bound in cases[interface_id]["declared"].split(" -> "))
            chain = list(zip([pred, join[0]["id"], join[1]["id"]], [join[0]["id"], join[1]["id"], succ], strict=True))
            if ({(edge["pred"], edge["succ"]) for edge in needed} != set(chain) or len(needed) != 3
                    or join[1]["element"] != owner or succ.split(":")[1] != owner):
                raise ValueError(f"Reference interface {interface_id} does not bind the required chain and owner.")
            generated_ops = {kind: [op["id"] for op in generation["activities"] if op["type"] == kind and
                                    (op.get("interface") or {}).get("interface_id") == interface_id]
                             for kind in ("JOINT_PREP", "JOINT_INSPECT")}
            explicit = any({(row["predecessor_activity"], prepare), (prepare, inspect),
                            (inspect, row["successor_activity"])} <= generated_edges
                           for prepare in generated_ops["JOINT_PREP"] for inspect in generated_ops["JOINT_INSPECT"])
            rows.append({
                "interface_id": interface_id, "orientation": cases[interface_id]["orientation"],
                "expected_bound": cases[interface_id]["declared"], "expected_joint_nodes": join,
                "expected_joint_edges": needed, "expected_bound_implied_without_joints": cases[interface_id]["implied_without_joint_nodes"],
                "production_untimed_horizontal": a.get(interface_id), "isolated_preview_horizontal": b.get(interface_id),
                "isolated_symbolic_obligation": isolated_joint[interface_id], "autonomous_predicates": row,
                "autonomous_pair_chain_has_unique_declared_interface": bool(row["P5a_complete_chain_strict_direct_edges"] and
                    not row["element_pair_shared_with_declared_interfaces"]),
                "autonomous_explicit_interface_id_chain_verified": explicit,
            })
        versions[version] = {
            "expected_nodes": len(nodes), "expected_edges": len(edges),
            "expected_edge_classes": dict(Counter(edge["relation_class"] for edge in edges)),
            "production": {"package_local_edges": len(production[version]["qualification_package_dependencies"]),
                           "untimed_lifecycle_edges": len(production[version]["untimed_lifecycle_edges"]),
                           "cross_element_events": len(production[version]["qualification_dependency_events"]),
                           "joint_edges": len(production[version]["qualification_joint_dependencies"])},
            "isolated": isolated[version]["inventory"],
            "autonomous": json.loads((CLAUDE / version / "00_counts.json").read_bytes()),
            "autonomous_endpoint_and_pair_predicates": source["summary"],
            "interfaces": rows,
        }
    return {"scope": "hypothetical_fixture_only", "real_project_eligible": False,
            "status": "developer_diagnostic_for_independent_review", "reference_member_sha256": manifest,
            "versions": versions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = compare(*load_reference(args.archive))
    result["reference_archive"] = args.archive.name
    result["reference_archive_sha256"] = sha256(args.archive.read_bytes()).hexdigest()
    if args.output:
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Verified {len(result['reference_member_sha256'])} reference hashes and {sum(len(x['interfaces']) for x in result['versions'].values())} declared interface rows.")


if __name__ == "__main__":
    main()
