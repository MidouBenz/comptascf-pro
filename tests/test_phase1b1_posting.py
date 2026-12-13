"""Draft lifecycle and posting invariants on isolated SQLite databases."""

from contextlib import closing
from decimal import Decimal
import sqlite3

import pytest

from app import migrate as migration
from app.accounting_engine import AccountingEngine
from app.database import AccountingValidationError, Database
from app.schema import SchemaError
from tests.test_phase1a3_migration import legacy, snapshot


@pytest.fixture
def books(tmp_path):
    with closing(Database(tmp_path / "books.db")) as db:
        company = db.create_company("C", "Synthetic")
        year = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
        journal = db.upsert_journal(company, "OD", "", "", "General")
        tier = db.create_tiers(company, "A", "Party")
        for code in ("530", "700"):
            db.upsert_account(company, code, "", "", "Test")
        args = dict(company_id=company, fiscal_year_id=year, journal_id=journal,
                    entry_date="2026-01-02", reference="A", description="Sale",
                    lines=[{"account_code": "530", "tiers_id": tier, "debit": "0.10"},
                           {"account_code": "530", "debit": "0.20"},
                           {"account_code": "700", "credit": "0.30"}])
        yield db, args


def test_draft_lifecycle_and_posted_api(books):
    db, args = books
    draft = db.save_entry(**args, status="draft")
    updated = {**args, "description": "Corrected"}
    assert db.save_entry(**updated, entry_id=draft, status="draft") == draft
    assert db.get_entry(draft)["description"] == "Corrected"
    db.delete_entry(draft)
    assert db.get_entry(draft) is None
    assert db.conn.execute("SELECT count(*) FROM entry_lines").fetchone()[0] == 0

    for mode in ("immediate", "validate", "edit_and_post"):
        if mode == "immediate":
            eid = db.save_entry(**args)
        else:
            eid = db.save_entry(**args, status="draft")
            if mode == "validate":
                db.validate_entry(eid)
            else:
                assert db.save_entry(**updated, entry_id=eid) == eid
                assert db.get_entry(eid)["description"] == "Corrected"
        original = db.get_entry(eid)
        assert original["status"] == "validated"
        assert original["total_credit"] == original["total_debit"] == Decimal("0.30")
        for status in ("draft", "validated"):
            with pytest.raises(AccountingValidationError, match="err_validated_readonly"):
                db.save_entry(**updated, entry_id=eid, status=status)
        for action in (db.delete_entry, db.validate_entry):
            with pytest.raises(AccountingValidationError, match="err_validated_readonly"):
                action(eid)
        assert db.get_entry(eid) == original and not db.conn.in_transaction


@pytest.mark.parametrize("existing", [False, True])
def test_atomic_post_rollback_after_full_assembly(books, existing):
    db, args = books
    eid = db.save_entry(**args, status="draft") if existing else None
    db.conn.execute("""CREATE TRIGGER fail_last AFTER UPDATE OF status ON entries
        WHEN OLD.status='draft' AND NEW.status='validated'
          AND (SELECT count(*) FROM entry_lines WHERE entry_id=NEW.id)=3
        BEGIN SELECT RAISE(ABORT,'injected after posting'); END""")
    before = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError, match="injected after posting"):
        db.save_entry(**{**args, "description": "Changed"}, entry_id=eid)
    assert not db.conn.in_transaction and snapshot(db.db_path) == before


