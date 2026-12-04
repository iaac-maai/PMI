# Phase B operator guide

The R1 fallback remains available as previously verified. C02 may be inspected as a local hypothetical workflow demonstration with a separate store. See the [C02 handover](../pmi_dec03_jury_plus_c02/CODEX_WORKFLOW_REVIEW_REQUEST.md) and [R1 operator procedure](../pmi_dec03_r1_independent_review/R1_VERIFIED_JURY_OPERATOR_GUIDE.md).

From the repository under Windows PowerShell, run the browser replay in the sibling review copy.

```powershell
Set-Location outputs/pmi_workflow_phaseb_scratch_20261203
$env:PYTHONIOENCODING = 'utf-8'
& ..\..\.venv\Scripts\python.exe -B dev_controls/c02/browser_suite.py 8917
& ..\..\.venv\Scripts\python.exe -B phaseb_independent_probe.py
& ..\..\.venv\Scripts\python.exe -B phaseb_comparison_probe.py
& ..\..\.venv\Scripts\python.exe -B phaseb_programme_browser.py
& ..\..\.venv\Scripts\python.exe -B phaseb_lifecycle_paths.py
```

The test servers bind loopback. Use a fresh test store for each independent run. The scripts link registered IFCs only in disposable memory stores. For the operator path, open the PM dashboard to declare a focal stage and record any completion using the dedicated stage form, including its rationale. Open the client workspace separately to submit a revision-linked request. Review and assign it from PM, respond from Professional and return to PM and Client for review. Review is separate from engineering approval. Use AI Research → Validation Evidence to access the authenticated R0 replay.

Rollback for this verification consists of stopping its own test processes and retiring the sibling review copy. The frozen candidate remains available at its original path and the accepted evidence remains in place. Shared R0 has its own lifecycle.
