"""Architectural change classification and semantic comparison of autonomous graphs."""

from collections import defaultdict
from math import isclose
import re


_REVIEW_PROPERTIES = {
    "acousticrating", "concretestrength", "firerating", "fireprotection", "framingmaterial",
    "isexternal", "loadbearing", "materialgrade", "nominalheight", "nominalthickness",
    "nominalwidth", "pitchangle", "prefabricated", "reference", "section", "slope",
    "strengthclass", "thermaltransmittance",
}
_EXPORT_PROPERTIES = {
    "sourcefilename", "sourcefilesha256", "sourceprototypefile", "sourceprototypesha256",
    "sourcespeckleversionid", "specklesourcefile", "specklesourcesha256", "speckleversionid",
}
_REVISION_PREFIX = re.compile(r"^V\d+:", re.I)


def opening_hosts(model_bytes):
    """Return original IFC opening/host identities from already validated STEP bytes."""
    import ifcopenshell

    # STEP defines encoding escapes. Latin-1 preserves each raw byte when decoding the envelope.
    model = ifcopenshell.file.from_string(model_bytes.decode("latin-1"))
    hosts = defaultdict(set)
    for relation in model.by_type("IfcRelVoidsElement"):
        opening = relation.RelatedOpeningElement
        host = relation.RelatingBuildingElement
        if opening and host and opening.GlobalId and host.GlobalId:
            hosts[opening.GlobalId].add(host.GlobalId)
    return {opening: sorted(values) for opening, values in sorted(hosts.items())}


def _members(row):
    return frozenset(row.get("element_ids") or ())


def _ordered_ids(rows):
    return sorted(rows, key=lambda row: row["id"])


def _unique_pairs(left_rows, right_rows, left_key, right_key, rank, overlap=False):
    """Match only reciprocal unique best candidates and retain ties as ambiguous."""
    buckets = defaultdict(list)
    member_index = defaultdict(set)
    right = {row["id"]: row for row in right_rows}
    for item in right_rows:
        key = right_key(item)
        if key is not None:
            buckets[key].append(item["id"])
            for member in _members(item):
                member_index[(key, member)].add(item["id"])
    scores = {}
    for item in left_rows:
        key = left_key(item)
        if key is None:
            continue
        members = _members(item)
        candidates = buckets.get(key, [])
        if overlap and members:
            candidates = set().union(*(member_index[(key, gid)] for gid in members))
        for rid in sorted(candidates):
            score = rank(item, right[rid])
            if score is not None:
                scores[(item["id"], rid)] = score

    pairs = {}
    while scores:
        left_best, right_best = {}, {}
        for (lid, rid), score in scores.items():
            for index, src, dst in ((left_best, lid, rid), (right_best, rid, lid)):
                previous = index.get(src)
                if previous is None or score > previous[0]:
                    index[src] = (score, [dst])
                elif score == previous[0]:
                    previous[1].append(dst)
        winners = {lid: choices[0] for lid, (_, choices) in left_best.items() if len(choices) == 1
                   and right_best[choices[0]][1] == [lid]}
        if not winners:
            break
        pairs.update(winners)
        used = set(winners.values())
        scores = {(lid, rid): score for (lid, rid), score in scores.items()
                  if lid not in winners and rid not in used}

    unresolved = defaultdict(set)
    for lid, rid in scores:
        unresolved[lid].add(rid)
    ambiguous = [{"baseline_ids": [lid], "revised_ids": sorted(unresolved[lid]),
                  "reason": "Ambiguous reciprocal semantic match"}
                 for lid in sorted(unresolved)]
    return pairs, ambiguous


def _equivalent(left, right):
    if type(left) in (float, int) and type(right) in (float, int):
        return isclose(left, right, rel_tol=0, abs_tol=1e-9)
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(_equivalent(left[key], right[key]) for key in left)
    if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
        return len(left) == len(right) and all(_equivalent(a, b) for a, b in zip(left, right))
    return type(left) == type(right) and left == right


