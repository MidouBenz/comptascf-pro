# Architecture Audit — ComptaSCF Pro (Phase 0 Baseline)

**Baseline Commit:** `9deb22e07f8cee94ff50259b013b94b7dbe2c88f` (`phase0-baseline`)  
**Audit Date:** 2026-12-10

---

## 1. High-Level Layered Architecture

```
+-------------------------------------------------------------------+
|  Presentation Layer (PySide6 Widgets - app/ui/*.py)               |
|  MainWindow -> Dashboard, Dossiers, Accounts/Tiers, Entries,      |
|                GrandLivre, Balance, Bilan, TCR, G50, ImportDialog |
+----------------------------------+--------------------------------+
                                   | Direct method calls (no service/DTO layer)
                                   v
+----------------------------------+--------------------------------+
|  Business & Reporting Layer                                       |
|  - AccountingEngine (app/accounting_engine.py)                    |
|  - Importers (app/importers.py) / Exporters (app/exporters.py)    |
|  - i18n & Seed (app/i18n.py, app/scf_seed.py)                     |
+----------------------------------+--------------------------------+
                                   | Direct SQLite connection (self.db.conn)
                                   v
+----------------------------------+--------------------------------+
|  Persistence Layer (app/database.py)                              |
|  Database class -> sqlite3.Connection (PRAGMA foreign_keys = ON)  |
+-------------------------------------------------------------------+
```

---

## 2. Architectural Observations & Structural Risks

### 2.1 Tight Coupling Between UI, Business Logic, and SQLite
- Views (`dossiers_view.py`, `accounts_view.py`, `journals_entry_view.py`) call `self.db.*` directly alongside `self.engine.*`.
- `AccountingEngine` executes raw SQL queries directly against `self.db.conn` (e.g., `self.db.conn.execute(...)` in `accounting_engine.py:50, 573, 608, 628, 638`), bypassing repository encapsulation.
- `exporters.py` imports `PySide6.QtGui.QTextDocument` and `PySide6.QtPrintSupport.QPrinter`, coupling PDF export to an active Qt GUI `QApplication` context.

### 2.2 Transaction & Concurrency Model
- `Database.__init__` opens a single `sqlite3.connect(...)` with default isolation (`DEFERRED`) and rollback journal mode (not `WAL`).
- Every write method (`create_company`, `create_fiscal_year`, `upsert_account`, `upsert_tiers`, `save_entry`, `validate_entry`, `delete_entry`) calls `self.conn.commit()` immediately.
- Multi-step workflows (`close_fiscal_year`, `import_accounts_from_excel`, `import_tiers_from_excel`, `import_entries_from_excel`, `_add_company`) are **not** wrapped in an atomic `BEGIN IMMEDIATE ... COMMIT / ROLLBACK` transaction. A failure mid-workflow leaves partial state committed.

### 2.3 Missing Domain Boundaries & Authorization
- No user/actor concept, session context, or permission model exists.
- `Database.save_entry(..., entry_id=...)` does not verify `existing["company_id"] == company_id` or `existing["fiscal_year_id"] == fiscal_year_id`, breaking multi-dossier tenant isolation at the persistence layer (`ADD-03`).
- `entries` and `entry_lines` lack a `hash` / sequence integrity chain or `audit_log` table (`ISS-002`).

### 2.4 Monetary Representation
- Amounts flow as Python `float` from UI strings (`_parse_num`), Excel cells (`_as_float`), and SQLite `REAL` columns. No centralized `Decimal` or integer minor-unit (`centimes`) money type exists (`ISS-010`).

### 2.5 Validation Consistency
- Validation rules are split inconsistently:
  - Calendar date parsing relies on `QDate` in UI (`journals_entry_view.py`) but only lexicographical string comparison in `Database.save_entry` (`ISS-008`).
  - `ExcelImportDialog` allows clicking **Confirm Import** even when `summary_lbl` displays `Out of Balance ✗` (the backend `import_entries_from_excel` rejects it afterwards, which is safe, though UI UX is inconsistent).
  - `accounts.is_tiers_required` is defined in schema and UI checkbox (`accounts_view.py`) but never enforced in `Database.save_entry` (`ADD-05`).

### 2.6 Strengths to Preserve
- Clean separation of `i18n.py` trilingual keys (`ar`, `fr`, `en`) and RTL/LTR layout switching.
- Vector SVG icon rendering (`icons.py`) and Light/Dark QSS theming (`styles.py`) with zero external heavy icon packs.
- Self-contained `tests/test_accounting_engine.py` using `tmp_path` isolation and `QT_QPA_PLATFORM=offscreen`.
