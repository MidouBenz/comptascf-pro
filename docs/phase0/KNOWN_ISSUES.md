# Known Issues Register — ComptaSCF Pro (Phase 0 Audit)

**Baseline Commit:** `9deb22e07f8cee94ff50259b013b94b7dbe2c88f`  
**Diagnostic Suite:** `tests/test_phase0_diagnostics.py` (`docs/phase0/logs/pytest_baseline.log`)

---

## Part A: Verification of the 12 Target Issues

### `ISS-001` — Validated accounting entries may be modified or deleted
- **Severity:** **CRITICAL**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/database.py` (`Database.save_entry` lines 620–642, `Database.delete_entry` lines 739–747); `app/ui/journals_entry_view.py` (`_save_entry`, `_delete_selected`)
- **Reproduction Steps:** Save an entry with `status="validated"`, then call `db.save_entry(..., status="draft", entry_id=eid)` or `db.delete_entry(eid)` inside an open fiscal year.
- **Expected Behavior:** Once an entry is `validated`, any modification or deletion must be rejected (`AccountingValidationError`); corrections must occur via reversal (`contre-passation`) or adjustment entry.
- **Actual Behavior:** `save_entry` overwrites header, status, and lines; `delete_entry` deletes the entry permanently.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss001_validated_entry_immutable` (`XFAIL`).
- **Remediation:** Enforce immutability in `save_entry`, `delete_entry`, SQLite `BEFORE UPDATE`/`BEFORE DELETE` triggers, and UI action locking; add reversal (`contre-passation`) workflow in Phase 1B.
- **Regression Test:** `test_iss001_validated_entry_immutable` (must `PASS` once fixed).

### `ISS-002` — Audit trail functionality is missing or insufficient
- **Severity:** **HIGH**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/database.py` (`Database._init_schema` lines 35–144; all write methods)
- **Reproduction Steps:** Inspect `sqlite_master` tables after creating/modifying/deleting companies, accounts, and entries.
- **Expected Behavior:** Append-only `audit_log` recording event timestamp, actor/user, entity type, entity ID, action, and before/after JSON payloads (per Décret exécutif n° 09-110).
- **Actual Behavior:** No `audit_log` table or logging mechanism exists.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss002_audit_trail_exists` (`XFAIL`).
- **Remediation:** Create append-only `audit_log` table with tamper-detection hash chain and automatic event logging in Phase 1B.
- **Regression Test:** `test_iss002_audit_trail_exists` + per-operation audit log assertions.

### `ISS-003` — Backup and restoration mechanisms are missing or insufficient
- **Severity:** **HIGH**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/database.py`, `app/ui/main_window.py`, `app/ui/dossiers_view.py`
- **Reproduction Steps:** Inspect `Database` methods and UI menus/views for backup, integrity check (`PRAGMA integrity_check`), or restore options.
- **Expected Behavior:** Automated/manual consistent online SQLite backup (`sqlite3.Connection.backup`), checksum manifest, `PRAGMA integrity_check` verification, and safe restore with pre-restore rollback snapshot.
- **Actual Behavior:** No backup or restore API or UI exists.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss003_backup_and_restore_supported` (`XFAIL`).
- **Remediation:** Implement `BackupManager` (SQLite backup API + SHA-256 + zip bundle + integrity verify + safe restore) and UI controls in Phase 1C.
- **Regression Test:** `test_iss003_backup_and_restore_supported` + round-trip restore & corruption rejection tests.

### `ISS-004` — Fiscal-year closing loses customer and supplier identifiers when carrying balances forward
- **Severity:** **HIGH**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/accounting_engine.py` (`AccountingEngine.close_fiscal_year` lines 618–661)
- **Reproduction Steps:** Post sales to two different customers (`tiers_id = c1, c2`) on account `411`, close fiscal year, inspect generated `AN` entry lines in next year.
- **Expected Behavior:** Opening `AN` entry must carry forward closing balances grouped by `(account_code, tiers_id)` for third-party accounts so individual customer/supplier balances are preserved.
- **Actual Behavior:** `close_fiscal_year` aggregates only by `account_code` and writes `"tiers_id": None` (`line 656`), collapsing all customers/suppliers into one unattributed line.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss004_year_closing_preserves_tiers_balances` (`XFAIL`).
- **Remediation:** Group balance-sheet closing balances by `(account_code, tiers_id)` in `close_fiscal_year`, carry forward per-tiers non-zero balances, and wrap year closing in a single atomic transaction in Phase 1D.
- **Regression Test:** `test_iss004_year_closing_preserves_tiers_balances`.

