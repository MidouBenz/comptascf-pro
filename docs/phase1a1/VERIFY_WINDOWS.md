# Windows verification (review only)

Use the separate phase1a1.patch, not the full archive as an overwrite of the working project.

1. Close ComptaSCF. In the original Git project, run `git status --short` and `git rev-parse HEAD`. Expect a clean worktree at `b1d48d0939f9478403231258399febf4176530c5`. Stop on divergence; do not reset or discard changes.
2. Create an isolated source worktree (no live database copied):
   ```powershell
   git worktree add --detach ..\comptascf_phase1a1_test b1d48d0939f9478403231258399febf4176530c5
   cd ..\comptascf_phase1a1_test
   git apply --check "C:\path\to\phase1a1.patch"
   git apply "C:\path\to\phase1a1.patch"
   ```
   Replace the example path. Stop if any command fails; never force apply.
3. From the isolated worktree run using the ORIGINAL project's Python executable (replace path as needed):
   ```powershell
   & "C:\path\to\original\compta_scf\.venv\Scripts\python.exe" -m pytest -v -rxXs
   & "C:\path\to\original\compta_scf\.venv\Scripts\python.exe" -m compileall -q app tests main.py
   ```
   With Qt available, expected: 24 passed, 10 xfailed, 0 failed/skipped/XPASS. Any difference must be reported, not suppressed.
4. If all tests pass, optionally launch `main.py` from the isolated worktree using the same Python. It creates a separate demo DB under that worktree. Check blocked dossier deletion displays a warning. Do not connect or copy the live database into this worktree.
5. Return pytest output, `git diff --stat`, GUI findings and any error. No new development, no commits to original main, no live database migration. Await review.

The full review archive is provided for inspection and contains no database, virtual environment, or Git history. The phase0 reports remain as historical evidence.
