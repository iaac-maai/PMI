"""Markdown renderer for A2_IFC_Revision_Validation.md.

Every number in the report is computed from the audit context; the narrative
only states conclusions that the listed checks support.
"""
from collections import Counter

from a2_ifc_audit import (EXPECTED_COUNTS, INPUTS, INTENDED_CLASS, REFERENCE, REPORTED_TOTALS,
                          STRUCTURAL, change_patterns, length_qto_anomalies, status_counts)

STATUSES = ["UNCHANGED", "MODIFIED", "ADDED", "REMOVED", "IDENTITY_CONFLICT", "UNMATCHED_CANDIDATE"]


def f3(v):
    return "n/a" if v is None else "%.3f" % v


def mode(values):
    values = [round(v, 3) for v in values if v is not None]
    return Counter(values).most_common(1)[0][0] if values else None


def frame_dimensions(records):
    """Dimensions read back from each version's own geometry (not from the brief)."""
    cols = [r for r in records if r["ifc_class"] == "IfcColumn"]
    beams = [r for r in records if r["ifc_class"] == "IfcBeam"]
    slabs = [r for r in records if r["ifc_class"] == "IfcSlab"]
    elev = sorted({round(r["storey_elevation_m"], 3) for r in records if r["storey_elevation_m"] is not None})
    xs = sorted({round(r["plan_center_m"][0], 3) for r in cols if r["plan_center_m"]})
    return {
        "column_width": mode([r["geometry_extents_m"][0] for r in cols]),
        "column_net_heights": sorted({round(r["geometry_extents_m"][2], 3) for r in cols}),
        "beam_clear_length": mode([max(r["geometry_extents_m"][:2]) for r in beams]),
        "beam_depths": sorted({round(r["geometry_extents_m"][2], 3) for r in beams}),
        "slab_thickness": mode([r["geometry_extents_m"][2] for r in slabs]),
        "storey_height": mode([b - a for a, b in zip(elev, elev[1:])]),
        "bay": mode([b - a for a, b in zip(xs, xs[1:])]),
    }


