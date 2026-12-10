# Phase 1A Implementation Plan — Database Integrity & Monetary Precision

**Status:** PROPOSED — Awaiting Project Owner & Supervisor Approval (DO NOT EXECUTE IN PHASE 0)  
**Target Issues Resolved:** `ISS-008`, `ISS-009`, `ISS-010`, `ISS-012`, `ADD-01`, `ADD-03`, `ADD-08`

---

## 1. Objectives
Establish an unbreakable persistence foundation before building lifecycle, audit, or compliance features:
1. Replace IEEE-754 `REAL`/`float` money storage and math with **integer centimes** (`INTEGER`, 1 DZD = 100 centimes) in SQLite and Python `Decimal` (`ROUND_HALF_UP`) in business logic.
2. Eliminate accidental data destruction via `ON DELETE CASCADE` (`ISS-012`) and enforce strict relational integrity (`CHECK` constraints, composite FKs, strict calendar dates, valid status enum).
3. Introduce a deterministic schema migration engine (`schema_migrations`) and explicit `BEGIN IMMEDIATE` transaction management with `WAL` mode.

---

## 2. Proposed Architecture & Modules

### 2.1 New Module: `app/money.py`
- `to_centimes(value: Decimal | str | int | float) -> int`: parses user/Excel input via `Decimal`, rejects >2 decimal places (or explicitly rounds only when configured), converts to exact `int` centimes.
- `from_centimes(centimes: int) -> Decimal`: converts `int` back to exact `Decimal("0.01") * centimes`.
- `format_centimes(centimes: int) -> str`: exact formatting without float conversion.

### 2.2 Schema Migration (`v1` -> `v2` in `app/migrations.py`)
- Create `schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)`.
- Enable `PRAGMA foreign_keys = ON;`, `PRAGMA journal_mode = WAL;`, `PRAGMA synchronous = NORMAL;`.
- Recreate tables safely inside a single atomic migration transaction (converting existing `REAL` `debit`/`credit`/`total_debit`/`total_credit` using `CAST(ROUND(val * 100.0) AS INTEGER)` and verifying `SUM(debit) == SUM(credit)` per entry post-migration):
  - `fiscal_years`: `company_id REFERENCES companies(id) ON DELETE RESTRICT`, `CHECK(length(start_date)=10 AND length(end_date)=10 AND start_date <= end_date)`, `UNIQUE(id, company_id)`.
  - `accounts`: `company_id REFERENCES companies(id) ON DELETE RESTRICT`, `CHECK(class_num BETWEEN 1 AND 7)`, `CHECK(account_type IN ('detail', 'summary'))`, `CHECK(normal_side IN ('D', 'C'))`, `UNIQUE(company_id, code)`.
  - `tiers`: `company_id REFERENCES companies(id) ON DELETE RESTRICT`, `CHECK(tiers_type IN ('client', 'supplier', 'employee', 'other'))`, `FOREIGN KEY(company_id, account_code) REFERENCES accounts(company_id, code) ON DELETE RESTRICT`.
  - `journals`: `company_id REFERENCES companies(id) ON DELETE RESTRICT`.
  - `entries`:
    - `FOREIGN KEY(fiscal_year_id, company_id) REFERENCES fiscal_years(id, company_id) ON DELETE RESTRICT`
    - `FOREIGN KEY(journal_id) REFERENCES journals(id) ON DELETE RESTRICT`
    - `CHECK(status IN ('draft', 'validated'))`
    - `total_debit_cents INTEGER NOT NULL DEFAULT 0 CHECK(total_debit_cents >= 0)`
    - `total_credit_cents INTEGER NOT NULL DEFAULT 0 CHECK(total_credit_cents >= 0)`
  - `entry_lines`:
    - `company_id INTEGER NOT NULL` (or join constraint) + `FOREIGN KEY(entry_id) REFERENCES entries(id) ON DELETE CASCADE` (deleting a *draft* entry cleans its lines, while validated entries & closed years are protected!)
    - `FOREIGN KEY(tiers_id) REFERENCES tiers(id) ON DELETE RESTRICT` (never silently `SET NULL` on posted history!)
    - `debit_cents INTEGER NOT NULL DEFAULT 0 CHECK(debit_cents >= 0)`
    - `credit_cents INTEGER NOT NULL DEFAULT 0 CHECK(credit_cents >= 0)`
    - `CHECK(NOT (debit_cents > 0 AND credit_cents > 0))`

### 2.3 Validation Hardening in `app/database.py`
- Date validator using `datetime.date.fromisoformat()` in `save_entry`, `create_fiscal_year`, and filters (`ISS-008`).
- Status validator (`status in ("draft", "validated")`) (`ISS-009`).
- Cross-company/cross-year ownership check on `entry_id` updates (`ADD-03`).
- Guard `upsert_account` against downgrading an account with existing lines to `'summary'` (`ADD-01`).
- Guard `delete_company` / `delete_fiscal_year` when any entries or closed years exist (`ISS-012`); add `is_archived` option for UI retirement.
- Fix `ensure_initial_data` stale `active_fiscal_year_id` fallback (`ADD-08`).
- Add `Database.transaction()` context manager (`BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK`).

---

## 3. Rollout & Verification Plan
1. Pre-migration automatic safety copy of any existing SQLite DB before running `v1 -> v2` migration.
2. Convert `accounting_engine.py`, `importers.py`, `exporters.py`, and UI views to consume `Decimal` / `centimes` cleanly.
3. Remove `@pytest.mark.xfail` from `test_iss008`, `test_iss009`, `test_iss010`, `test_iss012`, `test_add01`, `test_add03` and verify all pass alongside full migration tests on a copy of `data/compta_scf.db`.
