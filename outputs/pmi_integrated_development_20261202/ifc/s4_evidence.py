"""Reconcile the pinned S4 IFC4 pair and export comparison evidence."""

import argparse
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

from native_compare import ROOT, S4_PINS, compare, parse_ifc4
from ifcopenshell.util import element, unit


HERE = Path(__file__).resolve().parent
R2 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2"
REPORTS = {
    "crosswalk": ("reports/S4_Identity_Crosswalk.csv", "3e4fc3b96d173a5fc637894f9f7dc84fe0fb744d9be7355a3ff2e21486a8f56c"),
    "quantities": ("reports/S4_Element_Quantity_Reconciliation.csv", "f292380cfb3a0cd01d4e357a82ba6e6a9d4ab4c94064b0a3ea80c9712fb13baf"),
    "contacts": ("nandini/S4_Contact_Surface_Register.csv", "b9382b7b1bd347a6fc3786579e9d55a5a582edeB7f852391573dede7263a1d1f".lower()),
}


def pinned_read(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unmatched digest: {path}")
    return data


def record_s4():
    reports = {key: list(csv.DictReader(pinned_read(R2 / path, digest).decode("utf-8-sig").splitlines()))
               for key, (path, digest) in REPORTS.items()}
    names = {version: f"S4_{version}_computational_IFC4.ifc" for version in S4_PINS}
    sources = {version: pinned_read(R2 / "ifc" / name, S4_PINS[version]) for version, name in names.items()}
    comparison = compare(sources["V1"], sources["V2"], names["V1"], names["V2"])
    by_id = {row["global_id"]: row for row in comparison["rows"]}
    revisions = {}
    for version, side in (("V1", "original"), ("V2", "revised")):
        model, entities, metadata = parse_ifc4(sources[version], names[version])
        length_scale = unit.calculate_unit_scale(model, "LENGTHUNIT")
        volume_scale = unit.calculate_unit_scale(model, "VOLUMEUNIT")
        if length_scale != 1 or volume_scale != 1:
            raise ValueError("Pinned R2 source does not declare metric metre and cubic metre units.")
        cross = {row["ifc_global_id_computational"]: row for row in reports["crosswalk"] if row["version_label"] == version}
        quantities = {row["pmi_element_id"]: row for row in reports["quantities"]
                      if row["version"] == version and row["pmi_element_id"] != "TOTAL"}
        if set(cross) != {entity.GlobalId for entity in entities}:
            raise ValueError("The IFC and crosswalk GlobalIds disagree.")
        bound = []
        for entity in entities:
            row = cross[entity.GlobalId]
            pset = element.get_pset(entity, "PMI_Speckle_Source")
            pmi_id = row["pmi_element_id"]
            material = element.get_material(entity)
            storey = element.get_container(entity)
            if (pset["PMI_ID"], pset["SpeckleApplicationId"], entity.is_a(), storey.Name,
                    row["computational_ifc_sha256"]) != (pmi_id, row["speckle_application_id"],
                    row["ifc_entity_class"], row["ifc_storey"], metadata["sha256"]):
                raise ValueError(f"Crosswalk evidence mismatch for {version} {entity.GlobalId}.")
            vals = by_id[entity.GlobalId][side + "_values"]
            net, = (value["NetVolume"] for value in vals["authored_quantities"].values()
                    if isinstance(value, dict) and "NetVolume" in value)
            geom = vals["geometry"]
            report = quantities[pmi_id]
            if not all(math.isclose(float(number), net, abs_tol=1e-8, rel_tol=0) for number in (
                    geom["mesh_volume_m3"], report["computational_ifc_qto_NetVolume_m3"],
                    report["computational_ifc_solid_m3__tessellated"])):
                raise ValueError(f"Net volume evidence mismatch for {version} {pmi_id}.")
            bound.append({
                "global_id": entity.GlobalId, "pmi_element_id": pmi_id,
                "speckle_application_id": pset["SpeckleApplicationId"], "ifc_class": entity.is_a(),
                "storey": storey.Name, "material": material.Name, "authored_source_section": pset.get("Section"),
                "representation_items": [
                    {"type": rep.RepresentationType, "items": sorted({item.is_a() for item in rep.Items})}
                    for rep in entity.Representation.Representations
                ],
                "computed_net_body_volume_m3": geom["mesh_volume_m3"], "ifc_net_volume_quantity_m3": net,
                "reported_gross_authored_m3": float(report["s1_reference_gross_m3"]),
                "reported_allocation_removed_m3": float(report["removed_intersection_m3"]),
            })
        contacts = [row for row in reports["contacts"] if row["version"] == version]
        if any(row["geometric_contact_only"].lower() != "true" for row in contacts):
            raise ValueError("An S4 contact row was promoted beyond geometric evidence.")
        revisions[version] = {
            "schema": metadata["schema"], "source": str((R2 / "ifc" / names[version]).relative_to(ROOT)).replace("\\", "/"),
            "sha256": metadata["sha256"], "ifc_project_global_id": metadata["ifc_project_global_id"],
            "metres_per_length_unit": length_scale, "m3_per_volume_unit": volume_scale,
            "hierarchy": {kind: [row.Name for row in model.by_type(kind)]
                          for kind in ("IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey")},
            "element_count": len(bound), "registered_geometric_contact_rows": len(contacts),
            "contact_area_total_m2": math.fsum(float(row["contact_area_m2"]) for row in contacts),
            "computed_net_total_m3": math.fsum(row["computed_net_body_volume_m3"] for row in bound),
            "reported_gross_total_m3": math.fsum(row["reported_gross_authored_m3"] for row in bound),
            "elements": sorted(bound, key=lambda row: row["pmi_element_id"]),
            "geometric_contacts": contacts,
        }
    initial = {row["global_id"]: row for row in revisions["V1"]["elements"]}
    updated = {row["global_id"]: row for row in revisions["V2"]["elements"]}
    for result in comparison["rows"]:
        before, after = initial[result["global_id"]], updated[result["global_id"]]
        if (before["pmi_element_id"], before["speckle_application_id"]) != (
                after["pmi_element_id"], after["speckle_application_id"]):
            raise ValueError("PMI or Speckle application identity changed unexpectedly.")
        result["s4_comparison_origin"] = (
            "authored_dimensions_and_computational_allocation"
            if before["authored_source_section"] != after["authored_source_section"]
            else "computational_allocation_only"
            if not math.isclose(before["reported_allocation_removed_m3"], after["reported_allocation_removed_m3"])
            else "no_measured_body_change"
        )
    evidence = {"scope": "hypothetical_fixture_only", "planning_eligible": False, "registered_reports": REPORTS,
                "contacts_basis": "Hash-verified geometric contact evidence. No inference of construction support.",
                "revisions": revisions}
    return comparison, evidence


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "evidence")
    args = parser.parse_args(argv)
    if args.out.resolve().is_relative_to(HERE) is False:
        raise ValueError("Evidence destination must stay in the isolated IFC candidate directory.")
    comparison, evidence = record_s4()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, result in (("s4_native_comparison.json", comparison), ("s4_source_evidence.json", evidence)):
        with (args.out / name).open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2, allow_nan=False)
            handle.write("\n")
    print(comparison["counts"], comparison["channel_counts"])
    print({version: (item["computed_net_total_m3"], item["registered_geometric_contact_rows"])
           for version, item in evidence["revisions"].items()})


if __name__ == "__main__":
    main()
