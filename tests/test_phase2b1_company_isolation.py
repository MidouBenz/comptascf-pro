"""Phase 2B.1. Synthetic dossiers with colliding codes and different financial facts."""

from contextlib import closing
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256

import pytest
from openpyxl import load_workbook
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

from app.accounting_engine import AccountingEngine
from app.audit import history
from app.backup import BackupService
from app.context import ContextError
from app.database import AccountingValidationError, Database, LinePartyError
from app.excel_rows import ExcelError
from app.i18n import tr
from app.import_batches import commit_batch
from app.importers import import_excel, preview_import
from app.ui.accounts_view import AccountDialog
from app.ui.import_dialog import ExcelImportDialog
from app.ui.main_window import MainWindow
from tests.test_phase1a3_migration import snapshot
from tests.test_phase1e1_import import excel, voucher


def journal(db, company):
    return next(j["id"] for j in db.get_journals(company) if j["code"] == "OD")


def posting(db, company, year, amount, ref, **changes):
    args = dict(company_id=company, fiscal_year_id=year, journal_id=journal(db, company),
                entry_date="2026-01-21", reference=ref, description="Synthetic",
                lines=[dict(account_code="512", debit=amount), dict(account_code="101", credit=amount)])
    return db.save_entry(**{**args, **changes})


@pytest.fixture
def books(tmp_path):
    with closing(Database(tmp_path / "atlas.db")) as db:
        for code, value in (("A", "10.01"), ("B", "99.07")):
            company = db.create_company(code, "Atlas " + code)
            db.seed_scf_accounts(company)
            db.seed_default_journals(company)
            db.upsert_account(company, "512", "", "", "Bank " + code)
            db.create_tiers(company, "P01", "Client " + code)
            year = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
            posting(db, company, year, value, "ref-" + code)
        year = db.create_fiscal_year(1, "2025", "2025-01-01", "2025-12-31")
        posting(db, 1, year, "7.23", "prior", entry_date="2025-02-28")
        yield db, AccountingEngine(db)


def test_financial_isolation(books):
    db, engine = books
    for c, y, ref, value, sales, vat in (
        (1, 1, "ref-A", "10.01", "6.11", "1.09"),
        (2, 2, "ref-B", "99.07", "21.04", "3.87"),
        (1, 3, "prior", "7.23", "1.19", "0.02"),
    ):
        scope = dict(company_id=c)
        gl = engine.get_grand_livre(c, y)
        assert len(gl) == 2 and gl[1]["label_en"] == ("Bank A" if c == 1 else "Bank B")
        assert {line["reference"] for g in gl for line in g["lines"]} == {ref}
        assert gl[1]["closing_balance"] == Decimal(value)
        assert engine.get_trial_balance(c, y)["totals"]["period_debit"] == Decimal(value)
        assert engine.get_dashboard_kpis(c, y)["treasury"] == Decimal(value)
        assert [e["reference"] for e in db.get_entries(y, **scope)] == [ref]
        total = Decimal(sales) + Decimal(vat)
        posting(db, c, y, total, "sales", entry_date="2025-05-21" if y == 3 else "2026-05-21",
                lines=[dict(account_code="512", debit=total), dict(account_code="700", credit=sales),
                       dict(account_code="4457", credit=vat)])
        expected = Decimal(value) + total
        tb = engine.get_trial_balance(c, y)["totals"]
        assert tb["period_debit"] == tb["period_credit"] == expected
        bilan = engine.get_bilan(y, **scope)
        assert bilan["total_actif_net"] == bilan["total_passif"] == expected
        assert engine.get_tcr(y, **scope)["net_result"] == Decimal(sales)
        assert engine.get_g50_summary(y, 5, **scope)["totals"]["total_due"] == Decimal(vat)
        kpi = engine.get_dashboard_kpis(c, y)
        assert kpi["treasury"] == kpi["total_actif"] == expected
        assert kpi["entries_count"] == 2 and kpi["net_result"] == Decimal(sales)
        assert engine.get_bilan(y) == bilan