def _fields(row, names):
    return {key: row.get(key) for key in names}


def _diff(left_rows, right_rows, pairs, ambiguous, left_values, right_values):
    left = {row["id"]: row for row in left_rows}
    right = {row["id"]: row for row in right_rows}
    left_unknown = {lid for row in ambiguous for lid in row["baseline_ids"]}
    right_unknown = {rid for row in ambiguous for rid in row["revised_ids"]}
    modified, unchanged = [], []
    for lid, rid in sorted(pairs.items()):
        before, after = left[lid], right[rid]
        a, b = left_values(before), right_values(after)
        changes = {key: {"before": a.get(key), "after": b.get(key)}
                   for key in sorted(a.keys() | b.keys()) if not _equivalent(a.get(key), b.get(key))}
        if changes:
            modified.append({"before": before, "after": after, "changes": changes})
        else:
            unchanged.append({"baseline_id": lid, "revised_id": rid})
    for item in ambiguous:
        item["baseline_candidates"] = [left[lid] for lid in item["baseline_ids"]]
        item["revised_candidates"] = [right[rid] for rid in item["revised_ids"]]
    return {
        "added": _ordered_ids(right[rid] for rid in right.keys() - set(pairs.values()) - right_unknown),
        "removed": _ordered_ids(left[lid] for lid in left.keys() - pairs.keys() - left_unknown),
        "modified": modified, "unchanged": unchanged,
        "mappings": dict(sorted(pairs.items())), "ambiguous": ambiguous,
    }


def _phase_family(row):
    category = row.get("category")
    if category in ("horizontal_structure", "roof_top_deck"):
        return "horizontal_structure"
    return category


def _group_rank(left, right):
    a, b = _members(left), _members(right)
    shared = len(a & b)
    if not shared and (a or b or left.get("name") != right.get("name")):
        return None
    return (a == b, shared, shared / len(a | b) if a or b else 1,
            left.get("storeys") == right.get("storeys"), left.get("zone") == right.get("zone"),
            left.get("category") == right.get("category"))


def _phase_values(row):
    return {**_fields(row, ("name", "category", "zone", "purpose", "source_rule", "qualification_status")),
            "element_ids": sorted(_members(row)), "storeys": sorted(row.get("storeys") or [])}


def _mapped(ref, mapping):
    if ref is None:
        return None
    return mapping.get(ref, f"unmatched:{ref}")


def _package_key(row):
    return row.get("ifc_class") or row.get("name")


def _package_rank(left, right, phases):
    rank = _group_rank(left, right)
    if rank is not None:
        return rank + (phases.get(left.get("phase_id")) == right.get("phase_id"),
                       left.get("method") == right.get("method"))
    return None


def _package_values(row, phase):
    return {**_fields(row, ("name", "grouping", "method", "ifc_class", "source_rule", "qualification_status")),
            "phase_id": phase, "element_ids": sorted(_members(row))}


def _explicit_interface(interface):
    identity = interface.get("interface_id") or interface.get("registered_interface_id")
    return _REVISION_PREFIX.sub("", identity) if isinstance(identity, str) else None


def _activity_key(row):
    interface = row.get("interface") or {}
    if interface.get("supporting") and interface.get("supported"):
        return row.get("type"), interface["supporting"], interface["supported"]
    return row.get("type"), *sorted(_members(row))


def _activity_rank(left, right, phases):
    a, b = _explicit_interface(left.get("interface") or {}), _explicit_interface(right.get("interface") or {})
    if a and b and a != b:
        return None
    return (bool(a and a == b), left.get("construction_method") == right.get("construction_method"),
            _mapped(left.get("phase_id"), phases) == right.get("phase_id"))


