"""Qualification and work-package candidates for the T12 research path."""

from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from pmi_core.bim.geometry_qualified import qualify_ifc_model
from pmi_core.construction import engineering_input as engineering
from pmi_core.construction import resource_lifecycle as lifecycle
from pmi_core.construction.classification import classify
from pmi_core.construction.dependencies import dependency_issues, package_dependencies
from pmi_core.construction.engine import OPERATIONS
from pmi_core.construction.library import load_library
from pmi_core.construction.joint_preparation import package_joint_preparation
from pmi_core.schemas.bim import stable_id

IFC_FAMILIES = {"IfcColumn": "COL", "IfcBeam": "BEAM", "IfcSlab": "SLAB"}


def read_source(path, expected_sha256):
    """Read the exact registered IFC4 bytes and identify direct storey containment."""
    import ifcopenshell
    from ifcopenshell.util.element import get_material
    from ifcopenshell.util.unit import calculate_unit_scale

    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != expected_sha256:
        raise ValueError("SOURCE_SHA_MISMATCH")
    model = ifcopenshell.file.from_string(data.decode("utf-8"))
    if model.schema != "IFC4":
        raise ValueError("SOURCE_SCHEMA_UNSUPPORTED")
    scale = calculate_unit_scale(model)
    storeys = {}
    for storey in model.by_type("IfcBuildingStorey"):
        gid = storey.GlobalId
        if not gid or gid in storeys:
            raise ValueError("DUPLICATE_OR_MISSING_STOREY_GLOBALID")
        storeys[gid] = {"storey_global_id": gid, "name": storey.Name,
                       "elevation_m": storey.Elevation * scale if storey.Elevation is not None else None}
    elements = {}
    for element in model.by_type("IfcElement"):
        gid = element.GlobalId
        if not gid or gid in elements:
            raise ValueError("DUPLICATE_OR_MISSING_GLOBALID")
        containers = [r.RelatingStructure for r in element.ContainedInStructure]
        if len(containers) != 1 or not containers[0].is_a("IfcBuildingStorey"):
            raise ValueError(f"STOREY_CONTAINMENT_CONFLICT {gid}")
        material = get_material(element)
        elements[gid] = {
            "name": element.Name, "storey_global_id": containers[0].GlobalId, "ifc_class": element.is_a(),
            "family": IFC_FAMILIES.get(element.is_a()),
            "material_name": material.Name if material is not None and material.is_a("IfcMaterial") else None,
        }
    return storeys, elements


