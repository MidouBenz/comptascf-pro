# Project Development Roadmap — ComptaSCF Pro

**Baseline:** `9deb22e07f8cee94ff50259b013b94b7dbe2c88f` (`phase0-baseline`)  
**Scope:** Phases 1A through 8 (Commercial Release)

---

## Dependency Graph

```
Phase 0 (Baseline Audit)
   └──> Phase 1A (DB Integrity & Monetary Precision)
           ├──> Phase 1B (Entry Lifecycle & Audit Trail)
           │       ├──> Phase 1C (Backup & Restoration)
           │       ├──> Phase 1D (Fiscal Year Closing & AN)
           │       └──> Phase 1E (Import Atomicity, Validation & Calculation Fixes)
           │               └──> Phase 2 (SCF & Regulatory Compliance)
           │                       ├──> Phase 3 (Professional Accounting Features)
           │                       └──> Phase 4 (Algerian Tax Engine)
           │                               └──> Phase 5 (UI/UX Modernization)
           │                                       └──> Phase 6 (Intelligent Automation)
           │                                               └──> Phase 7 (QA & Pilot Testing)
           │                                                       └──> Phase 8 (Commercial Release)
```

---

## Phase 1A: Database Integrity & Monetary Precision
- **Dependencies:** Phase 0 approval.
- **Deliverables:**
  - Versioned SQLite migration system (`schema_migrations`), `WAL` mode, `BEGIN IMMEDIATE` transaction wrapper.
  - Monetary migration from `REAL`/`float` to `INTEGER` centimes + Python `Decimal` (`ROUND_HALF_UP`) money utilities (`ISS-010`).
  - `ON DELETE RESTRICT` on companies/fiscal years/entries/accounts/tiers (`ISS-012`), soft archive flag, composite FKs (`ADD-01`, `ADD-03`), `CHECK` constraints (`ISS-009`), strict ISO date validation (`ISS-008`).
- **Risks:** Migrating existing `.db` files with `REAL` amounts without rounding mismatch.
- **Test Requirements:** Migration unit tests on copy of sample DBs; `ISS-008`, `ISS-009`, `ISS-010`, `ISS-012`, `ADD-01`, `ADD-03` tests passing without `xfail`.
- **Acceptance Criteria:** Zero `REAL` columns for monetary values; `delete_company` blocked when posted/closed data exists; all integrity constraints enforced at both Python & SQLite levels.

## Phase 1B: Accounting Entry Lifecycle & Audit Trail
- **Dependencies:** Phase 1A.
- **Deliverables:**
  - Immutable `validated` entries (`ISS-001`) enforced in Python + SQLite triggers; reversal (`contre-passation`) voucher generator.
  - Append-only `audit_log` table with SHA-256 hash chain, actor/workstation metadata, before/after JSON snapshots (`ISS-002`).
  - Enforced `is_tiers_required` (`ADD-05`) and consistent `entry_number` re-sequencing on draft journal change (`ADD-04`).
- **Risks:** UX friction if users accidentally post drafts; mitigate with clear Draft vs Post confirmation and 1-click Reversal.
- **Test Requirements:** `ISS-001`, `ISS-002`, `ADD-05` passing; reversal entry equilibrium tests; tamper-detection verification on `audit_log`.
- **Acceptance Criteria:** Validated entries cannot be edited/deleted; every state mutation leaves a verifiable `audit_log` record.

## Phase 1C: Backup & Restoration
- **Dependencies:** Phase 1A, 1B.
- **Deliverables:**
  - Consistent online SQLite backup (`sqlite3.Connection.backup`), ZIP bundle with `manifest.json` + SHA-256 + `PRAGMA integrity_check` (`ISS-003`).
  - Pre-restore automatic safety snapshot & rollback on corrupt archive; scheduled/exit auto-backup option; UI Backup/Restore manager.
- **Risks:** Locked DB handle during restore on Windows; mitigate by closing/reopening `Database` cleanly inside `MainWindow`.
- **Test Requirements:** `ISS-003` passing; corrupted archive rejection; full backup/restore round-trip preserving audit trail.
- **Acceptance Criteria:** 1-click backup and verified restore working in UI without leaving stale connections.

## Phase 1D: Fiscal-Year Closing & Opening Balances
- **Dependencies:** Phase 1A, 1B.
- **Deliverables:**
  - Atomic `close_fiscal_year` (`ADD-07`) carrying forward `(account_code, tiers_id)` balances for all auxiliary accounts (`ISS-004`).
  - Pre-closing checklist (no drafts, trial balance equilibrium check, period date verification) + prior-year `120`/`129` result separation/appropriation helper.
- **Risks:** Rounding differences if unclosed sub-accounts exist; mitigated by Phase 1A exact centimes.
- **Test Requirements:** `ISS-004` passing; multi-year rollover (`N -> N+1 -> N+2`) preserving customer/supplier sub-ledgers.
- **Acceptance Criteria:** Closing is atomic; every customer/supplier balance matches identically between Year `N` closing and Year `N+1` `AN`.

## Phase 1E: Import Integrity, Validation & Calculation Corrections
- **Dependencies:** Phase 1A, 1B.
- **Deliverables:**
  - Atomic batch imports (`BEGIN IMMEDIATE ... COMMIT/ROLLBACK`) for accounts, tiers, and entries (`ISS-006`).
  - `import_batches` SHA-256 + voucher duplicate detection (`ISS-007`).
  - Fix `get_g50_summary` month filter `ending_credit` isolation (`ISS-005`), Grand Livre range precision (`ADD-06`), and complete SCF Bilan/TCR prefix mapping (`ISS-011`).
