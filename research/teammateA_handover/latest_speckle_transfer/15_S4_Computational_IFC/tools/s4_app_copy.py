"""Copy the frozen S2 implementation (and the three S1 modules it imports) into app/, byte-exact, once.

    <venv>/python -I -B tools/s4_app_copy.py copy      # first time only; refuses to overwrite anything
    <venv>/python -I -B tools/s4_app_copy.py status    # which copied files were modified in S4 (hash vs original)

The originals in ../13_S2_Interactive_Demo and ../12_S1_Speckle_Interoperability are only read.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

S4 = Path(__file__).resolve().parent.parent
ROOT = S4.parent
APP = S4 / "app"
S2 = ROOT / "13_S2_Interactive_Demo"
S1 = ROOT / "12_S1_Speckle_Interoperability"
PROV = APP / "S4_APP_PROVENANCE.json"
MAP = [(S2 / "src", APP / "src"), (S2 / "web", APP / "web"), (S2 / "tests", APP / "tests"),
       (S2 / "data" / "cache", APP / "data" / "cache")] + \
      [(S1 / "scripts" / n, APP / "s1_modules" / "scripts" / n) for n in ("s1_retrieve.py", "s1_speckle_to_pmi.py", "s1_reference_model.py")]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def files():
    for src, dst in MAP:
        for f in ([src] if src.is_file() else sorted(x for x in src.rglob("*") if x.is_file() and "__pycache__" not in x.parts)):
            yield f, dst if src.is_file() else dst / f.relative_to(src)


def copy():
    rows = []
    for f, d in files():
        if d.exists():
            raise SystemExit(f"refusing to overwrite {d}")
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, d)
        rows.append({"original": f.relative_to(ROOT).as_posix(), "copy": d.relative_to(S4).as_posix(),
                     "sha256_original": sha(f), "sha256_at_copy": sha(d)})
    assert all(r["sha256_original"] == r["sha256_at_copy"] for r in rows)
    PROV.write_text(json.dumps({"description": "S4 app = copy of the frozen S2 demo (13_S2_Interactive_Demo) plus the three S1 modules it "
                                               "imports. Originals unchanged. Files changed in S4 are listed by 'status'.",
                                "copied_utc": "2026-11-29", "files": rows}, indent=2) + "\n", encoding="utf-8")
    print(len(rows), "files copied byte-exact")


def status():
    d = json.loads(PROV.read_text(encoding="utf-8"))
    out = []
    for r in d["files"]:
        p = S4 / r["copy"]
        state = "MISSING" if not p.exists() else "UNCHANGED" if sha(p) == r["sha256_original"] else "MODIFIED_IN_S4"
        out.append({**r, "state_now": state, "sha256_now": sha(p) if p.exists() else None})
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["copy"]:
        copy()
    elif sys.argv[1:] == ["status"]:
        for r in status():
            if r["state_now"] != "UNCHANGED":
                print(r["state_now"], r["copy"])
    else:
        raise SystemExit(__doc__)
