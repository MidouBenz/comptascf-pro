# Baseline gate and proposed acceptance tests

## Executed on Linux at da574ee9dff6aa231faf2d7c95b715a02bdc3b65

Existing .venv, Python 3.12.14, Linux 6.18.64 x86_64, glibc 2.41, SQLite 3.53.1, PySide6 6.12.1, openpyxl 3.1.5, pytest 9.2.0, argon2-cffi and bindings 25.1.0, cryptography 51.0.1. Checked against requirements.txt. No dependency change. Temporary synthetic data only. Set `export QT_QPA_PLATFORM=offscreen`. Wall times from Bash time.

|Command|Exit|Seconds|Observed|
|---|---:|---:|---|
|`.venv/bin/python -m pytest -q -rxXs`|0|254.564|781 passed, one strict XFAIL ISS-011, 0 unexpected failures, 0 XPASS, 0 skips. Pytest elapsed 253.69 s.|
|`.venv/bin/python -m compileall -q app tests main.py`|0|0.094|Clean|
|`.venv/bin/python -m tests.chart_baseline_probes`|0|0.550|S01 imbalance preserved, S23 still 95/90, S24 rejected mismatch and used-account change, S25 rejected missing document, empty positions and performance opening|
|`.venv/bin/python -m tests.chart_posting_demo`|0|9.052|Demo totals matched. Separate adverse case retained 1,973,510.00 DZD on inactive 512. Transfer 581 line 40 −1,000 centimes at 60 days. SCFD chart 154 rows and independent validation.|
|`.venv/bin/python -m tests.posting_evidence_demo`|0|0.345|Historical blank and IMP-001 readable, row 4 refused entire workbook, repaired draft posted one centime|

The strict expected failure remains tests/test_phase0_diagnostics.py::test_iss011_bilan_handles_all_scf_balance_sheet_classes. [Independent baseline and preservation](HISTORICAL_PRESERVATION_REPORT.md). No Windows run. No SCFE test result.

## Required after approval only

Repeat all five commands with no weakened expectations or new XFAIL, skipped case or XPASS. Run the full inherited phase2b1, phase2b2a/b/c, phase2b3, phase2b4 and phase2b4_1 tests plus new focused suites. Exercise UI, direct API, independent SQLite and competing processes. For every refusal compare before/after rows, audit groups, numbers, sqlite_sequence, control/decision facts, authorization and privacy of output. Expect only authorized operational failure evidence.

|Plan|Matrix or regression anchor|Required oracle|
|---|---|---|
|T01–02|P01–10, P32, P39, test_phase2b1_company_isolation|A/B same names and codes with 1,001 vs 9,907 centimes. Swap years, IDs, source/destination, cursor and caches. No leakage, even to a dual member. Revoke at publication.|
|T03|P19–21, phase1e1 import, phase1e3 parties|v7 preview/commit races, fingerprints, repeated rows and historical trace remain exact. SCFE refuses even one otherwise eligible row and mixed authorized/locked batch through all routes without parsing or effects.|
|T04|P12–15, P22–31, P45, phase2b2a–c|Enumerate 4 × 44 cells and scopes. Test same person through alternate login, unknown maker, last editor, self-approval, stale membership/credentials, step-up substitution, expiry, replay, revocation and clock changes.|
|T05–07|P41–45, phase1b2 audit, phase2b3 event journal|Exact operation, year-specific links and NULL actors. Test private forensic access, redaction canaries, station substitution, concurrent writer, capacity, disk failure, failed intent, inner rollback, uncertain commit, publication failure, acknowledgment loss, restart twice. No second mutation.|
|T08 G03|P07–09, P24, P30, phase2b4 and corrective suite|154 seed, 178 references, 56 pending, 104 unchanged. Cycle/alias, overlapping validity, 411001, missing party, inactive master, paired omission, S01–03/17/22–25, age cutoff, unsupported match, 181/471/581/53/38, failed finalization and no automatic clearing.|
|T09 G30|P05–18, P25–29, P41, phase1b1 posting and phase1b3 reversals|Inclusive endpoints, leap day, non-calendar partial months, repeated month, exceptional policy, bad dates, holes/overlap, two revisions, unknown history, unlinked flag and annual precedence. Every edge and forbidden move. Both parents, journal switch, cascade, DELETE/UPDATE/INSERT/REPLACE/IGNORE/UPSERT, recursion and FK off. Original inverse semantics in v7 and refusal in protected candidate.|
|T10 G32–34|P31, P38–40, [ten independent injections](INDEPENDENT_ACCOUNTING_CONTROLS.md)|OD January 40, February 160, year 200, closing 140 each, 411 D80 from three lines. Add second journal, AN once, empty month, repeated row, reversal, draft, inactive detail and late validation separately. Check predecessor proofs, both signs, opposite parties, overflow, paired omissions, post-commit hold and no definitive release. G50 unaffected.|
|T10 G30–31|P32–37, phase1d closing|Reminder with zero and nonzero drafts, cancel and bypass, stale acknowledgment, backup mismatch, competing writer, missing party, unsupported clearance and duplicate AN. Empty/zero positions, historical inactivity, VAT, unknown allocation, profit/loss and two consecutive rollovers. Check exact ordered events and full rollback after each step. Independent external reconciliation required.|
|T15|P42–45, phase1c backup and phase2b3 signed checkpoint tests|[Cutover fault table](MIGRATION_AND_CUTOVER_CONTRACT.md), exact object inventories and [financial oracle](HISTORICAL_PRESERVATION_REPORT.md). Include both historical fixtures, mixed format-1 policies, boundary hash vectors, changed build, skipped revision, corrupt copy, mismatched B, missing seals, stale independent receipt, old reader, altered trigger, interrupted fresh reopen, replay and downgrade.|
|Localization|Restricted SecurityWindow, every new action and denial|AR/FR/EN reminder, labels, status, signed DZD amounts, dates, ranges, navigation, Arabic RTL, revocation clearing and no hidden shortcut. Repeat on Windows with owner evidence.|
