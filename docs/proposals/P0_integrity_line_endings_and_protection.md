# Phase 0 proposal: teammate-delivery byte integrity, line-ending preservation and protection

Status: **PROPOSAL, not applied** (2026-11-29). Requested by the project lead after the branch recovery. Nothing below has been applied. Each step needs the lead's explicit approval and, for the guard, an independent review. All 88 approvals stay PENDING, AP-TOL is unset, M-A is open, real-project eligibility is false, and D13 stays in force.

## 1. Branch recovery (done by the lead, verified read-only)

| Check | Result |
|---|---|
| Active branch | `development/pmi-autonomous` |
| Branch head | `fe42aff`: fast-forward to `main` at 2026-11-29 21:46 (reflog) |
| `main` / `origin/main` | both `fe42aff`, unchanged by this session |
| Earlier commits | `26b414a`, `0d60e44`, `afd11e9`, `5eb71d6`, `046429f`, `74227b1`, `defc09a`, `b62c135`, `f45eb0c` and `1996aa5` all present on the branch |
| Restored teammate files | all 221 previously missing files are present again (0 missing) |
| Uncommitted work | `docs/development_handover.md` (decisions row) and the untracked `docs/handover/2026-11-29_Nandini_engineering_decision_request.md` are preserved |
| Stash | `stash@{0}` = `7e5d37e`, untouched |

The lead developer made no commit on `main`, and its session cannot push. The four commits after `defc09a` were made by the project lead.

## 2. Byte integrity against Ahmed's ZIP archives (authoritative)

Both transfer ZIPs match the SHA-256 values recorded in the protected-artifact manifest before any commit. For every ZIP member, the manifest's recorded hash equals the ZIP bytes (0 disagreements). The analysis is `outputs/g2_teammate_eol/zip_vs_repo.json`, produced by a read-only script.

| Category | Working tree | Committed blob (HEAD) |
|---|---|---|
| Exact match | 231 of 320 ZIP members | 202 tracked members |
| **Line-ending-only difference** | **89** (LF originals checked out as CRLF because `core.autocrlf=true`) | **113** (CRLF originals normalized to LF when committed) |
| Actual content difference | 0 | 0 |
| Missing | 0 | 4 SVG diagrams in `15_S4_Computational_IFC/nandini/diagrams/` were never committed (untracked, exact on disk) |
| Unexpected (tracked, not in the ZIP) | 0 | 0 |

Deliveries outside the ZIPs:
- `model/PMI-Speckle-Structural-Test-01_V2.3dm`: exact in both the working tree and the blob.
- Nandini's `PMI_Speckle_Structural_Test_01_comparison_v1.xlsx`: untracked, exact on disk.

**Conclusion.** No content is lost or altered, but byte-exact integrity is **not** currently true for 89 working-tree files or for 113 committed blobs. Normalized text equivalence is not treated as integrity. A fresh clone today reproduces the original bytes only by accident of the clone's line-ending settings. This is the same defect class as G2.

## 3. Proposed permanent, narrow line-ending preservation

**3.1 Root `.gitattributes`**, a new file, scoped to the protected teammate deliveries only:

```gitattributes
# Byte-exact preservation of protected teammate deliveries (lead decision required).
# -text: Git never converts line endings for these paths, on commit or checkout, on any OS.
research/teammateA_handover/latest_speckle_transfer/** -text
research/teammateB_handover/speckle_structural_test_01/** -text
```

- It covers Ahmed's S3/S4 packages, including the computational IFC files `15_S4_Computational_IFC/ifc/*.ifc`, the Rhino model and Nandini's workbook.
- It deliberately does not touch any other path. In particular, it is not the repository-wide option (b) that is still under review. G2's `speckle_frame.ifc` has its own `.gitattributes` and is handled separately (B4).
- Future PMI-generated computational IFC outputs live under the git-ignored `outputs/`, so they need no rule.

**3.2 Restore and re-commit procedure.** The lead runs each step. The guard and the pre-commit hook rightly block the lead developer from writing teammate paths or `.gitattributes`.

1. Create the `.gitattributes` above at the repository root and review it.
2. Restore the exact bytes of the 89 working-tree files from the verified ZIPs:
   ```
   .venv\Scripts\python.exe -I outputs\g2_teammate_eol\restore_teammate_bytes_from_zip.py            # dry run: "would restore 89 … 0 problems"
   .venv\Scripts\python.exe -I outputs\g2_teammate_eol\restore_teammate_bytes_from_zip.py --apply
   ```
   The script refuses to run unless both ZIPs match their recorded hashes. It writes only ZIP members whose difference is line endings only, and verifies each file after writing. Anything else is reported and left untouched.