def _activity_values(row, phase, package):
    quantity = row.get("quantity")
    result = _fields(row, ("type", "construction_method", "source_rule", "qualification_status", "schedulable"))
    for key, identity in (("required_inputs", "code"), ("required_resources", "category")):
        result[key] = sorted(row.get(key) or [], key=lambda entry: entry.get(identity) or "")
    interface = row.get("interface")
    return {**result, "element_ids": list(_activity_key(row)[1:]), "phase_id": phase,
            "work_package_id": package,
            "quantity": {k: v for k, v in quantity.items() if k != "basis"} if quantity else None,
            "interface": {**_fields(interface, ("supporting", "supported", "verified")),
                          "identity": _explicit_interface(interface)} if interface else None}


def _endpoint_key(edge, mapping=None):
    start, stop = edge.get("predecessor"), edge.get("successor")
    if mapping is not None:
        start, stop = mapping.get(start), mapping.get(stop)
    return (start, stop) if start and stop else None


def _edge_rank(left, right):
    return (left.get("kind") == right.get("kind"), left.get("relation") == right.get("relation"),
            left.get("rule_id") == right.get("rule_id"))


def _edge_values(edge):
    return _fields(edge, ("kind", "status", "qualification_status", "relation", "rule_id",
                          "lag", "lag_basis", "lag_minutes", "calendar_id"))


def _dependency_diff(baseline, revised, activity_diff):
    a = (baseline.get("dependencies") or {}).get("edges", [])
    b = (revised.get("dependencies") or {}).get("edges", [])
    activity_map = activity_diff["mappings"]
    uncertain = activity_diff["ambiguous"]
    a_uncertain = {gid for row in uncertain for gid in row["baseline_ids"]}
    b_uncertain = {gid for row in uncertain for gid in row["revised_ids"]}
    a_resolved = [edge for edge in a if not a_uncertain.intersection(_endpoint_key(edge) or ())]
    b_resolved = [edge for edge in b if not b_uncertain.intersection(_endpoint_key(edge) or ())]
    pairs, ties = _unique_pairs(a_resolved, b_resolved, lambda edge: _endpoint_key(edge, activity_map),
                                _endpoint_key, _edge_rank)
    tied_ids = (set(row["id"] for row in a_resolved), set(row["id"] for row in b_resolved))
    for edges, key, resolved in ((a, "baseline_ids", tied_ids[0]), (b, "revised_ids", tied_ids[1])):
        for edge in edges:
            if edge["id"] not in resolved:
                tied = {"baseline_ids": [], "revised_ids": [],
                        "reason": "An activity endpoint has ambiguous revision identity"}
                tied[key].append(edge["id"])
                ties.append(tied)
    return _diff(a, b, pairs, ties, _edge_values, _edge_values)


def _interfaces(graph):
    by_contact = {row["id"]: dict(row, interface_type="contact") for row in graph.get("contacts") or []}
    return [
        *by_contact.values(),
        *(dict(row, interface_type="support_candidate", contact=by_contact.get(row.get("contact_id")))
          for row in graph.get("support_candidates") or []),
    ]


def _interface_key(row):
    if row["interface_type"] == "support_candidate":
        return "support_candidate", row.get("supporting"), row.get("supported")
    return "contact", *sorted((row["a"], row["b"]))


def _interface_rank(left, right):
    return (left.get("kind") == right.get("kind"), left.get("normal_axis") == right.get("normal_axis"))


def _interface_values(row):
    if row["interface_type"] == "support_candidate":
        return {**_fields(row, ("basis", "verified")),
                "contact": _interface_values(row["contact"]) if row.get("contact") else None}
    a_below_b = row.get("a_below_b")
    return {**_fields(row, ("kind", "normal_axis", "area_m2")),
            "below_element_id": None if a_below_b is None else row["a"] if a_below_b else row["b"]}


