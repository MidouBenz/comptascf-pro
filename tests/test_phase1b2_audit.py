"""Audit regressions on temporary databases and the frozen v0 fixture."""

from contextlib import closing
from datetime import datetime, timedelta
import json
import sqlite3

import pytest

from app import migrate as migration
from app.accounting_engine import AccountingEngine
from app.audit import EVENT_TYPES, history
from app.database import AccountingValidationError, Database
from app.integrity_guards import guard_statements
from app.money import from_centimes
from app.posting_guards import posting_statements
from app.schema import SchemaError, inspect_schema
from tests.test_phase1a3_migration import legacy, snapshot
from tests.test_phase1b1_posting import books


def events(conn):
    return [dict(row) for row in conn.execute("SELECT * FROM audit_log ORDER BY event_id")]


def check_guards(conn):
    guards = dict(conn.execute("""SELECT name,sql FROM sqlite_schema WHERE type='trigger'
        AND (name GLOB 'phase1a1_*' OR name GLOB 'phase1b1_*')"""))
    assert len(guards) == 42
    assert guards == {sql.split()[2]: sql for sql in (*guard_statements(), *posting_statements())}


def test_fresh_and_reopened_schema(tmp_path):
    path = tmp_path / "fresh.db"
    with closing(Database(path)) as db:
        assert inspect_schema(db.conn) == "current"
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 7
        check_guards(db.conn)
        assert not db.conn.execute("PRAGMA foreign_key_list(audit_log)").fetchall()
        activated = db.conn.execute("SELECT activated_at FROM audit_meta").fetchone()[0]
        assert activated.endswith("Z") and datetime.fromisoformat(activated[:-1])
        db.set_setting("excluded", "unrelated")
        assert events(db.conn) == []
    with closing(Database(path)) as db:
        assert db.conn.execute("SELECT activated_at FROM audit_meta").fetchone()[0] == activated
        db.conn.execute("DROP TRIGGER phase1b2_entry_lines_insert")
    with pytest.raises(SchemaError, match="phase1b2_entry_lines_insert"):
        Database(path)


def test_draft_edit_and_cascaded_deletion(books):
    db, args = books
    eid = db.save_entry(**args, status="draft")
    creation = events(db.conn)[-4:]
    assert [r["event_type"] for r in creation] == ["entry.created"] + ["entry_line.created"] * 3
    for row in creation:
        assert row["operation_id"] and row["operation_id"] == creation[0]["operation_id"]
        assert row["actor_id"] is None and row["source"] == "sqlite"
        assert row["before_json"] is None and row["occurred_at"].endswith("Z")
    assert json.loads(creation[1]["after_json"])["debit_centimes"] == 10
    label = 'تصحيح "é"\n'
    maximum = "92233720368547758.07"
    args.update(description=label, lines=[{"account_code": "530", "debit": maximum},
                                          {"account_code": "700", "credit": maximum}])
    db.save_entry(**args, entry_id=eid, status="draft")
    edit = events(db.conn)[-6:]
    assert [r["event_type"] for r in edit] == ["entry.updated"] + ["entry_line.deleted"] * 3 + [
        "entry_line.created"] * 2
    assert edit[0]["before_json"] == creation[0]["after_json"]
    assert edit[0]["operation_id"] != creation[0]["operation_id"]
    assert json.loads(edit[0]["before_json"])["total_debit_centimes"] == 30
    after = json.loads(edit[0]["after_json"])
    assert after["description"] == label.strip()
    assert after["total_credit_centimes"] == 2**63 - 1
    assert json.loads(edit[-1]["after_json"])["credit_centimes"] == 2**63 - 1
    db.delete_entry(eid)
    with closing(Database(db.db_path)) as reopened:
        assert reopened.get_entry(eid) is None
        deleted = events(reopened.conn)[-3:]
        assert [r["event_type"] for r in deleted] == ["entry.deleted"] + ["entry_line.deleted"] * 2
        assert all(r["company_id"] == r["fiscal_year_id"] == 1 and r["after_json"] is None for r in deleted)
        assert {r["before_json"] for r in deleted} == {r["after_json"] for r in (edit[0], *edit[-2:])}


