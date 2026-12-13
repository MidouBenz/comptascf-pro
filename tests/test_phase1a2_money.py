"""Phase 1A.2 money contracts and synthetic posting/report regressions."""

from decimal import Decimal, localcontext
import sqlite3

import pytest
from openpyxl import Workbook

from app import money
from app.accounting_engine import AccountingEngine
from app.database import AccountingValidationError, Database
from app.importers import import_entries_from_excel


@pytest.fixture
def books(tmp_path):
    db = Database(tmp_path / "synthetic.db")
    try:
        company = db.create_company("TEST", "Precision tests")
        db.seed_scf_accounts(company)
        db.seed_default_journals(company)
        year = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
        journal = next(j["id"] for j in db.get_journals(company) if j["code"] == "OD")

        def post(debits, credits, **options):
            lines = [{"account_code": "530", "debit": amt} for amt in debits]
            lines.extend({"account_code": "700", "credit": amt} for amt in credits)
            return db.save_entry(company, year, journal, "2026-01-01", "Precision worksheet", "", lines, **options)

        yield db, company, year, post
    finally:
        db.close()


def test_exact_arithmetic_and_explicit_rounding():
    assert str(money.add(0.1, 0.2)) == "0.30"
    assert money.subtract("0.10", Decimal("0.3000")) == Decimal("-0.20")
    assert money.compare("-0.20", 0) == -1
    assert money.compare("42.00", 42) == 0
    assert money.compare("0.01", "-0.01") == 1
    assert money.to_centimes("-1.23000") == -123
    assert money.parse_amount_cell("١ ٢٣٤,٥٠") == Decimal("1234.50")
    assert money.validate_amount("-1.005", round_half_up=True) == Decimal("-1.01")
    assert money.validate_amount("1.005", round_half_up=True) == Decimal("1.01")
    with pytest.raises(money.MoneyError, match="fractional centime"):
        money.validate_amount(0.1 + 0.2)


@pytest.mark.parametrize("value", [
    True, False, None, b"0.01", [], "", "1_0", "1.2.3", "1e", "NaN",
    Decimal("sNaN"), float("inf"), float("-inf"), "1e100000", "1e-100000",
])
def test_invalid_amounts(value):
    with pytest.raises(money.MoneyError):
        money.to_centimes(value)


def test_signed_64_bit_limits_and_decimal_context():
    with localcontext() as ctx:
        ctx.prec = 3
        for cents in (money.MIN_CENTIMES, money.MAX_CENTIMES):
            assert money.to_centimes(money.from_centimes(cents)) == cents
        assert str(money.from_centimes(money.MIN_CENTIMES)) == "-92233720368547758.08"
        assert str(money.from_centimes(money.MAX_CENTIMES)) == "92233720368547758.07"
        with pytest.raises(money.MoneyError):
            money.add("92233720368547758.07", ".01")
        with pytest.raises(money.MoneyError):
            money.subtract("-92233720368547758.08", ".01")
    for cents in (money.MIN_CENTIMES - 1, money.MAX_CENTIMES + 1, True, 1.0):
        with pytest.raises(money.MoneyError):
            money.from_centimes(cents)


def test_exact_balancing_and_atomic_edit(books):
    db, _, year, post = books
    eid = post([0.1, 0.2], [Decimal("0.30")], status="draft")
    before = db.get_entry(eid)
    assert money.to_centimes(before["total_debit"]) == 30
    assert before["total_debit"] == before["total_credit"]
    for debits, credits, error in [
        (["0.301"], ["0.30"], "fractional"),
        ([-1], [-1], "non-negative"),
        (["10000000000000000", "0.01"], ["10000000000000000"], "err_unbalanced"),
        (["50000000000000000"] * 2, ["50000000000000000"] * 2, "64-bit"),
    ]:
        with pytest.raises(AccountingValidationError, match=error):
            post(debits, credits, entry_id=eid)
        assert db.get_entry(eid) == before
        assert not db.conn.in_transaction
    for amounts in (["10000000000000000.01"], ["10000000000000000", "0.01"]):
        post(amounts, amounts, entry_id=eid, status="draft")
        assert db.get_entry(eid)["total_debit"] == Decimal("10000000000000000.01")
    db.validate_entry(eid)
    assert db.get_entry(eid)["status"] == "validated"
    assert len(db.get_entries(year)) == 1


