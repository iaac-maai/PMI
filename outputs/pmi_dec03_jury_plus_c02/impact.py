"""Evidence-bound, untimed construction impact assessment for a pair of graphs."""

from collections import Counter, defaultdict, deque
from hashlib import sha256
import json

from engineering import (autonomous_validation, bound_evidence, element_quantity_comparison,
                         exact_declaration_matches, index_graph, joint_coverage, quantity_comparison)
from matching import classify_changes, compare_graphs, comparison_limitations


RULE_VERSION = "pmi-construction-impact/1"
DIRECT = "DIRECTLY_AFFECTED"
DOWNSTREAM = "POTENTIALLY_AFFECTED_DOWNSTREAM"
UPSTREAM = "ENGINEERING_REASSESSMENT_REQUIRED"
NEW = "NEW_PHASE"
REMOVED = "REMOVED_PHASE"
UNRESOLVED = "UNRESOLVED"
NO_IMPACT = "NO_IDENTIFIED_IMPACT"
INTERFACE = "INTERFACE_CHANGE_AFFECTED"
PRECEDENCE = (REMOVED, NEW, DIRECT, INTERFACE, UPSTREAM, DOWNSTREAM, UNRESOLVED, NO_IMPACT)

# Impact kinds separate *why* a record exists from its (preserved) classification.
GEOMETRY_CATEGORIES = {"dimensional", "geometry", "quantity", "spatial_relocation", "computational_geometry", "opening"}
SEMANTIC_CATEGORIES = {"material", "construction_property", "storey"}
GRAPH_CATEGORIES = {"activity", "dependency", "phase", "unresolved_dependency"}
KIND_ORDER = ("REMOVED_SCOPE", "ADDED_SCOPE", "DIRECT_ELEMENT_GEOMETRY", "DIRECT_ELEMENT_SEMANTIC",
              "GENERATED_GRAPH_CHANGE", "INTERFACE_CHANGE", "UPSTREAM_REASSESSMENT", "POTENTIAL_DOWNSTREAM",
              "UNRESOLVED_EVIDENCE")


def impact_kind(row):
    """Why a record exists. Interface-only changes on unchanged elements are never element changes."""
    category, classification = row["category"], row["classification"]
    if classification == UNRESOLVED:
        return "UNRESOLVED_EVIDENCE"
    if classification == UPSTREAM:
        return "UPSTREAM_REASSESSMENT"
    if classification == DOWNSTREAM:
        return "POTENTIAL_DOWNSTREAM"
    if category == "removed":
        return "REMOVED_SCOPE"
    if category == "added":
        return "ADDED_SCOPE"
    if category in GEOMETRY_CATEGORIES:
        return "DIRECT_ELEMENT_GEOMETRY"
    if category in SEMANTIC_CATEGORIES:
        return "DIRECT_ELEMENT_SEMANTIC"
    if category == "physical_interface":
        return "INTERFACE_CHANGE"
    if category in GRAPH_CATEGORIES:
        return "GENERATED_GRAPH_CHANGE"
    return "UPSTREAM_REASSESSMENT" if category == "joint" else "DIRECT_ELEMENT_GEOMETRY"


def phase_state(row):
    return INTERFACE if row["classification"] == DIRECT and row["impact_kind"] == "INTERFACE_CHANGE" else row["classification"]
RISK_KEYS = ("geometry", "quantity", "activity", "methodology", "dependency", "interface", "resource",
             "formwork", "temporary_works", "joint", "inspection", "strength_release", "programme", "cost",
             "environmental")
ALWAYS_UNASSESSED = {"resource", "programme", "cost", "environmental"}

