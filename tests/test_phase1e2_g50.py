"""G50 period isolation, exact carryforward and report snapshots."""

import os
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from app.accounting_engine import AccountingEngine
from app.context import ContextError
from app.database import AccountingValidationError, Database
from app.i18n import fmt_amount, tr
from app.money import ZERO


def company(db, code):
    cid = db.create_company(code, f"Synthetic {code}")
    db.seed_scf_accounts(cid)
    db.seed_default_journals(cid)
    return cid


@pytest.fixture
def books(tmp_path):
    db = Database(tmp_path / "g50.db")
    try:
        cid = company(db, "G50")
        fy = db.create_fiscal_year(cid, "FY26", "2026-01-01", "2026-12-31")
        yield db, AccountingEngine(db), cid, fy
    finally:
        db.close()


def post(db, fy, day, debit, credit, amount, journal="OD", status="validated"):
    cid = db.get_fiscal_year(fy)["company_id"]
    jid = next(j["id"] for j in db.get_journals(cid) if j["code"] == journal)
    return db.save_entry(cid, fy, jid, day, "G50", "Synthetic posting", [
        {"account_code": debit, "debit": amount, "credit": 0},
        {"account_code": credit, "debit": 0, "credit": amount},
    ], status=status)


def test_exact_carryforward_and_annual_flows(books):
    db, engine, _, fy = books
    post(db, fy, "2026-01-01", "44567", "512", "10.01", "AN")
    post(db, fy, "2026-01-02", "44562", "512", "0.09")
    post(db, fy, "2026-02-28", "44566", "512", "0.20")
    post(db, fy, "2026-04-01", "512", "4457", "8.35")
    post(db, fy, "2026-04-30", "44566", "512", "0.05")
    post(db, fy, "2026-05-01", "512", "4457", "2.00")
    post(db, fy, "2026-06-01", "512", "4457", "3.01")
    for code in ("442", "444", "447"):
        post(db, fy, "2026-06-30", "512", code, "0.01")
    post(db, fy, "2026-12-31", "44566", "512", "0.07")

    annual = engine.get_g50_summary(fy)
    rows, totals = annual["rows"], annual["totals"]
    assert rows[0]["tva_precompte_in"] == Decimal("10.01")
    assert [r["tva_credit_out"] for r in rows[:5]] == [
        Decimal("10.10"), Decimal("10.30"), Decimal("10.30"), Decimal("2.00"), ZERO
    ]
    assert rows[4]["tva_net_payable"] == ZERO
    assert totals == {
        "tva_collected": Decimal("13.36"), "tva_ded_immo": Decimal("0.09"),
        "tva_ded_goods": Decimal("0.32"), "tva_net_payable": Decimal("3.01"),
        "irg_salaires": Decimal("0.01"), "ibs": Decimal("0.01"), "other_taxes": Decimal("0.01"),
        "total_due": Decimal("3.04"), "ending_credit": Decimal("0.07"),
    }
    assert totals["ending_credit"] == rows[-1]["tva_credit_out"]
    assert [r["month"] for r in rows] == list(range(1, 13))
    movements = totals.keys() - {"ending_credit"}
    for key in movements:
        assert totals[key] == sum((r[key] for r in rows), ZERO)
    for i, row in enumerate(rows):
        report = engine.get_g50_summary(fy, row["month"])
        assert report["rows"] == [row]
        assert report["totals"]["ending_credit"] == row["tva_credit_out"]
        if i:
            assert row["tva_precompte_in"] == rows[i - 1]["tva_credit_out"]
        for key in movements:
            assert report["totals"][key] == row[key]


def test_opening_adjustments_only_apply_in_posting_period(books):
    db, engine, cid, fy = books
    post(db, fy, "2026-01-01", "44567", "512", "5.00", "AN")
    post(db, fy, "2026-01-02", "512", "4457", "1.00")
    jan = engine.get_g50_summary(fy, 1)
    opening = post(db, fy, "2026-03-01", "44567", "512", "3.27", "AN")
    db.reverse_entry(cid, fy, opening, "2026-05-01", "Cancel March adjustment")
    assert jan == engine.get_g50_summary(fy, 1)
    assert jan["totals"]["ending_credit"] == Decimal("4.00")
    rows = engine.get_g50_summary(fy)["rows"]
    assert [r["tva_precompte_in"] for r in rows[:5]] == [
        Decimal("5.00"), Decimal("4.00"), Decimal("7.27"), Decimal("7.27"), Decimal("4.00")
    ]
    assert rows[-1]["tva_credit_out"] == Decimal("4.00")


