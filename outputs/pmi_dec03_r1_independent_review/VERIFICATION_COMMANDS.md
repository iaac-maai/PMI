# Verification commands

Run from the PMI repository root, except for the candidate suite. The procedures in this directory preserve the exact Python sources used for independent controls.

```powershell
git --no-optional-locks status --short --branch
git rev-parse HEAD
git --no-optional-locks status --short --branch -uno
& ./.venv/Scripts/python.exe -B -i .claude/skills/pmi-regression-runner/scripts/check_integrity.py --json
& ./.venv/Scripts/python.exe -B -i .claude/skills/pmi-regression-runner/scripts/run_baseline.py --json
& ./.venv/Scripts/python.exe -B -i .claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py --json

# Run these two commands in outputs/pmi_dec03_live_inference_r1.
Remove-Item Env:PMI_IMPACT_RECORD_EVIDENCE -ErrorAction SilentlyContinue
& ../../.venv/Scripts/python.exe -B -m unittest test_live_inference test_impact_candidate test_architecture_ifc test_cr_controls
```

All Python controls were submitted through PowerShell here-strings to `.venv/Scripts/python.exe -B -`. To replay a control, feed its recorded source through the same interpreter. Set up fresh verifier-owned evidence destinations for controls that create files exclusively, and use a free port without stopping another service.

```powershell
Get-Content -Raw -Encoding utf8 outputs/pmi_dec03_r1_independent_review/procedures/model_reproduction.py.txt | & ./.venv/Scripts/python.exe -B -
```

| Exact procedure source | Execution |
|---|---|
| [release_fingerprints](procedures/release_fingerprints.py.txt) | Complete inventory, path protection, ZIP, source and initial listener checks. |
| [isolated_launcher](procedures/isolated_launcher.py.txt) | R1 launcher with `--port 8827`. Only its browser-opening step was suppressed in memory to let Playwright open the browser. |
| [model_reproduction](procedures/model_reproduction.py.txt) | Pinned checkpoint and transformer, independent arithmetic and grouped metrics. |
| [grouped_splits](procedures/grouped_splits.py.txt) | Fold membership and partition intersections. |
| [api_controls](procedures/api_controls.py.txt) | Independent manual and historical HTTP controls. |
| [predict_browser](procedures/predict_browser.py.txt) | Frozen Predict control executed with an added 1600 × 900 viewport. |
| [supplemental_browser](procedures/supplemental_browser.py.txt) | Actual untimed playback, comparison scenarios and R0 replay. |
| [context_browser](procedures/context_browser.py.txt) | Final targeted replay of revision/project switch and 1920 × 1080 R0. |
| [connector](procedures/connector.py.txt) | Temporary storage, isolated HTTP route and real-pointer Edge binding. |
| [engineering_boundaries](procedures/engineering_boundaries.py.txt) | Approval counts, Nandini hashes, benchmark and Observatory correspondence. |
| [authorized_checks](procedures/authorized_checks.py.txt) | Captures authorized baseline, integrity and provenance console output. |
| [baseline_direct](procedures/baseline_direct.py.txt) | Runs the direct baseline and frozen reference suites. Exact child commands also appear in the baseline log. |
| [post_review](procedures/post_review.py.txt) | Rechecks both freezes and verifies reviewer listener teardown. |

The verifier used a local stop marker to trigger normal launcher teardown for the service on 8827. The connector server shut down via its own context.