### `ISS-005` — Monthly VAT ending credit incorrectly includes subsequent periods
- **Severity:** **HIGH**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/accounting_engine.py` (`AccountingEngine.get_g50_summary` lines 471–565, specifically lines 551–564)
- **Reproduction Steps:** Record deductible VAT (`44566`) of 19,000 in Month 1 (Jan) and collected VAT (`4457`) of 50,000 in Month 12 (Dec). Call `engine.get_g50_summary(fy_id, month=1)`.
- **Expected Behavior:** `totals["ending_credit"]` for `month=1` must reflect Month 1's ending VAT credit (`19,000.00`).
- **Actual Behavior:** Loop continues to Month 12, overwriting `running_precompte` to `0.0`, and `totals["ending_credit"]` returns `0.0` even though `month=1` was filtered (`rows[0]["tva_credit_out"] == 19000.0`).
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss005_g50_monthly_ending_credit_isolated` (`XFAIL`).
- **Remediation:** Stop or capture `ending_credit` at the selected `month` (`rows[-1]["tva_credit_out"]` when `rows` is non-empty) in Phase 1E.
- **Regression Test:** `test_iss005_g50_monthly_ending_credit_isolated`.

### `ISS-006` — Excel imports may partially commit data when an error occurs
- **Severity:** **HIGH**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/importers.py` (`import_entries_from_excel` lines 420–435, `import_accounts_from_excel` lines 186–190, `import_tiers_from_excel` lines 265–273)
- **Reproduction Steps:** Import an `.xlsx` with Voucher #1 valid and Voucher #2 referencing nonexistent account `99999` (or out-of-range date).
- **Expected Behavior:** Entire import batch must roll back atomically on any failure (0 vouchers committed).
- **Actual Behavior:** Voucher #1 is committed (`saved == 1`) before Voucher #2 raises `AccountingValidationError` inside `db.save_entry`.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss006_excel_import_is_atomic` (`XFAIL`).
- **Remediation:** Wrap batch imports in an explicit SQLite `BEGIN IMMEDIATE` transaction with `commit=False` flag on repository helpers and full pre-validation in Phase 1E.
- **Regression Test:** `test_iss006_excel_import_is_atomic` (+ accounts & tiers batch rollback tests).

### `ISS-007` — Duplicate imports may create duplicate accounting entries
- **Severity:** **MEDIUM**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/importers.py` (`import_entries_from_excel` lines 364–436)
- **Reproduction Steps:** Call `import_entries_from_excel` twice on the same valid `.xlsx` file.
- **Expected Behavior:** Duplicate import must be detected and rejected (or require explicit user confirmation / idempotency tracking via `(fiscal_year_id, journal_id, entry_date, reference, total_debit)` or file SHA-256).
- **Actual Behavior:** Creates a second identical entry with a new `entry_number`, doubling financial balances.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss007_duplicate_excel_import_rejected` (`XFAIL`).
- **Remediation:** Add `import_batches` table storing file SHA-256 + duplicate voucher detection in Phase 1E.
- **Regression Test:** `test_iss007_duplicate_excel_import_rejected`.

### `ISS-008` — Invalid calendar dates may be accepted
- **Severity:** **MEDIUM**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/database.py` (`Database.save_entry` line 551, `create_fiscal_year` line 255)
- **Reproduction Steps:** Call `db.save_entry(..., entry_date="2026-02-30", ...)`.
- **Expected Behavior:** Reject invalid calendar dates via `datetime.date.fromisoformat()` validation.
- **Actual Behavior:** String comparison `"2026-01-01" <= "2026-02-30" <= "2026-12-31"` evaluates `True` and stores `"2026-02-30"`.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss008_invalid_calendar_date_rejected` (`XFAIL`).
- **Remediation:** Validate strict ISO `YYYY-MM-DD` calendar dates via `date.fromisoformat` in `save_entry`, `create_fiscal_year` (`start_date <= end_date`), and `importers.py`.
- **Regression Test:** `test_iss008_invalid_calendar_date_rejected`.

