# Phase 2B.3 validation · isolated Linux rehearsal

**Review status** — Production activation remains blocked. Only synthetic temporary databases were used. No owner's accounting database was opened or migrated. No Windows verification was performed. See the [Windows guide](WINDOWS_VERIFICATION_GUIDE.md).

## Provenance and execution

Remote main and phase2b2c-complete both resolved to 30b7b2ed78a99b7cb964b1b6f1c119b530e1953c, the merge of PR 16 containing 43f705a. The dedicated branch phase2b3-electronic-event-journal starts there. The initial workspace had an older checkout. No previous tests or expected-failure annotations were changed.

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs tests/test_phase2b3_event_journal.py
QT_QPA_PLATFORM=offscreen .venv/bin/python -m tests.event_journal_demo
```

| Linux CPython 3.12.14 | Pass | Strict XFAIL | Unexpected failure | Skip | XPASS |
|---|---:|---:|---:|---:|---:|
| Approved baseline | 589 | 1 | 0 | 0 | 0 |
| New journal suite | 76 | 0 | 0 | 0 | 0 |
| Complete | 665 | 1 | 0 | 0 | 0 |

Compilation passed. The only expected failure remains ISS-011 in test_iss011_bilan_handles_all_scf_balance_sheet_classes. Accounting formulas and mappings remain unchanged.

## Independent financial reconciliation

The demo test reconstructs opening and movement totals in integer centimes by journal type, nets postings per account, rebuilds assets and claims by fixture codes and computes income from classes 6 and 7. It also verifies the scoped engine outputs. This is a fixture oracle, without a general mapping conclusion.

| Measure | Expected DZD | Observed DZD | Difference DZD |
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

The approved demo retained 13 entries, 38 lines and 232 original audit rows, all actors NULL. A second WAL case retained imports, voucher fingerprints, reversal links, closing and opening evidence. Both compare every original object, rowid, stored field and sequence, check foreign keys and integrity, and compare the verified SCFC copy. The 109 original trigger definitions in name order joined by LF retain SHA-256 **4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2**. SCFD has 189 accounting-database triggers. The separate operational file has three.

## Interpretation of test evidence

* Canonical digest reconstruction, time ties and regression, modified fields, missing/duplicated/reordered observations, incorrect ancestry, foreign scope, signed-cut replay, damaged seals, trusted prefix truncation and single-source rewinds are covered.
* New vouchers use 3, 5 and 3 linked rows for a two-line create, replace and cascade delete. Faults in evidence selection, insertion and intent compare the whole reopened A image including sequences. A separate test checks independent validation, stale authority, historical draft refusal and immutable validated state.
* Tests cover genuine enrollment, session and password changes, throttle and expiry, profile rejection, expiry and replay, role changes, membership revocation, disablement and re-enablement. Staged retention interruption and postcommit acknowledgment loss reconcile once. Ambiguous security publication remains quarantined.
* The demo observed 22 committed headers before and after reconciliation. The operational stream advanced from 98 to 99 events in the verified run. UUIDs and digests vary. There is no duplicate accounting write.
* Qt offscreen tests exercise localized controls, RTL, filters, historical unknown indication, lock, logout, revocation and stale login callbacks. The normal desktop remains excluded. The [210-row inventory](EVENT_OPERATION_COVERAGE_MATRIX.csv) records blocked paths separately from exercised services.

## Supplemental Linux observations

On another disposable team fixture, call BackupService.verify_current and create_backup, then Authorization.accounting for an eligible Lead. Verify all refuse. Have Maker propose a Clerk display-name change, Checker approve it and confirm the changed directory and profile event. Attempt a credential change with a wrong current password and again with a rejected short replacement. Regress the injected authentication wall clock five seconds before a failed login. The reopened B stream contained both maintenance and backup refusal, profile, clock regression, password failure and rejection and the diagnostic policy event. These manual service checks are outside the 76-test count.

Tests use controlled fault points, file substitution, missing files, real locks and actual SQLite rollback. They do not establish physical power-loss behavior, hardware durability, key custody, load capacity, legal sufficiency, exhaustive fault coverage or native Windows behavior. The [remaining gates](SECURITY_ACTIVATION_GATES.md) require independent review and owner approval.