def test_invalid_books(books):
    db, engine = books
    for c, y in [(1, 2), (2, 1), (2, 3)] + [
        pair for bad in (None, True, 1.0, "1", 0, -1, 9999, 2**63)
        for pair in ((bad, 1), (1, bad))
    ]:
        for method in (engine.get_trial_balance, engine.get_grand_livre, engine.get_dashboard_kpis,
                       engine.get_bilan, engine.get_tcr, engine.get_g50_summary,
                       engine._get_account_net_balances, engine._fetch_posted_lines,
                       db.get_entries, db.opening_entry_id, engine.closing_preflight):
            with pytest.raises(ContextError, match="err_context"):
                method(company_id=c, fiscal_year_id=y)
            assert not db.conn.in_transaction
    for method in (engine.get_bilan, engine.get_tcr, engine.get_g50_summary, db.get_entries):
        with pytest.raises(ContextError):
            method(9876)
    with pytest.raises(ContextError):
        engine.get_grand_livre(1, 2, from_account="99999", include_drafts=True)


def test_masters_and_history(books):
    db, _ = books
    assert [a["label_en"] for a in db.get_accounts(1, search="Bank A")] == ["Bank A"]
    assert not db.get_accounts(2, search="Bank A")
    assert [t["name"] for t in db.get_tiers(1, search="P01")] == ["Client A"]
    assert db.get_journal(journal(db, 2), company_id=2)["code"] == "OD"
    assert {r["company_id"] for r in history(db.conn, 1, fiscal_year_id=3)} == {1}
    event = history(db.conn, 2)[0]
    cursor = (event["occurred_at"], event["event_id"])
    for action in (lambda: history(db.conn, 1, before=cursor), lambda: history(db.conn, 2, fiscal_year_id=1),
                   lambda: history(db.conn, 999), lambda: db.get_journals(True),
                   lambda: db.get_accounts("1"), lambda: db.get_tiers(None),
                   lambda: db.get_journal(journal(db, 2), company_id=1),
                   lambda: db.get_entries(1, journal_id=journal(db, 2)),
                   lambda: db.get_fiscal_year(3, company_id=2)):
        with pytest.raises(ContextError):
            action()
    tomb = db.create_company("X", "Deleted")
    year = db.create_fiscal_year(tomb, "2026", "2026-01-01", "2026-12-31")
    db.delete_company(tomb)
    assert history(db.conn, tomb, fiscal_year_id=year)[0]["event_type"] == "fiscal_year.deleted"
    with pytest.raises(ContextError):
        history(db.conn, 1, fiscal_year_id=year)


