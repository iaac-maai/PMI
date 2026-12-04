"""Isolated S4 precedence translation and untimed review graph."""

from collections import Counter, defaultdict, deque
from copy import deepcopy
from dataclasses import asdict, dataclass
from uuid import NAMESPACE_URL, uuid5

from pmi_core.construction.resource_lifecycle import EVENT_NAMES, chain_edges, element_event, find_cycles


ROLE_ENDPOINTS = {
    "support": {("COL", "RELEASE", "BEAM", "FORM"), ("BEAM", "RELEASE", "SLAB", "FORM")},
    "resource_retention": {("SLAB", "STRIP", "BEAM", "STRIP")},
    "stop_end_removal": {("COL", "STRIP", "SLAB", "FORM")},
}
ENDPOINT_FIELDS = ("predecessor_global_id", "predecessor_event", "successor_global_id", "successor_event")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(*parts):
    return str(uuid5(NAMESPACE_URL, "pmi:s4:untimed:" + "/".join(parts)))


def pending_provenance(data):
    require(isinstance(data, dict) and data.get("approval_state") == "PENDING" and data.get("evidence_ref"),
            "Expected source evidence with pending approval.")
    return deepcopy(data)


@dataclass(frozen=True)
class Dependency:
    id: str
    revision: str
    source_sha256: str
    predecessor: str
    successor: str
    role: str
    relation: str
    lag_minutes: int
    lag_basis: str
    calendar_id: str | None
    declaration_provenance: dict
    workbook_provenance: dict


def translate_links(version, source_sha, elements, rows, registered_calendars=()):
    edges = {}
    for row in rows:
        declaration = row.get("confirmed_declaration")
        require(isinstance(declaration, dict), "Unconfirmed dependency declaration.")
        expected = tuple(row.get(field) for field in ENDPOINT_FIELDS)
        require(expected == tuple(declaration.get(field) for field in ENDPOINT_FIELDS),
                "Confirmed dependency endpoints contradict the workbook candidate.")
        before, first, after, last = expected
        require(before in elements and after in elements and before != after, "Invalid revision-scoped endpoint.")
        require(first in EVENT_NAMES and last in EVENT_NAMES, "Unknown lifecycle event.")
        role = row.get("role")
        require((elements[before]["family"], first, elements[after]["family"], last)
                in ROLE_ENDPOINTS.get(role, set()) and row.get("relation") == "FS", "Unsupported S4 dependency role.")
        lag = declaration.get("lag_minutes")
        lag_basis = declaration.get("lag_basis")
        calendar = declaration.get("calendar_id")
        require(type(lag) is int and lag >= 0, "Expected explicit nonnegative integer lag.")
        require((lag_basis == "elapsed" and calendar is None)
                or (lag_basis == "working" and isinstance(calendar, str) and calendar in registered_calendars),
                "Elapsed lag requires no calendar. Working lag requires a registered calendar.")
        predecessor, successor = element_event(before, first), element_event(after, last)
        key = (predecessor, successor)
        require(key not in edges, "Duplicate or contradictory cross-element dependency.")
        edges[key] = Dependency(identity(version, source_sha, *key), version, source_sha, *key,
                                role, "FS", lag, lag_basis, calendar, pending_provenance(declaration.get("provenance")),
                                pending_provenance(row.get("provenance")))
    return [edges[key] for key in sorted(edges)]


def path(edges, source, destination):
    adjacent = defaultdict(set)
    for left, right in edges:
        adjacent[left].add(right)
    queue, seen = deque([[source]]), {source}
    while queue:
        route = queue.popleft()
        if route[-1] == destination:
            return route
        for node in sorted(adjacent[route[-1]] - seen):
            seen.add(node)
            queue.append([*route, node])
    return None


def joint_endpoint(endpoint, elements):
    require(isinstance(endpoint, dict) and endpoint.get("element_global_id") in elements
            and endpoint.get("event") in EVENT_NAMES, "Invalid or foreign joint endpoint.")
    return element_event(endpoint["element_global_id"], endpoint["event"])


