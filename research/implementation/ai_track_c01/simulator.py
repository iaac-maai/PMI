"""AI track Phase A: independent deterministic resource-constrained dispatch simulator.

Pure Python. Labels produced here are simulator outputs on synthetic projects
(label_origin = simulator, scope hypothetical_fixture_only); they are not real
construction outcomes. See PROTOCOL.md section 3 for the exact policy.

Time is integer calendar minutes from Monday 00:00 (t = 0). Durations and all
label quantities are working minutes unless the name ends in ``_cal``.
"""
from __future__ import annotations

DAY = 1440
WEEK = 7 * DAY
DEFAULT_WINDOWS = ((480, 720), (780, 1020))  # 08:00-12:00, 13:00-17:00
DEFAULT_WORKDAYS = (0, 1, 2, 3, 4)  # Monday..Friday


class Calendar:
    """Weekly calendar of working windows, tick = 1 minute, half-open windows [a, b)."""

    def __init__(self, windows=DEFAULT_WINDOWS, workdays=DEFAULT_WORKDAYS):
        self.wins = sorted((d * DAY + a, d * DAY + b) for d in workdays for a, b in windows)
        self.per_week = sum(b - a for a, b in self.wins)
        if self.per_week <= 0:
            raise ValueError("calendar has no working time")

    def worked(self, t: int) -> int:
        """Working minutes in [0, t)."""
        q, r = divmod(int(t), WEEK)
        acc = q * self.per_week
        for a, b in self.wins:
            if r <= a:
                break
            acc += min(r, b) - a
        return acc

    def inverse(self, n: int) -> int:
        """Smallest t with worked(t) >= n."""
        if n <= 0:
            return 0
        q, rem = divmod(int(n), self.per_week)
        if rem == 0:
            return (q - 1) * WEEK + self.wins[-1][1]
        cum = 0
        for a, b in self.wins:
            if cum + (b - a) >= rem:
                return q * WEEK + a + (rem - cum)
            cum += b - a
        raise AssertionError("unreachable")

    def is_working(self, t: int) -> bool:
        return self.worked(t + 1) - self.worked(t) == 1

    def next_working(self, t: int) -> int:
        """Earliest working instant >= t."""
        return self.inverse(self.worked(t) + 1) - 1

    def between(self, a: int, b: int) -> int:
        """Working minutes in [a, b)."""
        return self.worked(b) - self.worked(a)

    def finish(self, start: int, duration_wm: int) -> int:
        return self.inverse(self.worked(start) + duration_wm) if duration_wm > 0 else start


def rpw_priority(durations, edges):
    """Rank positional weight: longest working-minute path from the activity to any sink,
    including its own duration (holds ignored). Higher = dispatched first."""
    n = len(durations)
    succ = [[] for _ in range(n)]
    indeg = [0] * n
    for p, s, _h in edges:
        succ[p].append(s)
        indeg[s] += 1
    order, stack = [], [i for i in range(n) if indeg[i] == 0]
    deg = indeg[:]
    while stack:
        i = stack.pop()
        order.append(i)
        for s in succ[i]:
            deg[s] -= 1
            if deg[s] == 0:
                stack.append(s)
    if len(order) != n:
        raise ValueError("precedence graph has a cycle")
    rpw = [0] * n
    for i in reversed(order):
        rpw[i] = durations[i] + max((rpw[s] for s in succ[i]), default=0)
    return rpw


def dispatch(durations, demands, capacities, edges, calendar: Calendar | None = None,
             unconstrained: bool = False):
    """Deterministic list dispatch (parallel schedule-generation scheme, activities considered
    serially in priority order at each decision time). Returns per-activity schedule dict."""
    cal = calendar or Calendar()
    n, k = len(durations), len(capacities)
    if not unconstrained:
        for i in range(n):
            for r in range(k):
                if demands[i][r] > capacities[r]:
                    raise ValueError(f"activity {i} demand exceeds capacity on resource {r}")
    preds = [[] for _ in range(n)]
    succ = [[] for _ in range(n)]
    for p, s, h in edges:
        if h < 0:
            raise ValueError("negative hold")
        preds[s].append((p, int(h)))
        succ[p].append(s)
    rpw = rpw_priority(durations, edges)
    remaining = [len(preds[i]) for i in range(n)]
    release = [0] * n
    pred_finish = [0] * n
    start = [None] * n
    finish = [None] * n
    pool = {i for i in range(n) if remaining[i] == 0}
    running = []  # (finish, i)
    avail = list(capacities)
    t = cal.next_working(0)
    unstarted = n
    while unstarted or running:
        done = [(f, i) for f, i in running if f <= t]
        if done:
            running = [(f, i) for f, i in running if f > t]
            for f, i in done:
                if not unconstrained:
                    for r in range(k):
                        avail[r] += demands[i][r]
                for s in succ[i]:
                    remaining[s] -= 1
                    if remaining[s] == 0:
                        pred_finish[s] = max(finish[p] for p, _h in preds[s])
                        release[s] = max(finish[p] + h for p, h in preds[s])
                        pool.add(s)
        cands = sorted((i for i in pool if release[i] <= t), key=lambda i: (-rpw[i], i))
        for i in cands:
            if unconstrained or all(demands[i][r] <= avail[r] for r in range(k)):
                if not unconstrained:
                    for r in range(k):
                        avail[r] -= demands[i][r]
                start[i] = t
                finish[i] = cal.finish(t, durations[i])
                running.append((finish[i], i))
                pool.discard(i)
                unstarted -= 1
        events = [f for f, _i in running if f > t] + [release[i] for i in pool if release[i] > t]
        if not events:
            if unstarted:
                raise RuntimeError("dispatch deadlock")
            break
        t = cal.next_working(min(events))
    return {"start_cal": start, "finish_cal": finish, "release_cal": release,
            "pred_finish_cal": pred_finish, "rpw": rpw}


def simulate(durations, demands, capacities, edges, calendar: Calendar | None = None):
    """Run the constrained and the unconstrained reference dispatch and derive labels.

    Primary label  resource_wait_wm[i] = working minutes in [release_i, start_i)
    Secondary      displacement_wm[i]  = working minutes in [start_i^unconstrained, start_i)
    Decomposition  displacement_wm = propagated_wm + resource_wait_wm (exact)
    """
    cal = calendar or Calendar()
    con = dispatch(durations, demands, capacities, edges, cal)
    unc = dispatch(durations, demands, capacities, edges, cal, unconstrained=True)
    n = len(durations)
    out = {k: [] for k in ("resource_wait_wm", "displacement_wm", "propagated_wm",
                           "hold_extension_cal", "nonworking_in_wait_cal")}
    for i in range(n):
        s, r = con["start_cal"][i], con["release_cal"][i]
        e = cal.next_working(r)
        su = unc["start_cal"][i]
        wait = cal.between(r, s)
        prop = cal.between(su, e)
        if su > e or s < e:
            raise AssertionError("monotonicity violated")
        out["resource_wait_wm"].append(wait)
        out["propagated_wm"].append(prop)
        out["displacement_wm"].append(cal.between(su, s))
        out["hold_extension_cal"].append(r - con["pred_finish_cal"][i])
        out["nonworking_in_wait_cal"].append((s - e) - wait)
    out["constrained"] = con
    out["unconstrained"] = unc
    out["label_origin"] = "simulator"
    return out


def simulate_project(project, calendar: Calendar | None = None):
    return simulate(project.durations, project.demands, project.capacities, project.edges, calendar)