def test_atomic_refusals(books):
    db, engine = books
    db.upsert_account(2, "51209", "", "", "B only")
    other = posting(db, 2, 2, 2, "other", status="draft")
    old = posting(db, 1, 3, 3, "old", status="draft", entry_date="2025-01-01")
    scope = dict(company_id=1, fiscal_year_id=1)
    before = snapshot(db.db_path)
    actions = [
        lambda: posting(db, 1, 2, 1, "wrong year"),
        lambda: posting(db, 1, 1, 1, "wrong journal", journal_id=journal(db, 2)),
        lambda: posting(db, 1, 1, 1, "wrong draft", entry_id=other),
        lambda: posting(db, 1, 1, 1, "wrong period", entry_id=old),
        lambda: db.get_entry(other, **scope), lambda: db.validate_entry(other, **scope),
        lambda: db.delete_entry(old, **scope), lambda: db.delete_entry(other, **scope),
        lambda: db.reverse_entry(1, 1, 2, "2026-01-30", "wrong"),
        lambda: db.reversal_link(2, **scope), lambda: db.set_fiscal_year_closed(2, True, company_id=1),
        lambda: db.update_tiers(2, company_id=1, name="wrong"),
        lambda: db.delete_tiers(2, company_id=1), lambda: db.delete_journal(journal(db, 2), company_id=1),
        lambda: db.create_tiers(1, "X", "X", account_code="51209"),
        lambda: db.upsert_journal(1, "X", "", "", "", counterpart_account="51209"),
        lambda: db.upsert_account(1, "51210", "", "", "", parent_code="51209"),
        lambda: db.seed_scf_accounts(True), lambda: db.seed_default_journals(999),
        lambda: db.update_company(1.0, name="wrong"), lambda: db.delete_company(None),
        lambda: db.create_fiscal_year(False, "2029", "2029-01-01", "2029-12-31"),
        lambda: db.save_selection(1, 2), lambda: engine.close_fiscal_year(2, 1),
    ]
    for action in actions:
        with pytest.raises(ContextError):
            action()
        assert snapshot(db.db_path) == before
    with pytest.raises(LinePartyError, match="err_invalid_posting"):
        posting(db, 1, 1, 1, "party", lines=[dict(account_code="411", debit=1, tiers_id=2),
                                            dict(account_code="700", credit=1)])
    with pytest.raises(AccountingValidationError, match="err_account_invalid:51209"):
        posting(db, 1, 1, 1, "account", lines=[dict(account_code="51209", debit=1),
                                              dict(account_code="101", credit=1)])
    assert snapshot(db.db_path) == before
    assert engine.get_dashboard_kpis(1, 1)["treasury"] == Decimal("10.01")
    assert not list(BackupService(db.db_path).history())
    draft = posting(db, 1, 1, 1, "draft", status="draft")
    assert db.get_entry(draft, **scope)["entry_number"] == "OD-2026-0002"
    posting(db, 1, 1, 5, "edited", status="draft", entry_id=draft)
    db.validate_entry(draft, **scope)
    inverse = db.reverse_entry(1, 1, draft, "2026-02-01", "Correction")
    assert db.reversal_link(inverse, **scope)["original_entry_id"] == draft
    assert engine.get_dashboard_kpis(1, 1)["treasury"] == Decimal("10.01")


def test_rollover(books):
    db, engine = books
    year = engine.close_fiscal_year(1, 1)
    opening = db.opening_entry_id(1, year)
    assert db.get_entry(opening, company_id=1, fiscal_year_id=year)["total_debit"] == Decimal("10.01")
    assert engine.get_trial_balance(1, year)["totals"]["opening_credit"] == Decimal("10.01")
    assert engine.get_dashboard_kpis(2, 2)["treasury"] == Decimal("99.07")
    with pytest.raises(ContextError):
        db.opening_entry_id(2, year)


def test_snapshot_during_concurrent_post(books, monkeypatch):
    db, engine = books
    assert db.conn.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    original = engine.get_bilan
    with closing(Database(db.db_path)) as writer:
        def post_after_bilan(*args, **kwargs):
            result = original(*args, **kwargs)
            posting(writer, 1, 1, 8, "concurrent")
            return result
        monkeypatch.setattr(engine, "get_bilan", post_after_bilan)
        kpis = engine.get_dashboard_kpis(1, 1)
        assert kpis["total_actif"] == kpis["treasury"] == Decimal("10.01")
        assert kpis["entries_count"] == 1
        assert engine.get_trial_balance(1, 1)["totals"]["period_debit"] == Decimal("18.01")
    db.conn.execute("BEGIN")
    with pytest.raises(ContextError):
        engine.get_trial_balance(1, 2)
    assert db.conn.in_transaction
    db.conn.rollback()


