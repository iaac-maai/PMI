"""Traceable joint-interface to registered-face binding (J-F1).

Each candidate interface ``V:Jnn`` is bound to exactly one row of Ahmed's registered contact-surface
register and to the two reciprocal faces of the registered face register. The plane comes from the
interface's own provenance (``Contact_Inputs <axis> = <coordinate>``) and is cross-checked against
the candidate ``contact_evidence`` row with the same ordinal. Any zero or multiple match refuses.
The binding is geometric traceability only: it states no engineering joint requirement or approval.
"""

import csv
from hashlib import sha256
from math import isclose
import re

FACE_REGISTER_SHA = "4fecf1774a155c44d65375e9419bd57bb7ba2eb2d7f688d1402eeb361e7153d1"
CONTACT_REGISTER_SHA = "b9382b7b1bd347a6fc3786579e9d55a5a582edeb7f852391573dede7263a1d1f"
_PLANE = re.compile(r"Contact_Inputs ([XYZ]) = (-?\d+(?:\.\d+)?)$")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _rows(data, digest, name):
    _require(sha256(data).hexdigest() == digest, f"Unregistered {name} bytes")
    return list(csv.DictReader(data.decode("utf-8-sig").splitlines()))


def bind_interfaces(version, candidate, names, contact_register, face_register):
    """Return one binding per interface; ``names`` maps GlobalId to PMI element ID."""
    contacts = [r for r in _rows(contact_register, CONTACT_REGISTER_SHA, "contact register") if r["version"] == version]
    faces = [r for r in _rows(face_register, FACE_REGISTER_SHA, "face register")
             if r["version"] == version and r["kind"] == "CONTACT"]
    evidence = candidate["configuration"]["versions"][version]["contact_evidence"]
    interfaces = candidate["intake"]["joint_preparation"]["interfaces"]
    _require(len(interfaces) == len(evidence), "Interface and contact-evidence counts differ")
    bindings = []
    for index, row in enumerate(interfaces):
        identity = row["interface_id"]
        _require(identity == f"{version}:J{index + 1:02}", f"Unexpected interface ordinal {identity}")
        match = _PLANE.search(row["provenance"]["evidence_ref"])
        _require(match is not None, f"{identity} records no contact plane")
        axis, coordinate = match.group(1), float(match.group(2))
        plane = f"{axis} = {match.group(2)}"
        a, b = row["element_global_ids"]
        pair = sorted((names[a], names[b]))
        area = row["quantity"]["value"]
        source = evidence[index]
        _require({source["element_a"], source["element_b"]} == {a, b} and source["plane"] == plane
                 and isclose(source["area_m2"], area, abs_tol=1e-9), f"{identity} disagrees with contact_evidence")
        _require((axis == "Z") == (row["orientation"] == "horizontal"), f"{identity} orientation disagrees with plane")
        register = [r for r in contacts if sorted((r["element_a"], r["element_b"])) == pair
                    and r["contact_plane"] == plane and isclose(float(r["contact_area_m2"]), area, abs_tol=1e-9)]
        _require(len(register) == 1, f"{identity}: {len(register)} contact register rows match")
        sides = {}
        for gid, other in ((a, b), (b, a)):
            found = [r for r in faces if r["element"] == names[gid] and r["neighbour"] == names[other]
                     and r["normal_axis"] == axis and isclose(float(r["plane_coordinate_m"]), coordinate, abs_tol=1e-9)
                     and isclose(float(r["area_m2"]), area, abs_tol=1e-9)]
            _require(len(found) == 1, f"{identity}: {len(found)} registered faces for {names[gid]}")
            sides[gid] = found[0]
        _require({s["orientation"] for s in sides.values()} == {f"+{axis}", f"-{axis}"},
                 f"{identity}: faces are not reciprocal")
        bindings.append({
            "interface_id": identity, "version": version, "orientation": row["orientation"],
            "plane": plane, "contact_area_m2": area,
            "elements": [{"global_id": gid, "pmi_id": names[gid], "face_id": sides[gid]["face_id"],
                          "face_orientation": sides[gid]["orientation"]} for gid in (a, b)],
            "source_evidence": {"interface_provenance": row["provenance"]["evidence_ref"],
                                "contact_evidence_index": index,
                                "contact_register_sha256": CONTACT_REGISTER_SHA,
                                "face_register_sha256": FACE_REGISTER_SHA},
            "geometric_contact_only": True, "engineering_status": "UNCONFIRMED_PENDING",
        })
    return bindings