def compile_joint_obligations(version, source_sha, elements, interfaces, supersessions):
    obligations, seen = [], set()
    for item in sorted(interfaces, key=lambda row: row["interface_id"]):
        interface = item["interface_id"]
        require(interface.startswith(version + ":") and interface not in seen, "Duplicate or foreign joint interface.")
        seen.add(interface)
        current = item.get("dependencies")
        require(isinstance(current, dict), "Missing joint endpoint declaration.")
        start, end = current.get("after"), current.get("before")
        predecessor, successor = joint_endpoint(start, elements), joint_endpoint(end, elements)
        members = {start["element_global_id"], end["element_global_id"]}
        require(len(members) == 2 and members == set(item["element_global_ids"])
                and item.get("owner_element_global_id") == end["element_global_id"], "Contradictory joint members or owner.")
        address = f"joints/{version}/{interface}/dependencies"
        superseded = supersessions.get(address)
        expected_pair = {"horizontal": ("RELEASE", "POUR"), "vertical": ("STRIP", "FORM")}.get(item.get("orientation"))
        require((start["event"], end["event"]) == expected_pair, "Unrecognized S4 joint ordering.")
        require((superseded is not None) == (item["orientation"] == "vertical"),
                "Vertical bounds must come from registered supersessions.")
        if superseded:
            require(superseded["after"] == current and superseded["before"] != current, "Joint supersession differs from source.")
            joint_endpoint(superseded["before"]["after"], elements)
            joint_endpoint(superseded["before"]["before"], elements)
        prepare = identity(version, source_sha, interface, "joint_preparation")
        inspect = identity(version, source_sha, interface, "inspection")
        blockers = [field for field in ("effort", "inspection") if not item.get(field)]
        obligations.append({
            "interface_id": interface,
            "orientation": item["orientation"],
            "owner_global_id": item["owner_element_global_id"],
            "predecessor": predecessor,
            "successor": successor,
            "declared_bounds": deepcopy(current),
            "supersession": deepcopy(superseded),
            "provenance": pending_provenance(item.get("field_provenance", {}).get("dependencies")),
            "preview_nodes": [{"id": prepare, "kind": "joint_preparation"}, {"id": inspect, "kind": "inspection"}],
            "preview_order": [[predecessor, prepare], [prepare, inspect], [inspect, successor]],
            "execution_authorized": False,
            "missing_joint_fields": blockers,
        })
    require({address for address in supersessions if address.startswith(f"joints/{version}/")} ==
            {f"joints/{version}/{row['interface_id']}/dependencies" for row in obligations if row["supersession"]},
            "Incomplete vertical supersession inventory.")
    return obligations


def compile_preview(version, source_sha, section, intake, observed, supersessions):
    require(section["source_sha256"] == observed["source_sha256"] == source_sha
            and version == observed["version"], "Dependency evidence bound to a different source or revision.")
    elements = section["elements"]
    chains = [pair for gid in sorted(elements) for pair in chain_edges(gid)]
    previous = [tuple(row["ids"]) for row in observed["untimed_lifecycle_edges"]]
    require(set(previous) == set(chains) and not observed["qualification_dependency_events"],
            "Stored production graph differs from its untimed-loss checkpoint.")
    typed = translate_links(version, source_sha, elements, intake["dependency_candidates"])
    declared = {(row["from"], row["to"], row["role"]) for row in observed["confirmed_intake_links"]}
    require(declared == {(row.predecessor, row.successor, row.role) for row in typed},
            "Typed graph does not contain exactly the verified declared links.")
    preview = chains + [(row.predecessor, row.successor) for row in typed]
    require(not find_cycles(preview), "Cycle in isolated translation.")
    obligations = compile_joint_obligations(version, source_sha, elements,
                                            intake["joint_preparation"]["interfaces"], supersessions)
    joint_order = [tuple(pair) for row in obligations for pair in row["preview_order"]]
    require(not find_cycles(preview + joint_order), "Cycle in the symbolic joint-order rehearsal.")
    horizontal = []
    for row in obligations:
        if row["orientation"] != "horizontal":
            continue
        start, end = row["predecessor"], row["successor"]
        candidate = path(preview, start, end)
        require(candidate is not None, f"Confirmed horizontal bound is unreachable: {row['interface_id']}.")
        horizontal.append({
            "interface_id": row["interface_id"], "source": start, "destination": end,
            "previous_untimed_path": path(previous, start, end),
            "isolated_candidate_path": candidate,
            "isolated_candidate_direct": (start, end) in preview,
        })
    observed_interfaces = {row["interface_id"]: (row["source_id"], row["destination_id"])
                           for row in observed["comparison"]}
    require(observed_interfaces == {row["interface_id"]: (row["source"], row["destination"]) for row in horizontal},
            "Horizontal bounds differ from the verified inventory.")
    return {
        "revision": version, "source_sha256": source_sha, "status": "isolated_untimed_review_candidate",
        "cross_element_dependencies": [asdict(row) for row in typed],
        "intra_element_event_edges": [[left, right] for left, right in chains],
        "executable_cross_element_dependencies": [],
        "horizontal_reachability": horizontal,
        "joint_obligations": obligations,
        "inventory": {
            "physical_contact_instances": len(observed["geometry_contacts"]),
            "physical_support_relationship_records": len(observed["support_relationships"]),
            "qualification_package_local_edges": len(observed["qualification_package_dependencies"]),
            "previous_cross_element_dependency_edges": len(observed["qualification_dependency_events"]),
            "isolated_candidate_cross_element_dependency_edges": len(typed),
            "isolated_roles": dict(Counter(row.role for row in typed)),
            "previous_reachable_horizontal_bounds": sum(row["previous_untimed_path"] is not None for row in horizontal),
            "isolated_candidate_reachable_horizontal_bounds": sum(row["isolated_candidate_path"] is not None for row in horizontal),
            "vertical_supersessions": sum(row["supersession"] is not None for row in obligations),
            "blocked_joint_obligations": len(obligations),
        },
        "execution_authorized": False,
    }
