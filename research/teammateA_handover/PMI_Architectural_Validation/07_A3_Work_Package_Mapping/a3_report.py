"""Markdown renderer for A3_Mapping_Validation.md (all numbers from the build context).
Deterministic: no timestamps; the run time is recorded only in A3_Input_Manifest.json."""
from collections import Counter

from a3_mapping import (ASSUMPTIONS, EVIDENCE_CLASSES, NOT_PRODUCED, REFERENCE, STRUCTURAL,
                        TAXONOMY_CONFIG, TAXONOMY_SPEC, UNSUPPORTED_ACTIVITY_CATEGORIES, VERSIONS)


def f3(v):
    return "n/a" if v is None or v == "" else "%.3f" % float(v)


def render(ctx):
    els, metas, pk, imp, chk = ctx["elements"], ctx["metas"], ctx["packages"], ctx["impacts"], ctx["checks"]
    L = []
    w = L.append
    w("# A3 - IFC-to-Construction Work Package Mapping: Validation")
    w("")
    w("Built by `07_A3_Work_Package_Mapping/a3_mapping.py` from the four frozen IFC4 models and the "
      "Stage A2 audit (`06_A2_IFC_Revision_Audit/reports`). Inputs are read-only; hashes are in "
      "`A3_Input_Manifest.json`.")
    w("")
    w("IFC SHA-256 equal to the A2 manifest: %s." % ", ".join(
        "%s=%s" % kv for kv in ctx["a2_hash_ok"].items()))
    w("")

    # -------------------------------------------------------------- evidence classes
    w("## 1. Evidence classes used in all outputs")
    w("")
    w("| Class | Meaning | CSV column prefix |")
    w("|---|---|---|")
    prefix = {"VERIFIED_IFC_FACT": "`fact_`", "DERIVED_GEOMETRY": "`derived_`",
              "PROPOSED_GROUPING": "work package / zone columns", "ENGINEERING_ASSUMPTION": "`EA-xx` ids",
              "UNSUPPORTED_OR_MISSING": "`unsupported_activity_categories`"}
    for k, v in EVIDENCE_CLASSES.items():
        w("| %s | %s | %s |" % (k, v, prefix[k]))
    w("")

    # -------------------------------------------------------------- spatial
    m = metas[REFERENCE]
    w("## 2. Spatial structure recovered from the IFC")
    w("")
    w("| Storey code | Name | Elevation (m) | GlobalId |")
    w("|---|---|---|---|")
    for s in m["storeys"]:
        w("| %s | %s | %.3f | `%s` |" % (s["storey_code"], s["name"], s["elevation_m"], s["global_id"]))
    w("")
    w("- Storeys, containment (`IfcRelContainedInSpatialStructure`) and storey GlobalIds are verified "
      "IFC facts and identical in all four versions.")
    w("- Grid: %d `IfcGrid` instances per file; their axes coincide. Axes (project coordinates, m): %s." % (
        m["grid_count"], "; ".join("%s" % ", ".join("%s=%.3f" % (t, c) for t, c in ax)
                                   for ax in m["grid_families"].values())))
    w("- Grid issues: %s." % ("; ".join(m["grid_issues"]) or "none"))
    w("- `IfcZone`: %d, `IfcSpace`: %d. **No construction zones exist in the IFC.**" % (
        m["zones_in_file"], m["spaces_in_file"]))
    w("- Coordinate system: IFC project coordinates in metres (no `IfcMapConversion`). Element "
      "positions are **derived** from the exported Body geometry (bounding box and its centre), "
      "because the Revit exporter places every `ObjectPlacement` at the origin (A2 finding). "
      "Grid tolerance: element centre within 5 mm of an axis.")
    w("")
    w("| Version | Grid reference status | Elements |")
    w("|---|---|---|")
    for ver in VERSIONS:
        for st, n in sorted(Counter(e["grid_ref_status"] for e in els[ver]).items()):
            w("| %s | %s | %d |" % (ver, st, n))
    w("")
    w("Columns resolve to axis intersections (e.g. `B-2`), beams to one axis between two others "
      "(e.g. `A/1-2`), slabs to the area `A-D/1-4`. The grid reference is recorded per element as "
      "derived evidence for a future, approved zoning; it is not used to split packages.")
    w("")

    # -------------------------------------------------------------- packages
    w("## 3. Candidate work packages")
    w("")
    w("Grouping rule from the PMI taxonomy (`%s`, `%s`): IfcColumn, IfcBeam, IfcSlab -> trade "
      "`structure`, phase 2 `Frame`; one activity per **(trade, storey, zone)**. This stage keeps one "
      "package per IFC class within that group (EA-03) and one zone per storey (EA-01)." % (
          TAXONOMY_CONFIG.name, TAXONOMY_SPEC.name))
    w("")
    w("| Version | Packages | Elements assigned | Net concrete (m3) |")
    w("|---|---|---|---|")
    for ver in VERSIONS:
        w("| %s | %d | %d | %.3f |" % (ver, len(pk[ver]), sum(p["element_count"] for p in pk[ver]),
                                      sum(p["net_volume_m3"] for p in pk[ver])))
    w("")
    w("| Work package | Storey | Class | Elements | V1 (m3) | V2 (m3) | V3 (m3) | V4 (m3) | Id status V2/V3/V4 |")
    w("|---|---|---|---|---|---|---|---|---|")
    by = {ver: {p["base_id"]: p for p in pk[ver]} for ver in VERSIONS}
    for base in sorted(by[REFERENCE]):
        p0 = by[REFERENCE][base]
        w("| `%s` | %s | %s | %d | %s | %s | %s | %s | %s |" % (
            base, p0["storey_name"], p0["ifc_class"], p0["element_count"],
            *[f3(by[v][base]["net_volume_m3"]) if base in by[v] else "missing" for v in VERSIONS],
            "/".join(by[v][base]["id_status"].split("_")[0] if base in by[v] else "-" for v in VERSIONS[1:])))
    w("")
    w("Activity categories: the PMI taxonomy defines trades and phases only, **no sub-activities**. "
      "`candidate_activity_categories` is therefore empty; %s are listed as "
      "`unsupported_activity_categories` and need an approved taxonomy extension before use." %
      ", ".join("`%s`" % c for c in UNSUPPORTED_ACTIVITY_CATEGORIES))
    w("")

    # -------------------------------------------------------------- revisions
    w("## 4. Revision propagation (vs V1)")
    w("")
    w("`DIRECT` = the package contains elements whose IFC type changed. `INDIRECT_JOIN_GEOMETRY` = no "
      "type change, but Revit join geometry changed the exported NetVolume (A2 Section 5).")
    w("")
    w("| Comparison | Level | Id | V1 (m3) | Revision (m3) | Delta (m3) | Direct | Indirect | Unchanged | Impact | A2 (m3) | Reconciled |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in imp:
        w("| %s | %s | `%s` | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["comparison"], r["level"], r["id"], f3(r["v1_net_volume_m3"]), f3(r["revision_net_volume_m3"]),
            f3(r["delta_m3"]), r["direct_elements"], r["indirect_elements"], r["unchanged_elements"],
            r["impact_type"], f3(r["a2_reference_m3"]), r["reconciled_with_a2"]))
    w("")
    w("No double counting: every element belongs to exactly one package, and package volumes are sums "
      "of NetVolume, which Revit has already reduced by the join overlaps (slab-column and slab-beam "
      "overlap stays in the slab, column-beam overlap stays in the column, per A2 Section 5). "
      "Package, class and total deltas therefore add up exactly (EA-04).")
    w("")

    # -------------------------------------------------------------- checks
    w("## 5. Automated checks")
    w("")
    w("| Check | Passed | Detail |")
    w("|---|---|---|")
    for c in chk:
        w("| %s | %s | %s |" % (c["check"], c["passed"], c["detail"]))
    w("")
    failed = [c for c in chk if not c["passed"]]

    # -------------------------------------------------------------- exceptions
    w("## 6. Mapping exceptions and warnings")
    w("")
    flags = Counter()
    for ver in VERSIONS:
        for e in els[ver]:
            for fl in e["flags"]:
                flags[(ver, fl)] += 1
    w("| Version | Element flag | Elements |")
    w("|---|---|---|")
    for (ver, fl), n in sorted(flags.items()):
        w("| %s | %s | %d |" % (ver, fl, n))
    w("")
    w("- `A2_QTO_LENGTH_CSA_UNRELIABLE_NOT_USED`: edge/corner columns whose authored `Length` / "
      "`CrossSectionArea` are wrong (A2 Section 6). This stage uses NetVolume only.")
    w("- `STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE`: C30/37 appears only in the material name; no "
      "strength is inferred.")
    w("- Every package carries `PROPOSED_NOT_APPROVED` and `ZONE_IS_WHOLE_STOREY_REQUIRES_APPROVAL`.")
    w("")

    # -------------------------------------------------------------- assumptions
    w("## 7. Engineering assumptions requiring approval")
    w("")
    w("| Id | Statement | Affects | Status |")
    w("|---|---|---|---|")
    for a in ASSUMPTIONS:
        w("| %s | %s | %s | %s |" % (a["id"], a["statement"], a["affects"], a["status"]))
    w("")
    w("Not produced by this stage: %s." % ", ".join(NOT_PRODUCED))
    w("")

    # -------------------------------------------------------------- decision
    w("## 8. Decision for downstream engineering integration")
    w("")
    verdict = "NO-GO" if failed else "CONDITIONAL GO"
    w("**%s**" % verdict)
    w("")
    if failed:
        w("Failed checks:")
        for c in failed:
            w("- %s: %s" % (c["check"], c["detail"]))
    else:
        w("All %d checks pass: 123/123 elements assigned exactly once in every version, package "
          "quantities reconcile with A2 at element, class and total level, package ids are stable "
          "V1-V4 (identical membership fingerprints) and every changed package is classified direct "
          "or indirect." % len(chk))
    w("")
    w("Conditions before scheduling use:")
    w("")
    w("1. Engineering approval of EA-01 to EA-05 (zoning, column storey assignment, class-separated "
      "packages, net-of-joins quantities, taxonomy trade).")
    w("2. A sub-activity taxonomy (formwork, reinforcement, concreting, inspection, stripping, "
      "curing) must be approved and versioned before packages are split into activities.")
    w("3. Indirect (join-geometry) volume changes must be handled as exported quantity changes, not "
      "as new design scope.")
    w("4. Identity stability is demonstrated only for models from one Revit document lineage.")
    w("")
    return "\n".join(L)