def compare_graphs(baseline, revised):
    """Compare proposed graph rows without confusing revision-bound IDs for semantics."""
    def items(graph, field):
        return graph.get(field) or []

    def packages(graph):
        return [row for row in (graph.get("wbs") or {}).get("nodes", []) if row["level"] == "work_package"]

    def compare(getter, left_key, right_key, rank, left_values, right_values, overlap=False):
        a, b = getter(baseline), getter(revised)
        pairs, ambiguous = _unique_pairs(a, b, left_key, right_key, rank, overlap)
        return _diff(a, b, pairs, ambiguous, left_values, right_values)

    phases = compare(lambda g: items(g, "phases"), _phase_family, _phase_family,
                     _group_rank, _phase_values, _phase_values, overlap=True)
    pm = phases["mappings"]
    wbs = compare(packages, _package_key, _package_key, lambda a, b: _package_rank(a, b, pm),
                  lambda row: _package_values(row, _mapped(row.get("phase_id"), pm)),
                  lambda row: _package_values(row, row.get("phase_id")), overlap=True)
    wm = wbs["mappings"]
    activities = compare(lambda g: items(g, "activities"), _activity_key, _activity_key,
                         lambda a, b: _activity_rank(a, b, pm),
                         lambda row: _activity_values(row, _mapped(row.get("phase_id"), pm),
                                                      _mapped(row.get("work_package_id"), wm)),
                         lambda row: _activity_values(row, row.get("phase_id"), row.get("work_package_id")))
    interfaces = compare(_interfaces, _interface_key, _interface_key, _interface_rank,
                         _interface_values, _interface_values)
    keys = ("engineering_evidence_bound", "missing_inputs", "qualification_status", "timed_schedule_eligible")
    left, right = baseline.get("readiness") or {}, revised.get("readiness") or {}
    qualification = {field: {"before": left.get(field), "after": right.get(field)}
                     for field in keys if not _equivalent(left.get(field), right.get(field))}
    return {"phases": phases, "work_packages": wbs, "activities": activities,
            "dependencies": _dependency_diff(baseline, revised, activities), "interfaces": interfaces,
            "storeys": _storey_diff(baseline, revised),
            "qualification_requirements": qualification}


def _storey_diff(baseline, revised):
    def storeys(graph):
        return [dict(row, id=row["global_id"]) for row in graph.get("storeys") or [] if row.get("global_id")]

    left, right = storeys(baseline), storeys(revised)
    common = {row["id"] for row in left} & {row["id"] for row in right}
    pairs = {gid: gid for gid in common}

    def key(row):
        name, elevation = row.get("name"), row.get("elevation_m")
        return (name, elevation) if name and elevation is not None else None

    # Some export pipelines regenerate storey GUIDs while keeping the level and label.
    fallback, ambiguous = _unique_pairs([row for row in left if row["id"] not in common],
                                        [row for row in right if row["id"] not in common],
                                        key, key, lambda a, b: 0)
    pairs.update(fallback)
    values = lambda row: _fields(row, ("name", "elevation_m"))
    return _diff(left, right, pairs, ambiguous, values, values)


def _property_name(field):
    return re.sub(r"[^a-z0-9]", "", field.split(".")[-1].lower())


def is_comparison_limitation(row):
    """A static parser limitation: identical extracted values and diagnostics on both sides.

    Equivalent evidence on both sides establishes that this occurrence did not change in any
    channel the comparison could observe. The limitation stays reportable as a readiness
    warning, but it is not evidence of a revision.
    """
    diagnostics = row.get("diagnostics") or {}
    before, after = row.get("original_values"), row.get("revised_values")
    if not diagnostics or before is None or after is None:
        return False
    if set(row.get("changes") or {}) - {"metadata"}:
        return False
    return _equivalent(before, after) and _equivalent(diagnostics.get("original"), diagnostics.get("revised"))


def comparison_limitations(comparison):
    """Rows whose partial-comparison diagnostics are shared by both revisions (not revision impacts)."""
    if comparison.get("identical_bytes"):
        return []
    return [{"element_id": row["global_id"], "ifc_class": row.get("ifc_class"),
             "diagnostics": row["diagnostics"], "classification": "COMPARISON_LIMITATION_NOT_A_REVISION_IMPACT"}
            for row in comparison.get("rows") or [] if is_comparison_limitation(row)]


