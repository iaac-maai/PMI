"""Resource lifecycle and release-event dependency graph (T12, research-only).

Events are atomic points of one element's lifecycle: FORM, POUR, RELEASE and STRIP. RELEASE
(the element may carry the next element) and STRIP (forms physically removed) are distinct events.
A reservation holds `units` of a pool from the moment its acquire event executes until its release
event executes. Pool capacity has three distinct states: an integer >= 0 (zero is a real capacity),
None (explicitly unconstrained) and MISSING (unknown, refused by the analysis).

Feasibility is decided by graph and resource-holding reasoning only: precedence-cycle detection, a
counting bound over reservations that are forced to overlap, and an exhaustive search over event
orders (down-sets of the precedence order). No duration, calendar, cost, CPM or CP-SAT is involved,
and this module imports nothing outside the standard library.

Scope: hypothetical_fixture_only. A result about a synthetic graph says nothing about any real
project, and nothing here is engineering approval.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

MISSING = "MISSING"
EVENT_NAMES = ("FORM", "POUR", "RELEASE", "STRIP")
COUNTING_RESERVATION_LIMIT = 40


@dataclass(frozen=True)
class Issue:
    code: str
    path: str
    message: str


@dataclass(frozen=True)
class ResourcePool:
    pool_id: str
    capacity: object  # int >= 0, None (unconstrained) or MISSING


@dataclass(frozen=True)
class Reservation:
    reservation_id: str
    pool_id: str
    units: int
    acquire_event: str
    release_event: str


@dataclass(frozen=True)
class LifecycleGraph:
    events: tuple
    edges: tuple
    pools: tuple
    reservations: tuple


@dataclass
class Analysis:
    status: str  # FEASIBLE | INFEASIBLE | UNDECIDED | INVALID
    method: str
    certificate: dict = field(default_factory=dict)
    witness_order: list | None = None
    deadlocks: list = field(default_factory=list)
    explored_states: int = 0
    issues: list = field(default_factory=list)


def element_event(element, name):
    if name not in EVENT_NAMES:
        raise ValueError(f"Unknown lifecycle event {name!r}; expected one of {EVENT_NAMES}.")
    return f"{element}:{name}"


def chain_edges(element):
    """The intra-element order FORM -> POUR -> RELEASE -> STRIP (RELEASE and STRIP stay distinct)."""
    return [(element_event(element, left), element_event(element, right))
            for left, right in zip(EVENT_NAMES, EVENT_NAMES[1:])]


def find_cycles(edges):
    """Return the cycles found by a deterministic depth-first search (first node repeated last)."""
    adjacency = defaultdict(set)
    nodes = set()
    for left, right in edges:
        adjacency[left].add(right)
        nodes |= {left, right}
    ordered = {node: sorted(adjacency[node]) for node in nodes}
    state, cycles = {}, []
    for root in sorted(nodes):
        if root in state:
            continue
        state[root] = 1
        path, stack = [root], [(root, iter(ordered[root]))]
        while stack:
            node, successors = stack[-1]
            for nxt in successors:
                if nxt not in state:
                    state[nxt] = 1
                    path.append(nxt)
                    stack.append((nxt, iter(ordered[nxt])))
                    break
                if state[nxt] == 1:
                    cycles.append(path[path.index(nxt):] + [nxt])
            else:
                state[node] = 2
                path.pop()
                stack.pop()
    return cycles


def reachability(graph):
    """Strict ancestors (`before`) and descendants (`after`) of every event."""
    successors, predecessors = defaultdict(set), defaultdict(set)
    for left, right in graph.edges:
        successors[left].add(right)
        predecessors[right].add(left)

    def closure(start, relation):
        seen, queue = set(), deque(relation[start])
        while queue:
            node = queue.popleft()
            if node not in seen:
                seen.add(node)
                queue.extend(relation[node])
        return seen

    return {event: {"before": closure(event, predecessors), "after": closure(event, successors)}
            for event in graph.events}


def _is_count(value):
    return isinstance(value, int) and not isinstance(value, bool)


def validate_graph(graph):
    issues = []
    events = set(graph.events)
    if len(events) != len(graph.events):
        issues.append(Issue("DUPLICATE_ID", "events", "Duplicate event identifiers."))
    for index, (left, right) in enumerate(graph.edges):
        for node in (left, right):
            if node not in events:
                issues.append(Issue("UNKNOWN_EVENT", f"edges[{index}]", f"Unknown event {node!r}."))
    pool_ids = set()
    for index, pool in enumerate(graph.pools):
        path = f"pools[{index}]"
        if pool.pool_id in pool_ids:
            issues.append(Issue("DUPLICATE_ID", path, f"Duplicate pool {pool.pool_id!r}."))
        pool_ids.add(pool.pool_id)
        if isinstance(pool.capacity, str) and pool.capacity == MISSING:
            issues.append(Issue("CAPACITY_MISSING", path, f"Capacity of {pool.pool_id!r} is MISSING."))
        elif pool.capacity is not None and (not _is_count(pool.capacity) or pool.capacity < 0):
            issues.append(Issue("INVALID_CAPACITY", path, "Capacity must be an integer >= 0, None or MISSING."))
    reservation_ids = set()
    for index, res in enumerate(graph.reservations):
        path = f"reservations[{index}]"
        if res.reservation_id in reservation_ids:
            issues.append(Issue("DUPLICATE_ID", path, f"Duplicate reservation {res.reservation_id!r}."))
        reservation_ids.add(res.reservation_id)
        if res.pool_id not in pool_ids:
            issues.append(Issue("UNKNOWN_POOL", path, f"Unknown pool {res.pool_id!r}."))
        if not _is_count(res.units) or res.units < 1:
            issues.append(Issue("INVALID_UNITS", path, "Units must be an integer >= 1."))
        for node in (res.acquire_event, res.release_event):
            if node not in events:
                issues.append(Issue("UNKNOWN_EVENT", path, f"Unknown event {node!r}."))
    if issues:
        return issues
    cycles = find_cycles(graph.edges)
    for cycle in cycles:
        issues.append(Issue("PRECEDENCE_CYCLE", "edges", " -> ".join(cycle)))
    if cycles:
        return issues
    reach = reachability(graph)
    for index, res in enumerate(graph.reservations):
        if res.release_event not in reach[res.acquire_event]["after"]:
            issues.append(Issue("RESERVATION_NOT_ORDERED", f"reservations[{index}]",
                                f"{res.release_event} is not forced after {res.acquire_event}."))
    return issues


def _max_weight_clique(weights, adjacent):
    best = [0, []]

    def expand(current, weight, candidates):
        if weight > best[0]:
            best[0], best[1] = weight, list(current)
        if weight + sum(weights[c] for c in candidates) <= best[0]:
            return
        for position, node in enumerate(candidates):
            rest = [other for other in candidates[position + 1:] if other in adjacent[node]]
            current.append(node)
            expand(current, weight + weights[node], rest)
            current.pop()

    expand([], 0, list(range(len(weights))))
    return best[0], best[1]


def _counting_certificate(graph, reach):
    """Sound infeasibility proof: reservations forced to overlap whose units exceed a pool capacity."""
    for pool in sorted(graph.pools, key=lambda p: p.pool_id):
        if pool.capacity is None:
            continue
        members = sorted((r for r in graph.reservations if r.pool_id == pool.pool_id),
                         key=lambda r: r.reservation_id)
        for res in members:
            if res.units > pool.capacity:
                return {"kind": "UNIT_EXCEEDS_CAPACITY", "pool_id": pool.pool_id,
                        "capacity": pool.capacity, "required_units": res.units,
                        "reservation_ids": [res.reservation_id]}
        if not members or len(members) > COUNTING_RESERVATION_LIMIT:
            continue
        adjacent = {i: set() for i in range(len(members))}
        for i, a in enumerate(members):
            for j, b in enumerate(members):
                # forced overlap: each acquires strictly before the other releases, in every order
                if i != j and b.release_event in reach[a.acquire_event]["after"] \
                        and a.release_event in reach[b.acquire_event]["after"]:
                    adjacent[i].add(j)
        weight, clique = _max_weight_clique([r.units for r in members], adjacent)
        if weight > pool.capacity:
            return {"kind": "FORCED_OVERLAP", "pool_id": pool.pool_id, "capacity": pool.capacity,
                    "required_units": weight, "reservation_ids": [members[i].reservation_id for i in clique]}
    return None


def _search(graph, state_limit):
    names = sorted(graph.events)
    index = {name: i for i, name in enumerate(names)}
    predecessors = [0] * len(names)
    for left, right in graph.edges:
        predecessors[index[right]] |= 1 << index[left]
    capacity = {p.pool_id: p.capacity for p in graph.pools}
    reservations = sorted(graph.reservations, key=lambda r: r.reservation_id)
    acquire_pools = defaultdict(set)
    for res in reservations:
        if capacity[res.pool_id] is not None:
            acquire_pools[index[res.acquire_event]].add(res.pool_id)

    def used(mask, pool_id):
        return sum(r.units for r in reservations if r.pool_id == pool_id
                   and mask >> index[r.acquire_event] & 1 and not mask >> index[r.release_event] & 1)

    def blocked_pool(mask, event):
        for pool_id in sorted(acquire_pools.get(event, ())):
            if used(mask, pool_id) > capacity[pool_id]:
                return pool_id
        return None

    full = (1 << len(names)) - 1
    parent, stack, dead_ends = {0: None}, [0], []
    while stack:
        mask = stack.pop()
        if mask == full:
            order, node = [], mask
            while parent[node] is not None:
                node, event = parent[node]
                order.append(names[event])
            return "FEASIBLE", list(reversed(order)), [], len(parent), 0
        moves, waiting = [], []
        for event in range(len(names)):
            if mask >> event & 1 or predecessors[event] & ~mask:
                continue
            new = mask | 1 << event
            pool_id = blocked_pool(new, event)
            if pool_id is None:
                moves.append((new, event))
            else:
                waiting.append({"event": names[event], "pool_id": pool_id})
        if not moves:
            dead_ends.append({
                "executed": [names[i] for i in range(len(names)) if mask >> i & 1],
                "open_reservations": [r.reservation_id for r in reservations
                                      if mask >> index[r.acquire_event] & 1
                                      and not mask >> index[r.release_event] & 1],
                "waiting": waiting})
        for new, event in reversed(moves):
            if new not in parent:
                parent[new] = (mask, event)
                stack.append(new)
        if len(parent) > state_limit:
            return "UNDECIDED", None, [], len(parent), 0
    return "INFEASIBLE", None, dead_ends[:5], len(parent), len(dead_ends)


def analyze(graph, *, exhaustive=False, state_limit=1_000_000):
    """Decide whether some order of the events respects precedence and every pool capacity.

    With exhaustive=False a counting certificate (sound, never a guess) may settle infeasibility
    early. The search itself is exact; when it exceeds `state_limit` the result is UNDECIDED.
    """
    issues = validate_graph(graph)
    if any(issue.code == "PRECEDENCE_CYCLE" for issue in issues) and all(
            issue.code == "PRECEDENCE_CYCLE" for issue in issues):
        return Analysis("INFEASIBLE", "PRECEDENCE_CYCLE", {"cycles": find_cycles(graph.edges)}, issues=issues)
    if issues:
        return Analysis("INVALID", "INVALID_GRAPH", issues=issues)
    if not exhaustive:
        certificate = _counting_certificate(graph, reachability(graph))
        if certificate:
            return Analysis("INFEASIBLE", "COUNTING_BOUND", certificate)
    status, order, deadlocks, explored, dead_end_count = _search(graph, state_limit)
    if status == "UNDECIDED":
        return Analysis("UNDECIDED", "STATE_LIMIT", {"state_limit": state_limit}, explored_states=explored)
    certificate = {"dead_end_count": dead_end_count} if status == "INFEASIBLE" else {}
    return Analysis(status, "TOPOLOGICAL_RESOURCE_SEARCH", certificate, order, deadlocks, explored)
