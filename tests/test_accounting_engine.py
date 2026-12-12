"""Comprehensive test suite for ComptaSCF Pro."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from app.accounting_engine import AccountingEngine
from app.database import AccountingValidationError, Database
from app.importers import (
    generate_accounts_template,
    generate_entries_template,
    generate_tiers_template,
    import_accounts_from_excel,
    import_entries_from_excel,
    import_tiers_from_excel,
)


@pytest.fixture(scope="session")
def qapp():
    # Only the GUI-dependent tests require Qt. Core tests run without it.
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def db_engine(tmp_path: Path):
    db = Database(tmp_path / "test_compta.db")
    cid, fy_id = db.ensure_initial_data()
    engine = AccountingEngine(db)
    yield db, engine, cid, fy_id
    db.close()


def test_demo_seed_and_scf_classes(db_engine):
    db, _eng, cid, _fy_id = db_engine
    accounts = db.get_accounts(cid)
    classes = {a["class_num"] for a in accounts}
    assert classes == {1, 2, 3, 4, 5, 6, 7}
    assert len(db.get_journals(cid)) >= 7
    assert len(db.get_tiers(cid)) >= 4


def test_double_entry_validations(db_engine):
    db, _eng, cid, fy_id = db_engine
    journals = {j["code"]: j["id"] for j in db.get_journals(cid)}

    # Unbalanced entry rejected
    with pytest.raises(AccountingValidationError, match="err_unbalanced"):
        db.save_entry(
            cid,
            fy_id,
            journals["OD"],
            "2026-04-01",
            "REF-1",
            "Bad entry",
            [
                {"account_code": "530", "debit": 1000.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 900.0},
            ],
        )

    # Summary account rejected
    with pytest.raises(AccountingValidationError, match="err_account_invalid"):
        db.save_entry(
            cid,
            fy_id,
            journals["OD"],
            "2026-04-01",
            "REF-2",
            "Summary account",
            [
                {"account_code": "10", "debit": 1000.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 1000.0},
            ],
        )

    # Out of fiscal year range rejected
    with pytest.raises(AccountingValidationError, match="err_date_range"):
        db.save_entry(
            cid,
            fy_id,
            journals["OD"],
            "2025-12-31",
            "REF-3",
            "Wrong year",
            [
                {"account_code": "530", "debit": 100.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 100.0},
            ],
        )


def test_trial_balance_and_bilan_equilibrium(db_engine):
    _db, engine, cid, fy_id = db_engine
    tb = engine.get_trial_balance(cid, fy_id)
    t = tb["totals"]
    assert abs(t["opening_debit"] - t["opening_credit"]) < 0.01
    assert abs(t["period_debit"] - t["period_credit"]) < 0.01
    assert abs(t["closing_debit"] - t["closing_credit"]) < 0.01

    bilan = engine.get_bilan(fy_id)
    assert bilan["balanced"] is True
    assert abs(bilan["total_actif_net"] - bilan["total_passif"]) < 0.01


def test_tcr_and_grand_livre(db_engine):
    _db, engine, cid, fy_id = db_engine
    tcr = engine.get_tcr(fy_id)
    assert abs(tcr["net_result"] - (tcr["total_produits"] - tcr["total_charges"])) < 0.01
    # Demo data: sales 700,000 + 250,000 = 950,000
    assert tcr["total_produits"] == pytest.approx(950000.0, abs=0.01)

    gl = engine.get_grand_livre(cid, fy_id, from_account="512", to_account="512")
    assert len(gl) == 1
    assert gl[0]["account_code"] == "512"
    assert len(gl[0]["lines"]) >= 3


def test_g50_vat_and_payroll_taxes(db_engine):
    _db, engine, _cid, fy_id = db_engine
    g50 = engine.get_g50_summary(fy_id)
    rows_by_m = {r["month"]: r for r in g50["rows"]}
    # Jan: 57,000 deductible on immo -> VAT credit 57,000
    assert rows_by_m[1]["tva_ded_immo"] == pytest.approx(57000.0)
    assert rows_by_m[1]["tva_credit_out"] == pytest.approx(57000.0)
    # Feb: 133,000 collected - (76,000 + 5,700) ded - 57,000 precompte = -5,700 credit
    assert rows_by_m[2]["tva_collected"] == pytest.approx(133000.0)
    assert rows_by_m[2]["tva_credit_out"] == pytest.approx(5700.0)
    # Mar: 47,500 collected - 5,700 precompte = 41,800 VAT payable + 18,500 IRG = 60,300
    assert rows_by_m[3]["tva_net_payable"] == pytest.approx(41800.0)
    assert rows_by_m[3]["irg_salaires"] == pytest.approx(18500.0)
    assert rows_by_m[3]["total_due"] == pytest.approx(60300.0)


def test_close_fiscal_year_rollover(db_engine):
    db, engine, cid, fy_id = db_engine
    tcr_2026 = engine.get_tcr(fy_id)
    next_fy_id = engine.close_fiscal_year(cid, fy_id)

    old_fy = db.get_fiscal_year(fy_id)
    assert old_fy["is_closed"] == 1

    # Cannot post into closed year
    journals = {j["code"]: j["id"] for j in db.get_journals(cid)}
    with pytest.raises(AccountingValidationError, match="err_closed_year"):
        db.save_entry(
            cid,
            fy_id,
            journals["OD"],
            "2026-06-01",
            "X",
            "Blocked",
            [
                {"account_code": "530", "debit": 100.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 100.0},
            ],
        )

    # Next year should be balanced and carry net income in 120/129
    tb_2027 = engine.get_trial_balance(cid, next_fy_id)
    assert abs(tb_2027["totals"]["opening_debit"] - tb_2027["totals"]["opening_credit"]) < 0.01
    bilan_2027 = engine.get_bilan(next_fy_id)
    assert bilan_2027["balanced"] is True
    # Check 120 or 129 exists in opening rows
    codes_2027 = {r["account_code"]: r for r in tb_2027["rows"]}
    expected_code = "120" if tcr_2026["net_result"] > 0 else "129"
    assert expected_code in codes_2027


def test_exporters(qapp, tmp_path: Path):
    from app.exporters import export_html_to_pdf, export_table_to_excel
    xlsx_path = export_table_to_excel(
        tmp_path / "out.xlsx",
        "Test",
        ["Header 1", "Header 2"],
        ["Code", "Amount"],
        [["512", 1250.5]],
        numeric_cols={1},
        rtl=True,
    )
    assert xlsx_path.exists() and xlsx_path.stat().st_size > 0

    pdf_path = export_html_to_pdf(
        tmp_path / "out.pdf",
        "تقرير اختبار",
        "Test Subtitle",
        ["الحساب", "المبلغ"],
        [["512", "1 250.50"]],
        lang="ar",
        numeric_cols={1},
    )
    assert pdf_path.exists() and pdf_path.stat().st_size > 0


def test_gui_main_window_navigation_and_i18n(qapp, tmp_path: Path):
    from app.ui.main_window import MainWindow
    db = Database(tmp_path / "gui.db")
    win = MainWindow(db)
    for theme in ("light", "dark"):
        win._apply_theme(theme)
        for lang in ("ar", "fr", "en"):
            win._apply_language(lang)
            for route in ("dashboard", "dossiers", "accounts", "tiers", "entries", "journals", "ledger", "balance", "bilan", "tcr", "g50"):
                win.navigate(route)
    win.close()
    db.close()


def test_excel_templates_and_importers(qapp, db_engine, tmp_path: Path):
    from app.ui.import_dialog import ExcelImportDialog
    db, _engine, cid, fy_id = db_engine

    # 1. Accounts template + import
    acc_tpl = generate_accounts_template(tmp_path / "tpl_accounts.xlsx")
    assert acc_tpl.exists()
    acc_count, acc_errs = import_accounts_from_excel(db, cid, acc_tpl)
    assert acc_errs == []
    assert acc_count == 3
    assert db.get_account(cid, "401001") is not None

    # 2. Tiers template + import
    tiers_tpl = generate_tiers_template(tmp_path / "tpl_tiers.xlsx")
    assert tiers_tpl.exists()
    t_count, t_errs = import_tiers_from_excel(db, cid, tiers_tpl)
    assert t_errs == []
    assert t_count == 2
    assert any(t["code"] == "F-SONELGAZ" for t in db.get_tiers(cid))

    # 3. Entries template + import
    ent_tpl = generate_entries_template(tmp_path / "tpl_entries.xlsx")
    assert ent_tpl.exists()

    # Preview all templates before the journal batch has been committed.
    for mode in ("accounts", "tiers", "entries"):
        dlg = ExcelImportDialog(db, cid, fy_id, mode=mode, lang="ar")
        dlg.selected_path = str(acc_tpl if mode == "accounts" else (tiers_tpl if mode == "tiers" else ent_tpl))
        dlg._reload_preview()
        assert dlg.import_btn.isEnabled() is True
        dlg.close()

    e_count, e_errs = import_entries_from_excel(db, cid, fy_id, ent_tpl)
    assert e_errs == []
    assert e_count == 1

    # 4. Unbalanced Excel entry is rejected cleanly
    from openpyxl import Workbook

    bad_xlsx = tmp_path / "bad_entries.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["account_code", "label", "debit", "credit"])
    ws.append(["607", "Elec", 1000.0, 0.0])
    ws.append(["401", "Sonelgaz", 0.0, 900.0])
    wb.save(bad_xlsx)
    bad_count, bad_errs = import_entries_from_excel(db, cid, fy_id, bad_xlsx, default_journal="AC")
    assert bad_count == 0
    assert len(bad_errs) == 1 and "unbalanced" in bad_errs[0].lower()