# Rule, activities addressed, assessed categories, action, discipline.
RULES = {
    "added": ("ACT-01", None, ("activity", "methodology"), "Review construction method and inputs for the added element.", "Construction engineering"),
    "removed": ("ACT-02", None, ("activity", "dependency"), "Review deleted packages and dependencies tied to this element.", "Construction engineering"),
    "dimensional": ("ACT-03", {"FORM", "STRIP", "POUR", "CURE", "REBAR", "INSPECT", "TEMP_SUPPORT", "TEMP_SUPPORT_REMOVE"},
                    ("geometry", "quantity", "formwork", "inspection"), "Check changed dimensions against quantity, formwork, detailing and inspection inputs.", "Structural and temporary works engineering"),
    "geometry": ("ACT-04", {"FORM", "STRIP", "POUR", "INSPECT", "REBAR"}, ("geometry", "formwork", "inspection"),
                 "Review the changed geometry and its effect on formwork and inspection requirements.", "Construction engineering"),
    "material": ("ACT-05", {"POUR", "CURE", "RELEASE", "INSPECT"}, ("methodology", "inspection", "strength_release"),
                 "Verify material specification, inspection requirements and strength-release criteria.", "Structural engineering"),
    "quantity": ("ACT-06", {"FORM", "STRIP", "POUR", "REBAR"}, ("quantity",),
                 "Recheck the quantity and its measurement basis before using it for planning.", "Quantity surveying"),
    "spatial_relocation": ("ACT-07", {"FORM", "INSPECT", "TEMP_SUPPORT", "RELEASE", "JOINT_PREP", "JOINT_INSPECT"},
                           ("geometry", "interface", "temporary_works"), "Verify changed location, adjacent interfaces and support assumptions.", "Structural and temporary works engineering"),
    "storey": ("ACT-08", None, ("activity", "interface", "methodology"),
               "Review storey grouping, revised work packages and interfaces with adjacent levels.", "Construction engineering"),
    "physical_interface": ("ACT-09", {"FORM", "POUR", "RELEASE", "STRIP", "JOINT_PREP", "JOINT_INSPECT"},
                           ("interface", "joint", "temporary_works"), "Verify contact, load-transfer assumptions and applicable joint operations.", "Structural engineering"),
    "opening": ("ACT-10", {"FORM", "REBAR", "POUR", "INSPECT", "STRIP"}, ("geometry", "formwork", "inspection"),
                "Review the affected opening, host formwork, detailing and inspection.", "Structural engineering"),
    "construction_property": ("ACT-11", {"FORM", "REBAR", "POUR", "INSPECT", "RELEASE"},
                               ("methodology", "inspection"), "Confirm which construction-method inputs the changed property governs.", "Construction engineering"),
    "computational_geometry": ("ACT-12", {"POUR", "FORM", "REBAR"}, ("quantity", "interface"),
                               "Confirm whether overlap-resolved computational geometry changes a quantity basis or interface obligation.", "BIM and structural engineering"),
    "unresolved": ("ACT-13", None, (), "Resolve geometry or element identity before classifying construction impact.", "BIM coordination"),
    "dependency": ("ACT-14", None, ("dependency",), "Review the dependency endpoints, semantics and qualification evidence.", "Construction engineering"),
    "unresolved_dependency": ("ACT-18", None, ("dependency",), "Determine why the declared relationship is absent and review the affected activity ordering.", "Construction engineering"),
    "joint": ("ACT-15", None, ("joint", "inspection", "dependency"),
              "Bind joint preparation and inspection to the interface and verify the declared predecessor and successor.", "Structural engineering"),
    "activity": ("ACT-16", None, ("activity",), "Review added, removed or revised activity requirements.", "Construction engineering"),
    "phase": ("ACT-17", None, ("activity", "methodology"), "Review the changed phase scope and work package boundaries.", "Construction engineering"),
}
FORWARD_TRIGGERS = {"added", "removed", "material", "spatial_relocation", "storey", "physical_interface", "dependency"}
REVERSE_TRIGGERS = {"added", "removed", "spatial_relocation", "storey", "physical_interface", "dependency"}
FORWARD_KINDS = {"support", "joint", "stop_end_removal", "temporary_works"}
REVERSE_KINDS = {"support", "joint", "retention", "stop_end_removal", "temporary_works"}
MAX_PROPAGATION_HOPS = 10


def _stable_id(*values):
    text = json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(text.encode()).hexdigest()[:24]


def _activity_ids_for(index, elements, types):
    return sorted(a["id"] for a in index["nodes"].values()
                  if (types is None or a.get("type") in types) and set(a.get("element_ids", [])) & set(elements))


def _phase_ids_for(graph, index, elements, activity_ids):
    candidates = {index["nodes"][a].get("phase_id") for a in activity_ids if a in index["nodes"]}
    return sorted(p["id"] for p in graph.get("phases", []) if p["id"] in candidates or set(p.get("element_ids", [])) & set(elements))


def _missing_for(index, activity_ids):
    return sorted({item["code"] for aid in activity_ids for item in index["nodes"][aid].get("required_inputs", [])
                   if item.get("status") == "missing" and item.get("code")})


def _field_assessment(category, classification):
    if classification == DIRECT and category in {"geometry", "quantity", "activity", "dependency", "interface"}:
        return "IDENTIFIED"
    if classification == DOWNSTREAM:
        return "POTENTIAL"
    return "REVIEW_REQUIRED"