def test_import_scope(books, tmp_path):
    db, engine = books
    path = tmp_path / "absent.xlsx"
    before = snapshot(db.db_path)
    for c, y in ((1, 2), (2, 1), (True, 1), (1, None), (1, "1")):
        with pytest.raises(ContextError):
            preview_import(db, "entries", c, path, y)
    path = excel(tmp_path, *voucher("sentinel", key="42"))
    plan = preview_import(db, "entries", 1, path, 1)
    for swap in (replace(plan, status="draft"), replace(plan, company_id=2, fiscal_year_id=2)):
        with pytest.raises(ExcelError, match="changed"):
            commit_batch(db, swap)
    assert import_excel(db, "entries", 2, path, 2, confirmed=plan)[0] == 0
    db_other = Database(db.db_path)
    with closing(db_other), pytest.raises(ExcelError, match="changed"):
        commit_batch(db_other, plan)
    assert snapshot(db.db_path) == before
    assert import_excel(db, "entries", 1, path, 1, confirmed=plan) == (1, [])
    assert engine.get_dashboard_kpis(1, 1)["treasury"] == Decimal("10.01")
    assert engine.get_trial_balance(1, 1)["totals"]["period_debit"] == Decimal("22.35")
    assert engine.get_trial_balance(2, 2)["totals"]["period_debit"] == Decimal("99.07")
    after = snapshot(db.db_path)
    assert import_excel(db, "entries", 1, path, 1)[0] == 0
    assert snapshot(db.db_path) == after


def test_whole_database(books, tmp_path):
    db, _ = books
    db.save_selection(1, 1)
    before = snapshot(db.db_path)
    saved = db.create_backup(tmp_path / "copies")
    assert snapshot(saved.path) == before
    posting(db, 2, 2, 5, "later")
    db.restore_backup(saved, confirmed=True)
    assert snapshot(db.db_path) == before
    with closing(Database(db.db_path)) as restored:
        engine = AccountingEngine(restored)
        assert [engine.get_dashboard_kpis(c, c)["treasury"] for c in (1, 2)] == [
            Decimal("10.01"), Decimal("99.07")]


def test_demo_and_guards(tmp_path):
    with closing(Database(tmp_path / "demo.db")) as db:
        c, y = db.ensure_initial_data()
        engine = AccountingEngine(db)
        totals = engine.get_trial_balance(c, y)["totals"]
        for period, amount in (("opening", 2200000), ("period", 4307000), ("closing", 4069000)):
            assert totals[period + "_debit"] == totals[period + "_credit"] == Decimal(amount)
        bilan = engine.get_bilan(y, company_id=c)
        assert bilan["total_actif_net"] == bilan["total_passif"] == Decimal("3321200.00")
        assert engine.get_tcr(y, company_id=c)["net_result"] == Decimal("202200.00")
        # Reconstruct both sides independently from the approved fixture's exact codes.
        movements = db.conn.execute("""
            SELECT j.journal_type, l.account_code, l.debit_centimes, l.credit_centimes
            FROM entry_lines l JOIN entries e ON e.id=l.entry_id JOIN journals j ON j.id=e.journal_id
            WHERE e.company_id=? AND e.fiscal_year_id=? AND e.status='validated'
        """, (c, y)).fetchall()
        net = {}
        for _, code, debit, credit in movements:
            net[code] = net.get(code, 0) + debit - credit
        for opening, expected in ((True, 220000000), (False, 430700000)):
            rows = [r for r in movements if (r[0] == "opening") == opening]
            assert sum(r[2] for r in rows) == sum(r[3] for r in rows) == expected
        assert sum(net.values()) == 0 and sum(max(n, 0) for n in net.values()) == 406900000
        income = -sum(n for code, n in net.items() if code[0] in "67")
        assets = sum(net[k] for k in ("2183", "300", "411", "44562", "44566", "512", "530"))
        claims = income - sum(net[k] for k in ("101", "106", "401", "421", "431", "442", "4457"))
        assert income == 20220000 and assets == claims == 332120000
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 7
        sql = [r[0] for r in db.conn.execute("SELECT sql FROM sqlite_schema WHERE type='trigger' ORDER BY name")]
        assert len(sql) == 109
        assert sha256("\n".join(sql).encode()).hexdigest() == (
            "4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2")