### `ISS-009` — Invalid accounting entry statuses may be accepted
- **Severity:** **MEDIUM**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/database.py` (`_init_schema` line 120, `save_entry` lines 543, 614, 636)
- **Reproduction Steps:** Call `db.save_entry(..., status="arbitrary_status")`.
- **Expected Behavior:** Reject any status not in `('draft', 'validated')` at both application and SQLite `CHECK` constraint levels.
- **Actual Behavior:** Accepts arbitrary strings; entry is saved but excluded from posted reports (`WHERE status = 'validated'`).
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss009_invalid_entry_status_rejected` (`XFAIL`).
- **Remediation:** Add `CHECK(status IN ('draft', 'validated'))` in schema migration and validate `status` in `save_entry` in Phase 1A/1B.
- **Regression Test:** `test_iss009_invalid_entry_status_rejected`.

### `ISS-010` — Floating-point arithmetic may introduce financial precision risks
- **Severity:** **HIGH**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/database.py` (`REAL` columns lines 121–122, 134–135; `float()` lines 569–595); `app/accounting_engine.py`; `app/importers.py` (`_as_float`)
- **Reproduction Steps:** Inspect `PRAGMA table_info(entry_lines)` (`debit`/`credit` are `REAL`) and pass Python `float` values (`100.004` silently rounds to `100.0`).
- **Expected Behavior:** Monetary amounts stored as exact integer minor units (`INTEGER` centimes, e.g. `10000` = `100.00 DZD`) and computed via Python `Decimal` (`ROUND_HALF_UP`).
- **Actual Behavior:** SQLite stores IEEE-754 `REAL` and engine computes with `float` + `round(..., 2)` and `0.005` tolerance.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss010_monetary_storage_uses_exact_decimal_or_centimes` (`XFAIL`).
- **Remediation:** Migrate monetary storage to `INTEGER` centimes + `Decimal` arithmetic across `database.py`, `accounting_engine.py`, `importers.py`, and UI in Phase 1A.
- **Regression Test:** `test_iss010_monetary_storage_uses_exact_decimal_or_centimes` + sub-centime rejection & multi-line Decimal precision tests.

### `ISS-011` — Financial statement mapping rules may be incomplete
- **Severity:** **HIGH**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/accounting_engine.py` (`get_bilan` lines 342–469, `get_tcr` lines 256–340)
- **Reproduction Steps:** Create valid SCF Class 1 account `181` (Compte de liaison) and post a balanced entry (`512` D `50,000` / `181` C `50,000`). Compute `engine.get_bilan(fy_id)`.
- **Expected Behavior:** All valid SCF classes 1–5 map completely so `Bilan` remains balanced (`Actif Net == Passif`); `TCR` maps all Class 6–7 groups (`67`/`77`, `692`/`693`) cleanly so `VII - 69 == VIII`.
- **Actual Behavior:** `18x` (and `24x`, `25x`, `109` debit, unexpected credit `3x` or debit `28x`/`39x`/`49x`) are omitted in `get_bilan`, causing `total_actif_net = 50,000` vs `total_passif = 0` (`balanced == False`). Also `67`/`77` are missing from TCR lines, and prior-year `120`/`129` mixes with current-year net income on Bilan.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss011_bilan_handles_all_scf_balance_sheet_classes` (`XFAIL`).
- **Remediation:** Complete SCF mapping table covering all prefixes (`10`–`59`, `60`–`79`) with strict balance-invariant assertion and SCF-compliant `N` / `N-1` presentation in Phase 1E & Phase 2.
- **Regression Test:** `test_iss011_bilan_handles_all_scf_balance_sheet_classes` + exhaustive prefix coverage tests.

