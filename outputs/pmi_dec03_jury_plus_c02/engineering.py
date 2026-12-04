"""Engineering evidence binding and diagnostic checks for proposed construction graphs."""

from collections import defaultdict, deque
from math import isfinite


S4_BY_REVISION = {
    "V1": "f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109",
    "V2": "bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc",
}
QUANTITY_UNITS = {
    "net_concrete_m3": ("m³", "calculated"),
    "hypothetical_formed_area_m2": ("m²", "hypothetical"),
    "synthetic_reinforcement_kg": ("kg", "synthetic"),
}


def bound_evidence(source, graph, side):
    """Use a revision section only if it and its graph bind to the registered digest."""
    source = source or {}
    binding = graph.get("binding", {})
    sha, revision = binding.get("model_sha256"), binding.get("revision")
    if binding.get("project") != "s4" or S4_BY_REVISION.get(revision) != sha or not sha:
        return {}, {}
    section = source.get(side, {})
    evidence = section.get("engineering") or source.get("evidence", {}).get("versions", {}).get(revision, {})
    declarations = section.get("dependencies") or source.get("dependencies", {}).get("versions", {}).get(revision, {})
    return tuple(doc if doc.get("source_sha256") == sha and doc.get("revision") == revision else {}
                 for doc in (evidence, declarations))


def quantity_comparison(before, after):
    out = []
    for key, (unit, classification) in QUANTITY_UNITS.items():
        old, new = (v.get("totals", {}).get(key) for v in (before, after))
        if not all(type(v) in (float, int) and isfinite(v) for v in (old, new)):
            continue
        out.append({"key": key, "unit": unit, "before": old, "after": new, "classification": classification,
                    "approval_state": "PENDING", "basis": "registered engineering revision totals",
                    "absolute_change": round(new - old, 9),
                    "relative_change_pct": round(100 * (new - old) / old, 6) if old else None,
                    "qualification": {"baseline": before.get("qualification_status"),
                                      "revised": after.get("qualification_status")},
                    "source_sha256": [before["source_sha256"], after["source_sha256"]]})
    return out


def element_quantity_comparison(graphs, bound):
    """Keep authored engineering and geometry previews in separate measurement channels."""
    channels = {side: defaultdict(dict) for side in graphs}
    for side, graph in graphs.items():
        for element in graph.get("elements", []):
            volume = (element.get("quantities") or {}).get("volume_m3_geometry")
            if type(volume) in (float, int) and isfinite(volume):
                channels[side][element["global_id"]]["geometry_volume"] = {
                    "value": volume, "unit": "m3", "classification": "geometry_derived_preview",
                    "source_ref": "autonomous generation element quantities"}
        for element in bound[side][0].get("elements", []):
            for name in ("net_concrete", "formed_area", "reinforcement"):
                quantity = element.get("quantities", {}).get(name)
                if quantity:
                    channels[side][element["global_id"]][name] = quantity
    before, after = channels["baseline"], channels["revised"]
    output = []
    for element in sorted(before.keys() | after.keys()):
        for name in sorted(before[element].keys() | after[element].keys()):
            a, b = before[element].get(name), after[element].get(name)
            delta, relative = None, None
            if a and b and a["unit"] == b["unit"]:
                old, new = a["value"], b["value"]
                if all(type(v) in (float, int) and isfinite(v) for v in (old, new)):
                    delta = round(new - old, 9)
                    relative = round(100 * (new - old) / old, 6) if old else None
            output.append({"element_id": element, "quantity": name, "before": a, "after": b,
                           "absolute_change": delta, "relative_change_pct": relative})
    return output