def _direct_values(source, side):
    snapshot = source.get(side)
    if snapshot is None:
        return None
    graph_changes = source.get("changes")
    if graph_changes:
        return {key: change.get(side) for key, change in graph_changes.items()}
    value_key = "original" if side == "before" else "revised"
    channels = (source.get("evidence") or {}).get("changes", {}) if isinstance(source.get("evidence"), dict) else {}
    fields = {item["field"]: item.get(value_key, item.get(side)) for channel, entries in channels.items()
              if channel not in {"metadata", "representation_evidence"} for item in entries
              if "field" in item and not item["field"].endswith(".mesh_digest")}
    if fields:
        return fields
    return {key: snapshot[key] for key in ("id", "type", "name", "element_ids", "predecessor", "successor", "material")
            if key in snapshot}


def _observed_fields(source):
    evidence = source.get("evidence")
    changes = evidence.get("changes") if isinstance(evidence, dict) else None
    if not isinstance(changes, dict):
        return []
    return sorted({item["field"] for entries in changes.values() if isinstance(entries, list)
                   for item in entries if isinstance(item, dict) and item.get("field")})


def _record(side, category, classification, source, source_id, elements, activity_ids, phase_ids, graphs, indexes,
            path=None, missing=()):
    rule, _, categories, action, discipline = RULES[category]
    hashes = [graphs[key].get("binding", {}).get("model_sha256") for key in ("baseline", "revised")]
    explicit = set(missing) | set(_missing_for(indexes[side], activity_ids))
    identity = _stable_id(hashes, side, category, classification, elements, activity_ids, phase_ids, source_id, path)
    field_risks = {risk: _field_assessment(risk, classification) for risk in categories}
    if category == "activity" and "required_resources" in source.get("changes", {}):
        field_risks["resource"] = "REVIEW_REQUIRED"
    return {"id": identity, "classification": classification, "category": category, "rule_id": rule,
            "baseline_sha256": hashes[0], "revised_sha256": hashes[1], "revision": side,
            "element_id": elements[0] if len(elements) == 1 else None, "element_ids": elements,
            "source_element_id": source.get("element_id"), "source_record_id": source_id,
            "source_change": {key: source[key] for key in ("element_id", "ifc_class", "source_status", "origin", "group", "change", "interface_id") if key in source},
            "observed_fields": _observed_fields(source),
            "before": _direct_values(source, "before") if classification == DIRECT else None,
            "after": _direct_values(source, "after") if classification == DIRECT else None, "activity_ids": activity_ids,
            "activities": [{key: indexes[side]["nodes"][aid].get(key) for key in ("id", "name", "type", "phase_id", "element_ids")}
                           for aid in activity_ids],
            "phase_ids": phase_ids, "path": path, "missing_evidence": sorted(explicit),
            "risk_categories": field_risks,
            "qualification_status": "untimed_preview_requires_engineering_review",
            "recommended_review_action": action, "discipline": discipline}


def _propagation_paths(index, seeds, side, direction, elements):
    """Follow only supported causal paths and stop at ten dependency hops."""
    if index["errors"]:
        return
    links = index[direction]
    endpoint = "successor" if direction == "forward" else "predecessor"
    allowed = FORWARD_KINDS if direction == "forward" else REVERSE_KINDS
    queue, seen = deque((node, [node], []) for node in seeds), set(seeds)
    reported = set()
    while queue:
        node, chain, edges = queue.popleft()
        activity = index["nodes"][node]
        node_elements = set(activity.get("element_ids", [])) - set(elements)
        phase = activity.get("phase_id")
        cross = any(e.get("kind") in allowed for e in edges)
        if node_elements and phase and cross and (phase, tuple(sorted(node_elements))) not in reported:
            reported.add((phase, tuple(sorted(node_elements))))
            yield activity, sorted(node_elements), {"revision": side, "direction": direction, "activity_ids": chain, "edges": edges}
        if len(edges) >= MAX_PROPAGATION_HOPS:
            continue
        for edge in links.get(node, []):
            child, kind = edge[endpoint], edge.get("kind")
            if child not in seen and (kind in allowed or (direction == "forward" and kind == "intra_element" and edges)):
                seen.add(child)
                queue.append((child, [*chain, child], [*edges, edge]))


def _entities(change):
    for mode in ("added", "removed", "modified"):
        for value in change.get(mode, []):
            if mode == "modified":
                yield "revised", mode, value["after"], value
            else:
                side = "baseline" if mode == "removed" else "revised"
                yield side, mode, value, {"before": value if mode == "removed" else None,
                                          "after": value if mode == "added" else None}


def _interface_pair(item):
    return frozenset({item.get("a"), item.get("b"), item.get("supporting"), item.get("supported")} - {None})


