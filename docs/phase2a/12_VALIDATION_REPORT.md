# 12 · Validation and traceability

12 December 2026 · MidouBenz/comptascf-pro · branch phase2a-scf-compliance-audit. Remote main and phase1-complete resolved to `7dbcad9625a79f0766909c2d32ed3e24b440b758`. The local starting branch was older. The audit branch was created directly at the fetched tag. Only the twelve files in docs/phase2a are in scope.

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

Read back CSVs and JSON, checked seed fields against source, hierarchy, references to the proposed nomenclature in the cited PDF pages, unique IDs and formula dependencies. The mapping contains 42 Bilan, 30 TCR and seven control records. The 35 Bilan leaves occur once across the two grand totals. All 18 TCR leaves contribute once with the expected sign to X. Conditional routes require resolution by sign, term or eligibility. 581 is deliberately a transfer control, not a statement leaf. The gap register has 26 distinct IDs. No legal currency assurance, signed accountant review or Windows rerun is implied.