3. Re-stage the exact bytes and commit, from a terminal **outside** Claude Code (the pre-commit safeguard blocks Claude sessions from staging teammate paths):
   ```
   git add -- .gitattributes
   git add --renormalize -- research/teammateA_handover/latest_speckle_transfer research/teammateB_handover/speckle_structural_test_01
   git add -- research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/nandini/diagrams research/teammateB_handover/speckle_structural_test_01/workbooks
   git diff --cached --stat
   git commit -m "Preserve exact bytes of teammate deliveries (-text) and add untracked originals"
   ```
   The third `git add` is optional: it commits the 4 SVGs and the workbook, which are currently untracked. These are new blob versions in a new commit; no history is rewritten.
4. **Verification (lead developer, read-only):**
   - re-run `zip_vs_repo.py`, expecting 0 line-ending-only differences in the working tree **and** the blobs;
   - check out a disposable clone in the system temp folder with `core.autocrlf=true` and `false`, and confirm every file equals the ZIP bytes;
   - run the 83/83 baseline and the provenance check.
5. **Only then** re-record the protected manifest (an ask prompt). The old manifest (`fd959a94…`) is preserved in `outputs/integrity_manifest_history/`, and the reason is recorded in the handover log. Because the recorded hashes already equal the ZIP bytes, the re-record should change no hash for these files. It adds only the four core files from section 4.

## 4. P0.1: guard changes (exact, for review before applying)

Every change **adds** protection. No existing rule is removed or weakened, and no blanket `.claude` permission is granted.

**4.1 Four protected core files**, in `.claude/hooks/pmi_guard.py`, appended to the existing `FROZEN_R0` list. Entries in this list are an *ask* for the lead session, *deny* for subagents and shell writes, and are fingerprinted by `check_integrity.py`.

```python
FROZEN_R0 = [  # frozen-R0 files mixed with generic code: the lead must approve (ask)
    ("pmi_core/adapters/ifc4d.py", "frozen R0 IFC4D adapter"),
    ("pmi_core/scheduling/fixture.py", "frozen R0 adapter"),
    ("pmi_core/estimation/engine.py", "contains frozen estimate_frame"),
    # Protected core files (project lead approval 2026-11-29, plan defc09a P0.1). Generalization goes behind
    # new entry points; these change only with the lead's approval (same ask / deny-shell / fingerprint rules).
    ("pmi_core/bim/geometry.py", "protected core file (geometry importer used by R0)"),
    ("pmi_core/adapters/ifc.py", "protected core file (IFC adapter used by R0)"),
    ("pmi_core/construction/classification.py", "protected core file (Stage 5.2 classification)"),
    ("pmi_core/construction/engine.py", "protected core file (Stage 5.2 package builder)"),
]
```

Matching `ask` rules are added in `.claude/settings.local.json` for L1 consistency: `Edit(/pmi_core/bim/geometry.py)`, `Edit(/pmi_core/adapters/ifc.py)`, `Edit(/pmi_core/construction/classification.py)` and `Edit(/pmi_core/construction/engine.py)`.

**4.2 Branch safeguard.** Autonomous changes are allowed only on `development/pmi-autonomous`:

```python
OFF_BRANCH = "autonomous changes are allowed only on development/pmi-autonomous (current: {})"

def on_dev_branch(root):
    return current_branch(root) == BRANCH          # a detached HEAD ("") is off-branch

# in check_path(), after `rel` is computed and before any allow decision:
    if rel is not None and not on_dev_branch(root):
        return decision("deny", OFF_BRANCH.format(current_branch(root) or "detached HEAD"))

# in check_shell(), after the SHELL_DENY loop and before the verifier allow-list:
    if re.search(GIT + r"(checkout|switch)\b(?!\s+development/pmi-autonomous\s*$)", text, re.I):
        return decision("deny", "switching branches is reserved for the project lead")
    if (WRITE_VERBS.search(text) or re.search(GIT + r"add\b", text, re.I)) and not on_dev_branch(root):
        return decision("deny", OFF_BRANCH.format(current_branch(root) or "detached HEAD"))
```

