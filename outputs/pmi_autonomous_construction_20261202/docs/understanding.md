# Stage 1: IFC understanding (`engine/ifc_understanding.py`)

`understand(ifc_path, display_name=None) -> dict` (schema `pmi-ifc-understanding/1`, see SPEC.md).
`python -I -B engine/understand_worker.py <ifc> [--name N]` prints canonical JSON (sorted keys, no
timestamps, no absolute paths). Scope: `hypothetical_fixture_only`; no timing, cost or approval.

## Design
- Reuses ifcopenshell: `open`, `geom.create_shape` (setting `use-world-coords`; the kernel returns metres
  for any declared length unit, verified with a millimetre test model), `util.element.get_material /
  get_container / get_psets`, `util.unit.calculate_unit_scale` (storey elevations, authored volumes).
- Supported classes: IfcColumn, IfcBeam, IfcSlab, IfcFooting, IfcWall (subtypes included). Every other
  IfcElement (IfcMember, IfcPlate, stairs, windows, ...) is listed in `unsupported`; openings are skipped.
- Material: names/category/description from any IfcMaterialSelect (layer/profile/constituent sets, type
  inheritance). `concrete` only on a concrete keyword (concrete, beton, C30/37, C25, ...) with no
  competing steel/timber/masonry keyword. Steel/timber/masonry, contradictory or missing material go to
  `unsupported` with a reason (nothing is assumed to be concrete).
- Geometry: mesh vertices merged and rounded to 6 dp; volume = signed tetrahedra sum on closed meshes
  only (`null` + diagnostic otherwise); area = triangle sum; bbox from mesh.
- Levels: anchor-based clustering with 0.05 m tolerance (decks by z_base of horizontal elements; lifts by
  (z_base, z_top) of vertical elements). Storey names are labels only.
- Contacts: axis-aligned bbox proximity. Flush contact when faces are within 0.05 m and the other two
  axes overlap; area = overlap rectangle of the two bbox faces (approximation for rotated/non-prismatic
  elements). A lower element whose top ends inside an upper element (column through slab) is also a
  `vertical_contact`, the evidence stating the penetration; all fully interpenetrating pairs are listed in
  `diagnostics` (no overlap convention is chosen).
- support_candidates: vertical contacts only, lower top touching/entering upper base, class pairs
  footing->column|wall, column->beam|slab, wall->beam|slab, beam->slab. `verified` is always false.
  Lateral (x/y) contacts, e.g. beam end against column, are `horizontal_contact` and never support.
- Continuity: columns/walls with equal plan footprint (0.05 m) and touching top/base form a stack.
- foundation_present: any IfcFooting, or a non-vertical element wholly below the lowest vertical base.
- Ids: `uuid5(NAMESPACE_URL, "pmi/<sha256>/<kind>/<key>")`, key = sorted GlobalIds (contact: a|b|axis;
  support: supporting|supported).
- Failures: per element (`geometry.status = failed`, element stays in `elements` with null bbox, and
  also appears in `unsupported` and `diagnostics`). Consumers must skip null-bbox elements.

## Limits
- Bbox-based contacts over/under-estimate for non-axis-aligned or non-prismatic elements.
- No column->column/wall->wall support candidates (stack continuity covers them); beam->column not used.
- Walls are vertical if height >= min(plan dims); curved/inclined elements may be `other`.
- Declared units are trusted: a model whose coordinates disagree with its unit declaration yields
  mis-scaled output (seen in Agent E's current fixtures, declared mm but authored in metres).
- Geometric proximity is not structural support; no structural-safety inference is made.
