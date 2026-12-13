# Phase 2B.2B validation

## Linux

Verified the clean checkout, remote main and tag `phase2b2a-complete` at `da3e0d3e44aa899b48719ce10e0e5f386f250564`. Previous tag `phase2b1-complete` resolved to `516f8437697f8eeafaf0b95c04cf8e8a676b8eec`. No prior test file changed. Only temporary synthetic databases, credentials and keys were used. No live database was accessed.

Linux, Python 3.12.14, Unicode 15.0.0, SQLite 3.53.1, PySide6 6.12.1, pytest 9.2.0.

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
```

|Run|Passed|Strict XFAIL|Failures / skips / XPASS|
|---|---:|---:|---|
|Unchanged baseline|487|1|0 / 0 / 0|
|With 50 new regressions|537|1|0 / 0 / 0|

Compilation succeeded. ISS-011 remains the sole expected failure, `test_iss011_bilan_handles_all_scf_balance_sheet_classes`. No broader Bilan coverage is implied.

The new suite checks signed revision, rollback, real persisted attempt counts, capped delays, concurrent work, current verifiers, Unicode, clock changes, incorrect credentials, session ownership, expiry and lock, change and lost acknowledgement, stale results, restored images and startup routing. Qt checks use offscreen widgets, real verification threads and event delivery. They cover localized labels and RTL, password masking, duplicate submission, locking, shutdown, self-service and restricted startup. Native desktop, power events and password-manager products still require independent tests.

## Synthetic reconciliation in DZD

|Measure|v7|After revision, login and password change|
|---|---:|---:|
|Opening debit|2,200,000.00|2,200,000.00|
|Opening credit|2,200,000.00|2,200,000.00|
|Period debit|4,307,000.00|4,307,000.00|
|Period credit|4,307,000.00|4,307,000.00|
|Closing debit|4,069,000.00|4,069,000.00|
|Closing credit|4,069,000.00|4,069,000.00|
|Assets|3,321,200.00|3,321,200.00|
|Liabilities and equity|3,321,200.00|3,321,200.00|
|Net income|202,200.00|202,200.00|

The existing read-only test adapter compares the approved fixture totals. The demo retained 13 entries, 38 lines and 232 audit records. The independent v7 row snapshot includes rowids, entry numbers, sequences, dates, operation IDs, exact amounts and audit JSON. A separate populated WAL fixture covers import batches and fingerprints, reversals and fiscal closing relationships. Tests compare every original table including sqlite_sequence and all original schema objects, verify NULL historical actors, backup checksum, cutoff, FK and integrity. Two-company sentinel movements 10.01 and 99.07 plus prior year 7.23 remain isolated. Mixed pairs are rejected.

The 109 original trigger definitions, ordered by name and joined with one LF, retain SHA-256 `4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2`. Revised v8 has 167 triggers. The sole trigger replacement is the candidate-only credential update guard.

## Windows PowerShell · independent verification required

Windows was not run. Start from a fresh isolated checkout of the reviewed branch on a local NTFS test machine. Verify the checkout SHA against the draft PR. Require success from each command. Use a trusted interactive console, an isolated temporary directory with restricted inherited ACLs and 64-bit CPython 3.12.

```powershell
git rev-parse HEAD HEAD^1 phase2b2a-complete
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --only-binary=:all: -r requirements.txt cffi==2.1.1 pycparser==3.12
& $python -m pip check
& $python -m pip freeze
& $python -c "import sqlite3, unicodedata; print(sqlite3.sqlite_version, unicodedata.unidata_version)"
$env:QT_QPA_PLATFORM = "offscreen"
& $python -m pytest -q -rxXs
& $python -m compileall -q app tests main.py
$suite = "tests/test_phase2b2b_authentication.py"
& $python -m pytest -q -rxXs $suite
& $python -m pytest -q $suite -k "session or lock or expiry or worker or shutdown or suspend or password"
& $python -m pytest -q $suite -k "financial or historical or isolation or revision"
& $python -m pytest -q $suite -k "startup or restored or maintenance"
& $python -m pytest -q tests/test_phase2b2a_identity.py tests/test_phase1c_backup.py
```

### Isolated creation, enrollment and UI

The first command below restores normal Qt desktop selection. The fixture prompts twice for a new disposable test passphrase, creates an unused temporary target, enrolls `Demo.1` using a random handoff and two ephemeral synthetic signatures and performs the explicitly signed revision. It never accepts a database input. No signing material or password is supplied in a command line. The script models both custodians in one process for reproducibility. It provides no proof of operator independence.

```powershell
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
$candidate = & $python -m tests.security_demo
if ($LASTEXITCODE -ne 0 -or !$candidate) { throw "Rehearsal creation failed" }
$root = Split-Path -Parent $candidate
icacls $root /T
& $python main.py --security $candidate
& $python main.py --security $candidate
```

Follow the [manual checks](CONTROLLED_STARTUP.md) on first launch. Test an incorrect unlock, a correct unlock and 15 minutes of inactivity. Check that lock clears identity and secrets and the changed password requires fresh login. Exit during verification and confirm that the second launch is signed out. Never launch against operational data. Independently test Windows locks, power transitions, protected storage, interrupted publication and the [distinct-identity ACL matrix](SECURITY_ACTIVATION_GATES.md). Retain only sanitized results for review.
