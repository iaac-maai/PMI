"""Read-only qualification audit; no labels or feature values are exported."""
from collections import Counter
import csv
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median

from openpyxl import load_workbook


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
SOURCE = ROOT / "data" / "raw" / "ghent" / "construction_excel"
FIELDS = ("Baseline Start", "Baseline End", "Actual Start", "Actual Duration", "Actual Finish", "Actual End",
          "Remaining Duration", "Percentage Completed", "Resource Demand", "Earned Value (EV)", "Planned Value (PV)")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def audit_book(path):
    book = load_workbook(path, read_only=True, data_only=True)
    found = Counter()
    numeric = Counter()
    progress = []
    summary_rows = 0
    observation_dates = []
    try:
        sheets = []
        for name in book.sheetnames:
            match = re.fullmatch(r"(?:Project Control\s*-\s*)?TP\s*(\d+)", name)
            if match:
                sheets.append((int(match[1]), name))
        for _, name in sorted(sheets):
            preview = list(book[name].iter_rows(max_row=32, max_col=64, values_only=True))
            seen = set()
            when = None
            for row in preview[:7]:
                for i, value in enumerate(row[:-1]):
                    if value == "TP Status Date" and isinstance(row[i+1], datetime):
                        when = row[i+1]
                seen.update(value for value in row if isinstance(value, str))
            observation_dates.append(when)
            head = next((h for h, row in enumerate(preview[:8]) if "ID" in row and "Name" in row), None)
            if head is None:
                continue
            columns = {key: i for i, key in enumerate(preview[head]) if key in FIELDS or key == "ID"}
            found.update(key for key in FIELDS if key in columns)
            summary = [row for row in preview[head+1:] if row[columns["ID"]] in (0, "0")]
            if len(summary) != 1:
                continue
            summary_rows += 1
            row = summary[0]
            numeric.update(key for key, i in columns.items()
                           if key in FIELDS and row[i] not in (None, ""))
            if "Percentage Completed" in columns:
                value = row[columns["Percentage Completed"]]
                if isinstance(value, (int, float)) and 0 <= value <= 1:
                    progress.append(value)
    finally:
        book.close()
    complete_dates = bool(observation_dates) and all(t is not None for t in observation_dates)
    chronological = complete_dates and all(a < b for a, b in zip(observation_dates, observation_dates[1:]))
    gaps = [(b-a).days for a, b in zip(observation_dates, observation_dates[1:])] if chronological else []
    last_full = bool(progress and progress[-1] >= 1 - 1e-8)
    observed_interval_only = any(a < 1 - 1e-8 and b >= 1 - 1e-8 for a, b in zip(progress, progress[1:]))
    return {"tracking_sheets": len(observation_dates), "chronological": chronological,
            "prefix_eligible": chronological and len(observation_dates) >= 2,
            "last_report_at_100_percent": last_full, "summary_transitions_to_100_percent": observed_interval_only,
            "median_tracking_gap_days": median(gaps) if gaps else None,
            "longest_tracking_gap_days": max(gaps, default=None), "project_summary_rows": summary_rows,
            "header_presence": found, "summary_cell_presence": numeric}


def main():
    manifest = read_csv(ROOT / "data" / "processed" / "gnn_dslib" / "manifest.csv")
    grouping_file = ROOT / "data" / "processed" / "stage2" / "ghent_related_projects_review.csv"
    grouping = {}
    for row in read_csv(grouping_file):
        for project in row["project_ids"].split(";"):
            project = project.strip()
            if project in grouping and grouping[project] != row["review_group_id"]:
                raise ValueError(f"Ambiguous family: {project}")
            grouping[project] = row["review_group_id"]
    included = [r for r in manifest if r["included"] == "True"]
    entries = []
    headers, values = Counter(), Counter()
    for row in included:
        pid = row["project_id"]
        path = SOURCE / row["file"]
        c = audit_book(path)
        headers.update(c.pop("header_presence"))
        values.update(c.pop("summary_cell_presence"))
        entries.append({"project_id": pid, "working_family": grouping.get(pid, "singleton:" + pid),
                        "declared_family_match": pid in grouping, "source_sha256": sha256(path.read_bytes()).hexdigest(),
                        **c, "verified_exact_finish": False, "publication_time_verified": False})
    assert len(entries) == len({row["project_id"] for row in entries})
    packs = {row["working_family"] for row in entries}
    out = {"eligible_for_timestamp_review_projects": len(entries),
           "working_families": len(packs), "family_provenance": "conservative name/phase groups; singleton independence unverified",
           "dated_chronological_projects": sum(bool(r["prefix_eligible"]) for r in entries),
           "tracking_sheets": sum(r["tracking_sheets"] for r in entries),
           "summary_rows_recovered_in_preview": sum(r["project_summary_rows"] for r in entries),
           "projects_last_report_at_100_percent": sum(bool(r["last_report_at_100_percent"]) for r in entries),
           "projects_with_reported_completion_transition": sum(bool(r["summary_transitions_to_100_percent"]) for r in entries),
           "observed_summary_cell_counts": dict(values), "tracking_header_counts": dict(headers),
           "verified_finish_labels": 0, "verified_publication_times": 0,
           "eligible_for_proposed_exact_target_experiment": 0,
           "grouping_file_sha256": sha256(grouping_file.read_bytes()).hexdigest(),
           "scope": "read-only metadata and summary completeness; no labels or feature values exported"}
    with (OUT / "dslib_qualification_inventory.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, entries[0])
        writer.writeheader()
        writer.writerows(entries)
    (OUT / "dslib_qualification_audit.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