def index_graph(graph):
    """Index activity dependencies and reject invalid topology for path analysis."""
    activities = graph.get("activities", [])
    edges = graph.get("dependencies", {}).get("edges", [])
    nodes = {a.get("id"): a for a in activities}
    forward, reverse, errors = defaultdict(list), defaultdict(list), []
    if len(activities) != len(nodes) or None in nodes:
        errors.append("Activity IDs must exist and be unique.")
    seen_pairs, seen_ids = set(), set()
    for edge in edges:
        first, second = edge.get("predecessor"), edge.get("successor")
        edge_id = edge.get("id")
        if not first or not second or first not in nodes or second not in nodes:
            errors.append(f"Unknown dependency endpoint on edge {edge_id}.")
            continue
        if not edge_id or edge_id in seen_ids or (first, second) in seen_pairs:
            errors.append(f"Missing or duplicate dependency ID or endpoints on edge {edge_id}.")
            continue
        seen_ids.add(edge_id)
        seen_pairs.add((first, second))
        forward[first].append(edge)
        reverse[second].append(edge)
    indegree = {node: len(reverse[node]) for node in nodes}
    queue = deque(node for node, degree in indegree.items() if not degree)
    reached = 0
    while queue:
        node = queue.popleft()
        reached += 1
        for edge in forward[node]:
            dest = edge["successor"]
            indegree[dest] -= 1
            if not indegree[dest]:
                queue.append(dest)
    if reached != len(nodes):
        errors.append("The activity dependency graph contains a cycle.")
    return {"nodes": nodes, "forward": forward, "reverse": reverse,
            "edges": {(e["predecessor"], e["successor"]): e for rows in forward.values() for e in rows},
            "errors": errors}


def graph_path(index, starts, targets):
    if index["errors"]:
        return []
    targets = set(targets)
    parents = {key: None for key in starts}
    queue = deque(starts)
    while queue:
        node = queue.popleft()
        if node in targets:
            path = []
            while parents[node] is not None:
                edge = parents[node]
                path.append(edge)
                node = edge["predecessor"]
            return path[::-1]
        for edge in index["forward"].get(node, []):
            successor = edge["successor"]
            if successor not in parents:
                parents[successor] = edge
                queue.append(successor)
    return []


def _interface_id(activity):
    return activity.get("interface_id") or (activity.get("interface") or {}).get("interface_id")


def _endpoint(index, endpoint):
    element, separator, event = endpoint.rpartition(":")
    if not separator:
        return []
    return [a["id"] for a in index["nodes"].values() if a.get("type") == event and a.get("element_ids") == [element]]


def _joint_operations(index, elements, interface_id, contact_id, owner):
    result = {k: [] for k in ("JOINT_PREP", "JOINT_INSPECT")}
    same_pair = {k: [] for k in result}
    for activity in index["nodes"].values():
        typ = activity.get("type")
        if typ not in result or set(activity.get("element_ids", [])) != set(elements):
            continue
        interface = activity.get("interface") or {}
        provided_pair = {interface.get("supporting"), interface.get("supported")} - {None}
        if provided_pair and provided_pair != set(elements):
            continue
        declared_owners = {interface.get("owner_global_id"), interface.get("supported"), activity.get("owner_global_id")} - {None}
        same_pair[typ].append(activity["id"])
        matches_interface = _interface_id(activity) == interface_id if interface_id else interface.get("contact_id") == contact_id
        if matches_interface and declared_owners == {owner}:
            result[typ].append(activity["id"])
    return result, same_pair


def _lag_is_traced(edge):
    value = edge.get("lag_minutes", edge.get("lag"))
    basis = edge.get("lag_basis")
    provenance = edge.get("lag_source") or edge.get("declaration_provenance")
    if isinstance(value, dict):
        basis = value.get("basis", basis)
        provenance = value.get("source", provenance)
        value = value.get("value")
    if value is None and basis is None and edge.get("lag_status") == "none declared":
        return bool(provenance)
    return type(value) in (float, int) and isfinite(value) and basis in {"elapsed", "working"} and bool(provenance)