def qualify_multistorey(source, document, version, *, reservations=(), retention_edges=(),
                         joint_preparation=None, required_interface_ids=(), include_contact_evidence=False):
    """Build qualification evidence and untimed candidates from a single contract version."""
    assessment = engineering.assess(document)
    report = {
        **assessment.to_dict(), "version": version, "inputs_ready": assessment.ready,
        "qualification_passed": False, "ready": False, "execution_authorized": False,
        "source_issues": [], "storeys": [], "packages": [], "dependencies": [],
    }
    if not assessment.validation.ok:
        return report
    contract = assessment.validation.model.versions.get(version)
    if contract is None:
        report["source_issues"].append("VERSION_NOT_DECLARED")
        return report
    report["source_sha256"] = contract.source_sha256
    try:
        storeys, elements = read_source(source, contract.source_sha256)
    except (ValueError, RuntimeError, OSError) as exc:
        report["source_issues"].append(str(exc))
        return report

    declared = {row.storey_global_id: row for row in contract.storeys}
    if set(storeys) != set(declared):
        report["source_issues"].append("STOREY_SET_MISMATCH")
    else:
        for gid, storey in storeys.items():
            if asdict(declared[gid]) != storey:
                report["source_issues"].append(f"STOREY_DEFINITION_CONFLICT {gid}")
    if set(elements) != set(contract.elements):
        report["source_issues"].append("ELEMENT_SET_MISMATCH")
    for gid in sorted(set(elements) & set(contract.elements)):
        for field, code in (("storey_global_id", "STOREY_CONTAINMENT_CONFLICT"),
                            ("family", "FAMILY_CONFLICT"), ("material_name", "STRENGTH_MISMATCH")):
            if elements[gid][field] != getattr(contract.elements[gid], field):
                report["source_issues"].append(f"{code} {gid}")
    classifications = _classifications(storeys, elements)
    for gid, element in sorted(contract.elements.items()):
        if gid in classifications and engineering.route_construction_method(element).candidate:
            classification = classifications[gid]
            if classification["family"] != element.family:
                report["source_issues"].append(f"METHOD_FAMILY_NOT_SUPPORTED {gid}")
            elif classification["category"] not in ("cast_in_place_concrete", "concrete_method_unstated"):
                report["source_issues"].append(f"METHOD_NOT_APPLICABLE {gid}")
    if report["source_issues"]:
        return report

    geometry = qualify_ifc_model(source, include_pairs=True)
    if geometry["source_sha256"] != contract.source_sha256 or not geometry["pairs"]["qualified"]:
        report["source_issues"].append("GEOMETRY_NOT_QUALIFIED")
        return report
    if include_contact_evidence:
        report["ifc_contact_surfaces"] = geometry["pairs"]["contact_surface_records"]
    for gid, storey in sorted(storeys.items()):
        report["storeys"].append({**storey, "source_sha256": contract.source_sha256,
                                  "pmi_storey_id": stable_id(contract.source_sha256, gid),
                                  "element_global_ids": sorted(
                                      k for k, e in elements.items() if e["storey_global_id"] == gid)})
    library = load_library()
    specification = assessment.validation.model.concrete_specification
    report["catalogue_issues"] = _catalogue_issues(contract, specification, library)
    report["engineering_specification"] = asdict(specification) if specification is not None else None
    report["library_provenance"] = {"version": library.version, "hashes": dict(library.hashes)}
    report["qualification_passed"] = not report["catalogue_issues"]
    if report["catalogue_issues"]:
        return report
    report["packages"], report["dependencies"] = _packages(
        contract, storeys, geometry, library, classifications)
    report["support_relationships"] = [asdict(row) for row in contract.support_relationships]
    report["catalogue_options"] = _catalogue_options(report["packages"], library)
    report["dependency_events"] = engineering.dependency_edges(contract)
    report["holds"] = [asdict(row) for row in contract.holds]
    report["resources"] = [asdict(row) for row in contract.resources]
    report["stop_end_bundles"] = [
        {**asdict(bundle), "requirement": "stop_end_installation_and_removal", "unit": "m2",
         "required_events": ["FORM", "STRIP"],
         "quantity_by_scenario": {
             key: asdict(quantity.temporary_stop_end_m2)
             for key, quantity in contract.elements[bundle.element_global_id].formwork.items()}}
        for bundle in contract.stop_end_bundles]
    if joint_preparation is not None or required_interface_ids:
        report["joint_preparation"] = package_joint_preparation(
            joint_preparation if joint_preparation is not None else [], contract, report["packages"],
            required_interface_ids=required_interface_ids)
        for package in report["packages"]:
            package["joint_activity_ids"] = [
                key for activity in report["joint_preparation"]["activities"]
                if activity.get("package_id") == package["id"]
                for key in (activity["id"], activity["inspection_activity_id"])]
    if reservations or retention_edges:
        try:
            graph = _lifecycle(contract, tuple(reservations), tuple(retention_edges))
        except ValueError as exc:
            report["resource_lifecycle"] = asdict(lifecycle.Analysis(
                "INVALID", "bundle_validation", issues=[lifecycle.Issue(
                    "RESOURCE_RESERVATION_CONFLICT", "reservations", str(exc))]))
        else:
            report["resource_lifecycle"] = asdict(lifecycle.analyze(graph))
    return report


