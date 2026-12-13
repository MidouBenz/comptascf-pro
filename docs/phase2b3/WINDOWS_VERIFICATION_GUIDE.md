# Independent Windows verification

**Pending.** These are instructions for a reviewer with access to the private repository and a clean Windows test machine. Use CPython 3.12 x64 with Unicode 15.0 and Git. Start PowerShell inside the existing repository, outside any virtual environment. Use an unused test directory on local NTFS. No command needs a real database, credentials or custody keys.

## Isolated worktree and dependencies

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
git fetch origin main phase2b3-electronic-event-journal tag phase2b2c-complete
if ($LASTEXITCODE) { throw 'Fetch failed' }
$baseline = '30b7b2ed78a99b7cb964b1b6f1c119b530e1953c'
if ((git rev-parse 'phase2b2c-complete^{commit}') -ne $baseline) { throw 'Unexpected tag' }
$head = git rev-parse origin/phase2b3-electronic-event-journal
$head
git merge-base --is-ancestor $baseline $head
if ($LASTEXITCODE) { throw 'Check branch ancestry' }
$tree = Join-Path $env:TEMP ('SCFD-' + [guid]::NewGuid().ToString('N'))
git worktree add --detach $tree $head
if ($LASTEXITCODE) { throw 'Worktree failed' }
Set-Location $tree
py -3.12 -m venv .venv
$python = Join-Path $tree '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $python -c "import sys,unicodedata; print(sys.version); assert unicodedata.unidata_version=='15.0.0'"
& $python -m pip check
```

Compare the displayed head to the reviewed draft PR SHA before proceeding. Stop on any unexpected version, error or dirty tracked file. Record the OS version, architecture, dependencies and results separately from Linux.

## Regression, integrity and historical checks

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$suite = 'tests/test_phase2b3_event_journal.py'
& $python -m pytest -q -rxXs
if ($LASTEXITCODE) { throw 'Investigate full suite' }
& $python -m compileall -q app tests main.py
& $python -m pytest -q -rxXs $suite
& $python -m pytest -vv $suite -k 'chain_corruption or signed_checkpoint or witness_truncation or direct_operational'
& $python -m pytest -vv $suite -k 'acknowledgment_restart or interrupted_intent or interrupted_retention or external_publication_hold'
& $python -m pytest -vv 'tests/test_phase2b3_event_journal.py::test_financial_history[demo]' 'tests/test_phase2b1_company_isolation.py::test_demo_and_guards'
& $python -m pytest -vv 'tests/test_phase2b3_event_journal.py::test_financial_history[history]' 'tests/test_phase2b3_event_journal.py::test_interrupted_conversion'
& $python -m pytest -vv $suite -k 'financial_history or attribution_and_cascade'
& $python -c "import json,pathlib; from app import release,candidate; m=json.loads(pathlib.Path('docs/phase2b3/SCFD_RELEASE.json').read_text()); assert release.inventory()==m['inventory'] and candidate.digest(m['inventory'])==m['digest']; print(m['digest'])"
& $python -m tests.event_journal_demo
```

The two financial_history cases check the original 109-trigger SHA-256, all original objects and typed rows, sequences, NULL actors and FK/integrity. Compare exact amounts and fingerprint to [validation](VALIDATION_REPORT.md). The demo creates its own temporary installation, verifies both signed prefixes, deliberately interrupts acknowledgment, prints pending status and reconciles twice. Expect reconciled then current, an unchanged operation tip and a new event tip. Each run uses fresh identities and removes the fixture when finished.

## Manual journal consultation

Run in a private interactive PowerShell console with no transcript or redirection. The GUI mode prints fresh synthetic credentials before showing the shell. There is no hidden console prompt. Never save passwords or capture the console in evidence.

```powershell
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
& $python -m tests.event_journal_demo --gui
```

1. Sign in as Maker. Inspect global security and administration metadata. Confirm no company audit history or ordinary accounting window. Repeat with Checker.
2. Sign out, then use Lead. Select company 1, check historical unknown attribution and new draft and validation actors. Copy an operation UUID into the filter. Clear it, try category accounting and outcome committed, then a UTC date excluding the rows. Confirm no security rows.
3. Switch language and reopen. Check Arabic RTL and localized timestamps, French and English. Confirm the local verification and reconciliation banner. Lock, unlock and sign out. The old result must clear on each invalidation.
4. Reader sees company 2 only. Clerk has no audit or security grant. On a second disposable run, use the automated revocation tests to exercise a stale session. Close the shell to dispose of all credentials.

## Separate deployment gate

Repeat with distinct ordinary, application-service and custody identities. Record effective NTFS permissions on executables, dependencies, install root and launch files, accounting and journal directories, database, journal, WAL/SHM, login state, installation pin, holds, seals, backup, restore, temporary, dump and staging areas. Test read, create, delete-child, overwrite, rename, hardlink, replacement, permission changes and key use. Verify permitted lock, flush, reopen, recovery hold and signing behavior after upgrade. Test native lock, switching users and suspend/resume before repaint. A single-account desktop rehearsal cannot establish this boundary.