@pytest.fixture
def window(books, monkeypatch):
    db, _ = books
    db.set_setting("language", "en")
    db.set_setting("active_company_id", "1")
    db.set_setting("active_fiscal_year_id", "2")
    app = QApplication.instance() or QApplication([])
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    with closing(MainWindow(db)) as win:
        yield win, warnings
    app.processEvents()


def test_switch_and_yearless(window):
    win, _ = window
    db = win.db
    assert win.stack.currentWidget() == win.dossiers_view
    assert win.status_bar.currentMessage() == tr("err_context", "en")
    assert win.fy_combo.currentData() == 1 and db.get_setting("active_fiscal_year_id") == "1"
    win.entries_view._load_entry(1)
    win.comp_combo.setCurrentIndex(win.comp_combo.findData(2))
    assert win.fy_combo.count() == 1 and win.fy_combo.currentData() == 2
    assert win.entries_view.editing_entry_id is None and not win.entries_view.ref_edit.text()
    assert win.bilan_view._last_bilan["total_actif_net"] == Decimal("99.07")
    assert win.audit_view.company.currentData() == 2
    assert {row["company_id"] for row in win.audit_view.rows} == {2}
    win._on_context_changed(2, 3)
    assert win.fy_combo.currentData() == 2 and win.company_id == 2
    assert win.status_bar.currentMessage() == tr("err_context", "en")
    no_year = db.create_company("C", "Atlas C")
    win._refresh_top_selectors()
    win.comp_combo.setCurrentIndex(win.comp_combo.findData(no_year))
    assert not db.get_fiscal_years(no_year) and win.fy_combo.currentData() is None
    assert win.status_bar.currentMessage() == tr("no_year", "en")
    assert win.dashboard_view.recent_table.rowCount() == win.entries_view.entries_table.rowCount() == 0
    assert not win.entries_view.tabs.isTabEnabled(0)
    for view in (win.ledger_view, win.balance_view, win.bilan_view, win.tcr_view, win.g50_view):
        assert not view.pdf_btn.isEnabled() and not view.xls_btn.isEnabled() and view._edition is None
    assert db.ensure_initial_data() == (no_year, 0)
    win.navigate("ledger")
    assert win.stack.currentWidget() == win.dossiers_view
    win.comp_combo.setCurrentIndex(win.comp_combo.findData(1))
    assert win.fy_combo.count() == 2 and win.fy_combo.findData(2) == -1
    win.fy_combo.setCurrentIndex(win.fy_combo.findData(3))
    assert win.bilan_view._last_bilan["total_actif_net"] == Decimal("7.23")


def test_stale_dialogs(window, tmp_path, monkeypatch):
    win, warnings = window
    db = win.db
    dlg = ExcelImportDialog(db, 1, 1, "entries", lang="en", parent=win.entries_view)
    dlg.selected_path = str(excel(tmp_path, *voucher("UI")))
    dlg._reload_preview()
    assert dlg.import_btn.isEnabled()
    before = snapshot(db.db_path)

    def switch(*_):
        win._on_context_changed(2, 2)
        win._on_context_changed(1, 1)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", switch)
    dlg._run_import()
    assert warnings.pop() == tr("err_context", "en")
    assert snapshot(db.db_path) == before

    def edit(dialog):
        dialog.code_edit.setText("51299")
        switch()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(AccountDialog, "exec", edit)
    win.accounts_view._add_account()
    assert warnings.pop() == tr("err_context", "en")
    assert snapshot(db.db_path) == before
    win.entries_view._load_entry(2)
    assert warnings.pop() == tr("err_context", "en")
    assert win.entries_view.editing_entry_id is None


