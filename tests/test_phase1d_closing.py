"""Synthetic closing, statement-level failure, concurrency and recovery tests."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from pathlib import Path
import sqlite3
from threading import Barrier, Lock

import pytest

from app import backup, closing as rollover, migrate, snapshots
from app.accounting_engine import AccountingEngine
from app.backup import BackupService
from app.database import AccountingValidationError, Database
from app.i18n import tr
from app.money import MAX_CENTIMES, from_centimes
from app.schema import SchemaError, inspect_schema
from tests.test_phase0_diagnostics import isolated_env
from tests.test_phase1a3_migration import legacy, snapshot


def post(env, rows, **options):
    db, _, cid, year, journals = env
    lines = [dict(account_code=code, tiers_id=party, debit=from_centimes(max(value, 0)),
                  credit=from_centimes(max(-value, 0))) for code, party, value in rows]
    return db.save_entry(cid, year, journals["OD"], "2026-06-02", "TX", "Test", lines, **options)


def amounts(db, year):
    return [tuple(row) for row in db.conn.execute("""
        SELECT account_code,tiers_id,debit_centimes,credit_centimes FROM entry_lines l
        JOIN entries e ON l.entry_id=e.id WHERE fiscal_year_id=? ORDER BY line_no
    """, (year,))]


def test_mixed_auxiliary_balances_two_rollovers(isolated_env):
    db, engine, cid, year, journals = isolated_env
    # Exercise mixed NULL and named balances on a configurable optional account.
    with db.conn:
        db.conn.execute("UPDATE accounts SET is_tiers_required=0 WHERE code='411'")
    a, b, c, d = [db.create_tiers(cid, code, code, kind, account_code=account)
                  for code, kind, account in (("A", "client", "411"), ("B", "client", "411"),
                                              ("C", "supplier", "401"), ("D", "supplier", "401"))]
    post(isolated_env, [("411", a, 10001), ("411", b, -8001), ("411", None, -2000),
                        ("401", c, -20123), ("401", d, 20123), ("530", None, 1), ("530", None, -1)])
    post(isolated_env, [("411", a, -1), ("411", b, 1)])
    expected = [("401", c, 0, 20123), ("401", d, 20123, 0), ("411", None, 0, 2000),
                ("411", a, 10000, 0), ("411", b, 0, 8000)]
    for label in ("2027", "2028"):
        before = snapshot(db.db_path)
        plan = engine.closing_preflight(cid, year)
        assert plan.total == 30123 and snapshot(db.db_path) == before
        year = engine.close_fiscal_year(cid, year, confirmed=plan)
        assert amounts(db, year) == expected
        entry, = db.get_entries(year)
        assert entry["entry_number"] == f"AN-{label}-0001"
        assert entry["entry_date"] == f"{label}-01-01" and entry["status"] == "validated"
        assert entry["total_debit"] == entry["total_credit"] == Decimal("301.23")
        assert engine.get_trial_balance(cid, year)["totals"]["opening_debit"] == 0
    assert db.conn.execute("SELECT count(*) FROM fiscal_closings").fetchone()[0] == 2
    BackupService(db.db_path).verify_current()


@pytest.mark.parametrize("result", [MAX_CENTIMES, -MAX_CENTIMES, 1, -1])
def test_result_mapping_and_storage_limit(isolated_env, result):
    db, engine, cid, year, _ = isolated_env
    income = result > 0
    post(isolated_env, [("530", None, result), ("700" if income else "600", None, -result)])
    assert engine.get_tcr(year)["net_result"] == from_centimes(result)
    destination = engine.close_fiscal_year(cid, year)
    assert amounts(db, destination) == [
        ("530", None, max(0, result), max(0, -result)),
        ("120" if income else "129", None, max(0, -result), max(0, result))]
    assert engine.get_tcr(destination)["net_result"] == 0


def test_unallocated_result_and_new_loss_are_separate(isolated_env):
    db, engine, cid, year, _ = isolated_env
    post(isolated_env, [("120", None, -100), ("530", None, 80), ("600", None, 20)])
    assert amounts(db, engine.close_fiscal_year(cid, year)) == [
        ("120", None, 0, 100), ("530", None, 80, 0), ("129", None, 20, 0)]


@pytest.mark.parametrize("empty", [False, True])
def test_zero_and_non_calendar_period(isolated_env, empty):
    db, engine, cid, year, _ = isolated_env
    with db.conn:
        db.conn.execute("UPDATE fiscal_years SET end_date='2026-06-30'")
    if not empty:
        with pytest.raises(AccountingValidationError, match="err_empty_positions"):
            post(isolated_env, [("530", None, 1), ("530", None, -1)])
        # Two real movements cancel across vouchers, preserving the zero closing case.
        post(isolated_env, [("530", None, 1), ("512", None, -1)])
        post(isolated_env, [("512", None, 1), ("530", None, -1)])
        assert len(db.get_entries(year)) == 2
    dest = engine.close_fiscal_year(cid, year)
    fy = db.get_fiscal_year(dest)
    assert fy["start_date"] == "2026-07-01" and fy["end_date"] == "2027-06-30"
    assert not db.get_entries(dest)
    assert db.get_fiscal_year(year)["is_closed"]
    with pytest.raises(AccountingValidationError):
        db.set_fiscal_year_closed(year, False)
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute("DELETE FROM fiscal_years WHERE id=?", (dest,))


def test_demo_reports_history_and_recovery(tmp_path):
    with closing(Database(tmp_path / "demo.db")) as db:
        cid, year = db.ensure_initial_data()
        engine = AccountingEngine(db)

        def reports():
            return (engine.get_tcr(year), engine.get_bilan(year), engine.get_trial_balance(cid, year),
                    engine.get_grand_livre(cid, year))

        before = reports()
        tcr, sheet, tb, _ = before
        assert tcr["net_result"] == 202200
        assert sheet["total_actif_net"] == sheet["total_passif"] == 3321200
        for key, value in [("opening", 2200000), ("period", 4307000), ("closing", 4069000)]:
            assert tb["totals"][key + "_debit"] == tb["totals"][key + "_credit"] == value
        previous = snapshot(db.db_path)
        dest = engine.close_fiscal_year(cid, year)
        assert reports() == before
        data = snapshot(db.db_path)[2]
        prior = previous[2]["audit_log"]
        assert data["audit_log"][:len(prior)] == prior
        assert engine.get_bilan(dest)["total_passif"] == engine.get_bilan(dest)["total_actif_net"] == 3321200
        entry, = db.get_entries(dest)
        assert entry["total_debit"] == entry["total_credit"] == 3321200
        assert len(amounts(db, dest)) == 16
        assert ("120", None, 0, 20220000) in amounts(db, dest)
        link, = db.conn.execute("SELECT * FROM fiscal_closings")
        assert tuple(link)[:3] == (year, dest, entry["id"])
        events = db.conn.execute("SELECT * FROM audit_log WHERE operation_id=? ORDER BY event_id",
                                 (link["operation_id"],)).fetchall()
        assert [e["event_type"] for e in events] == [
            "fiscal_year.created", "entry.created", *(["entry_line.created"] * 16),
            "entry.validated", "fiscal_year.closed"]
        assert all(e["actor_id"] is None and e["occurred_at"].endswith("Z") for e in events)
        assert [e["fiscal_year_id"] for e in events] == [dest] * 19 + [year]
        service = BackupService(db.db_path)
        event, = service.history()
        assert event["action"] == "pre-closing" and event["status"] == "verified"
        saved = snapshots.verify(event["destination"])
        assert saved.kind == "pre-closing" and snapshot(saved.path) == previous
        service.configure(True, saved.path.parent, 1)
        service.run_daily()
        assert snapshots.verify(saved.path) == saved
        after = snapshot(db.db_path)
        retained = db.restore_backup(saved, confirmed=True)
        assert snapshot(retained.path) == after and snapshot(db.db_path) == previous


@pytest.mark.parametrize("case", [
    "draft", "overlap", "existing", "other", "missing", "account", "journal", "mapping", "date",
    "party", "total", "overflow", "stale",
])
def test_preflight_rejections_do_not_write(isolated_env, case):
    db, engine, cid, year, journals = isolated_env
    party = db.create_tiers(cid, "T", "Customer")
    value = MAX_CENTIMES if case == "overflow" else 4
    post(isolated_env, [("411", party, value), ("700", None, -value)],
         status="draft" if case == "draft" else "validated")
    confirmed = None
    if case == "other":
        cid = db.create_company("B", "Other")
    elif case == "missing":
        year += 5
    elif case == "overlap":
        db.create_fiscal_year(cid, "Q", "2027-10-01", "2028-09-30")
    elif case == "existing":
        dest = db.create_fiscal_year(cid, "2027", "2027-01-01", "2027-12-31")
        db.save_entry(cid, dest, journals["AN"], "2027-01-01", "AN-2027", "",
                      [{"account_code": "530", "debit": 1}, {"account_code": "101", "credit": 1}])
    elif case == "account":
        with db.conn:
            db.conn.execute("UPDATE accounts SET is_active=0 WHERE code='411'")
    elif case == "mapping":
        db.delete_account(cid, "120")
    elif case == "journal":
        db.delete_journal(journals["AN"])
    elif case == "date":
        with db.conn:
            db.conn.execute("UPDATE fiscal_years SET end_date='2026-05-01'")
    elif case in ("party", "total"):
        # Simulate a damaged historical file, restoring its approved DDL before the test.
        table, trigger, mutation = {
            "party": ("entry_lines", "phase1b1_line_update", "tiers_id=987"),
            "total": ("entries", "phase1b1_entry_update", "total_credit_centimes=1")
        }[case]
        with db.conn:
            triggers = [trigger] + (["phase1a1_line_update"] if case == "party" else [])
            db.conn.execute("PRAGMA foreign_keys=OFF")
            restore = []
            for name in triggers:
                sql = db.conn.execute("SELECT sql FROM sqlite_schema WHERE name=?", (name,)).fetchone()[0]
                db.conn.execute(f"DROP TRIGGER {name}")
                restore.append(sql)
            db.conn.execute(f"UPDATE {table} SET {mutation}")
            for sql in restore:
                db.conn.execute(sql)
        db.conn.execute("PRAGMA foreign_keys=ON")
    elif case in ("overflow", "stale"):
        confirmed = engine.closing_preflight(cid, year)
        post(isolated_env, [("530", None, 1), ("700", None, -1)])
    before = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError):
        engine.close_fiscal_year(cid, year, confirmed=confirmed)
    assert snapshot(db.db_path) == before and not list(BackupService(db.db_path).history())


@pytest.mark.parametrize("stage", ["year", "lines", "posting", "reconciliation", "status", "audit", "skip"])
def test_add07_whole_transaction_rollback(isolated_env, stage, monkeypatch):
    db, engine, cid, year, _ = isolated_env
    post(isolated_env, [("530", None, 11), ("700", None, -11)])
    if stage == "reconciliation":
        save = db._save_entry

        def wrong_opening(*args, **kwargs):
            # Balanced and posted, but a different account from the expected one.
            args[6][0]["account_code"] = "512"
            return save(*args, **kwargs)

        monkeypatch.setattr(db, "_save_entry", wrong_opening)
    else:
        target = {
            "year": "AFTER INSERT ON fiscal_years",
            "lines": "BEFORE INSERT ON entry_lines WHEN NEW.line_no=2",
            "posting": "AFTER UPDATE ON entries WHEN NEW.status='validated'",
            "status": "AFTER UPDATE ON fiscal_years WHEN NEW.is_closed=1",
            "audit": "BEFORE INSERT ON audit_log WHEN NEW.event_type='fiscal_year.closed'",
            "skip": "BEFORE INSERT ON audit_log WHEN NEW.event_type='entry.validated'",
        }[stage]
        action = "IGNORE" if stage == "skip" else "ABORT,'injected'"
        db.conn.execute(f"CREATE TEMP TRIGGER fault {target} BEGIN SELECT RAISE({action}); END")
    before = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError, match="injected|Reconciliation|Missing audit"):
        engine.close_fiscal_year(cid, year)
    assert not db.conn.in_transaction and snapshot(db.db_path) == before
    event, = BackupService(db.db_path).history()
    assert event["status"] == "verified" and snapshot(Path(event["destination"])) == before


@pytest.mark.parametrize("stage", ["create", "verify", "final"])
def test_protected_backup_is_required(isolated_env, monkeypatch, stage):
    db, engine, cid, year, _ = isolated_env
    before = snapshot(db.db_path)

    def fail(*args):
        raise OSError("backup unavailable")

    module, name = {"create": (backup, "create_snapshot"), "verify": (snapshots, "verify"),
                    "final": (rollover, "verify")}[stage]
    monkeypatch.setattr(module, name, fail)
    with pytest.raises(OSError, match="backup unavailable"):
        engine.close_fiscal_year(cid, year)
    assert snapshot(db.db_path) == before
    event, = BackupService(db.db_path).history()
    assert event["action"] == "pre-closing"
    assert event["status"] == ("verified" if stage == "final" else "failed")


@pytest.mark.parametrize("mode", ["WAL", "DELETE"])
def test_backup_race_even_unrelated_commit_aborts(isolated_env, monkeypatch, mode):
    db, engine, cid, year, _ = isolated_env
    db.conn.execute(f"PRAGMA journal_mode={mode}")
    create = BackupService.pre_closing

    def concurrent(service):
        saved = create(service)
        with closing(Database(db.db_path)) as other:
            other.set_setting("race", "committed")
        return saved

    monkeypatch.setattr(BackupService, "pre_closing", concurrent)
    with pytest.raises(AccountingValidationError, match="Data changed"):
        engine.close_fiscal_year(cid, year)
    assert len(db.get_fiscal_years(cid)) == 1 and not db.get_fiscal_year(year)["is_closed"]
    assert db.get_setting("race") == "committed"


def test_two_prepared_writers_only_one_can_commit(isolated_env, monkeypatch):
    db, _, cid, year, _ = isolated_env
    post(isolated_env, [("530", None, 11), ("700", None, -11)])
    gate = Barrier(2, timeout=10)
    # Let both backups finish in sequence through the real nonblocking
    # maintenance lock, then compete for the same SQLite writer reservation.
    sequence = Lock()
    prepare = BackupService.pre_closing

    def serialized(service):
        with sequence:
            return prepare(service)

    monkeypatch.setattr(BackupService, "pre_closing", serialized)
    commit = rollover._commit

    def race(*args):
        gate.wait()
        return commit(*args)

    def attempt(_):
        with closing(Database(db.db_path)) as writer:
            try:
                return AccountingEngine(writer).close_fiscal_year(cid, year)
            except AccountingValidationError as exc:
                assert "Data changed" in str(exc)
                return None

    monkeypatch.setattr(rollover, "_commit", race)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))
    assert results.count(None) == 1
    assert len(db.get_fiscal_years(cid)) == 2 and len(db.get_entries(2)) == 1
    assert db.conn.execute("SELECT count(*) FROM fiscal_closings").fetchone()[0] == 1


def test_completed_year_and_reversal_history(isolated_env):
    db, engine, cid, year, journals = isolated_env
    rows = [("530", None, 11), ("700", None, -11)]
    first = post(isolated_env, rows)
    db.reverse_entry(cid, year, first, "2026-06-03", "Correction")
    previous = db.reversal_link(first)
    eid = post(isolated_env, rows)
    dest = engine.close_fiscal_year(cid, year)
    assert db.reversal_link(first) == previous
    opening, = db.get_entries(dest)
    assert not db.can_reverse_entry(cid, dest, opening["id"])
    before = snapshot(db.db_path)
    for action in (
        lambda: engine.close_fiscal_year(cid, year),
        lambda: db.set_fiscal_year_closed(year, False),
        lambda: post(isolated_env, rows, status="draft"),
        lambda: post(isolated_env, rows, entry_id=eid),
        lambda: db.validate_entry(eid),
        lambda: db.delete_entry(eid),
        lambda: db.reverse_entry(cid, year, eid, "2026-06-04", "Correction"),
        lambda: db.reverse_entry(cid, dest, opening["id"], "2027-01-01", "Correction"),
        lambda: db.upsert_journal(cid, "AN", "", "", "Changed", "general"),
        lambda: db.save_entry(cid, dest, journals["AN"], "2027-01-01", "", "",
                              db.get_entry(eid)["lines"]),
    ):
        with pytest.raises(AccountingValidationError):
            action()
        assert snapshot(db.db_path) == before


@pytest.mark.parametrize("recursive", [0, 1])
def test_persistent_sql_guards_and_conflict_paths(isolated_env, recursive):
    db, engine, cid, year, _ = isolated_env
    post(isolated_env, [("530", None, 11), ("700", None, -11)])
    engine.close_fiscal_year(cid, year)
    before = snapshot(db.db_path)
    with closing(sqlite3.connect(db.db_path)) as conn:
        conn.execute(f"PRAGMA recursive_triggers={recursive}")
        conn.execute("PRAGMA foreign_keys=ON")
        for sql in (
            "UPDATE fiscal_years SET is_closed=0 WHERE id=1",
            "UPDATE OR REPLACE fiscal_years SET is_closed=NULL WHERE id=1",
            "UPDATE fiscal_years SET end_date='2026-12-30' WHERE id=1",
            "UPDATE fiscal_years SET start_date='2027-02-01' WHERE id=2",
            "UPDATE fiscal_years SET year_label='X' WHERE id=1",
            "UPDATE journals SET journal_type='general' WHERE code='AN'",
            "UPDATE OR REPLACE journals SET journal_type=NULL WHERE code='AN'",
            "UPDATE journals SET code='OTHER' WHERE code='OD'",
            "UPDATE accounts SET is_active=0 WHERE code='530'",
            "INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_date,entry_number,status) "
            "VALUES(1,1,1,'2026-01-01','new','draft')",
            "UPDATE entries SET fiscal_year_id=2 WHERE id=1",
            "DELETE FROM entries WHERE id=1",
            "UPDATE entry_lines SET label='new' WHERE entry_id=1",
            "DELETE FROM fiscal_closings",
            "UPDATE fiscal_closings SET opening_id=NULL",
            "REPLACE INTO fiscal_closings SELECT * FROM fiscal_closings",
            "REPLACE INTO fiscal_years SELECT * FROM fiscal_years WHERE id=1",
            "INSERT INTO fiscal_years(company_id,year_label,start_date,end_date) "
            "VALUES(1,'2026','2026-01-01','2026-12-31') ON CONFLICT DO UPDATE SET is_closed=0",
            "UPDATE OR REPLACE fiscal_years SET id=1 WHERE id=2",
        ):
            with pytest.raises(sqlite3.DatabaseError), conn:
                conn.execute(sql)
    assert snapshot(db.db_path) == before


def test_v4_backup_migration_and_reversal_preserved(legacy, tmp_path):
    migrate.migrate(legacy, target_version=4)
    # Build a genuine v4 reversal with its posted lines and correlated events.
    with closing(sqlite3.connect(legacy)) as conn, conn:
        conn.create_function("reversal_allowed", 4, lambda *args: 1)
        conn.execute("UPDATE fiscal_years SET is_closed=0")
        conn.execute("UPDATE entries SET status='validated'")
        conn.execute("UPDATE audit_meta SET operation_id='synthetic'")
        conn.execute("""INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_number,entry_date,
            reference,status,total_debit_centimes,total_credit_centimes)
            VALUES(5,9,8,'OD-2026-0002','2026-02-01','TEST','draft',12345,12345)""")
        conn.execute("""INSERT INTO entry_lines(entry_id,line_no,account_code,tiers_id,label,
            debit_centimes,credit_centimes) SELECT 83,line_no,account_code,tiers_id,label,
            credit_centimes,debit_centimes FROM entry_lines WHERE entry_id=31""")
        conn.execute("UPDATE entries SET status='validated' WHERE id=83")
        conn.execute("""INSERT INTO entry_reversals(original_entry_id,reversal_entry_id,reason,operation_id)
                        VALUES(31,83,'Correction','synthetic')""")
        conn.execute("UPDATE audit_meta SET operation_id=NULL")
    before = snapshot(legacy)
    with pytest.raises(SchemaError, match="Migration required"):
        Database(legacy)
    assert snapshot(legacy) == before
    service = BackupService(legacy)
    saved = service.create_backup(tmp_path / "v4")
    assert saved.schema == 4 and snapshots.verify(saved.path) == saved
    retained = migrate.migrate(legacy)
    assert snapshot(retained) == before
    after = snapshot(legacy)
    assert after[0] == 7 and {k: after[2][k] for k in before[2]} == before[2]
    assert migrate.migrate(legacy) is None and snapshot(legacy) == after
    with pytest.raises(SchemaError, match="Legacy v4"):
        service.restore_backup(saved, confirmed=True)
    assert snapshot(legacy) == after
    with closing(Database(legacy)) as db:
        assert db.reversal_link(31)["reversal_entry_id"] == 83
        service.verify_current()
        with pytest.raises(SchemaError, match="unexpected closing"), db.conn:
            db.conn.execute("BEGIN")
            db.conn.execute("PRAGMA user_version=4")
            inspect_schema(db.conn)
        db.conn.execute("DROP TRIGGER phase1d_year")
    with pytest.raises(SchemaError, match="phase1d_year"):
        Database(legacy)


@pytest.mark.parametrize("source", [0, 1, 2, 3, 4])
def test_v5_install_failure_rolls_back(legacy, source, monkeypatch):
    if source:
        migrate.migrate(legacy, target_version=source)
    before = snapshot(legacy)
    statements = migrate.closing_statements

    def fail():
        yield from statements()
        raise sqlite3.OperationalError("v5 failure")

    monkeypatch.setattr(migrate, "closing_statements", fail)
    with pytest.raises(migrate.MigrationError, match="v5 failure"):
        migrate.migrate(legacy, target_version=5)
    retained, = legacy.parent.glob("*.pre-v5-*.bak")
    assert snapshot(retained) == snapshot(legacy) == before


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_desktop_closing_review_cancel_block_confirm(isolated_env, lang, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from app.ui.dossiers_view import DossiersView

    db, engine, cid, year, _ = isolated_env
    draft = post(isolated_env, [("530", None, 105), ("700", None, -105)], status="draft")
    app = QApplication.instance() or QApplication([])
    notices, errors, changes = [], [], []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: notices.append(args[2]))
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: errors.append(args[2]))
    decisions = iter([QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Yes])
    with closing(DossiersView(db, engine, lambda *args: changes.append(args))) as view:
        view.set_context(cid, year, lang)
        view.close_fy_btn.click()
        assert tr("close_drafts", lang).format(detail=1) in errors.pop()
        db.validate_entry(draft)
        before = snapshot(db.db_path)

        def confirm(dialog):
            if dialog.windowTitle() == tr("success", lang):
                notices.append(dialog.text())
                return QMessageBox.StandardButton.Ok
            assert not view.close_fy_btn.isEnabled()
            assert dialog.defaultButton() == dialog.button(QMessageBox.StandardButton.Cancel)
            assert all(t in dialog.text() for t in ("SARL Synthetic Audit", "2026", "2027"))
            assert tr("close_year_confirm", lang) in dialog.informativeText()
            assert "1.05" in dialog.informativeText()
            return next(decisions)

        monkeypatch.setattr(QMessageBox, "exec", confirm)
        view.close_fy_btn.click()
        assert not changes and not notices and snapshot(db.db_path) == before
        assert not list(BackupService(db.db_path).history())
        view.close_fy_btn.click()
        assert changes == [(cid, 2)] and view.close_fy_btn.isEnabled()
        assert tr("closed", lang) in view.fy_table.item(1, 3).text()
        assert "AN-2027-0001" in notices[0] and "1.05" in notices[0]
        assert tr("close_done", lang).format(source="2026", next="2027") in notices[0]
        assert not errors


def test_open_generated_entry_in_main_window(isolated_env, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from app.ui.main_window import MainWindow

    db, _, cid, year, _ = isolated_env
    post(isolated_env, [("530", None, 11), ("700", None, -11)])
    db.set_setting("language", "en")
    app = QApplication.instance() or QApplication([])
    show = QMessageBox.exec

    def interact(dialog):
        if dialog.windowTitle() == tr("success", "en"):
            button = next(b for b in dialog.buttons() if b.text() == tr("nav_entries", "en"))
        else:
            button = dialog.button(QMessageBox.StandardButton.Yes)
        QTimer.singleShot(0, button.click)
        return show(dialog)

    monkeypatch.setattr(QMessageBox, "exec", interact)
    with closing(MainWindow(db)) as window:
        window.navigate("dossiers")
        window.dossiers_view.close_fy_btn.click()
        assert window.fy_combo.currentData() == 2 and window.stack.currentWidget() == window.entries_view
        assert window.entries_view.entry_no_lbl.text() == "AN-2027-0001"
        assert not window.entries_view.reverse_btn.isEnabled()
        assert not window.entries_view.save_post_btn.isEnabled()
