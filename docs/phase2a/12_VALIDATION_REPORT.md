# 12 · Validation and traceability

12 December 2026 · MidouBenz/comptascf-pro · branch phase2a-scf-compliance-audit. Remote main and phase1-complete resolved to `7dbcad9625a79f0766909c2d32ed3e24b440b758`. The local starting branch was older. The audit branch was created directly at the fetched tag. The original review covered twelve files in docs/phase2a. The supplement below adds 13 and updates 01, 02, 10, 11 and this report.

## Unmodified Linux baseline

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
```

434 passed, 1 xfailed in 48.18 s. No unexpected failures, skips or XPASS. Both commands exited 0. Sole strict XFAIL is tests/test_phase0_diagnostics.py::test_iss011_bilan_handles_all_scf_balance_sheet_classes. Fresh temporary SQLite database returned PRAGMA user_version 7 and 109 triggers from sqlite_schema. No migration requested or made to an existing installation. The existing regression suite exercises synthetic migrations. **Windows** was not rerun. Owner-reported Phase 1 verification is historical evidence only.

|Independent seed_demo_data run, DZD|Observed|Approved|Result|
|---|---:|---:|---|
|Net income|202,200.00|202,200.00|match|
|Assets|3,321,200.00|3,321,200.00|match|
|Liabilities and equity|3,321,200.00|3,321,200.00|match|
|Opening debit and credit each|2,200,000.00|2,200,000.00|match|
|Movements each|4,307,000.00|4,307,000.00|match|
|Closing debit and credit each|4,069,000.00|4,069,000.00|match|

The successor preserved equal 3,321,200 totals, zero TCR and an incorrectly labeled +202,200 period-result line. Matching the demo is regression continuity only.

## Inspection record

* Phase 0 KNOWN_ISSUES, REGULATORY_REQUIREMENTS_MATRIX, PROJECT_ROADMAP and PHASE1A_IMPLEMENTATION_PLAN are historical leads. Followed Phase 1A integrity, money and migration, 1B posting, audit and reversal, 1C recovery, 1D closing and 1E import, G50 and party documentation to the current implementation. The earlier assertion of blanket coverage needed for every numeric family is unsafe (04–05).
* app/schema.py inspect_schema and schema.sql define the v7 base with generated guards in integrity_guards, posting_guards, party_guards and closing_guards plus audit, reversals, import_history and closing records. app/money.py validate_amount/to_centimes and exact_calculation preserve centimes and Decimal reporting. app/database.py _entry_context and _check_line_owners constrain posting. Database.reverse_entry preserves parties and swaps sides. app/audit.py history and the original/reversal link provide traceability. app/closing.py preflight, _balances, _opening, _reconcile and _commit provide protected rollover with BackupService.pre_closing. These controls do not classify statements.
* app/scf_seed.py SCF_ACCOUNTS and seed_demo_data, Database.seed_scf_accounts/_upsert_account, app/ui/accounts_view.py AccountDialog/AccountsView and app/importers.py _accounts are compared in 01/03. JournalsEntryView._collect_lines/_save_entry and _export_register_excel/_pdf expose vouchers. importers.preview_import/import_excel, excel_rows.read_rows and import_batches.validate_batch/commit_batch retain Phase 1 batch controls. No statement-purpose or maturity data arrive through these paths.
* app/accounting_engine.py _fetch_posted_lines filters year and normally validated entries, optionally dates and drafts. get_grand_livre includes earlier movements in opening for a later start, reports running balances and uses lexical account bounds. get_trial_balance nets openings and closings by active detail code, reports gross period movements. With full-year start, journal type opening determines AN treatment. GrandLivreView.refresh_data and _flat_export_rows in app/ui/reports_view.py omit a party column despite fetched data. The flat export also omits the on-screen reference. BalanceView.refresh_data renders six amounts. For statutory work reconcile auxiliary detail and supporting documents separately (L4–5 arts 17–20).
* MainWindow._propagate_context passes company/year to views. Database.ensure_initial_data repairs mismatched saved selections. Unit-level report APIs lack an equivalent ownership check. BilanView and TcrView refresh and export single-year rows, app/exporters.py export_table_to_excel and export_html_to_pdf render tables. Large Decimal Excel values use text protection. G50 and KPI reports are not annual statements.
* tests/test_accounting_engine.py checks equality, aggregate result, navigation, rollover and file creation, not row completeness. tests/test_phase1a2_money.py tests precision and demo. tests/test_phase1d_closing.py covers separate prior 12 and new loss, AN party detail, races and recovery. Its mixed-party fixture explicitly configures an optional account. tests/test_phase1e3_parties.py enforces the configured policy. These tests do not prove that opposite parties stay separate on Bilan. The remaining Phase 1 suites passed unchanged.

## Independent reproduction protocol and output

Used scratch-only processes outside the repository, TemporaryDirectory, Database with explicit temporary path, fresh companies, seed_scf_accounts, seed_default_journals and 1 Jan–31 Dec 2026 fiscal years. Created missing detail codes via upsert_account and named same-company parties via create_tiers. Posted balanced validated OD vouchers on 1 April unless noted. Compared get_bilan, get_tcr and where relevant closing_preflight. No live database, production fixture, test file, schema or seed change. Values below are observed DZD, not proposed results.

|Probe|Observed|
|---|---|
|D512 C181 50,000|A 50,000 P 0, false. Preflight contains 181 −5,000,000 centimes. Inverse direction at 50 gives A 0 P 50.|
|D241 C101 50, then separate D241 C181 50|0/50 false, then 0/0 true. Both missing in second case.|
|D670 30 D512 20 C770 50|Only nonzero TCR row VIII 20, A=P=20.|
|D411 A 100 C411 B 80 C700 20|20/20. Proposal keeps 411 +10,000 and −8,000 centimes separately and 120 −2,000.|
|C401 A 100 D401 B 80 D600 20|0/0 with supplier 20, loss 20.|
|D232 100 C293 15 C101 85 and separate D467 100 C496 20 C101 80|100/85 and 100/80.|
|D221 C229 100 and separate D512 100 C591 10 C101 90|0/0 and 100/100 with treasury liability 10.|
|D503 C101 100, D417 C700 10, D512 C442 10 separately|Cash 100, other debtor 10, tax payable 10 respectively.|
|D512 C471 10 and D512 C581 10 separately|Other debts 10 and treasury liability 10 respectively. Both included by preflight.|
|D600 C530 10 and separate D133 C692 20|First shows treasury liability 10. Second shows negative equity component 20 offset by income 20.|
|D411001 C700 40 with no flag or party, D512 C7X 10 separately|First posts to clients 40. Second posts only VIII 10.|
|D512 C512 100, then separate D512 C101 10 with empty reference|Both accepted. Using the latter year with another seeded company returned 2 ledger groups, trial movements 10 each and assets KPI 10. Deactivating 512 through upsert_account in the original open year gave trial closing 0 debit vs 10 credit.|
|AN D512 C700 10 on 1 April|Trial opening 10 each, zero movement, TCR 10.|
|D355 C724 80, separate sale and cost fully reversed on 2 April|72 and X-equivalent 80. Net on the second dataset moved from +50 to zero.|

Additional sensitivity check used an isolated engine instance supplying one signed balance at a time to the existing report functions in memory. For all 105 seeded details at +1 and −1, net assets less passif moved by exactly the signed unit. All 38 performance details reconciled VII less 69 to engine VIII individually. This checks aggregate sensitivity only. It cannot establish correct rows, balance of a one-sided hypothetical posting, or handling of unseeded codes. The posted probes above used the normal database path. Other scenarios in 09 are designs, not claims of execution.

### Documentation checks

Read back CSVs and JSON, checked seed fields against source, hierarchy, references to the proposed nomenclature in the cited PDF pages, unique IDs and formula dependencies. The mapping contains 42 Bilan, 30 TCR and seven control records. The 35 Bilan leaves occur once across the two grand totals. All 18 TCR leaves contribute once with the expected sign to X. Conditional routes require resolution by sign, term or eligibility. 581 is deliberately a transfer control, not a statement leaf. The initial gap register had 26 distinct IDs. No legal currency assurance, signed accountant review or Windows rerun is implied.

## Targeted supplement · Executive Decree 09-110

Reviewed Draft PR #11 at `fc65cd91c3a24983a4e9ff230cb8697014fdee7d`. Its production tree matches phase1-complete. Checked the supplied F2009021.pdf digest against 02 and read both columns on printed pages 4–6, including continuations of arts 8, 19 and 24. [13](13_COMPUTERIZED_ACCOUNTING_COMPLIANCE.md) covers arts 1–26. The legal currency limitations in 02 remain open.

**Repeat verification on Linux.** The two commands above exited 0. Pytest returned 434 passed, 1 strict XFAIL (ISS-011) in 46.34 s, no XPASS, skips or unexpected failures. Compilation passed. Windows was not rerun. No application, schema, test or seed edits and no live database access. The following observations use disposable SQLite files and synthetic data. No migration of an installation or formal compliance certification was attempted.

### Reproducing the operation sample

Use an explicit fresh temporary path for Database and the same path for BackupService, with offscreen Qt. Read PRAGMA user_version (7), count triggers (109), inspect PRAGMA table_info(audit_log) and collect event_type, actor_id, operation_id, occurred_at and source ordered by event_id after each action. Count increments separately from BackupService.history(). Use calendar 2026 and DZD. All three vouchers use journal OD and the same buyer for 411.

|Action in order|New audit_log rows|Other observations|
|---|---:|---|
|Create Synthetic, seed accounts and journals, create year and buyer P01|164|154 accounts, 7 journals and 3 other records, 5 distinct operation IDs|
|Save F1, 15 February, draft D411 C700 100|3|Header and two lines, OD-2026-0001|
|AccountingEngine.closing_preflight|0|Rejected one remaining draft|
|Database.validate_entry F1|1|entry.validated|
|Direct validated F2, 16 January, D411 C700 40|4|OD-2026-0002 despite earlier date|
|Direct validated PAY, 20 February, D512 C411 60|4|OD-2026-0003|
|Attempt delete_entry F1|0|err_validated_readonly|
|set_setting language to fr, audit.history, get_entry, get_trial_balance, get_bilan and get_grand_livre|0|No read or parameter event|
|Issue register XLSX, register PDF and general ledger XLSX in English|0|All three files produced|
|generate_accounts_template and preview_import|0|No preview event|
|import_excel with confirmed preview|3|Three account.created events, one operation ID|
|Read fresh daily default, configure enabled with keep 7, manual backup and verify_backup|0|Initially disabled. Manual and verify JSON actions outside audit_log|
|AccountingEngine.close_fiscal_year|7|One year creation, one entry creation, three lines, validation and year close under one ID. Separate pre-closing JSON action|

Aggregate with the following query on the disposable sample only.

```sql
SELECT count(*), count(actor_id), count(DISTINCT operation_id),
       count(occurred_at), count(DISTINCT source)
