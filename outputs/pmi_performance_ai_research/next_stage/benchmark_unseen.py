"""Measure correctness and timing on unseen, generated IFCs of three sizes."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
import time

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))

from fixtures import fixture
from interfaces import Context, ProjectJobs
from spatial import VERSION, all_pairs, cache_bytes, compare, contact_graph, extract, features, spatial_pairs
from optimization import graph_rebuild_scope


def median_time(action, repeat=3):
    samples = []
    for _ in range(repeat):
        start = time.perf_counter_ns()
        answer = action()
        samples.append((time.perf_counter_ns() - start) / 1e6)
    return statistics.median(samples), answer


def geometry_probe(blocks, rows, evidence):
    family = f"pmi-next-stage-size-{blocks * 2}"
    raw_old, raw = fixture(blocks, family=family), fixture(blocks, family=family, revision=True)
    sha = sha256(raw).hexdigest()
    cached_input_build, revised = median_time(lambda: extract(raw))
    before = extract(raw_old)
    assert not (before.unsupported or revised.unsupported)
    brute_ms, brute = median_time(lambda: all_pairs(revised.boxes))
    sweep_ms, sweep = median_time(lambda: spatial_pairs(revised.boxes))
    old_contacts = spatial_pairs(before.boxes)
    incremental_ms, update = median_time(lambda: compare(before, revised, old_contacts, same_scope=True))
    assert brute == sweep == update["contacts"]
    assert len(update["added"]) == len(update["removed"]) == len(update["geometry_changed"]) == 1
    versioned = (Context("project-A", "r2", "auth-1"), "geometry", (sha,), {"coverage": "box-subset"})
    assert len(before.boxes) == len(revised.boxes) == blocks * 2
    def graph(rows):
        return {b.guid: repr(b) for b in rows}

    def edge_refs(edges):
        return {(a, b, f"{axis}:{area}") for a, b, axis, area in edges}

    affected = graph_rebuild_scope(graph(before.boxes), graph(revised.boxes), edge_refs(old_contacts), edge_refs(brute))
    previous_graph = contact_graph(before.boxes, old_contacts)
    graph_full_ms, full_graph = median_time(lambda: contact_graph(revised.boxes, brute))
    graph_reuse_ms, reused_graph = median_time(lambda: contact_graph(revised.boxes, brute, previous=previous_graph,
                                                                    affected=affected))
    assert full_graph == reused_graph
    jobs = ProjectJobs(lambda caller, ctx: caller == "operator" and ctx.project_id == "project-A", workers=1)
    opts = {"units": "m,m3", "engine": VERSION, "schema": VERSION}
    try:
        def finish(job_id):
            while True:
                response = jobs.inspect("operator", job_id)
                if response["state"] not in ("queued", "running"):
                    return response
                time.sleep(.001)

        first = jobs.submit("operator", *versioned, lambda: cache_bytes(extract(raw)), **opts)
        response = finish(first)
        jobs.forget("operator", first)
        assert response["result"] == cache_bytes(revised)

        def warm():
            handle = jobs.submit("operator", *versioned, lambda: b"unexpected-cache-miss", **opts)
            result = finish(handle)
            jobs.forget("operator", handle)
            return result

        cache_ms, hit = median_time(warm, repeat=15)
        assert hit == response
    finally:
        jobs.close()
    rows.append({"elements": len(revised.boxes), "ifc_bytes": len(raw), "contacts": len(brute),
                 "geometry_fresh_ms": cached_input_build, "full_contacts_ms": brute_ms,
                 "sweep_contacts_ms": sweep_ms, "incremental_contacts_ms": incremental_ms, "cache_hit_ms": cache_ms,
                 "graph_full_ms": graph_full_ms, "graph_reuse_ms": graph_reuse_ms,
                 "edges_reused": update["reused_edges"], "graph_nodes_invalidated": len(affected)})
    evidence.append({"fixture": revised.ifc_project, "sha256": sha, "base_sha256": before.digest,
                     "outputs_equivalent": True, "submission_features": features(revised)})


def main():
    rows, evidence = [], []
    for n in (16, 144, 768):
        geometry_probe(n, rows, evidence)
    with (OUT / "UNSEEN_IFC_BENCHMARKS.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "generalization_evidence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