@pytest.mark.parametrize("recursive", [0, 1])
@pytest.mark.parametrize("foreign_keys", [0, 1])
def test_sql_immutability_including_replace_and_parent_actions(books, recursive, foreign_keys):
    db, args = books
    assert db.save_entry(**args) == 1
    assert db.save_entry(**args, status="draft") == 2
    before = snapshot(db.db_path)
    queries = [
        "UPDATE entries SET status='draft' WHERE id=1",
        "UPDATE entries SET reference='x' WHERE id=1",
        "UPDATE entries SET entry_number='X' WHERE id=1",
        "UPDATE entries SET entry_date='2026-05-01' WHERE id=1",
        "UPDATE entries SET total_debit_centimes=1 WHERE id=1",
        "UPDATE entries SET company_id=2 WHERE id=1",
        "UPDATE entries SET fiscal_year_id=2 WHERE id=1",
        "UPDATE entries SET journal_id=2 WHERE id=1",
        "UPDATE entries SET rowid=99 WHERE id=1",
        "DELETE FROM entries WHERE id=1",
        "INSERT INTO entry_lines(entry_id,line_no,account_code) VALUES(1,4,'530')",
        "UPDATE entry_lines SET label='x' WHERE id=1",
        "UPDATE entry_lines SET debit_centimes=1 WHERE id=1",
        "UPDATE entry_lines SET entry_id=2 WHERE id=1",
        "UPDATE entry_lines SET entry_id=1 WHERE id=4",
        "DELETE FROM entry_lines WHERE id=1",
        "INSERT OR REPLACE INTO entries(id,company_id,fiscal_year_id,journal_id,entry_number,entry_date,status) "
        "VALUES(1,1,1,1,'X','2026-02-01','draft')",
        "REPLACE INTO entries(company_id,fiscal_year_id,journal_id,entry_number,entry_date,status) "
        "SELECT company_id,fiscal_year_id,journal_id,entry_number,entry_date,'draft' FROM entries WHERE id=1",
        "UPDATE OR REPLACE entries SET id=1 WHERE id=2",
        "UPDATE OR REPLACE entries SET entry_number=(SELECT entry_number FROM entries WHERE id=1) WHERE id=2",
        "INSERT OR REPLACE INTO entry_lines(id,entry_id,line_no,account_code) VALUES(1,2,4,'530')",
        "UPDATE OR REPLACE entry_lines SET rowid=1 WHERE id=4",
        "INSERT INTO entry_lines(id,entry_id,line_no,account_code) VALUES(1,2,4,'530') "
        "ON CONFLICT(id) DO UPDATE SET label='x'",
        "REPLACE INTO companies(code,name) VALUES('C','Other')",
        "REPLACE INTO fiscal_years(company_id,year_label,start_date,end_date) "
        "VALUES(1,'2026','2026-01-01','2026-12-31')",
        "REPLACE INTO journals(company_id,code) VALUES(1,'OD')",
        "REPLACE INTO tiers(company_id,code,name) VALUES(1,'A','Other')",
        "REPLACE INTO accounts(company_id,code,class_num,account_type) VALUES(1,'530',5,'summary')",
        "DELETE FROM tiers WHERE id=1",
        "DELETE FROM journals WHERE id=1",
        "DELETE FROM companies WHERE id=1",
        "DELETE FROM fiscal_years WHERE id=1",
        "UPDATE tiers SET id=88 WHERE id=1",
        "UPDATE journals SET id=88 WHERE id=1",
        "UPDATE companies SET id=88 WHERE id=1",
        "UPDATE fiscal_years SET id=88 WHERE id=1",
    ]
    with closing(sqlite3.connect(db.db_path)) as conn:
        conn.execute(f"PRAGMA recursive_triggers={recursive}")
        conn.execute(f"PRAGMA foreign_keys={foreign_keys}")
        for sql in queries:
            with pytest.raises(sqlite3.IntegrityError), conn:
                conn.execute(sql)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert snapshot(db.db_path) == before