- **Risks:** Breaking user workflows if strict duplicate check blocks intentional corrections; provide clear duplicate error with batch reference.
- **Test Requirements:** `ISS-005`, `ISS-006`, `ISS-007`, `ISS-011` passing; Excel formula-injection sanitization tests (`ADD-10`).
- **Acceptance Criteria:** Zero partial commits on failed imports; duplicate imports blocked; Bilan balanced across all SCF classes `1–5`.

## Phase 2: SCF & Regulatory Compliance
- **Dependencies:** Phase 1A–1E + Qualified Algerian Accountant review.
- **Deliverables:** Full official SCF nomenclature (Arrêté 26/07/2008), `N` and `N-1` comparative Bilan & TCR, Tableau des Flux de Trésorerie (TFT), Tableau de Variation des Capitaux Propres (TVCP), Notes/Annexes templates, Décret 09-110 inspection export & documentation pack.
- **Risks:** Misinterpreting SCF subtotal rules; mitigated by CPA sign-off on test datasets.
- **Test Requirements:** Golden-dataset tests verified against published SCF cases.
- **Acceptance Criteria:** Professional accountant sign-off on all 5 SCF financial statements.

## Phase 3: Professional Accounting Features
- **Dependencies:** Phase 2.
- **Deliverables:** Auxiliary General Ledger & Trial Balance by Tiers (`411`/`401`), Lettrage (account reconciliation & aging balance), Rapprochement bancaire (bank reconciliation), Immobilisations & Amortissements (fixed assets & depreciation schedule), Centres de coûts / analytique (optional), Multi-user roles & local authentication.
- **Risks:** Scope creep; deliver sequentially (Lettrage -> Bank Recon -> Fixed Assets -> RBAC).
- **Test Requirements:** Reconciliation invariants, depreciation schedule to `28x`/`681` voucher generation tests.
- **Acceptance Criteria:** End-to-end monthly close workflow matching PC Compta core workflows.

## Phase 4: Algerian Tax Engine
- **Dependencies:** Phase 2, Phase 3 + Tax specialist review.
- **Deliverables:** Full G50 engine (TVA 19%/9%, prorata, précompte, IRG barème salaires, IBS acomptes, timbre fiscal, LF 2024+ compliant), Liasse Fiscale (G4/Bilan fiscal), *État 104* (clients turnover), DGI/Jibayatic compatible export formats.
- **Risks:** Annual Loi de Finances rule changes; externalize tax rates/rules into versioned year-effective tables.
- **Test Requirements:** Parametric Finance-Law tax test vectors per fiscal year.
- **Acceptance Criteria:** Tax calculations match reference manual G50 & État 104 filings.

## Phase 5: UI/UX Modernization
- **Dependencies:** Phase 3, Phase 4.
- **Deliverables:** Keyboard-first fast voucher entry (PC Compta productivity parity: F-keys, Enter-to-next-cell, inline account/tiers search popup, entry templates/abonnements), decoupled PDF engine, responsive high-DPI polish, multi-tab workspace.
- **Risks:** Keyboard focus regressions in Qt tables; mitigate with automated Qt widget focus/keystroke tests.
- **Test Requirements:** `QT_QPA_PLATFORM=offscreen` UI interaction tests + visual screenshot checks.
- **Acceptance Criteria:** Full voucher entry without mouse; sub-100ms UI responsiveness on 50k+ lines.

## Phase 6: Intelligent Automation
- **Dependencies:** Phase 3, Phase 4, Phase 5.
- **Deliverables:** Smart OCR/PDF invoice extraction, AI-assisted SCF account & VAT suggestion with human confirmation (never auto-posting without review), bank statement CSV/OFX auto-matching, anomaly detection (duplicate invoices, unbalanced VAT ratios).
- **Risks:** Incorrect automated classification; mitigate with mandatory human-in-the-loop Draft staging and confidence scores.
- **Test Requirements:** Precision/recall evaluation on synthetic Algerian invoices + strict Draft-only guardrails.
- **Acceptance Criteria:** Automation produces Draft vouchers only; zero unreviewed postings.

## Phase 7: Quality Assurance & Pilot Testing
- **Dependencies:** Phase 5, Phase 6.
- **Deliverables:** 100k+ line performance benchmarks, fuzz/property-based accounting invariant tests, security/tamper audit, pilot deployment with 3–5 Algerian accounting cabinets/SMEs, defect triage.
- **Risks:** Real-world legacy PC Compta data edge cases; build dedicated migration/import validator.
- **Test Requirements:** Zero critical/high defects; full regression suite + pilot UAT sign-off.
- **Acceptance Criteria:** Signed pilot acceptance from accounting professionals.

## Phase 8: Commercial Release
- **Dependencies:** Phase 7.
- **Deliverables:** Signed Windows installer (PyInstaller/Inno Setup), offline/online license management, user manuals (AR/FR), upgrade/migration runner, support & telemetry opt-in diagnostics.
- **Risks:** Antivirus false positives on unsigned binaries; use EV/authenticode code signing.
- **Test Requirements:** Clean VM install/upgrade/uninstall & backup-restore smoke tests.
- **Acceptance Criteria:** Reproducible release build pipeline + published v1.0.0 release checklist.