def property_names(entries):
    """Individual property names. A whole added/removed property set is expanded to its members."""
    names = set()
    for item in entries or []:
        expanded = set()
        for side in ("original", "revised"):
            value = item.get(side)
            if isinstance(value, dict):
                expanded |= {_property_name(key) for key in value}
        names |= expanded or {_property_name(item["field"])}
    return names


def _row_categories(row):
    status = row.get("category")
    channels = row.get("changes") or {}
    limitation = is_comparison_limitation(row)
    categories = {status} if status in {"added", "removed", "unresolved", "metadata_only"} else set()
    if limitation:
        categories.discard("unresolved")
    elif row.get("diagnostics"):
        categories.add("unresolved")
    if status in ("added", "removed"):
        return categories
    if channels.get("material"):
        categories.add("material")
    if channels.get("placement"):
        categories.add("spatial_relocation")
    if channels.get("authored_quantities"):
        categories.add("quantity")
        authored = {_property_name(item["field"]) for item in channels["authored_quantities"]}
        if authored & {"overallheightm", "overallwidthm"}:
            categories.add("dimensional")
    geometry = {item["field"].split(".")[-1] for item in channels.get("geometry") or []}
    origin = row.get("s4_comparison_origin")
    allocated = origin in ("authored_dimensions_and_computational_allocation", "computational_allocation_only")
    if allocated:
        categories.add("computational_geometry")
    if any(field.startswith("body_axis_") for field in geometry) and origin != "computational_allocation_only":
        categories.add("dimensional")
    if "mesh_volume_m3" in geometry:
        categories.add("quantity")
    if geometry and not allocated and "dimensional" not in categories:
        # A tessellation signature alone cannot establish substantive change across exports.
        categories.add("unresolved" if geometry == {"mesh_digest"} else "geometry")
    properties = property_names(channels.get("properties"))
    attributes = {_property_name(item["field"]) for item in channels.get("attributes") or []}
    if channels.get("class") or properties & _REVIEW_PROPERTIES or attributes & {"objecttype", "predefinedtype"}:
        categories.add("construction_property")
    if properties - _REVIEW_PROPERTIES - _EXPORT_PROPERTIES and not allocated:
        categories.add("unresolved")
    if not categories and channels:
        ordinary = set(channels) <= {"attributes", "metadata", "properties"} and properties <= _EXPORT_PROPERTIES
        categories.add("metadata_only" if ordinary else "unresolved")
    return categories


def _changed_interfaces(section):
    result = defaultdict(list)
    for action in ("added", "removed", "modified"):
        for entry in section.get(action) or []:
            row = entry.get("after", entry)
            gids = _interface_key(row)[1:]
            evidence = {"change": action, "source": "autonomous graph geometric inference",
                        "before": entry.get("before", row if action == "removed" else None),
                        "after": entry.get("after", row if action == "added" else None)}
            for gid in set(gids):
                if gid is not None:
                    result[gid].append(evidence)
    return result


def _identity_candidates(rows):
    """Flag plausible GUID churn without merging, reassigning or discarding occurrences."""
    indexed = defaultdict(lambda: {"added": [], "removed": []})
    for gid, row in rows.items():
        status = row.get("category")
        if status not in ("added", "removed"):
            continue
        values = row.get("revised_values" if status == "added" else "original_values") or {}
        digest = (values.get("geometry") or {}).get("mesh_digest")
        location = values.get("placement")
        if digest and location:
            indexed[(row.get("ifc_class"), digest, tuple(tuple(line) for line in location))][status].append(gid)
    candidates = {}
    for presence in indexed.values():
        if not (presence["added"] and presence["removed"]):
            continue
        for gid in presence["added"]:
            candidates[gid] = sorted(presence["removed"])
        for gid in presence["removed"]:
            candidates[gid] = sorted(presence["added"])
    return candidates