@pytest.mark.parametrize("change", [
    "DELETE FROM entry_lines",
    "UPDATE entry_lines SET credit_centimes=29 WHERE id=3",
    "UPDATE entries SET total_credit_centimes=31,total_debit_centimes=31",
    "UPDATE entry_lines SET credit_centimes=1 WHERE id=1",
    "UPDATE entry_lines SET line_no=1 WHERE id=2",
    "INSERT INTO entry_lines(entry_id,line_no,account_code) VALUES(1,4,'530')",
    "UPDATE accounts SET is_active=0 WHERE code='530'",
    "UPDATE fiscal_years SET is_closed=1",
    "UPDATE fiscal_years SET start_date='2026-03-01'",
    "UPDATE entry_lines SET debit_centimes=9223372036854775807 WHERE id IN (1,2)",
])
def test_validation_rechecks_stored_draft_through_both_paths(books, change):
    db, args = books
    eid = db.save_entry(**args, status="draft")
    with db.conn:
        db.conn.execute(change)
    before = snapshot(db.db_path)
    with pytest.raises(AccountingValidationError):
        db.validate_entry(eid)
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute("UPDATE entries SET status='validated'")
    assert snapshot(db.db_path) == before


def test_only_status_may_change_at_validation(books):
    db, args = books
    db.save_entry(**args, status="draft")
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute("""INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_number,entry_date,status)
                           VALUES(1,1,1,'X','2026-02-01','validated')""")
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute("UPDATE OR REPLACE entries SET status=NULL")
    for change in ("reference=NULL", "description='x'", "created_at='x'", "entry_number='x'",
                   "entry_date='2026-03-01'", "journal_id=2", "id=2", "total_debit_centimes=31"):
        with pytest.raises(sqlite3.IntegrityError), db.conn:
            db.conn.execute(f"UPDATE entries SET status='validated', {change}")
    with db.conn:
        db.conn.execute("UPDATE entries SET status='validated'")
    assert db.get_entry(1)["status"] == "validated"


@pytest.mark.parametrize("source", [0, 1])
def test_controlled_upgrade_preserves_posted_history(legacy, source):
    with closing(sqlite3.connect(legacy)) as conn, conn:
        conn.execute("UPDATE entries SET status='validated'")
    if source == 1:
        migration.migrate(legacy, target_version=1)
    before = snapshot(legacy)
    with pytest.raises(SchemaError, match="Migration required"):
        Database(legacy)
    assert snapshot(legacy) == before
    backup = migration.migrate(legacy, target_version=2)
    assert snapshot(backup) == before
    version, schema, records = snapshot(legacy)
    assert version == 2
    if source == 1:
        assert records == before[2]
    assert len([r for r in schema if r[1].startswith("phase1a1_")]) == 15
    assert migration.migrate(legacy, target_version=2) is None
    migration.migrate(legacy)
    with closing(Database(legacy)) as db:
        assert db.get_entry(31)["total_debit"] == Decimal("123.45")
        assert db.get_entry(31)["status"] == "validated"
        with pytest.raises(sqlite3.IntegrityError), db.conn:
            db.conn.execute("UPDATE entry_lines SET label='new' WHERE id=21")
        with pytest.raises(sqlite3.IntegrityError), db.conn:
            db.conn.execute("DELETE FROM entries WHERE id=31")


@pytest.mark.parametrize("source", [0, 1])
def test_v2_trigger_install_failure_rolls_back_entire_upgrade(legacy, source, monkeypatch):
    if source == 1:
        migration.migrate(legacy, target_version=1)
    before = snapshot(legacy)
    statements = list(migration.posting_statements())

    def partial_install():
        yield statements[0]
        raise sqlite3.OperationalError("injected trigger failure")

    monkeypatch.setattr(migration, "posting_statements", partial_install)
    with pytest.raises(migration.MigrationError, match="injected trigger failure"):
        migration.migrate(legacy, target_version=2)
    assert snapshot(legacy) == before
    backup, = legacy.parent.glob("*.pre-v2-*.bak")
    assert snapshot(backup) == before


