"""Formed-area basis for FORM and STRIP (STRIP-F2).

The applicable formed area of one element package is counted once and shared by FORM and STRIP:

    formed = F-B standard formwork + staged addition (ADD-COL-PANEL) + bundled temporary stop-end

The staged column panel is the column face later cast against by a beam end. It is formed when the
column is cast, so it belongs to the column package. A stop-end belongs to its single owning
formwork set (bundled), never to a separate pool. Every component must be declared; an absent
component refuses instead of defaulting to zero.
"""

from math import fsum, isclose

TOLERANCE_M2 = 1e-9
BASIS = "standard_bundled_and_staged"
LEGACY_BASIS = "standard_and_bundled"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _provided(raw, name):
    _require(isinstance(raw, dict) and raw.get("state") == "PROVIDED"
             and type(raw.get("value")) in (int, float) and raw["value"] >= 0, f"Missing declared {name}.")
    return float(raw["value"])


def element_basis(candidate, version, scenario="F-B"):
    """Per-element formed-area components from a v5 candidate (configuration plus intake)."""
    section = candidate["configuration"]["versions"][version]
    panels = candidate["intake"].get("column_panels_by_global_id")
    _require(isinstance(panels, dict), "Missing staged column-panel declarations.")
    bundles = {row["element_global_id"]: row["owner_pool_id"] for row in section.get("stop_end_bundles", [])}
    rows = {}
    for gid, element in sorted(section["elements"].items()):
        values = element["formwork"][scenario]
        standard = _provided(values["standard_formwork_m2"], f"standard formwork for {gid}")
        stop_end = _provided(values["temporary_stop_end_m2"], f"stop-end area for {gid}")
        panel = panels.get(gid)
        _require(isinstance(panel, dict) and panel.get("unit") == "m2"
                 and type(panel.get("value")) in (int, float) and panel["value"] >= 0
                 and panel.get("evidence_ref"), f"Missing staged addition declaration for {gid}.")
        _require((stop_end > 0) == (gid in bundles), f"Stop-end area and bundle ownership disagree for {gid}.")
        rows[gid] = {"family": element["family"], "standard_m2": standard, "staged_addition_m2": float(panel["value"]),
                     "stop_end_m2": stop_end, "stop_end_owner_pool": bundles.get(gid),
                     "formed_m2": standard + float(panel["value"]) + stop_end,
                     "evidence": {"standard": values["standard_formwork_m2"]["provenance"]["evidence_ref"],
                                  "staged_addition": panel["evidence_ref"]}}
    return rows


def reconcile(rows, totals):
    """Check per-element components against the verified version totals; return the sums."""
    sums = {key: fsum(r[key] for r in rows.values())
            for key in ("standard_m2", "staged_addition_m2", "stop_end_m2", "formed_m2")}
    expected = {"standard_m2": totals["fb_base_m2"], "staged_addition_m2": totals["column_panel_m2"],
                "stop_end_m2": totals["temporary_stop_end_m2"], "formed_m2": totals["fb_staged_m2"]}
    for key, value in expected.items():
        _require(isclose(sums[key], value, rel_tol=0, abs_tol=1e-6), f"Formed-area {key} {sums[key]} != {value}.")
    return {key: round(value, 9) for key, value in sums.items()}


def production_area(gid, standard, stop_end, additions, direction=None):
    """Return the one formed area that FORM and STRIP both consume for a production package.

    ``additions`` maps each package GlobalId to an explicit ``{"value", "unit": "m2", "evidence_ref"}``
    staged addition (zero is a declaration, absence is refused). A STRIP productivity ``direction``
    must name the basis it was declared against.
    """
    addition = additions.get(gid) if isinstance(additions, dict) else None
    _require(isinstance(addition, dict) and addition.get("unit") == "m2"
             and type(addition.get("value")) in (int, float) and addition["value"] >= 0
             and isinstance(addition.get("evidence_ref"), str) and addition["evidence_ref"].strip(),
             f"Missing staged formwork addition declaration for {gid}.")
    staged = float(addition["value"])
    if direction is not None:
        basis = direction.get("area_basis")
        _require(basis == BASIS or (basis == LEGACY_BASIS and staged == 0),
                 f"STRIP productivity lacks a matching area basis for {gid}.")
    return standard + staged + stop_end