- **Off the development branch:** in-project Edit/Write calls are denied, and so are shell writes and `git add`. Commits were already refused off-branch, by the guard and by the pre-commit hook.
- **Branch switching:** autonomous switching is denied, including `-b` and `-c`. Switching to `development/pmi-autonomous` itself is still allowed.
- **Unchanged:** writes outside the project (the scratchpad) keep their existing rules, and the verifier keeps its existing restrictions.
- **Cost:** one `git branch --show-current` call per write-capable tool call.

**4.3 New guard tests** in `.claude/hooks/test_pmi_guard.py`; the existing tests are unchanged:

```python
class ProtectedCoreFiles(unittest.TestCase):  # P0.1
    CORE = ["pmi_core/bim/geometry.py", "pmi_core/adapters/ifc.py",
            "pmi_core/construction/classification.py", "pmi_core/construction/engine.py"]

    def test_lead_must_ask(self):
        for p in self.CORE:
            with self.subTest(p=p):
                self.assertEqual(run("Edit", file_path=f"{ROOT}/{p}"), "ask")

    def test_subagents_denied(self):
        for p in self.CORE:
            with self.subTest(p=p):
                self.assertEqual(run("Write", agent_type="pmi-bim-speckle-specialist", file_path=f"{ROOT}/{p}"), "deny")

    def test_shell_writes_denied(self):
        for p in self.CORE:
            with self.subTest(p=p):
                self.assertEqual(run("Bash", command=f"echo x > {p}"), "deny")
                self.assertEqual(run("Bash", command=f"python -c \"open('{p}','w')\""), "deny")

    def test_new_modules_beside_them_still_allowed(self):
        self.assertEqual(run("Write", file_path=f"{ROOT}/pmi_core/bim/geometry_qualified.py"), "pass")


class BranchSafeguard(unittest.TestCase):  # P0.1 branch safeguard, in disposable repositories
    def make_repo(self, branch):
        base = Path(tempfile.mkdtemp(prefix="pmi_branchtest_"))
        subprocess.run(["git", "init", "-q", "-b", branch, str(base)], check=True)
        self.addCleanup(shutil.rmtree, base, True)
        return str(base).replace("\\", "/")

    def guard(self, root, tool, **ti):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=root)
        out = subprocess.run([sys.executable, "-I", str(GUARD)], env=env, capture_output=True, text=True,
                             input=json.dumps({"tool_name": tool, "tool_input": ti, "cwd": root})).stdout.strip()
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "pass"

    def test_off_branch_writes_denied(self):
        root = self.make_repo("main")
        self.assertEqual(self.guard(root, "Write", file_path=f"{root}/docs/x.md"), "deny")
        self.assertEqual(self.guard(root, "Bash", command="echo x > docs/x.md"), "deny")
        self.assertEqual(self.guard(root, "Bash", command="git add -- docs/x.md"), "deny")

    def test_dev_branch_writes_pass(self):
        root = self.make_repo("development/pmi-autonomous")
        self.assertEqual(self.guard(root, "Write", file_path=f"{root}/docs/x.md"), "pass")
        self.assertEqual(self.guard(root, "Bash", command="echo x > docs/x.md"), "pass")

    def test_branch_switching_reserved(self):
        root = self.make_repo("development/pmi-autonomous")
        for cmd in ["git switch main", "git checkout feature/x", "git switch -c new", "git checkout -b new"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.guard(root, "Bash", command=cmd), "deny")
        self.assertEqual(self.guard(root, "Bash", command="git switch development/pmi-autonomous"), "pass")

    def test_reads_allowed_off_branch(self):
        root = self.make_repo("main")
        self.assertEqual(self.guard(root, "Bash", command="git status"), "pass")
```

(New imports: `shutil`.) The integrity test `test_policy_selection_uses_guard` in `test_run_baseline.py` gains the four core paths in its expected list.

**4.4 Apply and verify.**
1. The lead approves the exact text above.
2. The lead developer applies it with the Edit tool (each edit is an approval prompt), and syncs the reviewed copies in `.claude/proposed/`.
3. Guard tests, git-hook tests and runner tests are run.
4. An independent verifier reviews the guard diff.
5. The manifest is re-recorded (section 3, step 5).
6. 83/83.
7. Checkpoint commit of the handover entries; the guard itself is git-ignored.

## 5. Remaining Phase 0 items after sections 3 and 4

- **P0.2:** freeze the 3-element reference outputs (golden capture under `outputs/t12/golden/` plus a committed invariants file), after a determinism check across two fresh runs.
- **P0.3:** G2 fix, then S4 hash registration (D5), as separate checkpoints.
- **Verifier non-blocking findings NF1–NF9** from the correction re-review are routed to their owners before Phase 1 tests are written.