def test_signed_vat_reversals_stay_in_their_periods(books):
    db, engine, cid, fy = books
    sale = post(db, fy, "2026-01-01", "512", "4457", "12.34")
    purchase = post(db, fy, "2026-01-02", "44566", "512", "2.31")
    jan = engine.get_g50_summary(fy, 1)
    db.reverse_entry(cid, fy, sale, "2026-02-01", "Cancel sale")
    db.reverse_entry(cid, fy, purchase, "2026-03-31", "Cancel purchase")
    assert jan == engine.get_g50_summary(fy, 1)
    assert jan["totals"]["tva_net_payable"] == Decimal("10.03")
    rows = engine.get_g50_summary(fy)["rows"]
    assert rows[1]["tva_collected"] == Decimal("-12.34")
    assert rows[1]["tva_credit_out"] == Decimal("12.34")
    assert rows[2]["tva_ded_goods"] == Decimal("-2.31")
    assert rows[2]["tva_credit_out"] == Decimal("10.03")


def test_empty_missing_drafts_and_unrelated_books(books):
    db, engine, cid, fy = books
    with pytest.raises(ContextError, match="err_context"):
        engine.get_g50_summary(-1, 1)
    empty = engine.get_g50_summary(fy)
    assert len(empty["rows"]) == 12
    assert all(value == ZERO for value in empty["totals"].values())
    post(db, fy, "2026-01-01", "44567", "512", 900, "AN", "draft")
    post(db, fy, "2026-01-02", "512", "4457", 500, status="draft")
    for other in (cid, company(db, "OTHER")):
        unrelated = db.create_fiscal_year(other, "Other", "2026-01-01", "2026-12-31")
        post(db, unrelated, "2026-01-01", "44567", "512", 800, "AN")
        post(db, unrelated, "2026-02-02", "44566", "512", 100)
    assert engine.get_g50_summary(fy) == empty


@pytest.mark.parametrize("month", [0, -1, 13, True, False, "1", 1.0, Decimal("1")])
def test_invalid_month(books, month):
    _, engine, _, fy = books
    with pytest.raises(AccountingValidationError, match="G50 month"):
        engine.get_g50_summary(fy, month)


def test_partial_year_crosses_december_and_includes_leap_day(books):
    db, engine, cid, _ = books
    fy = db.create_fiscal_year(cid, "Partial", "2027-12-19", "2028-03-04")
    post(db, fy, "2027-12-19", "44566", "512", "4.23")
    post(db, fy, "2028-02-29", "512", "4457", "3.23")
    post(db, fy, "2028-03-04", "512", "4457", "1.01")
    annual = engine.get_g50_summary(fy)
    assert [r["period"] for r in annual["rows"]] == ["2027-12", "2028-01", "2028-02", "2028-03"]
    assert engine.get_g50_summary(fy, 1)["totals"]["ending_credit"] == Decimal("4.23")
    assert engine.get_g50_summary(fy, 2)["totals"]["ending_credit"] == Decimal("1.00")
    assert annual["totals"]["tva_net_payable"] == Decimal("0.01")
    assert annual["totals"]["ending_credit"] == engine.get_g50_summary(fy, 3)["totals"]["ending_credit"] == ZERO
    with pytest.raises(AccountingValidationError, match="exactly once"):
        engine.get_g50_summary(fy, 4)


