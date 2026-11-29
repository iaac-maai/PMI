"""A6 Task 1 - V4 Revit provenance evidence (read-only).

Hashes the current RVT, its Revit backups and the frozen IFC; compares them with the A3 input manifest;
extracts save/command evidence for the V4 document from the local Revit journal. Opens nothing in Revit and
writes nothing next to the model files.
"""
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _mtime(path):
    return datetime.fromtimestamp(Path(path).stat().st_mtime, timezone.utc).astimezone().isoformat(timespec="seconds")


def file_evidence(validation_root):
    root = Path(validation_root)
    manifest = json.loads((root / "07_A3_Work_Package_Mapping/A3_Input_Manifest.json").read_text(encoding="utf-8"))
    frozen_rvt = manifest["inputs"]["rvt"]["V4_Beams"]
    frozen_ifc = manifest["inputs"]["ifc"]["V4_Beams"]
    folder = root / "02_Revisions/V4_Beams"
    files = []
    for path in sorted(folder.glob("PMI_Frame_V4_Beams*.rvt")):
        digest = _sha(path)
        files.append({"file": path.name, "role": "current" if path.name == "PMI_Frame_V4_Beams.rvt" else "revit_backup",
                      "size_bytes": path.stat().st_size, "modified_local": _mtime(path), "sha256": digest,
                      "matches_frozen_a3_hash": digest == frozen_rvt["sha256"]})
    ifc = folder / "PMI_Frame_V4_Beams_IFC4.ifc"
    others = {}
    for version, rec in manifest["inputs"]["rvt"].items():
        p = Path(rec["path"])
        others[version] = {"frozen_sha256": rec["sha256"], "current_sha256": _sha(p), "modified_local": _mtime(p),
                           "unchanged": _sha(p) == rec["sha256"]}
    return {
        "frozen_rvt": {"path": frozen_rvt["path"], "sha256": frozen_rvt["sha256"], "size_bytes": frozen_rvt["size_bytes"]},
        "a3_manifest_generated_utc": manifest["generated_utc"],
        "rvt_files": files,
        "ifc4": {"path": str(ifc), "frozen_sha256": frozen_ifc["sha256"], "current_sha256": _sha(ifc),
                 "modified_local": _mtime(ifc), "unchanged": _sha(ifc) == frozen_ifc["sha256"]},
        "all_rvt_versions": others,
    }


TS = re.compile(r"'[CE] (\d{2}-[A-Za-z]{3}-\d{4} \d{2}:\d{2}:\d{2}\.\d{3});")


def journal_evidence(journal_path, document="PMI_Frame_V4_Beams.rvt"):
    """Summarise V4 save events and the commands between the scripted build save and the later save."""
    p = Path(journal_path)
    if not p.exists():
        return {"journal": str(p), "available": False}
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    events = []
    last_ts = None
    for number, line in enumerate(lines, 1):
        m = TS.search(line)
        if m:
            last_ts = m.group(1)
        if document in line and ("On save, Adler Checksum" in line or "Saved last modification time" in line
                                 or "Element Count" in line):
            events.append({"line": number, "near_timestamp": last_ts, "text": line.strip()[:220]})
        elif ("Jrn.Content.SaveAs" in line or "Jrn.Content.Save]" in line or "updateDITforSave" in line
              or ("Jrn.Command" in line and ("ID_REVIT_FILE_SAVE" in line or "ID_APP_EXIT" in line))):
            events.append({"line": number, "near_timestamp": last_ts, "text": line.strip()[:220]})
    build_save = max(e["line"] for e in events if "Jrn.Content.SaveAs" in e["text"])
    manual_save = min(e["line"] for e in events if "ID_REVIT_FILE_SAVE" in e["text"] and e["line"] > build_save)
    between = lines[build_save:manual_save - 1]
    kinds = Counter(m.group(1) for line in between for m in [re.search(r"\bJrn\.([A-Za-z]+)", line)] if m)
    directives = Counter(m.group(1) for i, line in enumerate(between) if "Jrn.Directive" in line
                         for m in [re.search(r'"([A-Za-z]+)"', between[i + 1] if i + 1 < len(between) else "")] if m)
    keys = Counter(m.group(1) for line in between for m in [re.search(r'Jrn\.Key\s+\d+\s*,\s*"([A-Z_]+)"', line)] if m)
    model_commands = [line.strip() for line in between if "Jrn.Command" in line]
    return {
        "journal": str(p), "available": True, "lines": len(lines),
        "v4_events": events,
        "between_build_save_and_manual_save": {
            "from_line": build_save, "to_line": manual_save,
            "journal_entry_kinds": dict(kinds), "directives": dict(directives), "keys": dict(keys),
            "jrn_command_lines": model_commands,
        },
    }