def test_masters_closure_and_cascades(books):
    db, args = books
    db.update_company(1, name="Revised")
    db.upsert_account(1, "530", "", "", "Cash")
    db.upsert_journal(1, "OD", "", "", "Other")
    db.upsert_tiers(1, "A", "Changed")
    db.set_fiscal_year_closed(1, True)
    db.set_fiscal_year_closed(1, False)
    with db.conn:
        db.conn.execute("UPDATE fiscal_years SET year_label='FY26'")
    db.delete_company(1)
    rows = events(db.conn)
    assert {e for e in EVENT_TYPES if not e.startswith("entry")} == {r["event_type"] for r in rows}
    closed, opened = [r for r in rows if r["event_type"] in ("fiscal_year.closed", "fiscal_year.reopened")]
    assert json.loads(closed["before_json"])["is_closed"] == 0
    assert closed["after_json"] == opened["before_json"]
    assert json.loads(opened["before_json"])["is_closed"] == 1
    assert rows[-1]["event_type"] == "company.deleted"
    assert json.loads(rows[-1]["before_json"])["name"] == "Revised"
    assert all(r["company_id"] == 1 for r in rows)
    assert len({r["operation_id"] for r in rows if r["event_type"].endswith(".deleted")}) == 1


@pytest.mark.parametrize("recursive", [0, 1])
@pytest.mark.parametrize("foreign_keys", [0, 1])
def test_external_dml_conflicts_and_append_only(books, recursive, foreign_keys):
    db, args = books
    db.save_entry(**args, status="draft")
    with closing(sqlite3.connect(db.db_path)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA recursive_triggers={recursive}")
        conn.execute(f"PRAGMA foreign_keys={foreign_keys}")
        with conn:
            conn.execute("INSERT INTO entry_lines(entry_id,line_no,account_code) VALUES(1,4,'530')")
            conn.execute("UPDATE entry_lines SET debit_centimes=1 WHERE id=4")
            conn.execute("DELETE FROM entry_lines WHERE id=4")
            conn.execute("UPDATE entries SET status='validated'")
        line, change, removal, posted = events(db.conn)[-4:]
        assert all(r["operation_id"] is None for r in (line, change, removal, posted))
        assert change["event_type"] == "entry_line.updated"
        assert line["after_json"] == change["before_json"]
        assert change["after_json"] == removal["before_json"]
        assert json.loads(removal["before_json"])["debit_centimes"] == 1
        assert posted["event_type"] == "entry.validated"
        assert json.loads(posted["before_json"])["status"] == "draft"
        assert json.loads(posted["after_json"])["status"] == "validated"
        before = events(conn)
        for sql in (
            "UPDATE audit_log SET source='sqlite'",
            "DELETE FROM audit_log",
            "INSERT OR REPLACE INTO audit_log SELECT * FROM audit_log WHERE event_id=1",
            "REPLACE INTO audit_log(rowid,event_type) VALUES(1,'company.created')",
            "UPDATE OR REPLACE audit_log SET event_id=1 WHERE event_id=2",
            "INSERT INTO audit_log SELECT * FROM audit_log WHERE event_id=1 "
            "ON CONFLICT(event_id) DO UPDATE SET entity_id=123",
            "INSERT INTO audit_log(event_type,entity_type,entity_id,company_id,after_json) "
            "VALUES('company.created','company',1,1,'{}')",
            "DELETE FROM audit_meta", "REPLACE INTO audit_meta(id) VALUES(1)",
            "UPDATE audit_meta SET activated_at='changed'",
        ):
            with pytest.raises(sqlite3.IntegrityError, match="append-only"), conn:
                conn.execute(sql)
        # Even an external writer deliberately opening the gate cannot overwrite a row.
        with pytest.raises(sqlite3.IntegrityError, match="append-only"), conn:
            conn.execute("UPDATE audit_meta SET writing=1")
            conn.execute("REPLACE INTO audit_log SELECT * FROM audit_log WHERE event_id=1")
        assert events(conn) == before
        with conn:
            conn.execute("INSERT INTO companies(code,name) VALUES('B','B'),('D','D')")
        for sql, expected in (
            ("INSERT INTO companies(code,name) VALUES('B','New') ON CONFLICT(code) DO UPDATE "
             "SET name=excluded.name", ["company.updated"]),
            ("UPDATE OR REPLACE companies SET code='D' WHERE code='B'", ["company.deleted", "company.updated"]),
            ("INSERT OR REPLACE INTO companies(code,name) VALUES('D','New')", ["company.deleted", "company.created"]),
        ):
            before = events(conn)
            if recursive:
                with conn:
                    conn.execute(sql)
                assert [r["event_type"] for r in events(conn)[len(before):]] == expected
            else:
                with pytest.raises(sqlite3.IntegrityError, match="recursive_triggers"), conn:
                    conn.execute(sql)
                assert events(conn) == before


def test_writer_lock_and_rollback(books):
    db, args = books
    before = events(db.conn)
    with closing(sqlite3.connect(db.db_path, timeout=0)) as peer:
        peer.row_factory = sqlite3.Row
        db.conn.execute("BEGIN IMMEDIATE")
        db.conn.execute("UPDATE companies SET name='Uncommitted'")
        assert events(db.conn)[-1]["event_type"] == "company.updated"
        assert events(peer) == before
        with pytest.raises(sqlite3.OperationalError, match="locked"), peer:
            peer.execute("UPDATE companies SET name='Competing'")
        db.conn.rollback()
        assert events(peer) == before and events(db.conn) == before
        with peer:
            peer.execute("UPDATE companies SET name='Committed'")
        db.update_company(1, name="Final")
        committed, final = events(db.conn)[-2:]
        assert json.loads(committed["after_json"])["name"] == "Committed"
        assert committed["after_json"] == final["before_json"]
    with pytest.raises(sqlite3.DatabaseError, match="authorized"), db.conn:
        db.conn.execute("UPDATE audit_meta SET writing=1")


@pytest.mark.parametrize("failure", ["ABORT,'injected'", "IGNORE", "FAIL,'injected'"])
def test_audit_failure_aborts_save_delete_and_seed(books, failure):
    db, args = books
    draft = db.save_entry(**args, status="draft")
    db.conn.execute(f"""CREATE TRIGGER fail_event BEFORE INSERT ON audit_log
        WHEN NEW.event_type IN ('entry_line.created','entry_line.deleted','account.created')
        BEGIN SELECT RAISE({failure}); END""")
    before = snapshot(db.db_path)
    for action in (lambda: db.save_entry(**args), lambda: db.delete_entry(draft),
                   lambda: db.seed_scf_accounts(1)):
        with pytest.raises(AccountingValidationError, match="injected|Missing audit event|FOREIGN KEY constraint failed"):
            action()
        assert not db.conn.in_transaction and snapshot(db.db_path) == before


def test_invalid_operations_do_not_leave_events(books):
    db, args = books
    eid = db.save_entry(**args, status="draft")
    db.set_fiscal_year_closed(1, True)
    before = snapshot(db.db_path)
    for action in (lambda: db.save_entry(**args), lambda: db.validate_entry(eid), lambda: db.delete_entry(eid)):
        with pytest.raises(AccountingValidationError):
            action()
        assert snapshot(db.db_path) == before


@pytest.mark.parametrize("source", [0, 1, 2])
def test_upgrade_to_v3(legacy, source):
    if source:
        migration.migrate(legacy, target_version=source)
    before = snapshot(legacy)
    with pytest.raises(SchemaError, match="Migration required"):
        Database(legacy)
    assert snapshot(legacy) == before
    backup = migration.migrate(legacy, target_version=3)
    assert snapshot(backup) == before
    assert migration.migrate(legacy, target_version=3) is None
    assert len(list(legacy.parent.glob("*.pre-v3-*.bak"))) == 1
    if source:
        tables = snapshot(legacy)[2]
        assert {k: tables[k] for k in before[2]} == before[2]
    assert snapshot(legacy)[0] == 3
    migration.migrate(legacy)
    with closing(Database(legacy)) as db:
        check_guards(db.conn)
        assert events(db.conn) == []
        assert db.get_entry(31)["total_debit"] == from_centimes(12345)
        db.set_fiscal_year_closed(9, False)
        db.delete_entry(31)
        rows = events(db.conn)
        assert [r["event_type"] for r in rows] == ["fiscal_year.reopened", "entry.deleted"] + ["entry_line.deleted"] * 3
        assert all((r["company_id"], r["fiscal_year_id"]) == (5, 9) for r in rows)


@pytest.mark.parametrize("source", [0, 1, 2])
def test_audit_install_failure_rolls_back_all_stages(legacy, source, monkeypatch):
    if source:
        migration.migrate(legacy, target_version=source)
    before = snapshot(legacy)
    install = migration.install_audit

    def failing(conn):
        install(conn)
        raise sqlite3.OperationalError("injected after audit install")

    monkeypatch.setattr(migration, "install_audit", failing)
    with pytest.raises(migration.MigrationError, match="injected after audit install"):
        migration.migrate(legacy, target_version=3)
    backup, = legacy.parent.glob("*.pre-v3-*.bak")
    assert snapshot(legacy) == snapshot(backup) == before


def test_import_demo_and_opening(tmp_path):
    from openpyxl import Workbook
    from app.importers import import_entries_from_excel

    with closing(Database(tmp_path / "demo.db")) as db:
        company, year = db.ensure_initial_data()
        assert len(history(db.conn, company, event_type="entry.validated")) == 13
        path = tmp_path / "synthetic.xlsx"
        workbook = Workbook()
        workbook.active.append(["account_code", "debit", "credit", "reference"])
        workbook.active.append(["530", "0.30", None, "Audit sample"])
        workbook.active.append(["700", None, "0.30", "Audit sample"])
        workbook.save(path)
        assert import_entries_from_excel(db, company, year, path, status="validated") == (1, [])
        imported = events(db.conn)[-4:]
        assert [r["event_type"] for r in imported] == [
            "entry.created", "entry_line.created", "entry_line.created", "entry.validated"]
        assert len({r["operation_id"] for r in imported}) == 1
        new_year = AccountingEngine(db).close_fiscal_year(company, year)
        opening, = db.get_entries(new_year)
        posted, = history(db.conn, company, fiscal_year_id=new_year, event_type="entry.validated")
        assert posted["entity_id"] == opening["id"]
        assert history(db.conn, company, fiscal_year_id=year)[0]["event_type"] == "fiscal_year.closed"


def test_query_filters_and_stable_pages(books):
    db, args = books
    other = db.create_company("B", "Other")
    eid = db.save_entry(**args)
    rows = history(db.conn, 1)
    assert all(row["company_id"] == 1 for row in rows)
    assert [r["company_id"] for r in history(db.conn, other)] == [other]
    assert rows == sorted(rows, key=lambda r: (r["occurred_at"], r["event_id"]), reverse=True)
    first = history(db.conn, 1, limit=3)
    assert len(first) == 3
    cursor = first[-1]["occurred_at"], first[-1]["event_id"]
    db.update_company(1, name="Another")
    assert first + history(db.conn, 1, before=cursor) == rows
    day = datetime.fromisoformat(rows[0]["occurred_at"][:-1]).date()
    assert history(db.conn, 1, fiscal_year_id=1, event_type="entry.validated", entity_id=eid,
                   from_date=str(day), to_date=str(day)) == rows[:1]
    for kwargs in (dict(fiscal_year_id=2), dict(entity_id=500), dict(event_type="' OR 1=1 --"),
                   dict(from_date=str(day + timedelta(days=1))), dict(to_date=str(day - timedelta(days=1)))):
        assert not history(db.conn, 1, **kwargs)
    for kwargs in (dict(limit=-1), dict(limit=201), dict(from_date="2026-02-29"),
                   dict(from_date="2026-04-02", to_date="2026-04-01")):
        with pytest.raises(ValueError):
            history(db.conn, 1, **kwargs)


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_history_view_read_only_and_deleted_filters(books, lang, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QPushButton, QTableWidget
    from app.i18n import tr
    from app.ui.audit_view import AuditView

    app = QApplication.instance() or QApplication([])
    db, args = books
    other = db.create_company("B", "Deleted")
    db.create_fiscal_year(other, "2025", "2025-01-01", "2025-12-31")
    db.delete_company(other)
    eid = db.save_entry(**args, status="draft")
    db.delete_entry(eid)
    monkeypatch.setattr(AuditView, "PAGE_SIZE", 3)
    before = snapshot(db.db_path)
    with closing(AuditView(db)) as view:
        if lang == "ar":
            view.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        view.set_context(1, 1, lang)
        assert view.table.editTriggers() == QTableWidget.EditTrigger.NoEditTriggers
        assert view.before.isReadOnly() and view.after.isReadOnly()
        assert set(view.findChildren(QPushButton)) == {view.apply, view.older, view.newer}
        assert view.labels["audit_before"].text() == tr("audit_before", lang) != "audit_before"
        assert all("audit_" not in view.event.itemText(i) for i in range(view.event.count()))
        assert view.table.rowCount() == 3
        first = view.rows
        view.older.click()
        assert first != view.rows and view.newer.isEnabled()
        view.newer.click()
        assert first == view.rows
        view.year.setCurrentIndex(view.year.findData(1))
        view.event.setCurrentIndex(view.event.findData("entry.deleted"))
        view.entity.setText(str(eid))
        view.apply.click()
        assert view.table.rowCount() == 1
        assert json.loads(view.before.toPlainText())["description"] == "Sale"
        assert view.after.toPlainText() == "—"
        view.entity.clear()
        view.event.setCurrentIndex(view.event.findData("fiscal_year.deleted"))
        view.company.setCurrentIndex(view.company.findData(other))
        view.year.setCurrentIndex(view.year.findData(2))
        view.apply.click()
        assert view.rows[0]["company_id"] == other
        assert json.loads(view.before.toPlainText())["year_label"] == "2025"
        view.start.setText("invalid")
        view.apply.click()
        assert view.table.rowCount() == 0 and view.message.text() == tr("audit_invalid", lang)
        assert view.before.toPlainText() == ""
    assert snapshot(db.db_path) == before


@pytest.mark.parametrize("foreign_keys", [0, 1])
@pytest.mark.parametrize("recursive", [0, 1])
def test_direct_draft_lifecycle_and_json_text(books, foreign_keys, recursive):
    db, args = books
    with closing(sqlite3.connect(db.db_path)) as conn, conn:
        conn.execute(f"PRAGMA foreign_keys={foreign_keys}")
        conn.execute(f"PRAGMA recursive_triggers={recursive}")
        conn.execute("""INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_number,entry_date,status)
                        VALUES(1,1,1,'TEST','2026-01-01','draft')""")
        conn.execute("UPDATE entries SET description=json_object('text',1)")
        conn.execute("INSERT INTO entry_lines(entry_id,line_no,account_code) VALUES(1,1,'530')")
        conn.execute("DELETE FROM entries")
        if not foreign_keys:
            # Without the FK cascade only the subsequent explicit deletion is audited.
            assert conn.execute("SELECT count(*) FROM entry_lines").fetchone()[0] == 1
            conn.execute("DELETE FROM entry_lines")
    rows = events(db.conn)[-5:]
    assert [r["event_type"] for r in rows] == [
        "entry.created", "entry.updated", "entry_line.created", "entry.deleted", "entry_line.deleted"]
    assert all((r["company_id"], r["fiscal_year_id"]) == (1, 1) for r in rows)
    assert json.loads(rows[1]["after_json"])["description"] == '{"text":1}'
    assert rows[1]["after_json"] == rows[3]["before_json"]


@pytest.mark.parametrize("policy", ["IGNORE", "REPLACE"])
def test_outer_conflict_policy_cannot_skip_audit(books, policy):
    db, args = books
    with closing(sqlite3.connect(db.db_path)) as conn:
        conn.execute("""CREATE TRIGGER skip_append BEFORE INSERT ON audit_log
                        BEGIN SELECT RAISE(IGNORE); END""")
        before = snapshot(db.db_path)
        with pytest.raises(sqlite3.IntegrityError, match="Missing audit event"):
            conn.execute(f"UPDATE OR {policy} companies SET name='Must abort'")
        conn.commit()  # Prove that the statement itself rolled back.
        assert snapshot(db.db_path) == before
        conn.execute("DROP TRIGGER skip_append")
        conn.execute("CREATE UNIQUE INDEX extra_key ON audit_log(occurred_at,event_id)")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(f"UPDATE OR {policy} companies SET name='Unsupported index'")
        conn.commit()
        assert snapshot(db.db_path)[2] == before[2]
