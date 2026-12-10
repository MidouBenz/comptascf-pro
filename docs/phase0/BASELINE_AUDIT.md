# Baseline Accounting & Database Integrity Audit — ComptaSCF Pro

**Baseline Commit:** `9deb22e07f8cee94ff50259b013b94b7dbe2c88f` (`phase0-baseline`)  
**Audit Date:** 2026-12-10

---

## 1. Inspection Summary by Integrity Domain

| Audit Area | Baseline Assessment | Classification | Key Findings |
| :--- | :--- | :--- | :--- |
| **Double-entry accounting invariants** | Checked at application layer (`save_entry`); not enforced at SQLite layer | **Confirmed Partial / Risk** | `save_entry` enforces `len(clean_lines) >= 2` and `abs(debit - credit) < 0.005`, but no DB triggers verify `SUM(debit) == SUM(credit)` on `entry_lines` or `debit >= 0 / credit >= 0`. |
| **Transaction atomicity** | Per-statement `commit()`; multi-step flows non-atomic | **Confirmed Defect** | `import_entries_from_excel` (`ISS-006`), `import_accounts_from_excel`, `import_tiers_from_excel`, and `close_fiscal_year` (`ADD-07`) commit per step without rollback on failure. |
| **Debit and credit balancing** | Float comparison with `0.005` tolerance | **Confirmed Defect** | Works for well-formed 2-decimal inputs, but uses IEEE-754 `float` (`ISS-010`) and silently rounds `100.004` -> `100.0` instead of rejecting sub-centime inputs. |
| **Monetary precision** | SQLite `REAL` + Python `float` | **Confirmed Defect** | `ISS-010`: No `Decimal` or integer centimes storage anywhere in schema or engine. |
| **Foreign-key constraints** | `PRAGMA foreign_keys = ON`, incomplete FKs | **Confirmed Defect** | `entry_lines.account_code` has no FK to `accounts` (`ADD-01`); `entries` lacks composite `(fiscal_year_id, company_id)` FK (`ADD-03`). |
| **Company & fiscal-year isolation** | Enforced on reads, missing on `entry_id` updates | **Confirmed Defect** | `ADD-03`: `save_entry(..., entry_id=...)` updates by primary key without checking `company_id` or `fiscal_year_id` match; `ensure_initial_data` has stale FY fallback (`ADD-08`). |
| **Accounting entry lifecycle** | Two states (`draft`, `validated`), unvalidated string | **Confirmed Defect** | `ISS-009`: Arbitrary `status` strings accepted; `validated -> draft` downgrade allowed (`ISS-001`). |
| **Validated-entry protection** | Absent | **Confirmed Defect** | `ISS-001`: Validated entries can be edited and deleted freely via both `Database` and UI. |
| **Closed-period restrictions** | Enforced in `save_entry`, `validate_entry`, `delete_entry` | **Confirmed Partial** | Application checks `fy["is_closed"]`, EXCEPT `db.delete_company(cid)` cascades and deletes closed years (`ISS-012`), and no DB trigger protects `closed` years from direct SQL. |
| **Opening balance generation** | Generates `AN` entry in next year, drops `tiers_id` | **Confirmed Defect** | `ISS-004`: Collapses all third-party balances (`411`, `401`, etc.) to `tiers_id=None`. Also leaves `120`/`129` unappropriated without clear separation in next year's Bilan (`ISS-011`). |
| **Third-party accounting balances** | Auxiliary `tiers` table exists, optional everywhere | **Confirmed Defect** | `is_tiers_required=1` is never checked in `save_entry` (`ADD-05`); `ON DELETE SET NULL` on `tiers_id` can orphan historical lines; no dedicated Balance Auxiliaire / Grand Livre Auxiliaire report. |
| **Data deletion behavior** | Dangerous cascades on company/year | **Confirmed Defect** | `ISS-012`: `ON DELETE CASCADE` on `companies`, `fiscal_years`, `entries` permits irreversible destruction of closed/posted accounting data. |
| **Financial statement aggregation** | Covers core demo accounts, incomplete SCF map | **Confirmed Defect** | `ISS-011`: Unmapped prefixes (`18`, `24`, `25`, `67`, `77`) break `Bilan` equilibrium or TCR line-by-line reconciliation; no `N-1` comparative column; missing TFT & Variation Capitaux Propres. |
| **Tax calculation logic** | Basic G50 monthly VAT/IRG/IBS/Other aggregation | **Confirmed Defect / Regulatory Question** | `ISS-005`: Month filter leaks Dec `ending_credit`. Also does not separate 19% vs 9% TVA bases, prorata de déduction, timbre fiscal, or Jibayatic export; `447` label references TAP despite LF 2024 abolition (regulatory review needed). |

---

## 2. Classification: Confirmed Defects vs Suspected Risks vs Regulatory Questions

### Confirmed Defects (Reproduced / Verified in Code)
- **Critical:** `ISS-001` (mutable/deletable validated entries), `ISS-012` (cascade deletion of posted/closed company ledgers).
- **High:** `ISS-002` (no audit trail), `ISS-003` (no backup/restore), `ISS-004` (year-end closing drops `tiers_id`), `ISS-005` (G50 month filter leaks Dec ending credit), `ISS-006` (non-atomic Excel imports), `ISS-010` (IEEE-754 float monetary storage), `ISS-011` (incomplete SCF Bilan/TCR mapping), `ADD-01` (account downgrade & missing FK), `ADD-03` (cross-company `entry_id` overwrite), `ADD-07` (non-atomic `close_fiscal_year`).
- **Medium:** `ISS-007` (duplicate Excel imports), `ISS-008` (invalid calendar dates), `ISS-009` (arbitrary entry statuses), `ADD-04` (journal switch leaves old `entry_number`), `ADD-05` (`is_tiers_required` unenforced), `ADD-06` (Grand Livre `to_account` range & `from_date` edge cases).
- **Low:** `ADD-02`, `ADD-08`, `ADD-09`, `ADD-10`, `ADD-11`.

### Suspected Risks (Code Inspection, Not Yet Exercised Concurrently)
- `ADD-12`: Sequential entry numbering race condition under concurrent connections without `BEGIN IMMEDIATE`.
- Long-term SQLite performance without `WAL` mode and composite indexes on `(fiscal_year_id, status, entry_date)` and `(tiers_id)`.

### Regulatory Questions Requiring Qualified Algerian Accounting Review
1. **Décret exécutif n° 09-110 compliance scope:** Exact technical/cryptographic expectations for entry sealing, sequential gapless numbering per journal vs per exercise, and fiscal inspection export format (e.g., FEC-equivalent or DGI inspection extract).
2. **G50 / Loi de finances 2024+:** Whether `447` / TAP residual regularization lines should remain configurable and how *droit de timbre*, *IRG/salaires*, *IBS acomptes*, and *TVA 19% vs 9%* (and VAT *prorata* / non-deductible rules) must be structured for real Algerian SMEs.
3. **SCF Simplified vs Standard Presentation:** Whether Phase 2 should implement full SCF 5-statement set (Bilan, TCR, TFT méthode directe/indirecte, Tableau de variation des capitaux propres, Annexe) plus *Système de comptabilité financière simplifiée* (très petites entreprises).
4. **Appropriation of Result (`120`/`129`) vs Opening Carryforward:** Standard PC Compta / SCF practice for separating unappropriated prior-year `120/129` on `N+1` Bilan until AGO resolution (`110`/`106`/`457`).