FROM audit_log
```

Result **186, 0, 11, 186, 1**. The only source was sqlite. No workstation column. The sampled pre-closing JSON contained time, action, source, destination, status, created, kind, size, sha256 and schema. The opening selected by fiscal_closings.opening_id contained 411 buyer D80, 512 D60 and 120 C140. Three movements contributed to a single customer balance, with no item allocation in that line.

For exports, use JournalsEntryView._export_register_excel and _export_register_pdf and GrandLivreView._export_excel. Substitute only the save dialog path and success notification. Inspect the workbook via openpyxl and the PDF via pdftotext -layout. The register workbook includes title, entity, entry number, date, journal, reference, description, debit, credit and entry status. It lacks line details. The PDF includes a printed 1 and omits entry status. Neither identifies issue date or provisional/final edition. The ledger workbook contains account codes, dates, journal, entry number, memo, debit, credit and running balance, without reference or party fields.

### Separate period and reissue sample

Repeat setup through draft F1 on a different temporary database. Database.set_fiscal_year_closed(year, True) succeeded with the draft present, is_closed = 1 and zero fiscal_closings rows. Passing False succeeded. The two events were fiscal_year.closed and fiscal_year.reopened. This direct API was not found in the normal UI close path. Validate F1 and close via AccountingEngine.close_fiscal_year. The same attempt to reopen now failed with err_closed_year. Export the source-year register, call Database.update_company to change Synthetic to Renamed and issue it again. The heading changed to Renamed with the same voucher values. G30 and G34 distinguish flag changes, formal close and reproducible editions. This sample is excluded from the 186 rows above.

### Scope checks

The six targeted paths are 01, 02, 10, 11, 12 and 13. Verified the original register prefix byte for byte, the 44 unique IDs G01–G44, 11 CSV fields per record and the article/page sequence in 13. Checked document tables, relative links and the path list against the reviewed commit and Phase 1 tag. The new items comprise 2 critical, 15 high and 1 medium. All original findings are preserved. Proposed acceptance cases in 13 are future checks unless specifically reported here or identified as existing test evidence.