def test_repeated_months_are_distinct_and_cannot_be_selected_by_number(books):
    db, engine, cid, _ = books
    fy = db.create_fiscal_year(cid, "Long", "2027-03-10", "2028-03-09")
    post(db, fy, "2027-03-10", "44566", "512", "7.00")
    post(db, fy, "2028-03-09", "512", "4457", "8.00")
    rows = engine.get_g50_summary(fy)["rows"]
    assert len(rows) == 13
    assert (rows[0]["period"], rows[-1]["period"]) == ("2027-03", "2028-03")
    assert rows[0]["tva_credit_out"] == Decimal("7.00")
    assert engine.get_g50_summary(fy, 2)["rows"] == [rows[-2]]
    assert rows[-1]["tva_net_payable"] == Decimal("1.00")
    with pytest.raises(AccountingValidationError, match="exactly once"):
        engine.get_g50_summary(fy, 3)


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
@pytest.mark.parametrize("month, closing, payable", [(1, "9.12", "0.00"), (0, "1.23", "0.88")])
def test_display_and_exports_share_snapshot(books, qapp, tmp_path, monkeypatch, lang, month, closing, payable):
    from app.ui import statements_view as ui

    db, engine, cid, fy = books
    post(db, fy, "2026-01-01", "44567", "512", "3.00", "AN")
    post(db, fy, "2026-01-02", "44566", "512", "6.12")
    post(db, fy, "2026-02-01", "512", "4457", "10.00")
    post(db, fy, "2026-12-31", "44562", "512", "1.23")
    view = ui.G50View(db, engine)
    view.set_context(cid, fy, lang)
    view.month_combo.setCurrentIndex(month)
    table = view.table
    headers = [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())]
    assert headers[4:7] == [tr(k, lang) for k in ("g50_tva_precompte", "g50_tva_net", "g50_tva_credit_out")]
    assert all(not h.startswith("g50_") for h in headers)
    displayed = [[table.item(r, c).text() for c in range(len(headers))] for r in range(table.rowCount())]
    assert len(displayed) == (2 if month else 13)
    assert displayed[0][4:7] == [fmt_amount(Decimal(x)) for x in ("3.00", "0.00", "9.12")]
    assert displayed[-1][4:7] == ["", fmt_amount(Decimal(payable)), fmt_amount(Decimal(closing))]
    assert displayed[-1][-1] == fmt_amount(Decimal(payable))

    # Exports must represent the visible report, even if the ledger has changed.
    post(db, fy, "2026-01-03", "44566", "512", "100.00")
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda _, title, name, ext: (str(tmp_path / name), ""))
    monkeypatch.setattr(ui.QMessageBox, "information", lambda *args: None)
    pdf = {}
    render = ui.export_html_to_pdf

    def capture(path, title, subtitle, columns, rows, **kwargs):
        pdf.update(title=title, subtitle=subtitle, columns=columns, rows=rows, lang=kwargs["lang"])
        return render(path, title, subtitle, columns, rows, **kwargs)

    monkeypatch.setattr(ui, "export_html_to_pdf", capture)
    view._export_pdf()
    view._export_excel()
    assert (tmp_path / "g50_tva.pdf").read_bytes().startswith(b"%PDF")
    assert pdf["lang"] == lang and pdf["title"] == tr("nav_g50", lang)
    assert pdf["columns"] == headers and pdf["rows"] == displayed
    assert "Synthetic G50" in pdf["subtitle"] and "FY26" in pdf["subtitle"]
    assert "2026-01-01 – 2026-12-31" in pdf["subtitle"]
    assert ("2026-01" if month else tr("full_year", lang)) == view.month_combo.currentText()
    assert pdf["subtitle"].split(" · ")[1].strip("\u2066\u2069") == view.month_combo.currentText()

    wb = load_workbook(tmp_path / "g50_tva.xlsx")
    try:
        ws = wb.active
        assert ws.sheet_view.rightToLeft == (lang == "ar")
        assert ws["A2"].value == pdf["subtitle"]
        assert [cell.value for cell in ws[4]] == headers
        excel_rows = [
            [row[0], *("" if v is None else fmt_amount(Decimal(str(v))) for v in row[1:])]
            for row in ws.iter_rows(min_row=5, values_only=True)
        ]
        assert excel_rows == displayed
    finally:
        wb.close()
        view.close()


def test_period_options_and_missing_context_clear_stale_results(books, qapp, monkeypatch):
    from app.ui import statements_view as ui

    db, engine, cid, fy = books
    view = ui.G50View(db, engine)
    view.set_context(cid, fy, "en")
    view.month_combo.setCurrentIndex(3)
    assert view.table.item(1, 6).text() == fmt_amount(ZERO)
    long_year = db.create_fiscal_year(cid, "Long", "2027-03-10", "2028-03-09")
    view.set_context(cid, long_year, "fr")
    assert view.month_combo.currentData() is None
    assert view.month_combo.findData(3) == -1
    assert view.table.item(0, 0).text() == "2027-03"
    assert view.table.item(12, 0).text() == "2028-03"
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda *args: pytest.fail("stale export"))
    for context in ((cid, 0), (cid, -1), (cid + 1, fy)):
        view.set_context(*context, "en")
        assert view.table.rowCount() == 0
        assert not view.xls_btn.isEnabled() and not view.pdf_btn.isEnabled()
        view._export_excel()
        view._export_pdf()
    view.close()