def test_export_selection(window, tmp_path, monkeypatch):
    win, warnings = window
    destination = tmp_path / "edition.xlsx"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(destination), ""))
    win.ledger_view._export_excel()
    with closing(load_workbook(destination, read_only=True)) as wb:
        cells = [v for row in wb.active.values for v in row]
        assert "Atlas A" in cells and "Atlas B" not in cells
        assert "512 - Bank A" in cells and "512 - Bank B" not in cells
        assert 10.01 in cells and 99.07 not in cells
    destination = tmp_path / "rejected.xlsx"

    def change_selection(*_):
        win._on_context_changed(2 if win.company_id == 1 else 1, 2 if win.company_id == 1 else 1)
        return str(destination), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", change_selection)
    for export in (win.ledger_view._export_pdf, win.balance_view._export_excel, win.bilan_view._export_pdf,
                   win.tcr_view._export_excel, win.g50_view._export_excel, win.entries_view._export_register_pdf,
                   win.accounts_view._export_accounts_excel):
        export()
        assert not destination.exists() and warnings.pop() == tr("err_context", "en")
    for lang in ("ar", "fr", "en"):
        win.bilan_view.set_context(1, 2, lang)
        assert win.bilan_view.title_lbl.text() == tr("err_context", lang) != "err_context"
        assert not win.bilan_view._last_bilan and not win.bilan_view.pdf_btn.isEnabled()
        win.bilan_view._export_excel()
        assert not destination.exists() and not warnings


def test_no_selection_never_calls_reports(window, monkeypatch):
    win, _ = window
    calls = []

    def unexpected(*args, **kwargs):
        calls.append((args, kwargs))
        pytest.fail("A yearless view requested financial data")

    for method in ("get_bilan", "get_tcr", "get_dashboard_kpis", "get_trial_balance",
                   "get_grand_livre", "get_g50_summary", "g50_periods"):
        monkeypatch.setattr(win.engine, method, unexpected)
    company = win.db.create_company("EMPTY", "No year")
    win._on_context_changed(company, 0)
    for lang in ("ar", "fr", "en"):
        win._apply_language(lang)
        win.navigate("g50")
        win.g50_view.refresh_data()
        assert win.g50_view.table.rowCount() == 0
        assert win.status_bar.currentMessage() == tr("no_year", lang) != "no_year"
    assert not calls and not win.g50_view.month_combo.count()


def test_invalid_master_import_and_writes(books, tmp_path):
    db, _ = books
    path = excel(tmp_path, ["X", "Name", "411"], header=["code", "name", "account_code"])
    before = snapshot(db.db_path)
    for c, y in ((1, 2), (2, True), (False, None), (999, None)):
        with pytest.raises(ContextError):
            preview_import(db, "tiers", c, path, y)
    with pytest.raises(ContextError):
        db.upsert_tiers(1, "P01", "Replacement", account_code="99991")
    with pytest.raises(ContextError):
        db.delete_account(1, "99991")
    plan = preview_import(db, "tiers", 1, path)
    plan.rows[0][1]["name"] = "Swapped"
    with pytest.raises(ExcelError, match="changed"):
        commit_batch(db, plan)
    assert snapshot(db.db_path) == before
    assert import_excel(db, "tiers", 1, path) == (1, [])
    assert [p["name"] for p in db.get_tiers(1, search="Name")] == ["Name"]
    assert not db.get_tiers(2, search="Name")


def test_export_rechecks_live_metadata(window, tmp_path, monkeypatch):
    win, warnings = window
    destination = tmp_path / "renamed.xlsx"

    def rename(*_):
        with closing(Database(win.db.db_path)) as other:
            other.update_company(1, name="Renamed")
        return str(destination), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", rename)
    win.bilan_view._export_excel()
    assert warnings == [tr("err_context", "en")] and not destination.exists()
    win.bilan_view.refresh_data()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(destination), ""))
    win.bilan_view._export_excel()
    with closing(load_workbook(destination, read_only=True)) as wb:
        cells = [v for row in wb.active.values for v in row]
        assert "Renamed" in cells and 10.01 in cells and 99.07 not in cells