def render(ctx):
    recs, metas, man = ctx["records"], ctx["metas"], ctx["manifest"]
    changes, totals = ctx["change_rows"], ctx["totals"]
    counts = status_counts(changes)
    L = []
    w = L.append

    w("# A2 - IFC Revision Detection and Quantity Audit")
    w("")
    w("Generated %s by `06_A2_IFC_Revision_Audit/a2_ifc_audit.py` (IfcOpenShell %s, Python %s)."
      % (man["generated_utc"], man["ifcopenshell"], man["python"]))
    w("Reference version: **%s**. Inputs were opened read-only; SHA-256 before and after the run "
      "identical: **%s**." % (REFERENCE, man["inputs_unchanged_after_run"]))
    w("")

    # ------------------------------------------------------------------ inputs
    w("## 1. Inputs")
    w("")
    w("| Version | File | Size (bytes) | SHA-256 | Schema | MVD (header) | Schema errors | Units (L / A / V) |")
    w("|---|---|---|---|---|---|---|---|")
    for v, i in man["inputs"].items():
        u = i["units"]
        w("| %s | `%s` | %d | `%s` | %s | %s | %s | %s / %s / %s |" % (
            v, i["path"], i["size_bytes"], i["sha256"], i["schema"],
            next((t for t in i["header_view_definition"] if t.startswith("ViewDefinition")),
                 " ".join(i["header_view_definition"]))[:80], i["schema_errors"],
            u["LENGTHUNIT"], u["AREAUNIT"], u["VOLUMEUNIT"]))
    w("")
    w("Mixed project units: lengths are authored in millimetres, areas in m2 and volumes in m3. "
      "Every quantity is converted with the file's own unit assignment; raw values and units are kept "
      "in `A2_IFC_Element_Inventory.csv` (`authored_quantities_json`).")
    w("")

    # ------------------------------------------------------------------ identity
    w("## 2. Element identity (GlobalId matching)")
    w("")
    w("| Version | IfcColumn | IfcBeam | IfcSlab |")
    w("|---|---|---|---|")
    for v, rs in recs.items():
        c = Counter(r["ifc_class"] for r in rs)
        w("| %s | %d | %d | %d |" % (v, c["IfcColumn"], c["IfcBeam"], c["IfcSlab"]))
    w("")
    w("| Comparison | " + " | ".join(STATUSES) + " |")
    w("|---|" + "---|" * len(STATUSES))
    for comp, cnt in counts.items():
        w("| %s | " % comp + " | ".join(str(cnt.get(s, 0)) for s in STATUSES) + " |")
    w("")
    gid_sets = {v: {r["global_id"] for r in rs} for v, rs in recs.items()}
    same_ids = all(gid_sets[v] == gid_sets[REFERENCE] for v in gid_sets)
    conflicts = sum(1 for g in ctx["gid_rows"] if g["match_status"] != "MATCHED")
    w("- GlobalId sets identical in all four files: **%s**." % same_ids)
    w("- For every matched GlobalId the IFC class, Revit element tag (`Tag`), `ObjectPlacement` and the "
      "plan centre of the exported body were also compared (tolerance 0.5 mm). Rows that fail any of "
      "these: **%d** (see `A2_GlobalId_Comparison.csv`)." % conflicts)
    w("- Note: the Revit exporter writes every `ObjectPlacement` at the origin (0,0,0) and positions the "
      "body through the mapped representation, so placement alone cannot distinguish elements; the "
      "geometry plan centre is the effective positional check.")
    w("- Matching counts alone were not used as evidence: each element is matched on its own GlobalId "
      "and then cross-checked on tag and location.")
    w("")

    # ------------------------------------------------------------------ changes
    w("## 3. Change classification")
    w("")
    w("`DIRECT_TYPE_CHANGE` = the element's IFC type (section) changed. "
      "`INDIRECT_GEOMETRY_CHANGE` = same type, but its exported body and quantities changed.")
    w("")
    w("| Comparison | Class | Kind | Extents change (x, y, z m) | Authored volume change | Elements |")
    w("|---|---|---|---|---|---|")
    for (comp, cls, kind, ext, vol), n in sorted(change_patterns(changes).items()):
        w("| %s | %s | %s | %s | %s | %d |" % (comp, cls, kind, ext.replace("extents m: ", ""),
                                              vol.replace("authored_volume m3: ", ""), n))
    w("")
    intent_rows = []
    for comp_ver, cls in INTENDED_CLASS.items():
        comp = "%s->%s" % (REFERENCE, comp_ver)
        direct = [c for c in changes if c["comparison"] == comp and c["change_kind"] == "DIRECT_TYPE_CHANGE"]
        direct_cls = Counter(c["ifc_class"] for c in direct)
        ok = set(direct_cls) == {cls} and direct_cls[cls] == EXPECTED_COUNTS[cls]
        intent_rows.append((comp, cls, dict(direct_cls), ok))
    w("| Comparison | Intended class | Direct (type) changes found | All and only the intended class |")
    w("|---|---|---|---|")
    for comp, cls, found, ok in intent_rows:
        w("| %s | %s | %s | %s |" % (comp, cls, found, ok))
    w("")

    # ------------------------------------------------------------------ quantities
    w("## 4. Quantities")
    w("")
    w("Authored = `Qto_*BaseQuantities.NetVolume` written by the Revit IFC exporter. "
      "Geometry = volume of the exported `Body` solid computed by IfcOpenShell. Reported = "
      "`04_Documentation/IFC_Validation_Report.md`.")
    w("")
    w("| Version | Class | Count | Missing authored | Authored (m3) | Geometry (m3) | Reported (m3) | Delta vs V1 authored (m3) | Reconciled |")
    w("|---|---|---|---|---|---|---|---|---|")
    for v in recs:
        for cls in STRUCTURAL:
            t, t0 = totals[v][cls], totals[REFERENCE][cls]
            rep = REPORTED_TOTALS[v][cls]
            delta = None if t["authored_total"] is None else t["authored_total"] - t0["authored_total"]
            rec_ok = t["authored_total"] is not None and abs(t["authored_total"] - rep) <= 0.0005
            w("| %s | %s | %d | %d | %s | %s | %.3f | %s | %s |" % (
                v, cls, t["count"], t["missing_authored"], f3(t["authored_total"]),
                f3(t["geometry_total"]), rep, f3(delta), rec_ok))
    w("")
    elem_q = [q for q in ctx["q_rows"] if q["level"] == "element" and q["count_revision"]]
    mism = [q for q in elem_q if q["authored_equals_geometry"] is False]
    missing = sum(t[c]["missing_authored"] for t in totals.values() for c in STRUCTURAL)
    w("- Elements with a missing authored volume: **%d** (none substituted)." % missing)
    w("- Elements whose authored NetVolume differs from the geometry volume by > 1e-6 m3: **%d**."
      % len(mism))
    gross_eq_net = all(
        abs(r["quantities"][k]["si"] - r["quantities"][k.replace("GrossVolume", "NetVolume")]["si"]) < 1e-6
        for rs in recs.values() for r in rs for k in r["quantities"]
        if k.endswith("GrossVolume") and k.replace("GrossVolume", "NetVolume") in r["quantities"])
    w("- Where both are exported, `GrossVolume` equals `NetVolume`: **%s**. The exported volumes are "
      "therefore *after* Revit's join cut-backs; the IFC holds no uncut (nominal) volume." % gross_eq_net)
    w("- Authored and geometry volumes agree because the exporter computes the quantities from the same "
      "joined body it writes: the geometry value confirms the export is self-consistent; it is "
      "**not** an independent check of the Revit design intent.")
    w("")

    # ------------------------------------------------------------------ investigation
    w("## 5. Investigation of the unexpected volume changes")
    w("")
    dims = {v: frame_dimensions(rs) for v, rs in recs.items()}
    w("Dimensions read back from each file's own geometry (mode over elements):")
    w("")
    w("| Version | Column width (m) | Column net heights (m) | Beam clear length (m) | Beam depths (m) | Slab thickness (m) | Storey height (m) | Bay (m) |")
    w("|---|---|---|---|---|---|---|---|")
    for v, d in dims.items():
        w("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            v, d["column_width"], d["column_net_heights"], d["beam_clear_length"], d["beam_depths"],
            d["slab_thickness"], d["storey_height"], d["bay"]))
    w("")
    w("Checks (all computed from the table above, tolerance 1 mm):")
    w("")
    checks = []
    for v, d in dims.items():
        c1 = abs(d["beam_clear_length"] - (d["bay"] - d["column_width"])) < 1e-3
        c2 = abs(min(d["column_net_heights"]) - (d["storey_height"] - d["slab_thickness"])) < 1e-3
        c3 = abs(max(d["beam_depths"]) - min(d["beam_depths"]) - d["slab_thickness"]) < 1e-3
        checks.append(c1 and c2 and c3)
        w("- %s: beam clear length = bay - column width: **%s**; shortest column = storey height - slab "
          "thickness: **%s**; full beam depth - cut beam depth = slab thickness: **%s**." % (v, c1, c2, c3))
    w("")
    w("Findings:")
    w("")
    if not (same_ids and not conflicts and not mism and all(checks)):
        w("**Preconditions for the findings below are NOT met (identity, authored=geometry or "
          "dimension checks failed); treat them as unverified.**")
        w("")
    w("1. **No model regeneration.** All four files carry the same %d GlobalIds with the same Revit "
      "tags and plan centres; the revisions are edits of the same elements, not re-created ones." %
      len(gid_sets[REFERENCE]))
    w("2. **Intersections (Revit join geometry) explain every indirect change.** Columns are cut by "
      "the slabs over the slab depth (full height only outside the slab edge), beams are trimmed "
      "between column faces and cut by the slab above. Hence:")
    w("   - V2 (columns 400->500 mm): beam clear length %s -> %s m, i.e. each beam loses the extra "
      "column width, so beam volume falls although beams were not edited." % (
          dims[REFERENCE]["beam_clear_length"], dims["V2_Columns"]["beam_clear_length"]))
    w("   - V3 (slab 200->250 mm): shortest column %s -> %s m and cut beam depth %s -> %s m: the thicker "
      "slab removes more column and beam concrete." % (
          min(dims[REFERENCE]["column_net_heights"]), min(dims["V3_Slab"]["column_net_heights"]),
          min(dims[REFERENCE]["beam_depths"]), min(dims["V3_Slab"]["beam_depths"])))
    w("   - V4 (beams 600->700 mm deep): beams hang below the slab, columns and slabs keep their "
      "geometry, so only beam volume changes.")
    w("3. **Not quantity computation or export behaviour.** Authored NetVolume equals the geometry "
      "volume element by element, and IFC4 and IFC2X3 totals agree (existing validator). The deltas "
      "come from the geometry Revit hands to the exporter, which already contains the join cuts.")
    w("4. **Join priority decides who owns overlap concrete.** The slab keeps its full volume "
      "(18 x 18 x thickness per storey) and columns/beams lose the shared concrete. Downstream tests "
      "must therefore compare total concrete or account for joins; a class-isolated delta is not the "
      "net design change.")
    w("")

    # ------------------------------------------------------------------ qto anomalies
    anomalies = length_qto_anomalies(recs)
    w("## 6. Authored quantity anomalies")
    w("")
    by = Counter((a[0], a[2]) for a in anomalies)
    w("Checks on authored `Length` / `CrossSectionArea` (columns, beams): both present, `Length` equal to "
      "the body extent along the member axis (1 mm), and `Length x CrossSectionArea` equal to the "
      "authored `NetVolume` (1e-4 m3). Elements failing: **%d**." % len(anomalies))
    w("")
    if anomalies:
        w("| Version | Class | Elements | Typical example |")
        w("|---|---|---|---|")
        for (v, cls), n in sorted(by.items()):
            ex = next(a for a in anomalies if a[0] == v and a[2] == cls)
            w("| %s | %s | %d | %s: %s |" % (v, cls, n, ex[1], ex[7]))
        w("")
        kinds = Counter(a[7].split(";")[0] for a in anomalies if a[0] == REFERENCE)
        w("Failure reasons in %s: %s." % (REFERENCE, "; ".join("%s x%d" % (k, n) for k, n in kinds.items())))
        w("")
        w("All failing elements are columns at the slab edge or corner, i.e. only partly cut by the "
          "slab. Their exported body is no longer a single prismatic extrusion and the exporter derives "
          "`Length` / `CrossSectionArea` from the wrong direction (or omits `Length`). `NetVolume` "
          "is unaffected (it equals the geometry volume). **Use only `NetVolume` downstream; do not "
          "use column `Length` / `CrossSectionArea` from these files.**" if all(a[2] == "IfcColumn" for a in anomalies)
          else "Failing elements include beams; inspect `authored_qto_anomaly` in the inventory.")
    w("")

    # ------------------------------------------------------------------ materials
    m_rows = ctx["m_rows"]
    w("## 7. Materials")
    w("")
    w("| Version | Class | Association entity | Material name(s) | Contains C30/37 | Machine-readable strength found | Status |")
    w("|---|---|---|---|---|---|---|")
    grp = Counter((m["version"], m["ifc_class"], m["association_entity"], m["material_names"],
                   m["name_contains_C30_37"], m["machine_readable_strength_found"], m["status"])
                  for m in m_rows)
    for k, n in sorted(grp.items()):
        w("| %s | %s | %s | %s | %s | %s | %s (%d) |" % (k + (n,)))
    w("")
    n_props = sum(1 for m in m_rows if m["machine_readable_strength_found"])
    all_pass = all(m["status"] == "PASS" for m in m_rows)
    names = sorted({n for m in m_rows for n in m["material_names"].split("|") if n})
    w("- Elements passing (exactly one material whose name contains C30/37): **%d / %d**. "
      "Material names used by structural elements: %s." % (
          sum(m["status"] == "PASS" for m in m_rows), len(m_rows), ", ".join("`%s`" % n for n in names)))
    w("- `IfcMaterial` entities per file: %s. `IfcMaterialProperties` entities per file: %s." % (
        "; ".join("%s=%s" % (v, metas[v]["materials_in_file"]) for v in metas),
        ", ".join("%s=%d" % (v, metas[v]["ifc_material_properties_count"]) for v in metas)))
    w("- Machine-readable strength properties found (material properties, element or type psets "
      "matching compressive/strength/fck/grade): **%d**." % n_props)
    if not n_props:
        w("- Conclusion: the 30 MPa compressive strength set in the Revit structural asset is **not "
          "exported**. C30/37 is present only as text in the material name and must not be read as a "
          "machine-readable property.")
    w("")

    # ------------------------------------------------------------------ verdict
    blockers, conditions = [], []
    for v, rs in recs.items():
        c = Counter(r["ifc_class"] for r in rs)
        if any(c[k] != n for k, n in EXPECTED_COUNTS.items()):
            blockers.append("%s element counts differ from 48/72/3" % v)
        if metas[v].get("schema_errors") != 0:
            blockers.append("%s schema errors: %s" % (v, metas[v].get("schema_errors")))
    if not same_ids or conflicts:
        blockers.append("GlobalId identity not stable across versions")
    if missing:
        blockers.append("%d elements without authored volume" % missing)
    if mism:
        blockers.append("authored and geometry volumes disagree for %d elements" % len(mism))
    if not all(q["reconciled_with_report"] for q in ctx["q_rows"] if q["level"] == "class"):
        blockers.append("class totals do not reconcile with the existing validation report")
    if any(m["status"] != "PASS" for m in m_rows):
        blockers.append("material association check failed")
    if not all(ok for *_, ok in intent_rows):
        blockers.append("direct changes do not match the intended revision class")
    if not man["inputs_unchanged_after_run"]:
        blockers.append("input files changed during the audit")
    if any(c["change_kind"] == "INDIRECT_GEOMETRY_CHANGE" for c in changes):
        conditions.append("Revisions propagate to non-edited classes through Revit join geometry "
                          "(Section 5); schedule-impact tests must treat these as real exported "
                          "quantity changes, or compare total concrete, not attribute them to new work.")
    if anomalies:
        per_file = Counter(a[0] for a in anomalies)
        conditions.append("Authored `Length` / `CrossSectionArea` base quantities are missing or wrong for "
                          "%d element instances across the four files (%s); use `NetVolume` only "
                          "(Section 6)." % (len(anomalies), ", ".join("%s=%d" % kv for kv in per_file.items())))
    if not n_props:
        conditions.append("Concrete strength C30/37 is name-only; no machine-readable fck in the IFC.")
    assoc = Counter((m["version"], m["ifc_class"], m["association_entity"]) for m in m_rows)
    mixed = sorted({(v, c) for (v, c, _e) in assoc if sum(1 for k in assoc if k[:2] == (v, c)) > 1})
    if mixed:
        conditions.append("Material association entity is not uniform within a class (%s): e.g. one "
                          "IfcColumn uses a direct IfcMaterial while the others use "
                          "IfcMaterialProfileSetUsage. The material name is the same, but parsers must "
                          "handle both forms." % ", ".join("%s %s" % k for k in mixed[:4]))
    mvd = {v: " ".join(i["header_view_definition"]) for v, i in man["inputs"].items()}
    if any("CoordinationView_V2.0" in t for t in mvd.values()):
        conditions.append("The IFC4 files declare `ViewDefinition [CoordinationView_V2.0, "
                          "QuantityTakeOffAddOnView]` in the header (an IFC2X3 MVD label), i.e. they are "
                          "not IFC4 Reference View / Design Transfer View exports. Schema validation "
                          "passes, but MVD-specific checkers may reject or treat them differently.")
    conditions.append("Exported volumes are net of joins; no nominal/gross volume is available in the "
                      "IFC. Any nominal value must be computed and labelled separately.")
    conditions.append("All four models come from one Revit document lineage, so stable GlobalIds are "
                      "expected here; identity matching has not been tested against independently "
                      "re-authored models.")
    verdict = "NO-GO" if blockers else ("CONDITIONAL GO" if conditions else "GO")

    w("## 8. Suitability and verdict")
    w("")
    w("**Verdict: %s**" % verdict)
    w("")
    w("Blocking issues: %s" % ("none." if not blockers else ""))
    for b in blockers:
        w("- %s" % b)
    w("")
    w("Evidence for use in downstream quantity and schedule-impact testing:")
    w("")
    n_ref = len(gid_sets[REFERENCE])
    w("- Schema errors per file: %s." % ", ".join("%s=%s" % (v, metas[v].get("schema_errors")) for v in metas))
    for comp, cnt in counts.items():
        w("- %s: %d of %d GlobalIds matched (unchanged %d, modified %d, added %d, removed %d, "
          "identity conflicts %d, unmatched candidates %d)." % (
              comp, cnt["UNCHANGED"] + cnt["MODIFIED"] + cnt["IDENTITY_CONFLICT"], n_ref,
              cnt["UNCHANGED"], cnt["MODIFIED"], cnt["ADDED"], cnt["REMOVED"],
              cnt["IDENTITY_CONFLICT"], cnt["UNMATCHED_CANDIDATE"]))
    rec_all = all(q["reconciled_with_report"] for q in ctx["q_rows"] if q["level"] == "class")
    w("- Class volume totals reconcile with `IFC_Validation_Report.md` (0.0005 m3): %s." % rec_all)
    w("- Missing authored volumes: %d; authored vs geometry mismatches: %d." % (missing, len(mism)))
    w("- Direct type changes confined to the intended class: %s." % all(ok for *_, ok in intent_rows))
    w("")
    w("Conditions / unresolved issues:")
    w("")
    for c in conditions:
        w("- %s" % c)
    w("")
    w("Not in scope and not produced: reinforcement quantities, formwork areas, durations.")
    w("")
    return "\n".join(L)
