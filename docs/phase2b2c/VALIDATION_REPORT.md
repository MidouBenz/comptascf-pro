# Phase 2B.2C verification

## Provenance and limits

Remote main and phase2b2b-complete resolved to `2d536cddb4aed7965737be4be703547fd3169010`. The dedicated phase2b2c-authorization-rbac branch starts there. Baseline ran before implementation. Existing test files were left unchanged. All candidates, custody records, credentials, backups and books were isolated synthetic fixtures. No live database was accessed or migrated. No Windows, real custody, production release or compliance conclusion is implied.

## Linux execution

CPython 3.12.14, SQLite 3.53.1, PySide6 6.12.1, pytest 9.2.0. The supplied virtual environment was used without dependency changes. The environment has no pip module. The independent uv dependency check passed.

```bash
uv --no-cache pip check --python .venv/bin/python
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs tests/test_phase2b2c_authorization.py
```

| Run | Passed | Strict XFAIL | Failure / skip / XPASS |
|---|---:|---:|---:|
| Approved baseline | 537 | 1 | 0 / 0 / 0 |
| Phase 2B.2C only | 52 | 0 | 0 / 0 / 0 |
| Integrated regression | 589 | 1 | 0 / 0 / 0 |

Compilation passed. ISS-011 remains the sole strict XFAIL in test_iss011_bilan_handles_all_scf_balance_sheet_classes. The new suite includes all template cells, live positive and negative scope checks, default denial, multi-instance revocation, maker checks, signed bootstrap, independent approvals, competing writers, target changes, credential revisions, expiry and replay, real direct SQL refusals, predecessor snapshots, restored state and two failure points around commit. The [inventory](AUTHORIZATION_ENFORCEMENT_MATRIX.csv) separates conditional evaluations from operations that actually run.

Offscreen tests cover the three translations, Arabic direction, pending review, approval, form clearing, role loss, ordinary window exclusion, lock and logout. During development a Qt close-method collision, inherited dialog direction and native teardown crash were found. Renaming the button, setting direction explicitly and removing dialog reference cycles corrected them. The three Qt/startup tests ran together after the fixes. Visual inspection led to explicit full selection details for elided review cells. No real Windows desktop or external password manager was tested.

## Reconciliation in DZD

Both readings used the existing test-only read-only adapter. No application path can open the candidate for accounting. Exact Decimal comparisons before and after the signed revision gave these results.

| Measure | v7 | SCFC | Difference |
|---|---:|---:|---:|
| Opening debit | 2,200,000.00 | 2,200,000.00 | 0.00 |
| Opening credit | 2,200,000.00 | 2,200,000.00 | 0.00 |
| Period debit | 4,307,000.00 | 4,307,000.00 | 0.00 |
| Period credit | 4,307,000.00 | 4,307,000.00 | 0.00 |
| Closing debit | 4,069,000.00 | 4,069,000.00 | 0.00 |
| Closing credit | 4,069,000.00 | 4,069,000.00 | 0.00 |
| Assets | 3,321,200.00 | 3,321,200.00 | 0.00 |
| Liabilities and equity | 3,321,200.00 | 3,321,200.00 | 0.00 |
| Net income | 202,200.00 | 202,200.00 | 0.00 |

The demonstration retained 13 entries, 38 lines and 232 audit rows. A separate populated WAL fixture included imports and fingerprints, reversal, close and opening. test_financial_history_and_revision compares all v7 tables, rowids, sequences, entry numbers, relationships, audit snapshots, historical NULL actors, original schema objects and source checksum. The pre-SCFC image was independently compared with its retained SCFB backup. Integrity returned ok and FK check returned no rows.

SHA-256 of the 109 original trigger SQL definitions in name order joined by one LF remains `4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2`. Candidate total moved from 167 to 179 with all accounting freezes preserved. SQLite user_version remains 8, application_id 0x53434643. Production remains v7.

## Independent Windows PowerShell procedure

**Unverified on Windows.** Use a fresh disposable checkout in a protected local NTFS directory, a private test console with no recording, an ACL-restricted temporary folder and 64-bit CPython 3.12. Verify each native exit code before continuing. Compare HEAD to the reviewed Draft PR. Verify HEAD^1, remote main and the tag against the baseline above at submission. Reconcile any later changes to main independently.

```powershell
git fetch origin main phase2b2c-authorization-rbac --tags
git switch phase2b2c-authorization-rbac
git rev-parse HEAD HEAD^1 origin/main phase2b2b-complete
git status --short
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --only-binary=:all: -r requirements.txt cffi==2.1.1 pycparser==3.12
& $python -m pip check
& $python -m pip freeze
& $python -c "import sqlite3,unicodedata,PySide6; print(sqlite3.sqlite_version,unicodedata.unidata_version,PySide6.__version__)"
$env:QT_QPA_PLATFORM = "offscreen"
& $python -m pytest -q -rxXs
& $python -m compileall -q app tests main.py
$suite = "tests/test_phase2b2c_authorization.py"
& $python -m pytest -q -rxXs $suite
& $python -m pytest -q $suite -k "qt or startup"
& $python -m pytest -q $suite -k "bootstrap or approval or enrollment or step_up or membership"
& $python -m pytest -q $suite -k "financial or restore or interruption or tamper or direct_sql"
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
icacls $env:TEMP
& $python -m tests.rbac_demo
```

On Linux with a graphical desktop, launch from the same reviewed checkout with `.venv/bin/python -m tests.rbac_demo`. Never point a command at live books. The demonstration takes no path, key or credential argument. It creates a temporary two-company installation, generates two ephemeral signing keys, runs both signed upgrades and real enrollment, approval, membership and scope services, and opens SecurityWindow. New random test passphrases appear once in the interactive terminal. No hidden input, redirected output, command-line password, fixture password file or persistent plaintext credential is required. Close the private console after use. Do not capture credentials, share scrollback or enable transcription. Only encrypted or disposable test storage is appropriate. Normal exit removes the temporary directory. Treat any leftovers after a crash as sensitive. Both signers run locally and cannot establish actual human independence.

### Desktop observations to record

1. Before signing in, switch languages. Check Arabic RTL and French and English LTR. Verify the development warning remains visible throughout. Use only the generated values.
2. Sign in as Maker. Check the five accounts and three memberships. Maker and Checker are global administrators without a company. Clerk is Accountant in Atlas A, Lead is Accounting_supervisor in A and Reader is Read_only_auditor in B. There is no ledger window.
3. Within 15 minutes select the pending Reader display-name correction. Maker cannot approve it. Sign out and sign in as Checker. Select the same row, check its full details, enter Checker's current test password and approve. Refresh and verify the new label and absence of pending authority. Wrong authentication must have no effect.
4. On New request as Maker choose Clerk and revoke membership for company 1 and role Accountant. Enter the current password and submit. Check that the membership still exists. As Checker reject this request using a fresh password proof. Signed changes deliberately require the supervised API. A positive signed grant is exercised by fixture creation. Submit another correction and confirm a separate administrator can approve it.
5. As Maker request disabling Reader. As Checker approve it. Check disabled status and revoked membership. Reader's credentials must fail. Sign in as Clerk or Lead and confirm administration is unavailable. Lock and unlock and check that closing the app ends the demonstration. Repeat on a fresh fixture if necessary.
6. Run the separate workstation, rollback and [activation checks](SECURITY_ACTIVATION_GATES.md). Record sanitized results only. Windows sign-off and independent review remain pending.
