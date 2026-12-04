"""PMI rule library for reinforced-concrete cast-in-place construction (hypothetical rules).

Every phase, WBS node and activity cites a rule id from RULES. All rules are
hypothetical engineering proposals (AP-DR09 / AP-X-SEQ-01 remain PENDING); none is
approved practice. No duration, date or cost is defined anywhere in this module.
"""
from __future__ import annotations

import uuid

LIBRARY_VERSION = "pmi-rc-rules/0.1"
SCOPE = "hypothetical_fixture_only"
METHOD = "cast_in_place_rc"
SOURCE_NOTE = "PMI hypothetical rule; qualification pending engineering review (not approved practice)"

SUPPORTED_CLASSES = ("IfcFooting", "IfcColumn", "IfcWall", "IfcBeam", "IfcSlab")
CLASS_LABEL = {
    "IfcFooting": "footing", "IfcColumn": "column", "IfcWall": "wall",
    "IfcBeam": "beam", "IfcSlab": "slab",
}
CLASS_LABEL_PLURAL = {
    "IfcFooting": "Footings", "IfcColumn": "Columns", "IfcWall": "Walls",
    "IfcBeam": "Beams", "IfcSlab": "Slabs",
}


def _rule(rid, title, applies_to, description):
    return {"id": rid, "title": title, "applies_to": applies_to,
            "description": description, "source": SOURCE_NOTE}


_RULE_LIST = [
    _rule("PH-FOUND", "Foundation phase", "IfcFooting; horizontal elements wholly below the lowest vertical base",
          "A foundation phase exists only when footing evidence exists (IfcFooting, or elements wholly below the "
          "lowest vertical base while the model reports foundation_present)."),
    _rule("PH-LIFT", "Vertical structure per lift", "IfcColumn, IfcWall",
          "Vertical elements are grouped by geometric lift (z_base, z_top clusters), not by declared storey."),
    _rule("PH-DECK", "Horizontal structure per deck group", "IfcBeam, IfcSlab",
          "Horizontal elements are grouped by the lift directly below them (highest lift top at or below the "
          "element base); decks of the same level form one phase. Floor-by-floor phases need more than one lift."),
    _rule("PH-ROOF", "Roof / top deck", "IfcBeam, IfcSlab",
          "A horizontal group is the roof/top deck only when it sits above the top lift of a model with at least "
          "two lifts."),
    _rule("PH-CORE", "Structural core", "IfcWall",
          "Walls forming a compact (small plan share), contact-connected group of at least three walls are one "
          "structural core phase."),
    _rule("PH-ZONE", "Plan zones", "all supported",
          "A level splits into zones only when its contact graph has at least two components of two or more "
          "elements each."),
    _rule("PH-CYCLE", "Repeated structural cycle", "levels",
          "Levels with the same class multiset and plan footprint within tolerance are annotated as a repeated "
          "cycle. Annotation only; no separate phase is created."),
    _rule("WBS-PROJECT", "WBS project node", "model", "One project root per model."),
    _rule("WBS-PHASE", "WBS phase node", "phase", "One node per generated phase."),
    _rule("WBS-ZONE", "WBS zone/storey node", "phase",
          "A zone or storey node is created only when it distinguishes something inside the phase."),
    _rule("WBS-WP", "WBS work package", "ifc_class + construction method",
          "Work package = element class + construction method (cast-in-place reinforced concrete)."),
    _rule("WBS-GROUP", "WBS element group", "elements",
          "Elements of one work package with identical class, dimensions and base elevation."),
    _rule("ACT-TEMP_SUPPORT", "Temporary support install", "IfcBeam, IfcSlab above grade",
          "Horizontal elements above grade need temporary support before formwork."),
    _rule("ACT-FORM", "Formwork", "all supported", "Formwork is erected for every cast element."),
    _rule("ACT-REBAR", "Reinforcement", "all supported", "Reinforcement is placed in every cast element."),
    _rule("ACT-EMBED", "Embedded items", "elements with embedded_items evidence",
          "Only when the model carries embedded-item evidence; never invented."),
    _rule("ACT-INSPECT", "Pre-pour inspection", "all supported", "Inspection before concrete is placed."),
    _rule("ACT-POUR", "Concrete placement", "all supported", "Concrete placement per element."),
    _rule("ACT-CURE", "Curing", "all supported", "Curing after placement (no duration defined)."),
    _rule("ACT-RELEASE", "Strength verification / release", "all supported",
          "Strength verification and release before loading or striking."),
    _rule("ACT-STRIP", "Formwork removal", "all supported", "Formwork removal after release."),
    _rule("ACT-TEMP_SUPPORT_REMOVE", "Temporary support removal", "IfcBeam, IfcSlab above grade",
          "Removal of the temporary support installed for the element."),
    _rule("ACT-JOINT_PREP", "Construction joint preparation", "support candidates across phases",
          "Only at interfaces between elements cast in different phases."),
    _rule("ACT-JOINT_INSPECT", "Construction joint inspection", "support candidates across phases",
          "Only at interfaces between elements cast in different phases."),
]
RULES = {r["id"]: r for r in _RULE_LIST}