def test_legacy_draft_is_rechecked_without_rewriting(books):
    db, _, year, post = books
    eid = post([1], [1], status="draft")
    with db.conn:
        db.conn.execute("UPDATE entries SET total_debit_centimes=101 WHERE id=?", (eid,))
    with pytest.raises(AccountingValidationError, match="totals"):
        db.validate_entry(eid)
    before = db.get_entry(eid)
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute("UPDATE entry_lines SET debit_centimes=100.1 WHERE entry_id=? AND line_no=1", (eid,))
    # Simulate on-disk corruption to exercise the independent reporting check.
    db.conn.execute("PRAGMA ignore_check_constraints=ON")
    with db.conn:
        db.conn.execute("UPDATE entry_lines SET debit_centimes=100.1 WHERE entry_id=? AND line_no=1", (eid,))
    with pytest.raises(AccountingValidationError, match="line 1.*integer centimes"):
        AccountingEngine(db).get_tcr(year, include_drafts=True)
    with pytest.raises(AccountingValidationError, match="integer centimes"):
        db.validate_entry(eid)
    assert db.conn.execute("SELECT status FROM entries WHERE id=?", (eid,)).fetchone()[0] == "draft"
    with db.conn:
        db.conn.execute("UPDATE entry_lines SET debit_centimes=100 WHERE entry_id=? AND line_no=1", (eid,))
    db.conn.execute("PRAGMA ignore_check_constraints=OFF")
    assert db.get_entry(eid) == before
    assert before["status"] == "draft"


def test_reports_accumulate_centimes_beside_large_balance(books):
    db, company, year, post = books
    post(["10000000000000000"], ["10000000000000000"])
    post(["0.01"] * 101, ["1.01"])
    expected = Decimal("10000000000000001.01")
    engine = AccountingEngine(db)
    with localcontext() as ctx:
        ctx.prec = 6
        ledger = engine.get_grand_livre(company, year, from_account="530", to_account="530")[0]
        assert ledger["lines"][1]["running_balance"] == Decimal("10000000000000000.01")
        assert ledger["lines"][-1]["running_balance"] == ledger["closing_balance"] == expected
        trial = engine.get_trial_balance(company, year)
        assert trial["totals"]["period_debit"] == trial["totals"]["period_credit"] == expected
        sales = next(r for r in trial["rows"] if r["account_code"] == "700")
        assert sales["net_balance"] == Decimal("-10000000000000001.01")
        assert engine.get_tcr(year)["net_result"] == expected
        sheet = engine.get_bilan(year)
        assert sheet["balanced"] and sheet["total_actif_net"] == sheet["total_passif"] == expected

    next_year = engine.close_fiscal_year(company, year)
    opening = engine.get_trial_balance(company, next_year)["totals"]
    assert opening["opening_debit"] == opening["opening_credit"] == expected
    assert db.get_fiscal_year(year)["is_closed"]


def test_demo_results(tmp_path):
    db = Database(tmp_path / "demo.db")
    try:
        company, year = db.ensure_initial_data()
        engine = AccountingEngine(db)
        assert engine.get_tcr(year)["net_result"] == Decimal("202200.00")
        sheet = engine.get_bilan(year)
        assert sheet["total_actif_net"] == sheet["total_passif"] == Decimal("3321200.00")
        totals = engine.get_trial_balance(company, year)["totals"]
        for period, expected in (("opening", "2200000.00"), ("period", "4307000.00"), ("closing", "4069000.00")):
            assert totals[period + "_debit"] == totals[period + "_credit"] == Decimal(expected)
    finally:
        db.close()


def test_excel_does_not_round_before_save(books, tmp_path):
    db, company, year, _ = books
    path = tmp_path / "entry.xlsx"
    wb = Workbook()
    sheet = wb.active
    sheet.append(["account_code", "debit", "credit"])
    sheet.append(["530", "1 234,561", None])
    sheet.append(["700", None, "1 234,56"])
    wb.save(path)
    count, errors = import_entries_from_excel(db, company, year, path)
    assert count == 0 and errors and db.get_entries(year) == []
    sheet["B2"] = "1 234,560"
    wb.save(path)
    count, errors = import_entries_from_excel(db, company, year, path)
    assert count == 0 and errors and db.get_entries(year) == []
    sheet["D1"] = "reference"
    sheet["D2"] = sheet["D3"] = "Precision worksheet"
    wb.save(path)
    assert import_entries_from_excel(db, company, year, path) == (1, [])
    assert money.to_centimes(db.get_entries(year)[0]["total_debit"]) == 123456


def test_journal_editor_preserves_invalid_precision(books, monkeypatch):
    qt = pytest.importorskip("PySide6.QtWidgets")
    from app.ui.journals_entry_view import JournalsEntryView

    db, company, year, _ = books
    qapp = qt.QApplication.instance() or qt.QApplication([])
    view = JournalsEntryView(db)
    try:
        view.set_context(company, year, "en")
        view.lines_table.item(0, 3).setText("1.001")
        assert view.lines_table.item(0, 3).text() == "1.001"
        warnings = []
        monkeypatch.setattr(qt.QMessageBox, "warning", lambda parent, title, msg: warnings.append(msg))
        view._save_entry("draft")
        assert warnings and "fractional" in warnings[0]
        assert db.get_entries(year) == []
    finally:
        view.close()