def _graph_records(changes, graphs, indexes):
    for group, category in (("phases", "phase"), ("work_packages", "phase"), ("activities", "activity"),
                            ("dependencies", "dependency"), ("interfaces", "physical_interface")):
        for side, mode, item, source in _entities(changes.get(group, {})):
            index = indexes[side]
            nodes = index["nodes"]
            phase_ids = [item["id"]] if group == "phases" else []
            elements = set(item.get("element_ids", []))
            if group in {"phases", "work_packages"} and mode == "modified":
                elements ^= set(source["before"].get("element_ids", []))
            if group == "interfaces":
                elements |= _interface_pair(item)
            ids = [aid for aid in (item.get("id"), item.get("predecessor"), item.get("successor")) if aid in nodes]
            elements |= {gid for aid in ids for gid in nodes[aid].get("element_ids", [])}
            if group == "work_packages" and item.get("phase_id"):
                phase_ids.append(item["phase_id"])
            if not ids and group in {"interfaces", "work_packages"}:
                ids = _activity_ids_for(index, elements, RULES[category][1])
            phase_ids = sorted(set(phase_ids) | set(_phase_ids_for(graphs[side], index, elements, ids)))
            provenance = item.get("provenance", item.get("source_evidence"))
            statement = {**source, "group": group, "change": mode, "evidence": item.get("evidence"), "provenance": provenance}
            if elements or phase_ids:
                yield side, category, statement, sorted(elements), sorted(ids), phase_ids


def _coverage(index, graph, diff, side, observed_issues, joint_rows):
    missing = list(index["errors"])
    if graph.get("unsupported"):
        missing.append("Some uploaded geometry could not be represented in the proposed graph.")
    if observed_issues:
        missing.append("The proposed graph reports unresolved relationships.")
    if any(row["missing_evidence"] for row in joint_rows):
        missing.append("Some joint interfaces lack operation coverage or engineering evidence.")
    field = "baseline_ids" if side == "baseline" else "revised_ids"
    ambiguities = {group: [row for row in data.get("ambiguous", []) if row.get(field)]
                   for group, data in diff.items() if isinstance(data, dict) and data.get("ambiguous")}
    if any(ambiguities.values()):
        missing.append("Some cross-revision matches are ambiguous.")
    return {"state": "INCOMPLETE" if missing else "PROPOSED_GRAPH_REVIEW_REQUIRED",
            "issues": missing, "unresolved_relationships": observed_issues, "ambiguities": ambiguities,
            "unsupported": graph.get("unsupported", [])}


def _joint_identity(row):
    # Revision-qualified J-numbers and generated contacts are evidence IDs, not cross-revision identity.
    return row["predecessor"], row["successor"], row.get("orientation"), row.get("owner_global_id")


def _joint_revision_states(joint, identity):
    grouped = {side: defaultdict(list) for side in joint}
    for side, rows in joint.items():
        for row in rows:
            grouped[side][_joint_identity(row)].append(row)
    for side, rows in joint.items():
        here, there = grouped[side], grouped["revised" if side == "baseline" else "baseline"]
        for row in rows:
            key = _joint_identity(row)
            peers = there.get(key, [])
            if identity:
                state = "PRE_EXISTING"
            elif len(peers) > 1 or len(here[key]) > 1:
                state = "UNRESOLVED_CROSS_REVISION_INTERFACE_MATCH"
            elif not peers:
                state = "NEW_OBLIGATION" if side == "revised" else "REMOVED_OBLIGATION"
            else:
                other = peers[0]
                changes = ("endpoint_reachable", "complete_interface_specific_chain", "pair_attribution_ambiguous")
                state = "CHANGED_GRAPH_COVERAGE" if any(row[key] != other[key] for key in changes) else "PRE_EXISTING"
            row["revision_change_status"] = state
            row["cross_revision_candidate_interface_ids"] = [peer.get("interface_id") for peer in peers]


def _joint_summary(rows):
    return {orientation: {"declared_bounds": len(group),
                         "endpoint_reachable": sum(row["endpoint_reachable"] for row in group),
                         "direct_endpoint_edges": sum(row["direct_endpoint_edge"] is not None for row in group),
                         "preparation_element_pair_matches": sum(bool(row["same_element_pair_operation_ids"]["JOINT_PREP"]) for row in group),
                         "inspection_element_pair_matches": sum(bool(row["same_element_pair_operation_ids"]["JOINT_INSPECT"]) for row in group),
                         "strict_pair_chains": sum(bool(row["strict_pair_chains"]) for row in group),
                         "via_pair_chains": sum(bool(row["pair_chains_via_paths"]) for row in group),
                         "pair_chains_with_unique_declared_interface": sum(row["pair_chain_with_unique_declared_interface"] for row in group),
                         "interface_specific_chains": sum(row["complete_interface_specific_chain"] for row in group)}
            for orientation in ("horizontal", "vertical", "geometric_candidates")
            for group in [[row for row in rows if (row.get("orientation") or "geometric_candidates") == orientation]]}