def test_inconsistent_v1_history_and_missing_v2_guard_fail_closed(legacy):
    migration.migrate(legacy, target_version=1)
    with closing(sqlite3.connect(legacy)) as conn, conn:
        conn.execute("UPDATE entries SET status='validated', total_credit_centimes=1")
    before = snapshot(legacy)
    with pytest.raises(migration.MigrationError, match="Entry 31.*line totals"):
        migration.migrate(legacy, target_version=2)
    assert snapshot(legacy) == before
    assert not list(legacy.parent.glob("*.pre-v2-*.bak"))
    with closing(sqlite3.connect(legacy)) as conn, conn:
        conn.execute("UPDATE entries SET total_credit_centimes=12345")
    migration.migrate(legacy, target_version=2)
    with closing(sqlite3.connect(legacy)) as conn:
        conn.execute("DROP TRIGGER phase1b1_line_delete")
    with pytest.raises(SchemaError, match="phase1b1_line_delete"):
        Database(legacy)


def test_demo_and_opening_are_posted_and_protected(tmp_path):
    with closing(Database(tmp_path / "demo.db")) as db:
        company, year = db.ensure_initial_data()
        entries = db.get_entries(year)
        assert len(entries) == 13 and all(e["status"] == "validated" for e in entries)
        next_year = AccountingEngine(db).close_fiscal_year(company, year)
        opening, = db.get_entries(next_year)
        assert opening["status"] == "validated"
        with pytest.raises(AccountingValidationError, match="err_validated_readonly"):
            db.delete_entry(opening["id"])


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_journal_read_only_then_duplicate_and_validate(books, lang, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox, QTableWidget
    from app.i18n import tr
    from app.ui.journals_entry_view import JournalsEntryView

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    db, args = books
    posted = db.save_entry(**args)
    original = db.get_entry(posted)
    with closing(JournalsEntryView(db)) as view:
        view.set_context(1, 1, lang)
        view.entries_table.selectRow(0)
        assert view.editing_entry_id == posted
        assert view.readonly_notice.text() == tr("err_validated_readonly", lang)
        assert not view.readonly_notice.isHidden()
        assert view.ref_edit.isReadOnly() and view.desc_edit.isReadOnly() and view.date_edit.isReadOnly()
        assert view.lines_table.editTriggers() == QTableWidget.EditTrigger.NoEditTriggers
        for control in (view.journal_combo, view.lines_table.cellWidget(0, 0), view.lines_table.cellWidget(0, 1),
                        view.add_line_btn, view.rem_line_btn, view.auto_bal_btn, view.del_entry_btn,
                        view.val_btn, view.save_draft_btn, view.save_post_btn):
            assert not control.isEnabled()
        assert view.exp_pdf_btn.isEnabled() and view.exp_xls_btn.isEnabled()
        view.dup_btn.click()
        assert view.editing_entry_id is None and view.save_draft_btn.isEnabled()
        assert not view.ref_edit.isReadOnly() and view.lines_table.cellWidget(0, 0).isEnabled()
        view.save_draft_btn.click()
        copy = view.editing_entry_id
        assert copy != posted and db.get_entry(copy)["status"] == "draft"
        assert view.del_entry_btn.isEnabled() and view.val_btn.isEnabled()
        assert db.get_entry(copy)["reference"] == ""
        warnings = []
        monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, msg: warnings.append(msg))
        view.val_btn.click()
        assert warnings == [tr("err_document_reference", lang)]
        assert db.get_entry(copy)["status"] == "draft"
        view.ref_edit.setText("Duplicate test worksheet")
        view.save_draft_btn.click()
        assert view.editing_entry_id == copy
        view.val_btn.click()
        assert db.get_entry(copy)["status"] == "validated"
        assert not view.save_post_btn.isEnabled() and not view.del_entry_btn.isEnabled()
        view.new_btn.click()
        assert not view.ref_edit.isReadOnly() and view.save_post_btn.isEnabled()
        assert db.get_entry(posted) == original


