"""Scratch-only: align line endings of a snapshot file to a recorded SHA-256 (LF or CRLF). Content is unchanged."""
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
h = lambda b: hashlib.sha256(b).hexdigest()
def align(path, expected):
    b = path.read_bytes(); lf = b.replace(b"\r\n", b"\n"); crlf = lf.replace(b"\n", b"\r\n")
    for form, data in (("LF", lf), ("CRLF", crlf)):
        if h(data) == expected:
            if data != b: path.write_bytes(data)
            return form
    return "NO_MATCH"
log = []
ref = root / "research/validation/stage5_4a_independent_verification"
for e in json.loads((ref / "deliverable_manifest.json").read_text(encoding="utf-8-sig"))["files"]:
    log.append((e["path"], align(ref / e["path"], e["sha256"])))
prep = root / "research/planning/stage5_4_preparation"
rc = json.loads((prep / "reference_calculation.json").read_text(encoding="utf-8-sig"))
src = rc["_meta"]["sources"]; print(json.dumps(src, indent=1)[:800])
fx = root / "research/implementation/stage5_3/controlled_fixture_inputs.json"
log.append((str(fx.relative_to(root)), align(fx, src["agent1_fixture_sha256"])))
from collections import Counter; print(Counter(f for _, f in log)); [print(p, f) for p, f in log if f == "NO_MATCH"]
