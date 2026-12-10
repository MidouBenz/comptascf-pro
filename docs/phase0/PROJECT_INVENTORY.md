# Project Inventory — ComptaSCF Pro (Phase 0 Baseline)

**Baseline Git Commit:** `9deb22e07f8cee94ff50259b013b94b7dbe2c88f` (tag: `phase0-baseline`)  
**Audit Date:** 2026-12-10  
**Runtime Stack:** Python 3.12.0, PySide6 6.12.1, openpyxl 3.1.5, pytest 9.2.0, SQLite 3 (stdlib `sqlite3`)

---

## 1. Entry Points & Source-of-Truth Files

| File | Role | Lines | Bytes | Status |
| :--- | :--- | ---: | ---: | :--- |
| `main.py` | Desktop GUI entry point (`QApplication`, `Database`, `MainWindow`) | 26 | 534 | Implemented |
| `run_app.bat` | Windows batch launcher pointing to `.venv\Scripts\python.exe main.py` | 3 | 59 | Implemented |
| `requirements.txt` | Dependency specification (`PySide6>=6.7.0`, `openpyxl>=3.1.2`, `pytest>=8.0.0`) | 3 | 45 | Implemented |
| `README.md` | Project overview & usage instructions (Arabic) | 22 | 2,253 | Implemented |
| `.gitignore` | Excludes `.venv/`, `data/`, `*.db`, caches, exports, credentials | 38 | 429 | Added in Phase 0 |

---

## 2. Core Application Modules (`app/`)

| Module | Responsibilities | Lines | Bytes | Audit Status |
| :--- | :--- | ---: | ---: | :--- |
| `app/__init__.py` | Package marker | 1 | 66 | Implemented |
| `app/database.py` | SQLite connection, DDL schema, CRUD, entry validation | 747 | 29,774 | Defective (see `KNOWN_ISSUES.md`) |
| `app/accounting_engine.py` | Grand Livre, Trial Balance, Bilan, TCR, G50/TVA, KPIs, Year Closing | 698 | 38,366 | Defective (precision, closing tiers, G50 month filter, Bilan/TCR mapping gaps) |
| `app/scf_seed.py` | Algerian SCF seed accounts (Classes 1–7), default journals, demo dossier (`DEMO01`) | 420 | 36,560 | Partially Implemented (subset of SCF nomenclature; lacks full 4-digit SCF plan & Class 18/24/25/67/77) |
| `app/i18n.py` | Trilingual dictionary (`ar`, `fr`, `en`), RTL check, `fmt_amount` (with Unicode LRI/PDI) | 266 | 20,313 | Implemented |
| `app/exporters.py` | Excel (`.xlsx` via `openpyxl`) and PDF (via `QTextDocument` + `QPrinter`) | 194 | 6,068 | Partially Implemented (PDF couples to Qt GUI; no Excel formula-injection escaping) |
| `app/importers.py` | Excel templates & importers for Accounts, Tiers, and Journal Entries | 436 | 18,538 | Defective (non-atomic batch commit, no duplicate detection) |

---

## 3. Desktop UI Modules (`app/ui/`)

| Screen / Module | Responsibilities & Navigation Route | Lines | Bytes | Audit Status |
| :--- | :--- | ---: | ---: | :--- |
| `app/ui/__init__.py` | UI package marker | 1 | 44 | Implemented |
| `app/ui/main_window.py` | Shell window, grouped sidebar, shortcuts (`F1`–`F8`), company/year/lang/theme selectors | 411 | 15,534 | Implemented |
| `app/ui/styles.py` | Light & Dark QSS palettes | 343 | 7,760 | Implemented |
| `app/ui/icons.py` | Inline Lucide-style SVG icon renderer + card drop shadow helper | 64 | 4,413 | Implemented |
| `app/ui/dashboard_view.py` | Route `dashboard` (`F1`): Hero banner, 6 KPI cards, `PerformanceBarChart`, `ClassDonutChart`, recent entries | 542 | 21,224 | Partially Implemented (KPI `treasury` excludes `519`/overdrafts) |
| `app/ui/dossiers_view.py` | Route `dossiers`: Company & fiscal year CRUD, activation, year closing button | 376 | 15,402 | Defective (exposes cascade company delete; hardcodes `"2026"` on new company) |
| `app/ui/accounts_view.py` | Routes `accounts` (`F2`), `tiers`: Plan Comptable & Tiers CRUD, SCF re-seed, Excel import/export | 521 | 21,294 | Partially Implemented (UI allows editing/downgrading accounts without entry-usage guard) |
| `app/ui/journals_entry_view.py` | Routes `entries` (`F3`), `journals`: Register, voucher grid, auto-balance, draft/post, import/export, journals CRUD | 800 | 33,156 | Defective (allows editing/deleting validated entries in UI & DB) |
| `app/ui/reports_view.py` | Routes `ledger` (`F4`), `balance` (`F5`): Grand Livre & 6-column Trial Balance + PDF/Excel | 546 | 20,529 | Partially Implemented (Grand Livre range filter edge cases; no third-party sub-ledger) |
| `app/ui/statements_view.py` | Routes `bilan` (`F6`), `tcr` (`F7`), `g50` (`F8`): Bilan, TCR, G50 + PDF/Excel | 617 | 24,242 | Defective (inherits `ISS-005` G50 credit leak & `ISS-011` mapping gaps) |
| `app/ui/import_dialog.py` | Modal Excel template download, preview, and import dialog | 269 | 11,500 | Partially Implemented (allows clicking import even when entries preview shows Out of Balance; inherits `ISS-006`/`ISS-007`) |

