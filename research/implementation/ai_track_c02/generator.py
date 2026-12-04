"""AI track Phase A: independent synthetic project generator (hypothetical fixtures only).

Every project is synthetic: hypothetical_fixture = True, real_project_eligible = False.
Families, variants and splits are defined in PROTOCOL.md section 4 and mirrored here.
Resource slots: R0 formwork crew, R1 rebar crew, R2 crane, R3 concrete crew (frame
families); other topologies use the four slots as generic crews.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

K = 4
MASTER_SEED = 20261130
SMOKE_SEED = 999
N_BASE_PER_FAMILY = 60
VARIANTS = ("base", "tight", "unconstrained")

FAMILIES = {
    "F1_frame_low": dict(no=1, topology="frame", contention="low", storeys=(2, 3), zones=(2, 3), cap=(2, 3), hold=(1440, 2880)),
    "F2_frame_high": dict(no=2, topology="frame", contention="high", storeys=(3, 4), zones=(3, 4), cap=(1, 2), hold=(1440, 2880)),
    "F3_repetitive_low": dict(no=3, topology="repetitive", contention="low", units=(8, 12), trades=(4, 5), cap=(2, 3)),
    "F4_repetitive_high": dict(no=4, topology="repetitive", contention="high", units=(10, 15), trades=(5, 6), cap=(1, 2)),
    "F5_layered_sparse": dict(no=5, topology="layered", contention="mixed", layers=(5, 8), width=(6, 12), p=0.2, cap=(2, 4)),
    "F6_layered_dense": dict(no=6, topology="layered", contention="mixed", layers=(6, 10), width=(6, 14), p=0.45, cap=(1, 3)),
    "F7_chains_low": dict(no=7, topology="chains", contention="low", chains=(8, 12), length=(4, 6), cap=(3, 4)),
    "F8_chains_high": dict(no=8, topology="chains", contention="high", chains=(10, 15), length=(4, 8), cap=(1, 2)),
    "F9_frame_holds": dict(no=9, topology="frame", contention="mixed", storeys=(3, 5), zones=(2, 3), cap=(1, 3), hold=(2880, 7200)),
    "F10_hub_fan": dict(no=10, topology="hub", contention="mixed", stages=(4, 7), fan=(7, 15), cap=(1, 3)),
}

SPLITS = {
    "train": ("F1_frame_low", "F2_frame_high", "F3_repetitive_low", "F5_layered_sparse", "F7_chains_low"),
    "val": ("F4_repetitive_high", "F8_chains_high"),
    "test_A": ("F6_layered_dense", "F9_frame_holds"),
    "test_B": ("F10_hub_fan",),
}

FRAME_ROLES = (  # (role, base duration wm, resource slots with demand 1)
    ("set_out", 240, ()), ("column_rebar", 960, (1,)), ("column_formwork", 720, (0,)),
    ("column_pour", 240, (2, 3)), ("slab_formwork", 1440, (0,)), ("slab_rebar", 1200, (1,)),
    ("slab_pour", 480, (2, 3)), ("strip", 480, (0,)),
)


@dataclass
class Project:
    project_id: str
    group_id: str
    family: str
    topology: str
    contention: str
    variant: str
    durations: list
    demands: list
    capacities: list
    edges: list  # (predecessor, successor, hold_cal_minutes)
    meta: dict = field(default_factory=lambda: {
        "hypothetical_fixture": True, "label_origin": "simulator",
        "real_project_eligible": False, "scope": "hypothetical_fixture_only"})

    @property
    def n(self):
        return len(self.durations)


def split_of(family: str) -> str:
    for split, fams in SPLITS.items():
        if family in fams:
            return split
    raise KeyError(family)


def _ri(rng, lo_hi):
    lo, hi = lo_hi
    return int(rng.integers(lo, hi + 1))


def _dur(rng, base):
    d = float(base) * float(np.exp(rng.normal(0.0, 0.4)))
    return int(min(4800, max(60, 30 * round(d / 30))))


def _demand_row(rng, slots, caps):
    row = [0] * K
    for r in slots:
        row[r] = 2 if (caps[r] >= 2 and rng.random() < 0.3) else 1
    return row


def _random_slots(rng, probs=(0.1, 0.7, 0.2)):
    m = int(rng.choice(3, p=probs))
    return tuple(sorted(rng.choice(K, size=m, replace=False).tolist())) if m else ()


def _frame(rng, f, caps):
    S, Z = _ri(rng, f["storeys"]), _ri(rng, f["zones"])
    dur, dem, edges, idx = [], [], [], {}
    for s in range(S):
        for z in range(Z):
            for j, (_role, base, slots) in enumerate(FRAME_ROLES):
                idx[(s, z, j)] = len(dur)
                dur.append(_dur(rng, base))
                dem.append(_demand_row(rng, slots, caps))
            for j in range(len(FRAME_ROLES) - 1):
                hold = 0
                if j == 3:  # column_pour -> slab_formwork
                    hold = _ri(rng, (480, 1440))
                elif j == 6:  # slab_pour -> strip (curing)
                    hold = _ri(rng, f["hold"])
                edges.append((idx[(s, z, j)], idx[(s, z, j + 1)], hold))
            if s > 0:  # slab_pour of storey below -> set_out above
                edges.append((idx[(s - 1, z, 6)], idx[(s, z, 0)], _ri(rng, f["hold"])))
    return dur, dem, edges


def _repetitive(rng, f, caps):
    U, T = _ri(rng, f["units"]), _ri(rng, f["trades"])
    bases = [int(rng.integers(480, 1921)) for _ in range(T)]
    dur, dem, edges = [], [], []
    for u in range(U):
        for j in range(T):
            dur.append(_dur(rng, bases[j]))
            dem.append(_demand_row(rng, (j % K,), caps))
            if j:
                edges.append((len(dur) - 2, len(dur) - 1, 0))
    return dur, dem, edges


def _layered(rng, f, caps):
    L = _ri(rng, f["layers"])
    layers, dur, dem, edges = [], [], [], []
    for l in range(L):
        ids = []
        for _ in range(_ri(rng, f["width"])):
            ids.append(len(dur))
            dur.append(_dur(rng, int(rng.integers(240, 2401))))
            dem.append(_demand_row(rng, _random_slots(rng), caps))
        if l:
            for i in ids:
                ps = [p for p in layers[-1] if rng.random() < f["p"]]
                if not ps:
                    ps = [int(rng.choice(layers[-1]))]
                if l >= 2:
                    ps += [p for p in layers[-2] if rng.random() < f["p"] / 4]
                for p in ps:
                    edges.append((p, i, _ri(rng, (480, 2880)) if rng.random() < 0.1 else 0))
        layers.append(ids)
    return dur, dem, edges


def _chains(rng, f, caps):
    dur, dem, edges = [], [], []
    for _c in range(_ri(rng, f["chains"])):
        for j in range(_ri(rng, f["length"])):
            dur.append(_dur(rng, int(rng.integers(480, 1921))))
            slots = (int(rng.integers(0, K)),) if rng.random() < 0.9 else ()
            dem.append(_demand_row(rng, slots, caps))
            if j:
                edges.append((len(dur) - 2, len(dur) - 1, 0))
    return dur, dem, edges


def _hub(rng, f, caps):
    dur, dem, edges = [_dur(rng, 480)], [_demand_row(rng, (2,), caps)], []
    hub = 0
    for _s in range(_ri(rng, f["stages"])):
        fan = []
        for _ in range(_ri(rng, f["fan"])):
            fan.append(len(dur))
            dur.append(_dur(rng, int(rng.integers(480, 1921))))
            dem.append(_demand_row(rng, (int(rng.integers(0, K)),), caps))
            edges.append((hub, fan[-1], 0))
        nxt = len(dur)
        dur.append(_dur(rng, 480))
        dem.append(_demand_row(rng, (2,), caps))
        edges.extend((i, nxt, 0) for i in fan)
        hub = nxt
    return dur, dem, edges


_TOPOLOGY = {"frame": _frame, "repetitive": _repetitive, "layered": _layered, "chains": _chains, "hub": _hub}


def make_variants(family: str, index: int, master_seed: int = MASTER_SEED):
    """Generate the base project for (family, index) and its tight and unconstrained variants."""
    if master_seed == MASTER_SEED:
        from stage_authority import require_official_data

        require_official_data(family, master_seed)
    f = FAMILIES[family]
    rng = np.random.default_rng(np.random.SeedSequence([master_seed, f["no"], index]))
    caps = [_ri(rng, f["cap"]) for _ in range(K)]
    dur, dem, edges = _TOPOLOGY[f["topology"]](rng, f, caps)
    group = f"{family}-{index:03d}"
    out = []
    for v in VARIANTS:
        if v == "base":
            c, d = list(caps), [list(r) for r in dem]
        elif v == "tight":
            c = [max(1, x - 1) for x in caps]
            d = [[min(x, c[r]) for r, x in enumerate(row)] for row in dem]
        else:
            d = [list(r) for r in dem]
            c = [max(caps[r], sum(row[r] for row in d)) for r in range(K)]
        out.append(Project(f"{group}-{v}", group, family, f["topology"], f["contention"], v,
                           list(dur), d, c, list(edges)))
    return out


def generate_family(family: str, n_base: int = N_BASE_PER_FAMILY, master_seed: int = MASTER_SEED):
    return [p for i in range(n_base) for p in make_variants(family, i, master_seed)]


def generate_split(split: str, n_base: int = N_BASE_PER_FAMILY, master_seed: int = MASTER_SEED):
    return [p for fam in SPLITS[split] for p in generate_family(fam, n_base, master_seed)]
