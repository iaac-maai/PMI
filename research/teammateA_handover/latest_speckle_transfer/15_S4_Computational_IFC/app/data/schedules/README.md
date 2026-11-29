# Where authorized PMI engine output goes

This folder is empty on purpose. The app shows **"Schedule data not available — awaiting authorized PMI engine output."** until files appear here.

```
data/schedules/V1/schedule.json   pmi-schedule/1     (required)  Agent 1 engine output for the V1 computational IFC
data/schedules/V1/viewer.json     pmi-ifc4d-viewer/1 (optional)
data/schedules/V1/manifest.json   run manifest       (optional; only scheduling.calendar.timezone is read)
data/schedules/V2/...             same for V2
```

The adapter (`src/s4_schedule_adapter.py`) shows a schedule only if **all** of these hold:
- `contract_version` is `pmi-schedule/1`;
- `source_ifc_sha256` equals the S4 computational IFC for that version;
- `internal_timestamp_validated` is true;
- `proof.status` is `OPTIMAL` and `proof.schedule_scope` is `complete_project`;
- `real_project_eligible` is false;
- every pending approval is still `PENDING`;
- every timestamp carries a UTC offset.

Anything else is shown as **REJECTED**, with the reason.

**Never put the synthetic test fixtures (`tests/fixtures/…`) here.** They carry a `SYNTHETIC_TEST_FIXTURE` marker and are shown with a red banner.