REQUIRED_INPUTS = {
    "productivity_formwork": "Formwork productivity (engineering input)",
    "crew_composition": "Crew composition",
    "formed_area": "Formed (contact) area; not computed from geometry here",
    "reinforcement_quantity": "Reinforcement quantity (mass)",
    "productivity_rebar": "Reinforcement placing productivity",
    "concrete_specification": "Concrete specification / grade mapping",
    "supply_and_placement_rate": "Concrete supply and placement rate",
    "curing_basis": "Curing basis",
    "strength_release_criterion": "Strength criterion for release",
    "removal_productivity": "Formwork / support removal productivity",
    "striking_criterion": "Striking criterion",
    "inspection_basis": "Inspection basis",
    "joint_method": "Construction joint method",
    "temporary_works_design": "Temporary works design",
    "embedded_item_specification": "Embedded item specification",
}

# order is a display order only, NOT a sequence or dependency claim
TYPE_ORDER = ["TEMP_SUPPORT", "JOINT_PREP", "JOINT_INSPECT", "FORM", "REBAR", "EMBED", "INSPECT",
              "POUR", "CURE", "RELEASE", "STRIP", "TEMP_SUPPORT_REMOVE"]

ACTIVITY_TEMPLATES = {
    "TEMP_SUPPORT": {"verb": "Install temporary support for", "horizontal_above_grade_only": True,
                     "inputs": ["temporary_works_design"], "resources": ["temporary_works", "crew"]},
    "JOINT_PREP": {"verb": "Prepare construction joint at", "interface_only": True,
                   "inputs": ["joint_method", "inspection_basis"], "resources": ["crew"]},
    "JOINT_INSPECT": {"verb": "Inspect construction joint at", "interface_only": True,
                      "inputs": ["joint_method", "inspection_basis"], "resources": ["inspector"]},
    "FORM": {"verb": "Erect formwork for", "inputs": ["productivity_formwork", "crew_composition", "formed_area"],
             "resources": ["formwork", "crew"]},
    "REBAR": {"verb": "Place reinforcement in", "inputs": ["reinforcement_quantity", "productivity_rebar"],
              "resources": ["reinforcement", "crew"]},
    "EMBED": {"verb": "Install embedded items in", "needs_evidence": True,
              "inputs": ["embedded_item_specification"], "resources": ["crew"]},
    "INSPECT": {"verb": "Inspect before pour:", "inputs": ["inspection_basis"], "resources": ["inspector"]},
    "POUR": {"verb": "Pour concrete for", "inputs": ["concrete_specification", "supply_and_placement_rate"],
             "resources": ["concrete_supply", "placing_equipment", "crew"]},
    "CURE": {"verb": "Cure", "inputs": ["curing_basis"], "resources": ["curing_provision"]},
    "RELEASE": {"verb": "Verify strength and release", "inputs": ["strength_release_criterion"],
                "resources": ["inspector"]},
    "STRIP": {"verb": "Remove formwork from", "inputs": ["removal_productivity", "striking_criterion"],
              "resources": ["crew"]},
    "TEMP_SUPPORT_REMOVE": {"verb": "Remove temporary support from", "horizontal_above_grade_only": True,
                            "inputs": ["temporary_works_design", "striking_criterion"],
                            "resources": ["temporary_works", "crew"]},
}


def usable_elements(und: dict) -> list:
    """Elements with a bbox and successful geometry; others get no phase/activity."""
    return [e for e in und["elements"]
            if e.get("bbox") and (e.get("geometry") or {}).get("status", "ok") == "ok"]


def excluded_elements(und: dict) -> list:
    ok = {e["global_id"] for e in usable_elements(und)}
    return [e for e in und["elements"] if e["global_id"] not in ok]


def det_id(model_sha: str, kind: str, key: str) -> str:
    """Deterministic uuid5 over model sha + semantic key."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"pmi/{model_sha}/{kind}/{key}"))