def _catalogue_issues(contract, specification, library):
    if specification is None or specification.catalogue_selection.state != "PROVIDED":
        return []
    designation = specification.design_code_designation.value
    issues = []
    if not designation:
        return ["DESIGNATION_MISSING_FOR_CATALOGUE_SELECTION"]
    for family in sorted({element.family for element in contract.elements.values()}):
        code = specification.catalogue_selection.value.get(family)
        if code is None:
            continue  # the engineering assessment already reports the missing family
        row = library.tables["catalogue"].get((f"{family}-CONC", code))
        if row is None or designation not in row["bcca_summary"].split() or row["bcca_unit"] != "m3":
            issues.append(f"CATALOGUE_GRADE_MISMATCH {family} {code}")
    return issues


def _classifications(storeys, elements):
    spatial = {gid: SimpleNamespace(id=gid, name=row["name"], ifc_class="IfcBuildingStorey", container_id=None)
               for gid, row in storeys.items()}
    results = {}
    for gid, row in elements.items():
        element = SimpleNamespace(id=gid, name=row["name"], ifc_class=row["ifc_class"],
                                  container_id=row["storey_global_id"])
        materials = [SimpleNamespace(id=gid, name=row["material_name"])] if row["material_name"] else []
        results[gid] = classify(element, materials, spatial)
    return results


def _packages(contract, storeys, geometry, library, classifications):
    packages, edges = [], []
    approvals_by_item = {}
    for approval, row in library.tables["approvals"].items():
        approvals_by_item.setdefault(row["item"], []).append(approval)
    for gid, element in sorted(contract.elements.items()):
        route = engineering.route_construction_method(element)
        if not route.candidate:
            continue
        sid = element.storey_global_id
        pid = stable_id(contract.source_sha256, gid, "T12", element.family)
        activities = {op: stable_id(pid, op) for op in OPERATIONS}
        rules = classifications[gid]["rule_ids"]
        evidence_rule = "CR05" if "CR05" in rules else "CR06"
        local_edges = package_dependencies(activities, element.family, library, element.package_sequence.value, None)
        package = {
            "id": pid, "status": "candidate", "element_global_id": gid, "family": element.family,
            "storey_global_id": sid, "storey_name": storeys[sid]["name"],
            "pmi_storey_id": stable_id(contract.source_sha256, sid),
            "source_sha256": contract.source_sha256, "strength_designation": route.strength_designation,
            "construction_method": route.method, "method_provenance": asdict(element.construction_method.provenance),
            "evidence_rule_id": evidence_rule, "routing_rule_id": route.routing_rule_id,
            "approval_state": "PENDING",
            "pending_approval_ids": [*route.pending_approval_ids,
                                     *(["AP-CR13"] if element.family == "SLAB" else [])],
            "specification_id": element.specification_id,
            "requires_props": element.requires_props.value,
            "formwork": {scenario: asdict(quantity) for scenario, quantity in element.formwork.items()},
            "reinforcement": asdict(element.reinforcement) if element.reinforcement else None,
            "geometry_volume_m3": geometry["elements"][gid]["qualified_volume_m3"],
            "activities": [_activity(op, activities[op], element.family, approvals_by_item, rules, local_edges)
                           for op in OPERATIONS],
        }
        packages.append(package)
        edges.extend(local_edges)
    issues = dependency_issues([a["id"] for p in packages for a in p["activities"]], edges)
    if issues:
        raise ValueError(f"Invalid package dependency graph: {issues}")
    return packages, edges


def _catalogue_options(packages, library):
    by_work = {}
    for (work, _), row in library.tables["catalogue"].items():
        by_work.setdefault(work, []).append(row)
    return [{**row, "activity_id": activity["id"], "work_item": activity["work_item"],
             "edition": "BCCA2023_V02", "region": "Andalucia", "currency": "EUR",
             "allocation_status": "pending_variant_and_measurement_approval"}
            for package in packages for activity in package["activities"]
            for row in by_work.get(activity["work_item"], ())
            if row["bcca_unit"].replace(chr(178), "2") == activity["unit"]]


