"""Full reversals on synthetic databases only."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
import json
import sqlite3
from threading import Barrier

import pytest

from app import migrate as migration
from app.accounting_engine import AccountingEngine
from app.audit import history
from app.database import AccountingValidationError, Database
from app.money import MAX_CENTIMES, from_centimes
from app.schema import SchemaError, inspect_schema
from tests.historical_vouchers import historical_books
from tests.test_phase1a3_migration import legacy, snapshot
from tests.test_phase1b1_posting import books
from tests.test_phase1b2_audit import check_guards, events


def reverse(db, eid, day="2026-02-01", reason="Duplicate invoice"):
    return db.reverse_entry(1, 1, eid, day, reason)


def test_full_inverse_and_dated_reports(books):
    db, args = books
    eid = db.save_entry(**args, status="draft")
    with db.conn:
        db.conn.execute("UPDATE entry_lines SET line_no=line_no*5, label='  '||id||'  '")
        db.conn.execute("UPDATE entries SET reference=NULL")
    before = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError, match="err_document_reference"):
        db.validate_entry(eid)
    assert snapshot(db.db_path) == before
    with db.conn:
        db.conn.execute("UPDATE entries SET reference=? WHERE id=?", (args["reference"], eid))
    db.validate_entry(eid)
    check_full_inverse(db, eid)


def test_historical_null_reference_inverse():
    with historical_books(null_reference=True) as old:
        assert old.get_entry(1)["reference"] is None
        check_full_inverse(old, 1)


def check_full_inverse(db, eid):
    engine = AccountingEngine(db)
    original = db.get_entry(eid)
    before = engine.get_trial_balance(1, 1)
    ledger = engine.get_grand_livre(1, 1)
    assert before["totals"]["closing_debit"] == before["totals"]["period_credit"] == Decimal("0.30")
    rid = reverse(db, eid)
    assert db.get_entry(eid) == original
    result = db.get_entry(rid)
    for key in ("journal_id", "company_id", "fiscal_year_id", "reference", "status"):
        assert original[key] == result[key]
    assert result["status"] == "validated" and result["entry_number"] == "OD-2026-0002"
    assert result["total_credit"] == original["total_debit"] == result["total_debit"] == original["total_credit"]
    for a, b in zip(original["lines"], result["lines"], strict=True):
        assert a["id"] != b["id"]
        for key in ("account_code", "tiers_id", "line_no", "label"):
            assert a[key] == b[key]
        assert (a["debit"], a["credit"]) == (b["credit"], b["debit"])
    assert db.conn.execute("""SELECT account_code,tiers_id FROM entry_lines GROUP BY account_code,tiers_id
                              HAVING sum(debit_centimes-credit_centimes)<>0""").fetchall() == []
    assert engine.get_trial_balance(1, 1, to_date="2026-01-31") == before
    assert engine.get_grand_livre(1, 1, to_date="2026-01-31") == ledger
    after = engine.get_trial_balance(1, 1)["totals"]
    assert after["period_debit"] == after["period_credit"] == Decimal("0.60")
    assert after["closing_debit"] == after["closing_credit"] == 0
    assert engine.get_tcr(1)["net_result"] == 0


def test_maximum_and_shared_operation(books):
    db, args = books
    args["lines"] = [{"account_code": "530", "debit": from_centimes(MAX_CENTIMES)},
                     {"account_code": "700", "credit": from_centimes(MAX_CENTIMES)}]
    eid = db.save_entry(**args)
    prior = events(db.conn)
    rid = reverse(db, eid, args["entry_date"], "  قيد مكرر  ")
    link = db.reversal_link(eid)
    assert db.reversal_link(rid) == link and link["reversal_entry_id"] == rid
    assert link["reason"] == "قيد مكرر"
    rows = events(db.conn)
    assert rows[:len(prior)] == prior
    rows = rows[len(prior):]
    assert [r["event_type"] for r in rows] == [
        "entry.created", "entry_line.created", "entry_line.created", "entry.validated", "entry.reversed"]
    assert all(r["actor_id"] is None and (r["company_id"], r["fiscal_year_id"]) == (1, 1) for r in rows)
    assert {r["operation_id"] for r in rows} == {link["operation_id"]}
    assert len(link["operation_id"]) == 32
    assert json.loads(rows[1]["after_json"])["credit_centimes"] == MAX_CENTIMES
    assert json.loads(rows[2]["after_json"])["debit_centimes"] == MAX_CENTIMES
    event, = history(db.conn, 1, fiscal_year_id=1, event_type="entry.reversed", entity_id=eid)
    assert event == rows[-1] and event["occurred_at"] == link["created_at"] and link["created_at"].endswith("Z")
    assert json.loads(event["after_json"]) == dict(original_entry_id=eid, reversal_entry_id=rid,
                                                   reason=link["reason"], created_at=link["created_at"])
    with closing(Database(db.db_path)) as reopened:
        assert reopened.reversal_link(eid) == link
        assert reopened.get_entry(rid)["total_debit"] == from_centimes(MAX_CENTIMES)


@pytest.mark.parametrize("day", ["", None, "2026-02-29", "2026-01-01", "2027-01-01", "20260103"])
def test_bad_dates(books, day):
    db, args = books
    eid = db.save_entry(**args)
    prior = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError):
        reverse(db, eid, day)
    assert snapshot(db.db_path) == prior


@pytest.mark.parametrize("reason", [None, "", "\t \n\u00a0", "...", "\u200b", "abc\x00def", 1])
def test_bad_reasons(books, reason):
    db, args = books
    eid = db.save_entry(**args)
    with pytest.raises(AccountingValidationError, match="err_reversal_reason"):
        reverse(db, eid, reason=reason)
    assert not db.reversal_link(eid) and len(db.get_entries(1)) == 1


def test_eligibility_scope_and_repeat_requests(books):
    db, args = books
    eid = db.save_entry(**args)
    draft = db.save_entry(**args, status="draft")
    other = db.create_company("B", "Other")
    year = db.create_fiscal_year(1, "2027", "2027-01-01", "2027-12-31")
    prior = snapshot(db.db_path)
    for request in [(1, 1, draft), (1, 1, 999), (other, 1, eid), (1, year, eid)]:
        assert not db.can_reverse_entry(*request)
        with pytest.raises(AccountingValidationError):
            db.reverse_entry(*request, "2026-04-01", "Correction")
    with pytest.raises(TypeError):
        db.reverse_entry(1, 1, eid, "2026-04-01", "Partial", lines=args["lines"][:1])
    assert snapshot(db.db_path) == prior
    db.set_fiscal_year_closed(1, True)
    with pytest.raises(AccountingValidationError, match="err_closed_year"):
        reverse(db, eid)
    db.set_fiscal_year_closed(1, False)
    rid = reverse(db, eid, "2026-12-31")
    prior = snapshot(db.db_path)
    for target in (eid, rid):
        assert not db.can_reverse_entry(1, 1, target)
        with pytest.raises(AccountingValidationError):
            reverse(db, target, "2026-12-31")
    assert snapshot(db.db_path) == prior


def test_unavailable_account_and_invalid_historical_date(books):
    db, args = books
    eid = db.save_entry(**args)
    for sql in ("UPDATE accounts SET is_active=0", "UPDATE fiscal_years SET start_date='2026-01-10'"):
        with db.conn:
            db.conn.execute("UPDATE accounts SET is_active=1")
            db.conn.execute(sql)
        before = snapshot(db.db_path)
        assert not db.can_reverse_entry(1, 1, eid)
        with pytest.raises(AccountingValidationError):
            reverse(db, eid)
        assert snapshot(db.db_path) == before


@pytest.mark.parametrize("stage", [
    "BEFORE INSERT ON entry_lines WHEN NEW.line_no=2",
    "BEFORE UPDATE ON entries WHEN NEW.status='validated'",
    "BEFORE INSERT ON entry_reversals",
    "BEFORE INSERT ON audit_log WHEN NEW.event_type='entry.reversed'",
    "BEFORE INSERT ON audit_log WHEN NEW.event_type='entry.validated'",
])
@pytest.mark.parametrize("failure", ["ABORT,'injected'", "IGNORE", "FAIL,'injected'"])
def test_atomic_failure_at_each_stage(books, stage, failure):
    db, args = books
    eid = db.save_entry(**args)
    db.conn.execute(f"CREATE TRIGGER fail_step {stage} BEGIN SELECT RAISE({failure}); END")
    prior = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError):
        reverse(db, eid)
    assert not db.conn.in_transaction and snapshot(db.db_path) == prior
    db.conn.execute("DROP TRIGGER fail_step")
    assert reverse(db, eid) == 2


def test_racing_connections(books):
    db, args = books
    eid = db.save_entry(**args)
    start = Barrier(2)

    def compete(_):
        with closing(Database(db.db_path)) as writer:
            start.wait(timeout=10)
            try:
                return reverse(writer, eid)
            except AccountingValidationError as error:
                assert str(error) == "err_reversal_invalid"
                return None

    with ThreadPoolExecutor(2) as pool:
        assert set(pool.map(compete, range(2))) == {None, 2}
    assert len(db.get_entries(1)) == 2 and db.reversal_link(eid)["reversal_entry_id"] == 2
    assert len(history(db.conn, 1, event_type="entry.reversed")) == 1


_INSERT = "INTO entry_reversals(original_entry_id,reversal_entry_id,reason,operation_id)"


@pytest.mark.parametrize("recursive", [0, 1])
@pytest.mark.parametrize("foreign_keys", [0, 1])
def test_sql_conflict_policies_and_immutability(books, recursive, foreign_keys):
    db, args = books
    assert db.save_entry(**args) == 1
    assert reverse(db, 1) == 2
    db.save_entry(**args)
    db.save_entry(**args)
    conn = db.conn
    conn.execute(f"PRAGMA recursive_triggers={recursive}")
    conn.execute(f"PRAGMA foreign_keys={foreign_keys}")
    before = snapshot(db.db_path)
    for sql in [
        "UPDATE entry_reversals SET reason='edited'",
        "UPDATE OR REPLACE entry_reversals SET rowid=3",
        "DELETE FROM entry_reversals",
        "DELETE FROM entries WHERE id=2",
        "DELETE FROM fiscal_years",
        "UPDATE entry_lines SET label='changed' WHERE entry_id=2",
        "REPLACE INTO entry_reversals(rowid,reversal_entry_id,reason,operation_id) VALUES(1,3,'x','y')",
        f"INSERT OR REPLACE {_INSERT} VALUES(3,2,'x','y')",
        f"INSERT OR REPLACE {_INSERT} SELECT 3,4,'x',operation_id FROM entry_reversals",
        f"INSERT OR IGNORE {_INSERT} VALUES(2,1,'cycle','y')",
        f"INSERT OR FAIL {_INSERT} VALUES(2,3,'chain','y')",
        f"INSERT {_INSERT} VALUES(3,1,'chain','y')",
        f"INSERT {_INSERT} VALUES(1,4,'x','y') ON CONFLICT DO UPDATE SET reason=excluded.reason",
        f"INSERT {_INSERT} VALUES(3,2,'x','y') ON CONFLICT DO NOTHING",
        f"INSERT {_INSERT} VALUES(3,3,'self','y')",
    ]:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql)
        conn.commit()
        assert snapshot(db.db_path) == before
    conn.execute("CREATE UNIQUE INDEX extra_reversal ON entry_reversals(reason)")
    with pytest.raises(sqlite3.IntegrityError, match="err_reversal_locked"), conn:
        conn.execute(f"REPLACE {_INSERT} VALUES(3,4,'Duplicate invoice','x')")
    assert snapshot(db.db_path)[2] == before[2]


def inverse_args(args):
    return {**args, "lines": [{**ln, "debit": ln.get("credit", 0), "credit": ln.get("debit", 0)}
                              for ln in args["lines"]]}


def test_no_retroactive_link_or_fabricated_event(books):
    db, args = books
    db.save_entry(**args)
    db.save_entry(**inverse_args(args))
    before = snapshot(db.db_path)
    sql = f"INSERT {_INSERT} VALUES(1,2,'Retroactive','fake')"
    with closing(sqlite3.connect(db.db_path)) as raw:
        raw.execute("PRAGMA foreign_keys=ON")
        raw.execute("PRAGMA recursive_triggers=ON")
        with pytest.raises(sqlite3.OperationalError, match="reversal_allowed"), raw:
            raw.execute("UPDATE audit_meta SET operation_id='fake'")
            raw.execute(sql)
        with pytest.raises(sqlite3.IntegrityError), raw:
            raw.execute("UPDATE audit_meta SET writing=1")
            raw.execute("""INSERT INTO audit_log(event_type,entity_type,entity_id,company_id,after_json)
                           VALUES('entry.reversed','entry',1,1,'{}')""")
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute("UPDATE audit_meta SET operation_id='fake'")
        db.conn.execute(sql)
    assert snapshot(db.db_path) == before


def test_independent_sql_content_checks(books):
    db, args = books
    eid = db.save_entry(**args)
    inverse = inverse_args(args)
    year = db.create_fiscal_year(1, "B", "2026-01-01", "2026-12-31")
    company = db.create_company("B", "Other")
    fy = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
    journal = db.upsert_journal(company, "OD", "", "", "")
    for code in ("530", "700"):
        db.upsert_account(company, code, "", "", "Other")
    second = db.upsert_journal(1, "BQ", "", "", "")
    first, middle, last = inverse["lines"]
    invalid = [
        args, {**inverse, "status": "draft"}, {**inverse, "journal_id": second},
        {**inverse, "entry_date": "2026-01-01"}, {**inverse, "reference": "changed"},
        {**inverse, "fiscal_year_id": year},
        {**inverse, "company_id": company, "fiscal_year_id": fy, "journal_id": journal,
         "lines": [{**first, "tiers_id": None}, middle, last]},
        {**inverse, "lines": [{**first, "tiers_id": None}, middle, last]},
        {**inverse, "lines": [middle, first, last]},
        {**inverse, "lines": [{**first, "label": "other"}, middle, last]},
        {**inverse, "lines": [{**first, "credit": "0.30"}, last]},
        {**inverse, "lines": [first, {**last, "debit": "0.10"}]},
    ]
    ids = [db.save_entry(**case) for case in invalid]
    # Exercise the SQL invariants independently of the connection permission.
    db.conn.create_function("reversal_allowed", 4, lambda *row: 1)
    for rid in ids:
        with pytest.raises(sqlite3.IntegrityError, match="err_reversal_invalid"), db.conn:
            db.conn.execute("UPDATE audit_meta SET operation_id='test'")
            db.conn.execute(f"INSERT {_INSERT} VALUES(?,?,'Reason','test')", (eid, rid))
    assert not db.reversal_link(eid)


def populate_v3(path):
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("UPDATE fiscal_years SET is_closed=0")
        conn.execute("UPDATE entries SET status='validated'")
        conn.execute("""INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_number,entry_date,
                     reference,status,total_debit_centimes,total_credit_centimes)
                     VALUES(5,9,8,'OD-2026-0002','2026-01-06','TEST','draft',12345,12345)""")
        conn.execute("""INSERT INTO entry_lines(entry_id,line_no,account_code,tiers_id,label,
                     debit_centimes,credit_centimes)
                     SELECT 83,line_no,account_code,tiers_id,label,credit_centimes,debit_centimes
                     FROM entry_lines WHERE entry_id=31""")
        conn.execute("UPDATE entries SET status='validated' WHERE id=83")
        conn.execute("UPDATE sqlite_sequence SET seq=200 WHERE name='audit_log'")


@pytest.mark.parametrize("source", [0, 1, 2, 3])
def test_verified_migration_and_idempotence(legacy, source):
    if source:
        migration.migrate(legacy, target_version=source)
    if source == 3:
        populate_v3(legacy)
    before = snapshot(legacy)
    with pytest.raises(SchemaError, match="Migration required"):
        Database(legacy)
    assert snapshot(legacy) == before
    backup = migration.migrate(legacy, target_version=4)
    assert snapshot(backup) == before and ".pre-v4-" in backup.name
    after = snapshot(legacy)
    assert after[0] == 4 and not after[2]["entry_reversals"]
    if source:
        assert {k: after[2][k] for k in before[2]} == before[2]
    assert migration.migrate(legacy, target_version=4) is None and snapshot(legacy) == after
    assert list(legacy.parent.glob("*.pre-v4-*.bak")) == [backup]
    migration.migrate(legacy)
    with closing(Database(legacy)) as db:
        check_guards(db.conn)
        assert inspect_schema(db.conn) == "current"
        assert db.get_entry(31)["total_credit"] == Decimal("123.45")
        assert not db.reversal_link(31)
        if source == 3:
            assert len(events(db.conn)) == 7
            assert AccountingEngine(db).get_trial_balance(5, 9)["totals"]["closing_debit"] == 0
            rid = db.reverse_entry(5, 9, 31, "2026-02-02", "Review")
            assert rid == 84 and events(db.conn)[7]["event_id"] == 201
            assert db.reversal_link(31)["reversal_entry_id"] == rid
        else:
            assert not events(db.conn)


@pytest.mark.parametrize("source", [0, 1, 2, 3])
def test_v4_rollback_and_preserved_backup(legacy, source, monkeypatch):
    if source:
        migration.migrate(legacy, target_version=source)
    if source == 3:
        populate_v3(legacy)
    before = snapshot(legacy)
    install = migration._install_v4

    def fail(conn):
        install(conn)
        raise sqlite3.OperationalError("injected v4 failure")

    monkeypatch.setattr(migration, "_install_v4", fail)
    with pytest.raises(migration.MigrationError, match="injected v4 failure"):
        migration.migrate(legacy, target_version=4)
    backup, = legacy.parent.glob("*.pre-v4-*.bak")
    assert snapshot(legacy) == snapshot(backup) == before


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_journal_confirmation_links_and_history(books, lang, monkeypatch):
    from PySide6.QtCore import QDate, QTimer
    from PySide6.QtWidgets import QApplication, QLabel, QMessageBox
    from app.i18n import fmt_amount, tr
    from app.ui.audit_view import AuditView
    from app.ui.journals_entry_view import JournalsEntryView, ReversalDialog

    app = QApplication.instance() or QApplication([])
    db, args = books
    draft = db.save_entry(**args, status="draft")
    eid = db.save_entry(**args)
    original = db.get_entry(eid)
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda parent, title, text: messages.append(text))
    run_dialog = ReversalDialog.exec
    decisions = iter(["cancel", "confirm"])

    def interact(dialog):
        labels = {label.text() for label in dialog.findChildren(QLabel)}
        assert {original["entry_number"], args["entry_date"], "OD", fmt_amount(Decimal(".30")) + " DZD",
                tr("reversal_confirm", lang)} <= labels
        assert dialog.date_edit.minimumDate() == QDate(2026, 1, 2)
        assert dialog.date_edit.maximumDate() == QDate(2026, 12, 31)
        assert dialog.cancel.text() == tr("cancel", lang)
        assert dialog.confirm.text() == tr("reverse_entry", lang) != "reverse_entry"
        for text in ("", "  ", "---"):
            dialog.reason.setText(text)
            assert not dialog.confirm.isEnabled()
        dialog.reason.setText("Duplicate")
        dialog.date_edit.setDate(QDate(2026, 3, 1))
        assert dialog.confirm.isEnabled()
        QTimer.singleShot(0, getattr(dialog, next(decisions)).click)
        return run_dialog(dialog)

    monkeypatch.setattr(ReversalDialog, "exec", interact)
    with closing(JournalsEntryView(db)) as view:
        view.set_context(1, 1, lang)
        assert not view.reverse_btn.isEnabled()
        view._load_entry(draft)
        assert not view.reverse_btn.isEnabled()
        db.set_fiscal_year_closed(1, True)
        view._load_entry(eid)
        assert not view.reverse_btn.isEnabled()
        db.set_fiscal_year_closed(1, False)
        view.entries_table.selectRow(0)
        assert view.reverse_btn.isEnabled() and not view.reverse_btn.isHidden()
        before = snapshot(db.db_path)
        view.reverse_btn.click()
        assert snapshot(db.db_path) == before and not messages
        view.reverse_btn.click()
        link = db.reversal_link(eid)
        assert link["reason"] == "Duplicate"
        assert messages == [tr("reversal_created", lang).format(number=link["reversal_number"])]
        assert view.editing_entry_id == link["reversal_entry_id"]
        assert view.date_edit.date() == QDate(2026, 3, 1)
        assert not view.reverse_btn.isEnabled() and original["entry_number"] in view.linked_btn.text()
        view.linked_btn.click()
        assert view.editing_entry_id == eid and not view.reverse_btn.isEnabled()
        assert view.linked_btn.text() == tr("reversed_by", lang).format(number=link["reversal_number"])
        view.linked_btn.click()
        assert view.editing_entry_id == link["reversal_entry_id"]
    with closing(AuditView(db)) as audit:
        audit.set_context(1, 1, lang)
        audit.event.setCurrentIndex(audit.event.findData("entry.reversed"))
        audit.apply.click()
        assert tr("audit_reversed", lang) in audit.event.currentText()
        assert len(audit.rows) == 1 and audit.rows[0]["entity_id"] == eid


@pytest.mark.parametrize("target", ["INSERT ON entries", "INSERT ON entry_lines", "UPDATE ON entries",
                                    "INSERT ON entry_reversals"])
def test_skipped_after_trigger_cannot_leave_incomplete_history(books, target):
    db, args = books
    eid = db.save_entry(**args)
    db.conn.execute(f"CREATE TRIGGER skip_history AFTER {target} BEGIN SELECT RAISE(IGNORE); END")
    before = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError):
        reverse(db, eid)
    assert snapshot(db.db_path) == before


def test_reject_damaged_v4_or_manual_version_downgrade(books):
    db, _ = books
    with pytest.raises(SchemaError, match="unexpected reversal"):
        with db.conn:
            db.conn.execute("BEGIN")
            db.conn.execute("PRAGMA user_version=3")
            inspect_schema(db.conn)
    db.conn.execute("DROP TRIGGER phase1b3_record")
    with pytest.raises(SchemaError, match="phase1b3_record"):
        Database(db.db_path)
