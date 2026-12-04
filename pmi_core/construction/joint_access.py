"""Joint-surface physical access (JA-F1) and five-source interface cross-checks.

A joint surface can be prepared only once it is exposed. The face of the earlier-cast element is
classified from Ahmed's registered face categories:

* a staged column panel (``ADD-COL-PANEL``, column face later cast against by a beam end) or a
  temporary stop-end (``ADD-STOPEND``, V2 column cap face against the slab) is a formed face. It
  stays covered by column formwork until that column's STRIP;
* an open top pour surface (``NF-JOINT-H-LOWER``) is exposed when its element is poured.

The rule refuses; it never edits a declaration. A missing or contradictory exposure record refuses
executable qualification. Horizontal open-top joints receive no STRIP prerequisite.
"""

from math import isclose

from pmi_core.construction.joint_face_binding import bind_interfaces

CHAIN = ("FORM", "POUR", "RELEASE", "STRIP")
FORMED_CATEGORIES = {"ADD-COL-PANEL": "column formwork panel", "ADD-STOPEND": "temporary stop-end (bundled with column formwork)"}
OPEN_CATEGORIES = {"NF-JOINT-H-LOWER": "open top pour surface"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def exposure_requirement(earlier_category, earlier_gid):
    """Return the event after which the earlier element's joint face is exposed, with the obstruction."""
    if earlier_category in FORMED_CATEGORIES:
        return {"element_global_id": earlier_gid, "event": "STRIP", "obstruction": FORMED_CATEGORIES[earlier_category]}
    if earlier_category in OPEN_CATEGORIES:
        return {"element_global_id": earlier_gid, "event": "POUR", "obstruction": None}
    raise ValueError(f"Unknown joint face category {earlier_category!r}: physical access is undetermined")


def check_access(interface_id, after, exposure):
    """Refuse a declared preparation bound that may start before the joint surface is exposed."""
    _require(isinstance(exposure, dict) and exposure.get("event") in CHAIN and exposure.get("element_global_id"),
             f"Physical access information missing for {interface_id}")
    _require(isinstance(after, dict) and after.get("event") in CHAIN, f"Invalid preparation bound for {interface_id}")
    _require(after.get("element_global_id") == exposure["element_global_id"],
             f"Contradictory physical access information for {interface_id}")
    _require(CHAIN.index(after["event"]) >= CHAIN.index(exposure["event"]),
             f"Joint preparation {interface_id} may start after {after['event']} while the surface stays covered "
             f"until {exposure['event']}")


def cross_check(version, candidate, names, contact_register, face_register, face_contact, ifc_records, categories):
    """Bind every interface and confirm plane, axis, area and faces agree across all registered sources.

    ``face_contact``: Ahmed's S4_Face_Contact_Register.json; ``ifc_records``: contact_surface_records from
    ``qualify_ifc_model(..., include_pairs=True)`` on the registered IFC; ``categories``: {(version, face_id):
    category} from the verified face allocation.
    """
    bindings = bind_interfaces(version, candidate, names, contact_register, face_register)
    json_contacts = [c for c in face_contact["contacts"] if c["version"] == version]
    json_faces = {f["face_id"]: f for f in face_contact["faces"] if f["version"] == version}
    _require(len(ifc_records) == len(bindings), f"{version}: IFC contact surfaces {len(ifc_records)} != {len(bindings)}")
    rows = []
    for row in bindings:
        axis, coordinate = row["plane"].split(" = ")
        gids = {e["global_id"] for e in row["elements"]}
        pmis = sorted(e["pmi_id"] for e in row["elements"])
        js = [c for c in json_contacts if sorted((c["element_a"], c["element_b"])) == pmis
              and c["contact_plane"] == row["plane"] and isclose(c["contact_area_m2"], row["contact_area_m2"], abs_tol=1e-9)]
        _require(len(js) == 1, f"{row['interface_id']}: face-contact JSON contact rows {len(js)}")
        for element in row["elements"]:
            face = json_faces.get(element["face_id"])
            _require(face is not None and face["normal_axis"] == axis
                     and isclose(face["plane_coordinate_m"], float(coordinate), abs_tol=1e-9)
                     and isclose(face["area_m2"], row["contact_area_m2"], abs_tol=1e-9),
                     f"{row['interface_id']}: face-contact JSON face {element['face_id']} disagrees")
        geo = [r for r in ifc_records if {r["element_a"], r["element_b"]} == gids and r["plane_axis"] == axis
               and isclose(r["plane_coordinate_m"], float(coordinate), abs_tol=1e-6)]
        _require(len(geo) == 1 and geo[0]["classification"] == "CONTACT_FACE"
                 and isclose(geo[0]["area_m2"], row["contact_area_m2"], abs_tol=1e-6),
                 f"{row['interface_id']}: registered IFC geometry disagrees ({len(geo)} surfaces)")
        row = {**row, "face_categories": {e["face_id"]: categories[(version, e["face_id"])] for e in row["elements"]},
               "ifc_geometry": {"classification": geo[0]["classification"], "area_m2": round(geo[0]["area_m2"], 9),
                                "plane_coordinate_m": geo[0]["plane_coordinate_m"]},
               "sources_agree": ["interface_provenance", "contact_evidence", "contact_register", "face_register",
                                 "face_contact_json", "ifc_geometry", "identity_crosswalk"]}
        rows.append(row)
    return rows


def access_register(rows, declarations):
    """Rows whose declared earlier bound precedes surface exposure. ``declarations``: interface_id -> fields."""
    register = []
    for row in rows:
        fields = declarations.get(row["interface_id"])
        if not fields or not fields.get("dependencies"):
            continue
        after, before = fields["dependencies"]["after"], fields["dependencies"]["before"]
        earlier = next(e for e in row["elements"] if e["global_id"] == after["element_global_id"])
        later = next(e for e in row["elements"] if e["global_id"] == before["element_global_id"])
        exposure = exposure_requirement(row["face_categories"][earlier["face_id"]], earlier["global_id"])
        try:
            check_access(row["interface_id"], after, exposure)
            continue
        except ValueError:
            pass
        register.append({
            "version": row["version"], "interface_id": row["interface_id"], "orientation": row["orientation"],
            "plane": row["plane"], "area_m2": row["contact_area_m2"],
            "earlier_pmi_id": earlier["pmi_id"], "earlier_global_id": earlier["global_id"],
            "earlier_face_id": earlier["face_id"], "earlier_face_category": row["face_categories"][earlier["face_id"]],
            "later_pmi_id": later["pmi_id"], "later_global_id": later["global_id"], "later_face_id": later["face_id"],
            "existing_earlier_bound": f"{earlier['pmi_id']}:{after['event']}",
            "proposed_earlier_bound": f"{earlier['pmi_id']}:{exposure['event']} (completed)",
            "later_bound": f"{later['pmi_id']}:{before['event']}",
            "physical_obstruction": exposure["obstruction"],
            "source_evidence": "; ".join(row["sources_agree"]),
        })
    return register