def _activity(operation, activity_id, family, approvals_by_item, rules, edges):
    suffix, kind, basis, unit, input_ids = OPERATIONS[operation]
    work_item = suffix if operation in ("cure", "strip") else f"{family}-{suffix}"
    required = list(input_ids)
    if family == "SLAB" and operation in ("form", "strip"):
        required.append("UI21")
    if work_item == "COL-CONC":
        required.append("UI22")
    dependency_rules = sorted({e["rule_id"] for e in edges
                               if activity_id in (e["predecessor_id"], e["successor_id"])})
    controls = {"rebar": ["DC05"], "form": ["DC02"], "place": ["DC03", "DC08"],
                "cure": ["DC03"], "strip": ["DC01", "DC02"]}[operation]
    if family == "SLAB":
        controls.append("DC04")
    if work_item in ("BEAM-CONC", "SLAB-CONC"):
        controls.append("DC06")
    if work_item in ("COL-CONC", "SLAB-CONC"):
        controls.append("DC07")
    approval_keys = {*rules, "CR05", work_item, *dependency_rules, *controls}
    if family == "SLAB":
        approval_keys.add("CR13")
    approvals = {approval for key in approval_keys for approval in approvals_by_item.get(key, ())}
    if operation == "place":
        approvals.add("AP-TOL")
    return {"id": activity_id, "operation": operation, "work_item": work_item, "kind": kind, "quantity_basis": basis,
            "unit": unit, "required_input_ids": required, "schedulable": False,
            "approval_state": "PENDING", "pending_approval_ids": sorted(approvals),
            "dependency_rule_ids": dependency_rules, "control_ids": controls}


def _lifecycle(contract, reservations, retention_edges):
    events = tuple(lifecycle.element_event(gid, event)
                   for gid in sorted(contract.elements) for event in lifecycle.EVENT_NAMES)
    edges = [edge for gid in sorted(contract.elements) for edge in lifecycle.chain_edges(gid)]
    edges.extend((row["predecessor"], row["successor"]) for row in engineering.dependency_edges(contract))
    edges.extend(retention_edges)
    pools = []
    reservations = list(reservations)
    for pool in contract.resources:
        capacity = pool.capacity
        if capacity.state == "SYNTHETIC_SET_PER_ELEMENT":
            for gid, set_id in capacity.element_sets:
                synthetic_pool = f"{pool.pool_id}/{set_id}"
                pools.append(lifecycle.ResourcePool(synthetic_pool, 1))
                reservations.append(_complete_set_reservation(gid, synthetic_pool))
            continue
        value = (capacity.count if capacity.state == "FINITE" else None if capacity.state == "UNCONSTRAINED"
                 else lifecycle.MISSING)
        pools.append(lifecycle.ResourcePool(pool.pool_id, value))
    categories = {p.pool_id: p.category for p in contract.resources}
    for bundle in contract.stop_end_bundles:
        owned = _complete_set_reservation(bundle.element_global_id, bundle.owner_pool_id)
        same_element = [
            reservation for reservation in reservations
            if categories.get(reservation.pool_id) in ("stop_end_sets", "formwork_sets")
            and (reservation.acquire_event.startswith(bundle.element_global_id + ":")
                 or reservation.release_event.startswith(bundle.element_global_id + ":"))
        ]
        if same_element:
            if len(same_element) != 1 or any(
                getattr(same_element[0], field) != getattr(owned, field)
                for field in ("pool_id", "units", "acquire_event", "release_event")
            ):
                raise ValueError(f"Bundled stop-end needs exactly one owner reservation: {bundle.element_global_id}")
        else:
            reservations.append(owned)
    return lifecycle.LifecycleGraph(events, tuple(edges), tuple(pools), tuple(reservations))


def _complete_set_reservation(gid, pool_id):
    return lifecycle.Reservation(
        f"{pool_id}/{gid}", pool_id, 1, lifecycle.element_event(gid, "FORM"), lifecycle.element_event(gid, "STRIP")
    )