def _joint_row(index, spec, registered, shared_interfaces=()):
    bound_start, bound_end = spec["predecessor"], spec["successor"]
    elements = sorted({bound_start.rpartition(":")[0], bound_end.rpartition(":")[0]})
    starts, ends = _endpoint(index, bound_start), _endpoint(index, bound_end)
    unique_bounds = len(starts) == len(ends) == 1
    direct = index["edges"].get((starts[0], ends[0])) if unique_bounds and not index["errors"] else None
    path = graph_path(index, starts, ends) if unique_bounds else []
    interface_id, contact_id = spec.get("interface_id"), spec.get("contact_id")
    operations, same_pair = _joint_operations(index, elements, interface_id, contact_id, spec.get("owner_global_id"))
    strict, via = [], []
    if unique_bounds and not index["errors"]:
        for preparation in same_pair["JOINT_PREP"]:
            for inspection in same_pair["JOINT_INSPECT"]:
                nodes = [starts[0], preparation, inspection, ends[0]]
                middle = index["edges"].get((preparation, inspection))
                entry = graph_path(index, starts, [preparation])
                exit_path = graph_path(index, [inspection], ends)
                if not (middle and entry and exit_path):
                    continue
                row = {"activity_ids": nodes, "edges": [*entry, middle, *exit_path],
                       "explicit_interface_binding": preparation in operations["JOINT_PREP"] and inspection in operations["JOINT_INSPECT"]}
                via.append(row)
                if len(entry) == len(exit_path) == 1:
                    strict.append(row)
    chains = [row for row in strict if row["explicit_interface_binding"]
              and all(e.get("kind") == "joint" and e.get("relation") == "FS" for e in row["edges"])]
    missing = list(spec.get("missing_joint_fields", []))
    if not unique_bounds:
        missing.append("unambiguous declared endpoint activities")
    if not operations["JOINT_PREP"]:
        missing.append("interface-specific joint preparation")
    if not operations["JOINT_INSPECT"]:
        missing.append("interface-specific joint inspection")
    if not chains:
        missing.append("complete explicit interface-specific dependency chain")
    elif len(chains) != 1:
        missing.append("unambiguous interface-specific dependency chain")
    elif any(not _lag_is_traced(e) for e in chains[0]["edges"]):
        missing.append("joint dependency lag and basis evidence")
    if not registered:
        missing.append("engineering declaration for this physical contact")
    return {**spec, "element_ids": elements, "endpoint_reachable": bool(path), "endpoint_path": path,
            "direct_endpoint_edge": direct, "operation_ids": operations, "same_element_pair_operation_ids": same_pair,
            "complete_interface_specific_chain": len(chains) == 1, "chains": chains,
            "strict_pair_chains": strict, "pair_chains_via_paths": via, "pair_attribution_ambiguous": bool(shared_interfaces),
            "other_declared_interfaces_with_same_pair": list(shared_interfaces),
            "pair_chain_with_unique_declared_interface": bool(strict) and not shared_interfaces and registered,
            "missing_evidence": sorted(set(missing)),
            "qualification_status": "REVIEW_REQUIRED" if missing else "untimed_preview_requires_engineering_review",
            "binding_kind": "registered_interface" if registered else "unqualified_geometric_support_contact"}


def joint_coverage(graph, index, declarations):
    """Inspect autonomous edges only. Isolated declarations specify desired behavior."""
    if declarations:
        specs = declarations.get("joint_obligations", [])
        ids_of_pair = defaultdict(list)
        for spec in specs:
            pair = frozenset(spec[key].rpartition(":")[0] for key in ("predecessor", "successor"))
            ids_of_pair[pair].append(spec["interface_id"])
        return [_joint_row(index, spec, True, [other for other in ids_of_pair[frozenset(spec[key].rpartition(":")[0]
                                                                                      for key in ("predecessor", "successor"))]
                                               if other != spec["interface_id"]]) for spec in specs]
    return [_joint_row(index, {"interface_id": None, "contact_id": row["contact_id"],
                               "orientation": None, "predecessor": row["supporting"] + ":RELEASE",
                               "successor": row["supported"] + ":POUR", "owner_global_id": row["supported"],
                               "provenance": row}, False)
            for row in graph.get("support_candidates", []) if row.get("contact_id")]


def exact_declaration_matches(index, declarations):
    """Record independent declaration provenance alongside existing activity links."""
    matched, missing = {}, []
    for spec in declarations.get("cross_element_dependencies", []):
        starts = _endpoint(index, spec["predecessor"])
        ends = _endpoint(index, spec["successor"])
        edge = index["edges"].get((starts[0], ends[0])) if len(starts) == len(ends) == 1 else None
        if edge:
            matched[edge["id"]] = spec
        else:
            missing.append(spec)
    return {"matched_by_edge_id": matched, "unmatched_declarations": missing,
            "matched_count": len(matched), "declared_count": len(matched) + len(missing)}


def autonomous_validation(source, graph):
    """Expose the separately supplied predicate report only for its exact graph and model."""
    binding = graph.get("binding", {})
    report = (source or {}).get("autonomous_validation", {}).get(binding.get("revision"), {})
    if (report and report.get("source_model_sha256") == binding.get("model_sha256")
            and report.get("generation_output_sha256") == binding.get("output_sha256")):
        return report
    return None