def test_stale_draft_rechecks_third_party_ownership(books):
    db, args = books
    eid = db.save_entry(**args, status="draft")
    # An external client with foreign keys off left a dangling reference.
    with closing(sqlite3.connect(db.db_path)) as other, other:
        other.execute("PRAGMA foreign_keys=OFF")
        # v7 blocks this at the identity change. Recreate the pre-v7 damage
        # in this synthetic fixture and restore the guard before testing posting.
        with pytest.raises(sqlite3.IntegrityError):
            other.execute("UPDATE tiers SET id=2 WHERE id=1")
        guard = other.execute("SELECT sql FROM sqlite_schema WHERE name='phase1e3_tiers'").fetchone()[0]
        other.execute("DROP TRIGGER phase1e3_tiers")
        other.execute("UPDATE tiers SET id=2 WHERE id=1")
        other.execute(guard)
        other.execute("INSERT INTO companies(code,name) VALUES('B','Other')")
        other.execute("INSERT INTO tiers(id,company_id,code,name) VALUES(1,2,'B','Foreign')")
    with pytest.raises(AccountingValidationError, match="err_invalid_posting"):
        db.validate_entry(eid)
    with pytest.raises(sqlite3.IntegrityError, match="err_invalid_posting"), db.conn:
        db.conn.execute("UPDATE entries SET status='validated'")
    assert db.get_entry(eid)["status"] == "draft"


def test_sql_rejects_single_centime_difference_near_integer_limit(books):
    db, args = books
    maximum = "92233720368547758.07"
    args["lines"] = [{"account_code": "530", "debit": maximum}, {"account_code": "700", "credit": maximum}]
    db.save_entry(**args, status="draft")
    with db.conn:
        db.conn.execute("UPDATE entry_lines SET debit_centimes=debit_centimes-1 WHERE line_no=1")
    with pytest.raises(sqlite3.IntegrityError, match="err_invalid_posting"), db.conn:
        db.conn.execute("UPDATE entries SET status='validated'")
    with db.conn:
        db.conn.execute("UPDATE entry_lines SET debit_centimes=debit_centimes+1 WHERE line_no=1")
        db.conn.execute("UPDATE entries SET status='validated'")
    assert db.get_entry(1)["total_credit"] == Decimal(maximum)


def test_external_post_while_editor_holds_draft(books, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from app.i18n import tr
    from app.ui.journals_entry_view import JournalsEntryView

    app = QApplication.instance() or QApplication([])
    db, args = books
    eid = db.save_entry(**args, status="draft")
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, msg: warnings.append(msg))
    with closing(JournalsEntryView(db)) as view, closing(Database(db.db_path)) as other:
        view.set_context(1, 1, "fr")
        view.entries_table.selectRow(0)
        view.desc_edit.setText("Unsaved")
        other.validate_entry(eid)
        view.save_draft_btn.click()
        assert warnings == [tr("err_validated_readonly", "fr")]
        assert view.desc_edit.text() == "Sale" and view.desc_edit.isReadOnly()
        assert not view.del_entry_btn.isEnabled()


def test_excel_post_uses_same_lock_and_draft_can_still_be_edited(books, tmp_path):
    from app.importers import import_entries_from_excel
    from openpyxl import Workbook

    db, args = books
    path = tmp_path / "synthetic.xlsx"
    workbook = Workbook()
    workbook.active.append(["account_code", "debit", "credit", "reference"])
    workbook.active.append(["530", "0.30", None])
    workbook.active.append(["700", None, "0.30"])
    for status in ("draft", "validated"):
        # Distinct vouchers exercise both lifecycles without replaying a committed batch.
        workbook.active["D2"] = workbook.active["D3"] = f"TEST-{status}"
        workbook.save(path)
        assert import_entries_from_excel(db, 1, 1, path, status=status) == (1, [])
        entry, = db.get_entries(1, status=status)
        assert entry["total_debit"] == Decimal("0.30")
        if status == "draft":
            db.save_entry(**args, status="draft", entry_id=entry["id"])
        else:
            with pytest.raises(AccountingValidationError, match="err_validated_readonly"):
                db.delete_entry(entry["id"])
