"""Generate deterministic, previously unseen IFC4 research fixtures; no repository IFC access."""
from uuid import NAMESPACE_URL, uuid5

import ifcopenshell
from ifcopenshell.guid import compress


def fixture(blocks, *, family="research-grid-a", revision=False):
    f = ifcopenshell.file(schema="IFC4")
    f.header.file_name.time_stamp = "2026-12-03T00:00:00"

    def guid(key):
        return compress(uuid5(NAMESPACE_URL, f"pmi-next-stage/{family}/{key}").hex)

    def point(*xyz):
        return f.createIfcCartesianPoint(tuple(float(v) for v in xyz))

    metre = f.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")
    origin = f.createIfcAxis2Placement3D(point(0, 0, 0), None, None)
    context = f.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-9, origin, None)
    project = f.createIfcProject(GlobalId=guid("project"), Name=family, RepresentationContexts=[context],
                                 UnitsInContext=f.createIfcUnitAssignment([metre]))
    site = f.createIfcSite(GlobalId=guid("site"), Name="Fixture site", CompositionType="ELEMENT")
    building = f.createIfcBuilding(GlobalId=guid("building"), Name="Fixture building", CompositionType="ELEMENT")
    storey = f.createIfcBuildingStorey(GlobalId=guid("storey"), Name="L00", CompositionType="ELEMENT", Elevation=0.)
    for label, parent, child in (("site", project, site), ("building", site, building), ("storey", building, storey)):
        f.createIfcRelAggregates(GlobalId=guid("aggregate-" + label), RelatingObject=parent, RelatedObjects=[child])

    def column(key, name, x, y, z, depth=1.):
        local = f.createIfcAxis2Placement3D(point(x + .5, y + .5, z), None, None)
        profile = f.createIfcRectangleProfileDef("AREA", None, None, 1., 1.)
        extruded = f.createIfcExtrudedAreaSolid(profile, local, f.createIfcDirection((0., 0., 1.)), depth)
        representation = f.createIfcShapeRepresentation(context, "Body", "SweptSolid", [extruded])
        definition = f.createIfcProductDefinitionShape(None, None, [representation])
        return f.createIfcColumn(GlobalId=guid(key), Name=name, Representation=definition)

    members = []
    for i in range(blocks):
        x, y = 3 * (i % 24), 3 * (i // 24)
        members.append(column(f"{i}-0", f"Lower {i}", x, y, 0, 1.25 if i == 0 and revision else 1.))
        if not (i == 1 and revision):
            members.append(column(f"{i}-1", f"Upper {i}", x, y, 1))
    if revision:
        members.append(column("extra", "Added", 0, 0, 2))
    f.createIfcRelContainedInSpatialStructure(GlobalId=guid("containment"), RelatedElements=members,
                                               RelatingStructure=storey)
    return f.to_string().encode()
