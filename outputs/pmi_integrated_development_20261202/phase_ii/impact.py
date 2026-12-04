"""Source-bound S4 revision impact. No time, cost or carbon calculation."""

from contracts import S4, s4_comparison, s4_evidence


ORIGINS = {
    "authored_dimensions_and_computational_allocation": "authored_column_change",
    "computational_allocation_only": "consequential_beam_trim",
    "no_measured_body_change": "metadata_only_geometry_unchanged",
}


def contact_rows(section, element):
    observed = set(element["contact_interfaces"])
    return [{"interface_id": row["interface_id"], "area_m2": row["contact_area_m2"],
             "element_ids": sorted(face["global_id"] for face in row["elements"]),
             "orientation": row["orientation"], "source_evidence": row["source_evidence"]}
            for row in section["contact_interfaces"] if row["interface_id"] in observed]


def incident(section, gid):
    return [{"id": row["id"], "predecessor": row["predecessor"], "successor": row["successor"],
             "role": row["role"]} for row in section["cross_element_dependencies"]
            if gid in (row["predecessor"].split(":")[0], row["successor"].split(":")[0])]


def report():
    before, after = [s4_evidence("engineering", v) for v in S4]
    deps_before, deps_after = [s4_evidence("dependencies", v) for v in S4]
    comparison = s4_comparison("V2", geometry=False)
    side_a = {row["global_id"]: row for row in before["elements"]}
    side_b = {row["global_id"]: row for row in after["elements"]}
    rows = []
    for row in comparison["rows"]:
        gid = row["global_id"]
        a, b = side_a[gid], side_b[gid]
        quantities = {}
        for field in ("net_concrete", "formed_area", "reinforcement"):
            lhs, rhs = a["quantities"][field], b["quantities"][field]
            if lhs["unit"] != rhs["unit"]:
                raise ValueError(f"Unmatched units for {gid} {field}")
            quantities[field] = {"unit": lhs["unit"], "original": lhs, "revised": rhs,
                                 "delta": round(rhs["value"] - lhs["value"], 9)}
        rows.append({
            "global_id": gid, "pmi_element_id": b["pmi_element_id"], "ifc_class": b["ifc_class"],
            "origin": ORIGINS[row["s4_comparison_origin"]], "comparison_category": row["category"],
            "geometry_evidence": row["changes"].get("geometry", []), "quantities": quantities,
            "contacts": {"V1": contact_rows(before, a), "V2": contact_rows(after, b)},
            "activity_packages": {"V1": a["activity_package"], "V2": b["activity_package"]},
            "resource_requirements": {"V1": a["resource_requirements"], "V2": b["resource_requirements"]},
            "dependency_preview": {"V1": incident(deps_before, gid), "V2": incident(deps_after, gid)},
            "readiness": {"schedule": "blocked_by_D13_and_unqualified_inputs",
                          "cost": "blocked_by_unqualified_rates_and_scope",
                          "environmental": "blocked_by_missing_qualified_factors_and_boundaries"},
        })
    return {"schema_version": "pmi-s4-revision-impact/1", "source_sha256": S4, "rows": rows,
            "execution_authorized": False, "limitations": [
                "The full dependency preview is isolated. Production still lacks typed support edges.",
                "Derived beam trims follow overlap allocation. Retained slab geometry can still have changed contacts or dependencies.",
                "Formwork is hypothetical and reinforcement is synthetic. No estimated duration, cost or carbon is computed.",
            ]}
