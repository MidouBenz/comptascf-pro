# Regulatory Requirements Matrix — Algeria (Phase 0 Preliminary Inventory)

**Disclaimer:** This matrix documents statutory and regulatory references identified during Phase 0 for planning purposes. **No legal compliance is claimed**; all requirements must be reviewed and signed off by qualified Algerian accounting professionals (*Experts-Comptables / Commissaires aux Comptes*) prior to commercial release.

---

## Requirements Matrix

| Req ID | Domain | Authoritative Source & Publication Date | Key Obligation | Applicability to ComptaSCF Pro | Baseline Verification Status | Affected Modules |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `REG-01` | SCF Framework & Principles | **Loi n° 07-11** du 25 novembre 2007 portant Système Comptable Financier (effective 1 Jan 2010) | Accrual accounting, double-entry integrity, true & fair view (*image fidèle*), mandatory books (Livre-Journal, Grand Livre, Livre d'Inventaire) | Core accounting engine, double-entry validation, ledgers | **Partially Met** (double-entry present; audit/immutability gaps) | `database.py`, `accounting_engine.py` |
| `REG-02` | Conceptual Framework | **Décret exécutif n° 08-156** du 26 mai 2008 | Conceptual framework, qualitative characteristics (intelligibility, relevance, reliability, comparability) | Exact decimal precision, comparative `N`/`N-1` reporting | **Not Met** (float precision; lacks `N-1` columns) | `database.py`, `accounting_engine.py`, `statements_view.py` |
| `REG-03` | SCF Nomenclature & Financial Statements | **Arrêté du 26 juillet 2008** (JO n° 19 du 25 mars 2009) | Mandatory 5 financial statements (Bilan, TCR, TFT, Variation des Capitaux Propres, Annexes) & official SCF chart of accounts (Classes 1–7) | Bilan, TCR, TFT, TVCP, Annexes, full SCF chart | **Not Met** (partial SCF seed; Bilan/TCR incomplete; TFT/TVCP/Annexes missing) | `scf_seed.py`, `accounting_engine.py`, `statements_view.py` |
| `REG-04` | Computerized Accounting Integrity & Audit Trail | **Décret exécutif n° 09-110** du 7 avril 2009 (Art. 24 of Loi 07-11) | Intangibility/immutability of validated entries, reliable audit trail linking vouchers to statements, technical documentation match, automated backups, parameter/update logs, fiscal inspection access | Entry locking, reversal entries, immutable `audit_log`, backup/restore, fiscal export | **Not Met (Critical Gap)** (`ISS-001`, `ISS-002`, `ISS-003`) | `database.py`, `journals_entry_view.py`, `dossiers_view.py` |
| `REG-05` | Statutory Retention Period | **Code de Commerce** (Art. 9–12) & **Loi n° 07-11** | Mandatory retention of accounting books, financial statements, and supporting vouchers for **10 years** from fiscal year closing | Archival, non-deletable closed years, portable long-term backups | **Not Met** (`ISS-012` cascade deletion destroys closed years) | `database.py`, `dossiers_view.py` |
| `REG-06` | Fiscal Year Closing & Opening Continuity | **Loi n° 07-11** & **Arrêté du 26 juillet 2008** | Opening balances of year `N+1` must equal closing balances of year `N` (intangibility of opening balance sheet), including auxiliary third-party detail | Year-end closing & `AN` journal generation | **Defective** (`ISS-004` drops `tiers_id`; `ADD-07` non-atomic) | `accounting_engine.py` |
| `REG-07` | Monthly Tax Return (G50) & Deadlines | **Code des Impôts Directs / Code des TCA** & **Loi de Finances 2024** (Art. 14 & 24 abolishing TAP) | Monthly G50 declaration due by **20th of following month** covering TVA (19% standard / 9% reduced, deductible/collected/précompte), IRG salaires, IBS acomptes, timbre; TAP abolished from 1 Jan 2024 | G50 summary view, VAT calculation, tax account configuration | **Defective / Needs Review** (`ISS-005` ending credit bug; UI/labels need LF 2024+ review) | `accounting_engine.py`, `statements_view.py`, `i18n.py` |

---

## Notes for Professional Review
- Verify exact G50 rubrics required for current Algerian Finance Laws (2024–2026+), including IBS advance installments (*acomptes provisionnels*), IRG categories, and *Jibayatic* e-filing format expectations.
- Confirm whether simplified SCF (*comptabilité de trésorerie / simplifiée*) should be offered as a dossier-level option alongside normal SCF.
