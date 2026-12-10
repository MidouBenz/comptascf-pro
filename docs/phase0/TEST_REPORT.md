# Test Baseline Report — ComptaSCF Pro (Phase 0)

**Baseline Commit:** `9deb22e07f8cee94ff50259b013b94b7dbe2c88f`  
**Test Execution Date:** 2026-12-10  
**Raw Log:** `docs/phase0/logs/pytest_baseline.log`

---

## 1. Test Environment

- **OS:** Windows
- **Python:** 3.12.0 (`.venv\Scripts\python.exe`)
- **Pytest:** 9.2.0
- **PySide6:** 6.12.1 (headless GUI tests run via `QT_QPA_PLATFORM=offscreen`)
- **openpyxl:** 3.1.5
- **Database Isolation:** All tests execute against `pytest`'s `tmp_path` temporary SQLite databases. Live database `data/compta_scf.db` was **never** touched or modified.

---

## 2. Reproduction Command

```powershell
cd C:\Users\pc\.gemini\antigravity\scratch\compta_scf
.\.venv\Scripts\python.exe -m pytest -v -rx
```

---

## 3. Execution Summary

| Metric | Count | Notes |
| :--- | ---: | :--- |
| **Total Tests Collected** | **24** | 9 baseline tests + 15 Phase 0 diagnostic tests |
| **Passed** | **9** | All existing tests in `tests/test_accounting_engine.py` |
| **Expected Failures (`XFAIL`)** | **15** | Strict `xfail` tests reproducing confirmed defects in `tests/test_phase0_diagnostics.py` |
| **Failed** | **0** | |
| **Skipped** | **0** | |

---

## 4. Detailed Results

### 4.1 Baseline Suite (`tests/test_accounting_engine.py`) — 9 Passed
1. `test_demo_seed_and_scf_classes` — **PASSED**
2. `test_double_entry_validations` — **PASSED**
3. `test_trial_balance_and_bilan_equilibrium` — **PASSED**
4. `test_tcr_and_grand_livre` — **PASSED**
5. `test_g50_vat_and_payroll_taxes` — **PASSED**
6. `test_close_fiscal_year_rollover` — **PASSED**
7. `test_exporters` — **PASSED**
8. `test_gui_main_window_navigation_and_i18n` — **PASSED**
9. `test_excel_templates_and_importers` — **PASSED**

### 4.2 Phase 0 Diagnostic & Defect-Reproduction Suite (`tests/test_phase0_diagnostics.py`) — 15 XFAIL
Each test asserts the **expected** compliant behavior under `@pytest.mark.xfail(strict=True, ...)` so that baseline defects fail deterministically without concealing issues or weakening assertions:

1. `test_iss001_validated_entry_immutable` — **XFAIL** (`ISS-001`)
2. `test_iss002_audit_trail_exists` — **XFAIL** (`ISS-002`)
3. `test_iss003_backup_and_restore_supported` — **XFAIL** (`ISS-003`)
4. `test_iss004_year_closing_preserves_tiers_balances` — **XFAIL** (`ISS-004`)
5. `test_iss005_g50_monthly_ending_credit_isolated` — **XFAIL** (`ISS-005`)
6. `test_iss006_excel_import_is_atomic` — **XFAIL** (`ISS-006`)
7. `test_iss007_duplicate_excel_import_rejected` — **XFAIL** (`ISS-007`)
8. `test_iss008_invalid_calendar_date_rejected` — **XFAIL** (`ISS-008`)
9. `test_iss009_invalid_entry_status_rejected` — **XFAIL** (`ISS-009`)
10. `test_iss010_monetary_storage_uses_exact_decimal_or_centimes` — **XFAIL** (`ISS-010`)
11. `test_iss011_bilan_handles_all_scf_balance_sheet_classes` — **XFAIL** (`ISS-011`)
12. `test_iss012_cascade_deletion_protected_for_posted_data` — **XFAIL** (`ISS-012`)
13. `test_add01_prevent_downgrading_posted_account_to_summary` — **XFAIL** (`ADD-01`)
14. `test_add03_cross_company_entry_update_rejected` — **XFAIL** (`ADD-03`)
15. `test_add05_tiers_required_enforced` — **XFAIL** (`ADD-05`)

---

## 5. Environment Limitations Noted
- GUI tests run with `QT_QPA_PLATFORM=offscreen` inside pytest; visual pixel layout requires interactive or grabbed-window inspection (`QWidget.grab()`).
- PDF export (`exporters.py`) requires a `QApplication` instance in memory.
- No concurrency stress testing or multi-100k-line performance benchmarks were run in Phase 0.