---

## 4. Feature Classification Matrix

| Domain / Capability | Classification | Notes |
| :--- | :--- | :--- |
| Multi-company & fiscal year creation/switching | Implemented | Works via `dossiers_view.py` and `main_window.py` top bar |
| Trilingual UI (`ar` RTL / `fr` / `en`) & Light/Dark themes | Implemented | Persisted in `settings`; verified across all routes |
| Algerian SCF seed chart (Classes 1–7) | Partially Implemented | Core ~105 accounts seeded; missing several SCF groups (`18`, `24`, `25`, `33`, `34`, `67`, `77`, `692`, `693`) |
| Double-entry balance check (`Debit == Credit`, `>= 2` lines) | Implemented | Enforced in `Database.save_entry` using float tolerance `< 0.005` |
| Validated entry immutability & reversal workflow | **Defective** | Validated entries can be edited, reverted to draft, or deleted (`ISS-001`) |
| Audit trail / event logging | **Missing** | No `audit_log` table or actor/timestamp history (`ISS-002`) |
| Backup & restoration + DB integrity verification | **Missing** | No backup/restore API or UI (`ISS-003`) |
| Monetary precision (fixed-point / integer centimes) | **Defective** | Uses SQLite `REAL` and Python `float` (`ISS-010`) |
| Third-party sub-ledger (Tiers 411/401) | Partially Implemented | `tiers` table exists, `is_tiers_required` not enforced, no auxiliary Grand Livre/Balance by Tiers |
| Fiscal year closing & À-nouveaux (`AN`) | **Defective** | Collapses `tiers_id=None` on closing (`ISS-004`); non-atomic multi-commit closing |
| Grand Livre (General Ledger) | Partially Implemented | Functional for full-year view; prefix-range `+"zzzz"` and `from_date` edge cases |
| Balance Générale (6-column Trial Balance) | Implemented | Opening D/C, Period D/C, Closing D/C verified balanced on seeded data |
| Bilan (Actif / Passif) | **Defective** | Unmapped SCF accounts (`18x`, `24x`, etc.) break Actif==Passif; lacks prior-year `N-1` column |
| TCR (Compte de Résultats) | **Defective** | Missing `67`/`77` extraordinary items line, lacks `N-1` column, lumps `692/693/695` |
| Tableau des Flux de Trésorerie (TFT) & Variation Capitaux Propres | **Missing** | Required by SCF (Arrêté du 26 juillet 2008), not yet implemented |
| Annexes aux états financiers | **Missing** | Required by SCF, not yet implemented |
| G50 / TVA monthly calculation | **Defective** | Month filter leaks December `ending_credit` (`ISS-005`); no TVA rate validation (`19%`/`9%`) or G50 XML/Jibayatic export |
| Excel import (Accounts, Tiers, Entries) | **Defective** | Non-atomic commits (`ISS-006`) and duplicate entry creation (`ISS-007`) |
| PDF & Excel reporting export | Partially Implemented | Functional; PDF requires `QApplication` GUI instance |
| User authentication / RBAC | **Missing** | Single-user unrestricted access; no roles or actor attribution |
| Build & distribution packaging (PyInstaller / installer) | **Missing** | Only local `.venv` + `run_app.bat` exist |

---

## 5. Build, Distribution & Configuration

- **Virtual Environment:** Local `.venv/` inside project root (excluded from Git).
- **Packaging:** None (`PyInstaller` / `cx_Freeze` / MSI not configured).
- **Live Local Database:** `data/compta_scf.db` (`118,784` bytes, SHA-256 `0f940aa83adcb56d289fa9d1a9596fe544e06d293df88a50e519c6af4086ffda`), preserved untouched with backup snapshot `data/compta_scf.db.phase0_snapshot`.
- **Existing Tests:** `tests/test_accounting_engine.py` (9 tests, 265 lines) + Phase 0 diagnostic suite `tests/test_phase0_diagnostics.py` (15 diagnostic tests, 396 lines).