def classify_changes(comparison, baseline, revised, *, opening_hosts_by_revision=None, graph_diff=None):
    """Keep IFC evidence distinct from graph-derived contact and containment changes."""
    if comparison.get("identical_bytes"):
        return []
    baseline_elements = {r["global_id"]: r for r in baseline.get("elements") or []}
    revised_elements = {r["global_id"]: r for r in revised.get("elements") or []}
    rows = {r["global_id"]: r for r in comparison.get("rows") or []}
    identity_candidates = _identity_candidates(rows)
    hosts = opening_hosts_by_revision or {}
    old_hosts, new_hosts = hosts.get("original", {}), hosts.get("revised", {})
    events = defaultdict(list)
    for gid in sorted(old_hosts.keys() | new_hosts.keys() | rows.keys()):
        opening = rows.get(gid, {})
        before, after = old_hosts.get(gid, []), new_hosts.get(gid, [])
        opening_change = _row_categories(opening) - {"metadata_only", "unresolved"}
        if not (before != after or opening.get("ifc_class", "").startswith("IfcOpening") and opening_change):
            continue
        event = {"opening_id": gid, "before_hosts": before, "after_hosts": after,
                 "source": "IFC opening element and IfcRelVoidsElement",
                 "changes": opening.get("changes") or {}, "diagnostics": opening.get("diagnostics") or {}}
        for owner in set(before + after + [gid]):
            events[owner].append(event)
    graph_diff = compare_graphs(baseline, revised) if graph_diff is None else graph_diff
    interfaces = _changed_interfaces(graph_diff.get("interfaces") or {})
    storeys = graph_diff.get("storeys") or {}
    storey_mapping = storeys.get("mappings", {})
    storey_definitions = {item["before"]["id"]: item["changes"] for item in storeys.get("modified", [])}
    classified = []
    for gid in sorted(rows.keys() | events.keys() | interfaces.keys() | baseline_elements.keys() & revised_elements.keys()):
        row = rows.get(gid, {})
        categories = _row_categories(row)
        old_element, new_element = baseline_elements.get(gid), revised_elements.get(gid)
        before_storey, after_storey = [_fields(item, ("storey_global_id", "storey_name")) if item else None
                                      for item in (old_element, new_element)]
        storey_definition = None
        storey = False
        if before_storey is not None and after_storey is not None:
            old_id = before_storey["storey_global_id"]
            storey_definition = storey_definitions.get(old_id)
            storey = (storey_mapping.get(old_id, old_id) != after_storey["storey_global_id"]
                      or before_storey["storey_name"] != after_storey["storey_name"] or bool(storey_definition))
        if storey:
            categories.add("storey")
        if gid in interfaces:
            categories.add("physical_interface")
        if gid in identity_candidates:
            categories.add("unresolved")
        if gid in events:
            categories.add("opening")
            if any(not e["before_hosts"] and not e["after_hosts"] or
                   len(e["before_hosts"]) > 1 or len(e["after_hosts"]) > 1 for e in events[gid]):
                categories.add("unresolved")
        if not categories:
            continue
        if len(categories) > 1:
            categories.discard("metadata_only")
        classified.append({
            "element_id": gid, "ifc_class": row.get("ifc_class") or (new_element or old_element or {}).get("ifc_class"),
            "categories": sorted(categories), "source_status": row.get("category"),
            "origin": row.get("s4_comparison_origin") or "uploaded_ifc_observation" if row else None,
            "before": row.get("original_values"),
            "after": row.get("revised_values"),
            "evidence": {"changes": row.get("changes") or {}, "diagnostics": row.get("diagnostics") or {},
                         "confidence": row.get("confidence"), "opening": events.get(gid, []),
                         "interfaces": interfaces.get(gid, []),
                         "possible_shared_identity": identity_candidates.get(gid, []),
                         "storey": {"before": before_storey, "after": after_storey,
                                    "definition_changes": storey_definition} if storey else None},
        })
    return classified