### `ISS-012` — Cascading deletion may expose accounting data to accidental loss
- **Severity:** **CRITICAL**
- **Status:** **CONFIRMED**
- **Files & Functions:** `app/database.py` (`_init_schema` lines 60, 71, 87, 101, 113–114, 129, 132; `delete_company` line 222); `app/ui/dossiers_view.py` (`_delete_company` lines 323–337)
- **Reproduction Steps:** Post an entry in a company, close the fiscal year, then call `db.delete_company(cid)`.
- **Expected Behavior:** Companies or fiscal years containing posted entries or closed periods must be protected against deletion (`AccountingValidationError`, `ON DELETE RESTRICT`).
- **Actual Behavior:** `ON DELETE CASCADE` silently wipes the company, closed fiscal years, accounts, tiers, and all posted journal entries.
- **Evidence:** `tests/test_phase0_diagnostics.py::test_iss012_cascade_deletion_protected_for_posted_data` (`XFAIL`).
- **Remediation:** Replace `ON DELETE CASCADE` on accounting ledger FKs with `ON DELETE RESTRICT` (`fiscal_years`, `entries`, `accounts`, `tiers`) and enforce guard in `delete_company` (allow archival/deactivation instead) in Phase 1A.
- **Regression Test:** `test_iss012_cascade_deletion_protected_for_posted_data`.

---

## Part B: Additional Defects Identified in Phase 0 (Task 4)

| ID | Severity | Description & File Location | Status | Evidence |
| :--- | :--- | :--- | :--- | :--- |
| `ADD-01` | **HIGH** | `upsert_account` (`database.py:320-356`) allows downgrading a posted `'detail'` account to `'summary'` (or disabling `is_active=0`), breaking subsequent edits/validations; `entry_lines.account_code` lacks composite FK to `accounts`. | Confirmed | `test_add01_prevent_downgrading_posted_account_to_summary` (`XFAIL`) |
| `ADD-02` | **MEDIUM** | `AccountDialog` (`accounts_view.py:32-78`) does not expose `is_active`, and `delete_account` only checks `entry_lines`, not `journals.counterpart_account` or `tiers.account_code`. | Confirmed | Code inspection |
| `ADD-03` | **HIGH** | `save_entry(..., entry_id=...)` (`database.py:620-642`) does not verify `existing["company_id"] == company_id` or `existing["fiscal_year_id"] == fiscal_year_id`, allowing cross-company overwrite via `entry_id`. | Confirmed | `test_add03_cross_company_entry_update_rejected` (`XFAIL`) |
| `ADD-04` | **MEDIUM** | Updating an entry with a different `journal_id` (`database.py:624-642`) does not update `entry_number`, causing journal-prefix mismatch (e.g. `AC-2026-0001` inside `VT` journal). | Confirmed | Code inspection |
| `ADD-05` | **MEDIUM** | `accounts.is_tiers_required = 1` (e.g. `401`, `411`) is not enforced in `save_entry` (`database.py:567-588`), allowing unattributed AR/AP lines. | Confirmed | `test_add05_tiers_required_enforced` (`XFAIL`) |
| `ADD-06` | **MEDIUM** | `get_grand_livre` (`accounting_engine.py:81`) filters `code > to_account + "zzzz"`, unintentionally matching sub-accounts (e.g., `512`..`512` includes `5121`), and `from_date != fy["start_date"]` misclassifies an `opening` entry dated after `start_date`. | Confirmed | Code inspection |
| `ADD-07` | **HIGH** | `close_fiscal_year` (`accounting_engine.py:600-698`) performs 3 separate commits (`create_fiscal_year`, `save_entry`, `set_fiscal_year_closed`), lacking atomicity on failure. | Confirmed | Code inspection |
| `ADD-08` | **LOW** | `ensure_initial_data` (`database.py:155-161`) can return a stale `active_fiscal_year_id` from `settings` if the previously active company was deleted. | Confirmed | Code inspection |
| `ADD-09` | **LOW** | `get_dashboard_kpis` (`accounting_engine.py:572`) calculates `treasury` excluding `519` (bank overdrafts) and `50`/`58`. | Confirmed | Code inspection |
| `ADD-10` | **LOW** | `exporters.py` couples PDF rendering to Qt GUI (`QTextDocument`/`QPrinter`) and does not neutralize Excel formula prefixes (`=`, `+`, `-`, `@`) on string export. | Confirmed | Code inspection |
| `ADD-11` | **LOW** | `dossiers_view.py:299` and `main_window.py:283` hardcode `"2026"` when creating a new company instead of prompting or using current year. | Confirmed | Code inspection |
| `ADD-12` | **LOW** | `_next_entry_number` (`database.py:521-532`) scans `entry_number` without `BEGIN IMMEDIATE` write lock; concurrent writers could collide on `UNIQUE(fiscal_year_id, entry_number)`. | Suspected Risk | Code inspection |