def _dependency_key(row):
    return row.get("predecessor"), row.get("successor")


def _declared_dependency_gaps(declarations, unresolved):
    result = {}
    for side, declaration in declarations.items():
        rows = {_dependency_key(row): row for row in declaration["unmatched_declarations"]}
        for issue in unresolved[side]:
            key = _dependency_key(issue)
            if issue.get("kind") == "confirmed_dependency_not_derived" and all(key):
                rows.setdefault(key, issue)
        result[side] = rows
    return result


def _direct_geometry(row):
    source = row["source_change"]
    return row["classification"] == DIRECT and row["source_element_id"] and (
        row["category"] == "opening" or source.get("source_status") in {"added", "removed", "modified"}
        and row["category"] not in {"physical_interface", "storey"})


def _graph_sources(graphs, bound):
    return {side: {"autonomous": {**graph["binding"], "activities": len(graph.get("activities", [])),
                                   "edges": len(graph.get("dependencies", {}).get("edges", []))},
                   "production_diagnostic": {"horizontal_reachable": inventory["previous_reachable_horizontal_bounds"],
                                             "edge_basis": "stored production untimed lifecycle read-only observation"}
                   if "previous_reachable_horizontal_bounds" in inventory else None,
                   "isolated_diagnostic": {"horizontal_reachable": inventory["isolated_candidate_reachable_horizontal_bounds"],
                                           "cross_element_edges": inventory["isolated_candidate_cross_element_dependency_edges"],
                                           "edge_basis": "unpromoted declaration translation with joint edges excluded"}
                   if {"isolated_candidate_reachable_horizontal_bounds", "isolated_candidate_cross_element_dependency_edges"} <= inventory.keys() else None}
            for side, graph in graphs.items() for inventory in [bound[side][1].get("inventory", {})]}


def _identity(side, aid, mapping, mapped_revised):
    """Revision-scoped activity identity: a retained activity counts once, whichever side reports it."""
    if side == "baseline":
        return ("retained", mapping[aid]) if aid in mapping else ("baseline_only", aid)
    return ("retained", aid) if aid in mapped_revised else ("revised_only", aid)


def _kind_rank(kind):
    return KIND_ORDER.index(kind)


def activity_accounting(impacts, diff, graphs):
    """Reconcile attribution records with unique affected activities, elements and phases."""
    mapping = diff["activities"].get("mappings", {})
    mapped_revised = set(mapping.values())
    kinds = {}
    records_per = Counter()
    for row in impacts:
        for aid in row["activity_ids"]:
            key = _identity(row["revision"], aid, mapping, mapped_revised)
            kinds.setdefault(key, set()).add(row["impact_kind"])
            records_per[key] += 1
    exclusive = Counter(min(v, key=_kind_rank) for v in kinds.values())
    overlapping = Counter(kind for v in kinds.values() for kind in v)
    scope = Counter(key[0] for key in kinds)
    elements = {(row["revision"], gid) for row in impacts for gid in row["element_ids"]}
    changed = {row["source_element_id"] for row in impacts if row["source_element_id"]
               and row["impact_kind"] in {"DIRECT_ELEMENT_GEOMETRY", "DIRECT_ELEMENT_SEMANTIC", "ADDED_SCOPE", "REMOVED_SCOPE"}}
    return {
        "basis": "Unique activity identities. A retained activity (matched across revisions) counts once even if "
                 "both revisions report it; added and removed activities are counted on their own side. "
                 "Attribution records are reasons, not activities.",
        "attribution_records": len(impacts),
        "unique_affected_activities": len(kinds),
        "unique_affected_activities_by_scope": dict(sorted(scope.items())),
        "by_primary_kind": {kind: exclusive[kind] for kind in KIND_ORDER if exclusive[kind]},
        "by_any_kind_overlapping": {kind: overlapping[kind] for kind in KIND_ORDER if overlapping[kind]},
        "activities_with_multiple_kinds": sum(len(v) > 1 for v in kinds.values()),
        "max_records_per_activity": max(records_per.values(), default=0),
        "records_without_activity": sum(not row["activity_ids"] for row in impacts),
        "unique_changed_source_elements": len(changed),
        "unique_affected_element_occurrences": len(elements),
        "unique_affected_phases": len({(row["revision"], pid) for row in impacts for pid in row["phase_ids"]}),
        "activity_totals": {"baseline": len(graphs["baseline"].get("activities", [])),
                            "revised": len(graphs["revised"].get("activities", [])),
                            "retained_matched": len(mapping),
                            "added": len(diff["activities"].get("added", [])),
                            "removed": len(diff["activities"].get("removed", []))},
    }


