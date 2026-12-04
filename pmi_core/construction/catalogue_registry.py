"""Fail-closed BCCA catalogue existence and applicability checks (C-F1).

A code is usable only when it exists in the registered BCCA2023_V02 extraction, its unit and
operation scope match the declared use, its element family matches, it has a resource
decomposition, and it is attributed to the registered source. A known catalogue item is evidence
of a priced item only. It is never an approved engineering correspondence: e.g. HA-30 against the
C30/37 strength class stays ``NOT_ASSUMED`` until a declared basis exists, and approval stays PENDING.

Source attribution: "Informacion obtenida del Portal de la Junta de Andalucia" (BCCA 2023).
"""

import csv
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "data/processed/candidates/stage4_0b/bcca2023"
SOURCE = "BCCA2023_V02.bc3"
SOURCE_SHA256 = "bee06981c4447c6b07a3434a6a4d934de11a7498687b0bf3462ba2ce36b7817d"
# SHA-256 of the extraction files after CRLF -> LF normalization (checkout-independent).
FILES_SHA256_LF = {
    "bcca2023_concepts.csv": "dcf07f43a6764e9a275f834e077991248b0e94cddf6765ee30efbcb27ab35d3c",
    "bcca2023_decompositions.csv": "bfe26e159aeaf9a64ebc70d98dbf3e35dd28d95503a6b6dba727398d7bdc0bac",
    "bcca2023_texts.csv": "a5f2e60eafc076a9210d80cf3142ee8ad2c53e6fce6843ff9931f7fe22f1ba33",
}
FAMILY_PREFIX = {"COL": "05HHP", "BEAM": "05HHJ", "SLAB": "05HHL"}
FAMILY_WORD = {"COL": "PILARES", "BEAM": "VIGAS", "SLAB": "LOSAS"}
OPERATIONS = {
    "concrete_placement": ("m3", re.compile(r"^HORMIG[OÓ]N PARA ARMAR HA-\d+/")),
    "formwork_installation": ("m2", re.compile(r"^ENCOFRADO ")),
    "formwork_stripping": ("m2", re.compile(r"^DESENCOFRADO ")),
    "reinforcement": ("kg", re.compile(r"^ACERO ")),
}


class CatalogueError(ValueError):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def _require(condition, code, message):
    if not condition:
        raise CatalogueError(code, message)


def _read(name, folder):
    data = (folder / name).read_bytes()
    _require(sha256(data.replace(b"\r\n", b"\n")).hexdigest() == FILES_SHA256_LF[name],
             "CATALOGUE_SOURCE_UNREGISTERED", f"{name} differs from the registered extraction")
    rows = list(csv.DictReader(data.decode("utf-8").splitlines()))
    _require(all(r["source_file"] == SOURCE and r["source_sha256"] == SOURCE_SHA256 for r in rows),
             "CATALOGUE_SOURCE_UNREGISTERED", f"{name} rows are not attributed to {SOURCE}")
    return rows


@lru_cache(maxsize=2)
def load(folder=FOLDER):
    folder = Path(folder)
    concepts = {r["code"]: r for r in _read("bcca2023_concepts.csv", folder)}
    texts = {r["code"]: r["text"] for r in _read("bcca2023_texts.csv", folder)}
    lines = {}
    for row in _read("bcca2023_decompositions.csv", folder):
        lines.setdefault(row["parent"], []).append({"child": row["child"], "factor": float(row["factor"]),
                                                     "yield_per_unit": float(row["yield_per_unit"])})
    return concepts, texts, lines


def lookup(code, folder=FOLDER):
    concepts, texts, lines = load(folder)
    _require(isinstance(code, str) and code in concepts and not code.endswith("#"),
             "CATALOGUE_CODE_UNKNOWN", f"{code!r} is not an item of {SOURCE}")
    row = concepts[code]
    return {"code": code, "unit": row["unit"], "summary": row["summary"], "text": texts.get(code, ""),
            "decomposition": lines.get(code, []), "source_file": SOURCE, "source_sha256": SOURCE_SHA256,
            "status": "KNOWN_CATALOGUE_ITEM", "engineering_correspondence": "NOT_ASSUMED",
            "approval_state": "PENDING"}


def check_use(code, operation, *, family=None, unit=None, folder=FOLDER):
    """Return the item when it exists and applies to the declared operation, unit and family."""
    item = lookup(code, folder)
    _require(operation in OPERATIONS, "CATALOGUE_SCOPE_MISMATCH", f"Unsupported operation {operation!r}")
    expected_unit, pattern = OPERATIONS[operation]
    _require(pattern.search(item["summary"]) is not None, "CATALOGUE_SCOPE_MISMATCH",
             f"{code} ({item['summary']}) is not a {operation} item")
    _require(item["unit"] == expected_unit and (unit is None or unit == item["unit"]), "CATALOGUE_UNIT_MISMATCH",
             f"{code} is measured in {item['unit']}, expected {unit or expected_unit}")
    if family is not None and operation == "concrete_placement":
        _require(family in FAMILY_PREFIX and code.startswith(FAMILY_PREFIX[family])
                 and FAMILY_WORD[family] in item["summary"], "CATALOGUE_FAMILY_MISMATCH",
                 f"{code} ({item['summary']}) does not apply to {family}")
    _require(item["decomposition"], "CATALOGUE_DECOMPOSITION_MISSING", f"{code} has no resource decomposition")
    return item


def concrete_designation(item):
    """The catalogue's own concrete designation, e.g. HA-30/P/20/XC2 (never mapped to a strength class)."""
    match = re.search(r"(HA-\d+/[A-Z]/\d+/[A-Z0-9+]+)", item["summary"])
    return match.group(1) if match else None


def check_concrete_selection(selection, folder=FOLDER):
    """Validate a family -> code selection fail-closed; return evidence per family."""
    _require(isinstance(selection, dict) and selection, "CATALOGUE_CODE_UNKNOWN", "Empty catalogue selection")
    evidence = {}
    for family, code in sorted(selection.items()):
        item = check_use(code, "concrete_placement", family=family, folder=folder)
        evidence[family] = {"code": code, "summary": item["summary"], "catalogue_designation": concrete_designation(item),
                            "unit": item["unit"], "source_sha256": SOURCE_SHA256,
                            "engineering_correspondence": "NOT_ASSUMED", "approval_state": "PENDING"}
    return evidence
