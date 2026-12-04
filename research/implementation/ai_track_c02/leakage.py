"""AI track Phase A, corrective candidate C01: preregistered leakage checklist (PROTOCOL 6) and C7.

Automated evidence for all 12 checklist items is produced here. C7 additionally requires an
independent reviewer attestation file bound to the exact candidate fingerprint. This module only
READS that file: no code in this candidate creates or edits it (tested). Absent -> "UNVERIFIED";
present but unbound/incomplete -> "INVALID"; C7 is True only for "VERIFIED".
"""
from __future__ import annotations

import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import provenance as P  # noqa: E402

C7_ATTESTATION_NAME = "C7_LEAKAGE_ATTESTATION.json"
C7_KIND = "PMI-AI-PhaseA-C02-C7-leakage-attestation"
ITEMS = {
    1: "graph.py does not import simulator.py",
    2: "feature names contain no forbidden token",
    3: "features and edges bit-identical under arbitrary labels",
    4: "competition edges only between precedence-incomparable activities sharing a slot",
    5: "generator, simulator and graph import no PMI production code",
    6: "labels only in data.y / data.y2, attached after feature construction",
    7: "splits by family; groups never straddle splits",
    8: "scalers fitted on training nodes only",
    9: "early stopping and hyperparameter / baseline selection on validation only",
    10: "held-out data generated and evaluated once",
    11: "no identifiers, family, variant or role names as features",
    12: "no real data, S4, Cambridge, DSLIB, Everse or frozen PMI fixtures",
}
_ID_TOKENS = {"id", "family", "variant", "role", "project", "group", "name", "index", "ordinal"}
_DATA_PATTERN = re.compile(r"data/raw|\bcambridge|\bdslib|\beverse|\bs4_|models/|\.ifc\b|\bjpf_")


def _imports(path):
    names = set()
    for node in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    return names


def _calls(path, fname):
    return [n for n in ast.walk(ast.parse(open(path, encoding="utf-8").read()))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == fname]


def static_checks(root=HERE) -> dict:
    """Items 1-7, 11, 12 from code and tiny smoke-seed fixtures (no official data)."""
    import generator as G
    import graph as GR
    import simulator as S
    res = {}
    res[1] = "simulator" not in _imports(os.path.join(root, "graph.py"))
    try:
        res[2] = GR.assert_no_leakage()
    except ValueError:
        res[2] = False
    p = G.make_variants("F2_frame_high", 0, master_seed=G.SMOKE_SEED)[1]
    lab = S.simulate_project(p)
    fake = {k: [v * 7 + 3 for v in lab[k]] for k in ("resource_wait_wm", "displacement_wm")}
    d1, d2 = GR.build_data(p, lab), GR.build_data(p, fake)
    res[3] = bool((d1.x == d2.x).all() and (d1.edge_index == d2.edge_index).all()
                  and (d1.edge_index_comp == d2.edge_index_comp).all())
    q = G.make_variants("F5_layered_sparse", 0, master_seed=G.SMOKE_SEED)[0]
    _x, comp, _prec = GR.features(q)
    reach = GR.cpm(q.durations, q.edges)["reach"]
    res[4] = all(not (reach[i, j] or reach[j, i]) and any(q.demands[i][r] and q.demands[j][r] for r in range(4))
                 for i, j in zip(comp[0].tolist(), comp[1].tolist()))
    res[5] = all(not any(m.split(".")[0] == "pmi_core" for m in _imports(os.path.join(root, f)))
                 and "pmi_core" not in open(os.path.join(root, f), encoding="utf-8").read()
                 for f in ("generator.py", "simulator.py", "graph.py"))
    bare = GR.build_data(q)
    res[6] = (not hasattr(bare, "y") or bare.y is None) and (not hasattr(bare, "y2") or bare.y2 is None) \
        and "labels" not in GR.features.__code__.co_varnames
    fams = [f for v in G.SPLITS.values() for f in v]
    where = {}
    for split in G.SPLITS:
        for pr in G.generate_split(split, n_base=1, master_seed=G.SMOKE_SEED):
            where.setdefault(pr.group_id, set()).add(split)
    res[7] = len(fams) == len(set(fams)) and all(len(v) == 1 for v in where.values())
    res[11] = not any(_ID_TOKENS & set(n.lower().split("_")) for n in GR.FEATURE_NAMES) \
        and bare.x.shape[1] == len(GR.FEATURE_NAMES)
    ok12 = True
    for f in ("generator.py", "simulator.py", "graph.py"):
        path = os.path.join(root, f)
        text = open(path, encoding="utf-8").read().lower()
        ok12 &= not _calls(path, "open") and not _DATA_PATTERN.search(text)
        allowed = {"__future__", "dataclasses", "numpy", "torch", "torch_geometric.data"}
        if f == "generator.py":
            allowed.add("stage_authority")
        ok12 &= _imports(path) <= allowed
    res[12] = bool(ok12)
    return res


def run_checks(manifest: dict | None, test_marker_fresh: bool | None) -> list:
    """Full checklist. Items 8-10 use frozen-run evidence; without it they are NOT_EVALUATED."""
    st = static_checks()
    if manifest is not None:
        ff = manifest.get("final_fit", {})
        st[8] = bool(ff.get("scaler_reproduced_from_train_nodes"))
        sel = manifest.get("selection", {})
        st[9] = sel.get("selection_partition") == "val" and ff.get("early_stopping_partition") == "val" \
            and manifest.get("strongest_chosen_on") == "val"
    if test_marker_fresh is not None:
        st[10] = bool(test_marker_fresh)
    out = []
    for i, text in ITEMS.items():
        v = st.get(i)
        out.append({"item": i, "text": text, "automated": "NOT_EVALUATED" if v is None else ("PASS" if v else "FAIL"),
                    "requires_reviewer_attestation": True})
    return out


def verify_attestation_obj(doc: dict, live: dict) -> tuple:
    """Check an attestation document against the live candidate (pure function)."""
    reasons = []
    if doc.get("kind") != C7_KIND:
        reasons.append("wrong kind")
    for k in ("implementation_fp", "protocol_fp", "errata_fp"):
        if doc.get(k) != live.get(k):
            reasons.append(f"{k} not bound to the evaluated candidate")
    items = doc.get("items_attested")
    if (not isinstance(items, list) or not all(type(item) is int for item in items)
            or sorted(items) != sorted(ITEMS)):
        reasons.append("not every checklist item attested")
    if not doc.get("reviewer") or doc.get("reviewer_role") != "independent_methodological_reviewer":
        reasons.append("reviewer identity/role missing")
    return ("VERIFIED" if not reasons else "INVALID"), reasons


def c7_status(attestation_path: str, checklist: list, root=HERE) -> dict:
    live = {"implementation_fp": P.implementation_fp(root), "protocol_fp": P.protocol_fp(root),
            "errata_fp": P.errata_fp(root)}
    failed = [c["item"] for c in checklist if c["automated"] != "PASS"]
    if not os.path.exists(attestation_path):
        status, reasons = "UNVERIFIED", ["independent reviewer attestation absent"]
    else:
        status, reasons = verify_attestation_obj(P.read_json(attestation_path), live)
    if failed:
        status = "INVALID" if status == "VERIFIED" else status
        reasons.append(f"automated checklist items not PASS: {failed}")
    return {"status": status, "reasons": reasons, "attestation_path": os.path.relpath(attestation_path, HERE),
            "checklist": checklist, "live": live}