def assess(comparison, baseline, revised, engineering=None, opening_hosts_by_revision=None):
    """Assess revision evidence on autonomous graph snapshots without modifying either graph."""
    graphs = {"baseline": baseline, "revised": revised}
    indexes = {side: index_graph(graph) for side, graph in graphs.items()}
    bound = {side: bound_evidence(engineering, graph, side) for side, graph in graphs.items()}
    joint = {side: joint_coverage(graph, indexes[side], bound[side][1]) for side, graph in graphs.items()}
    identity = baseline["binding"]["model_sha256"] == revised["binding"]["model_sha256"]
    _joint_revision_states(joint, identity)
    diff = compare_graphs(baseline, revised)
    changes = [] if identity else classify_changes(comparison, baseline, revised, graph_diff=diff,
                                                   opening_hosts_by_revision=opening_hosts_by_revision)
    declarations = {side: exact_declaration_matches(indexes[side], bound[side][1]) for side in graphs}
    validation = {side: autonomous_validation(engineering, graph) for side, graph in graphs.items()}
    phase_maps = diff["phases"].get("mappings", {})
    phase_reverse = {v: k for k, v in phase_maps.items()}
    unresolved = {side: graph.get("unresolved_relationships") or graph.get("dependencies", {}).get("unresolved", [])
                  for side, graph in graphs.items()}
    dependency_gaps = _declared_dependency_gaps(declarations, unresolved)
    coverage = {side: _coverage(indexes[side], graph, diff, side, unresolved[side], joint[side]) for side, graph in graphs.items()}
    impacts, seen = [], set()
    source_records = {}
    path_edge_records = {side: {} for side in graphs}

    def register_source(source):
        source_id = _stable_id(source)
        source_records.setdefault(source_id, source)
        return source_id

    def add(side, category, classification, source, elements, ids, phases, path=None, missing=(), source_id=None):
        source_id = source_id or register_source(source)
        if path:
            for edge in path["edges"]:
                path_edge_records[side].setdefault(edge["id"], edge)
            candidates = [edge["id"] for edge in path["edges"] if edge.get("status") != "engineering_confirmed"]
            path = {**path, "candidate_edge_ids": candidates, "graph_coverage": coverage[side]["state"],
                    "edges": [{key: edge[key] for key in ("id", "predecessor", "successor", "kind", "status", "relation", "lag", "lag_basis") if key in edge}
                              for edge in path["edges"]]}
        row = _record(side, category, classification, source, source_id, elements, ids, phases, graphs, indexes, path, missing)
        row["impact_kind"] = impact_kind(row)
        if row["id"] not in seen:
            seen.add(row["id"])
            impacts.append(row)

    def assess_one(side, category, source, elements, ids, phases):
        level = UNRESOLVED if category == "unresolved" or not phases else DIRECT
        source_id = register_source(source)
        add(side, category, level, source, elements, ids, phases,
            missing=["activity or phase mapping"] if not phases else [], source_id=source_id)
        for direction, triggers, classification in (("forward", FORWARD_TRIGGERS, DOWNSTREAM),
                                                     ("reverse", REVERSE_TRIGGERS, UPSTREAM)):
            if category in triggers:
                for act, gids, path in _propagation_paths(indexes[side], ids, side, direction, elements):
                    add(side, category, classification, source, gids, [act["id"]], [act["phase_id"]], path,
                        source_id=source_id)

    for change in changes:
        for category in change["categories"]:
            if category not in RULES:
                continue
            side = "baseline" if category == "removed" or "removed" in change["categories"] else "revised"
            hosts = change.get("host_element_ids", [])
            elements = sorted({change["element_id"], *hosts} - {None})
            ids = _activity_ids_for(indexes[side], elements, RULES[category][1])
            phases = _phase_ids_for(graphs[side], indexes[side], elements, ids)
            assess_one(side, category, change, elements, ids, phases)

    causal_categories = {category for change in changes for category in change["categories"]} - {"metadata_only", "unresolved"}
    # Graph output can change because evidence availability or graph versions differ. The comparison
    # reports those rows, but attribution requires independent revision or comparable graph evidence.
    comparable = (baseline["binding"].get("generation_version"), baseline["binding"].get("rule_library_version")) == (
        revised["binding"].get("generation_version"), revised["binding"].get("rule_library_version"))
    # A renamed or re-saved model does not inherit registered engineering evidence. Loss or gain of that
    # binding changes the generated graph (qualification, inputs) without any construction change, so it
    # is reported as a qualification warning and graph-derived differences are not attributed to the revision.
    binding_state = {side: bool(bound[side][0]) or bool(graph["binding"].get("engineering_evidence_bound"))
                     for side, graph in graphs.items()}
    binding_equal = binding_state["baseline"] == binding_state["revised"]
    binding_change = None if binding_equal else {
        "classification": "ENGINEERING_BINDING_CHANGE_NOT_A_REVISION_IMPACT",
        "baseline_bound": binding_state["baseline"], "revised_bound": binding_state["revised"],
        "statement": "Registered engineering evidence is bound to one side only. A renamed, re-saved or "
                     "otherwise different file does not inherit registered approvals or evidence. "
                     "Graph differences caused by this loss are not construction revision impacts.",
        "suppressed_graph_difference_counts": {
            key: {k: len(v) for k, v in diff[key].items() if k in ("added", "removed", "modified")}
            for key in ("activities", "dependencies")}}
    limitations = [] if identity else comparison_limitations(comparison)
    if not identity and comparable and binding_equal and (causal_categories or not changes):
        for side, category, source, elements, ids, phases in _graph_records(diff, graphs, indexes):
            assess_one(side, category, source, elements, ids, phases)

    if not identity and binding_equal:
        for key in sorted(dependency_gaps["revised"].keys() - dependency_gaps["baseline"].keys()):
            row = dependency_gaps["revised"][key]
            elements = sorted({bound.rpartition(":")[0] for bound in key if ":" in bound})
            ids = sorted(a["id"] for a in indexes["revised"]["nodes"].values() if len(a.get("element_ids", [])) == 1
                         and f'{a["element_ids"][0]}:{a["type"]}' in key)
            phases = _phase_ids_for(revised, indexes["revised"], elements, ids)
            add("revised", "unresolved_dependency", UNRESOLVED,
                {"after": row, "evidence": "New declaration gap in proposed graph", "provenance": row.get("declaration_provenance")},
                elements, ids, phases, missing=["matching activity dependency"])

    changed_interface_pairs = {side: set() for side in graphs}
    for side, _, item, _ in _entities(diff.get("interfaces", {})):
        changed_interface_pairs[side].add(_interface_pair(item))
    for side, rows in joint.items():
        for row in rows:
            status = row["revision_change_status"]
            change_on_side = binding_equal and (status in {"NEW_OBLIGATION", "REMOVED_OBLIGATION"} or side == "revised" and status != "PRE_EXISTING")
            changed_interface = frozenset(row["element_ids"]) in changed_interface_pairs[side]
            if identity or not row["missing_evidence"] or not (change_on_side or changed_interface):
                continue
            index = indexes[side]
            ids = sorted({aid for operations in row["same_element_pair_operation_ids"].values() for aid in operations})
            phases = _phase_ids_for(graphs[side], index, row["element_ids"], ids)
            source = {"interface_id": row.get("interface_id"), "evidence": row, "provenance": row.get("provenance"),
                      "revision_change_status": status, "changed_physical_interface": changed_interface}
            add(side, "joint", UPSTREAM, source, row["element_ids"], ids, phases, missing=row["missing_evidence"])

    phase_changes = diff.get("phases", {})
    new_phases = {x["id"] for x in phase_changes.get("added", [])} if not identity else set()
    removed_phases = {x["id"] for x in phase_changes.get("removed", [])} if not identity else set()
    phase_impacts = defaultdict(list)
    for impact in impacts:
        for pid in impact["phase_ids"]:
            revised_pid = phase_maps.get(pid) if impact["revision"] == "baseline" else None
            phase_impacts[("revised", revised_pid) if revised_pid else (impact["revision"], pid)].append(impact)

    phases = []
    direct_ids = {gid for row in impacts if _direct_geometry(row) for gid in row["element_ids"]}
    potential_ids = {side: {gid for row in impacts if row["revision"] == side and
                            (row["classification"] in {DOWNSTREAM, UPSTREAM} or row["category"] == "physical_interface")
                            for gid in row["element_ids"]} for side in graphs}
    members = {side: {phase["id"]: set(phase.get("element_ids", [])) for phase in graph.get("phases", [])}
               for side, graph in graphs.items()}
    rank = {key: i for i, key in enumerate(("NO_IDENTIFIED_IMPACT", "NOT_ASSESSED", "POTENTIAL", "REVIEW_REQUIRED", "IDENTIFIED"))}
    for side, graph in graphs.items():
        for phase in graph.get("phases", []):
            pid = phase["id"]
            if side == "baseline" and pid in phase_maps:
                continue
            related = phase_impacts[side, pid]
            states = {phase_state(row) for row in related}
            if pid in new_phases:
                states.add(NEW)
            if pid in removed_phases:
                states.add(REMOVED)
            if indexes[side]["errors"] or any(pid in row.get(f"{side}_ids", []) for row in phase_changes.get("ambiguous", [])):
                states.add(UNRESOLVED)
            states = states or {NO_IMPACT}
            ordered = [status for status in PRECEDENCE if status in states]
            assessment = {key: "NOT_ASSESSED" if key in ALWAYS_UNASSESSED or coverage[side]["issues"] else NO_IMPACT for key in RISK_KEYS}
            for record in related:
                for key, state in record["risk_categories"].items():
                    assessment[key] = max((state, assessment[key]), key=rank.get)
            phase_gids = members[side][pid]
            baseline_id = pid if side == "baseline" else phase_reverse.get(pid)
            revised_id = pid if side == "revised" else phase_maps.get(pid)
            geometry_by_revision = {}
            for rev, counterpart in (("baseline", baseline_id), ("revised", revised_id)):
                ids = members[rev].get(counterpart, set())
                geometry_by_revision[rev] = {"direct_element_ids": sorted(ids & direct_ids),
                                             "potential_element_ids": sorted(ids & (potential_ids[rev] - direct_ids))}
            phases.append({"id": pid, "name": phase.get("name"), "revision": side,
                           "baseline_phase_id": baseline_id, "revised_phase_id": revised_id,
                           "statuses": ordered, "status": ordered[0], "impact_ids": [x["id"] for x in related],
                           "qualification_status": phase.get("qualification_status"), "coverage": coverage[side]["state"],
                           "affected_activity_ids": sorted({a for row in related for a in row["activity_ids"]
                                                           if indexes[row["revision"]]["nodes"].get(a, {}).get("phase_id") in {baseline_id, revised_id}}),
                           "affected_activities_by_kind": {kind: len({a for row in related if row["impact_kind"] == kind
                                                                      for a in row["activity_ids"]
                                                                      if indexes[row["revision"]]["nodes"].get(a, {}).get("phase_id") in {baseline_id, revised_id}})
                                                           for kind in KIND_ORDER if any(row["impact_kind"] == kind for row in related)},
                           "impact_kinds": sorted({row["impact_kind"] for row in related}, key=_kind_rank),
                           "element_ids": sorted(phase_gids), "activity_ids": sorted(a["id"] for a in graph.get("activities", []) if a.get("phase_id") == pid),
                           "geometry_by_revision": geometry_by_revision, **geometry_by_revision[side],
                           "categories": assessment, "schedule_risk": "NOT_ASSESSED",
                           "review_priority": "PRIORITY_REVIEW" if any(x["category"] in {"removed", "physical_interface", "joint", "dependency"} for x in related) else "STANDARD_REVIEW" if related else None})

    summaries = Counter(row["classification"] for row in impacts)
    accounting = activity_accounting(impacts, diff, graphs)
    mitigation = [{"impact_id": row["id"], "phase_ids": row["phase_ids"], "rule_id": row["rule_id"],
                   "source_record_id": row["source_record_id"], "review_action": row["recommended_review_action"],
                   "missing_inputs": row["missing_evidence"],
                   "discipline": row["discipline"], "approval_state": "PENDING"} for row in impacts]
    return {"rule_version": RULE_VERSION, "qualification_status": "untimed_preview_requires_engineering_review",
            "graph_source": "autonomous_proposed_construction", "graph_sources": _graph_sources(graphs, bound),
            "graph_changes": diff, "identical_bytes": identity,
            "architectural_changes": changes, "impacts": impacts, "source_records": source_records,
            "path_edge_records": path_edge_records, "phases": phases, "joint_coverage": joint,
            "joint_coverage_summary": {side: _joint_summary(rows) for side, rows in joint.items()},
            "engineering_declaration_matches": declarations, "autonomous_validation_evidence": validation,
            "mitigation": mitigation, "readiness": {"scope": "hypothetical_fixture_only", "real_project_eligible": False,
              "timed_schedule_eligible": False, "d13_active": True, "coverage": coverage,
              "comparison_limitations": limitations, "engineering_binding_change": binding_change,
              "engineering_evidence_bound": {side: bool(evidence) for side, (evidence, _) in bound.items()},
              "engineering_missing_input_register": {side: evidence.get("missing_input_register", []) for side, (evidence, _) in bound.items()}},
            "quantity_comparison": quantity_comparison(bound["baseline"][0], bound["revised"][0]),
            "element_quantity_comparison": element_quantity_comparison(graphs, bound),
            "activity_accounting": accounting,
            "counts": {"unique_affected_activities": accounting["unique_affected_activities"],
                       "attribution_records": len(impacts),
                       "direct": summaries[DIRECT], "potential": summaries[DOWNSTREAM], "engineering_reassessment": summaries[UPSTREAM],
                       "unresolved": summaries[UNRESOLVED], "new_phases": len(new_phases), "removed_phases": len(removed_phases),
                       "total": len(impacts), "affected_phases": sum(p["status"] != NO_IMPACT for p in phases)}}
