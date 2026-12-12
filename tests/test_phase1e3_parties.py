"""Synthetic v7 party requirements, including genuine pre-v7 incomplete books."""

from contextlib import closing
from decimal import Decimal
import sqlite3

import pytest

from app import migrate, snapshots
from app.backup import BackupService
from app.closing import ClosingError, close, preflight
from app.database import AccountingValidationError, Database, LinePartyError
from app.excel_rows import ExcelError
from app.i18n import tr
from app.import_batches import commit_batch
from app.importers import import_excel, preview_import
from app.schema import SchemaError, inspect_schema
from tests.test_accounting_engine import qapp
from tests.test_phase0_diagnostics import isolated_env
from tests.test_phase1a3_migration import legacy, snapshot
from tests.test_phase1e1_import import excel, voucher


def save(env, code, party=None, *, journal="OD", **options):
    db, _, company, year, journals = env
    return db.save_entry(company, year, journals[journal], "2026-02-01", "TEST", "Sale", [
        dict(account_code="512", credit="1.01"),
        dict(account_code=code, debit="1.01", tiers_id=party),
    ], **options)


@pytest.mark.parametrize("code", ["401", "411", "404", "51209"])
@pytest.mark.parametrize("status", ["draft", "validated"])
def test_save_rejects_missing_and_invalid_before_numbering(isolated_env, code, status):
    db, _, company, year, _ = isolated_env
    db.upsert_account(company, "51209", "", "", "Custom", is_tiers_required=1)
    foreign = db.create_tiers(db.create_company("B", "Other"), "B", "Other")
    party = db.create_tiers(company, "A", "Local")
    before = snapshot(db.db_path)
    for value in (None, "", " ", 999, foreign, True, 2**64):
        with pytest.raises(LinePartyError, match=f"Line 2 .*Account {code}"):
            save(isolated_env, code, value, status=status)
    assert snapshot(db.db_path) == before
    entry = db.get_entry(save(isolated_env, code, party, status=status))
    assert entry["entry_number"] == "OD-2026-0001" and entry["status"] == status
    assert [line["tiers_id"] for line in entry["lines"]] == [None, party]
    assert entry["total_debit"] == Decimal("1.01")
    assert db.get_entries(year)[0]["id"] == 1


def test_edit_two_requirements_and_opening_journal(isolated_env):
    db, _, company, year, journals = isolated_env
    party = db.create_tiers(company, "A", "Party")
    eid = save(isolated_env, "411", party, status="draft")
    before = snapshot(db.db_path)
    with pytest.raises(LinePartyError):
        save(isolated_env, "401", journal="AN")
    for index, code in enumerate(("401", "411")):
        lines = [dict(account_code="401", credit=1, tiers_id=party),
                 dict(account_code="411", debit=1, tiers_id=party)]
        del lines[index]["tiers_id"]
        with pytest.raises(LinePartyError, match=code):
            db.save_entry(company, year, journals["OD"], "2026-01-01", "", "", lines, "draft", eid)
    assert snapshot(db.db_path) == before
    save(isolated_env, "401", party, entry_id=eid, status="draft")
    db.validate_entry(eid)
    rid = db.reverse_entry(company, year, eid, "2026-03-01", "Correction")
    assert db.get_entry(rid)["lines"][1]["tiers_id"] == party


@pytest.mark.parametrize("recursive", [0, 1])
def test_raw_writes_cannot_orphan_or_bypass(isolated_env, recursive):
    db, _, company, _, _ = isolated_env
    db.create_company("B", "Other")
    db.create_tiers(company, "A", "Local")
    db.create_tiers(2, "B", "Other")
    save(isolated_env, "411", 1, status="draft")
    before = snapshot(db.db_path)
    with closing(sqlite3.connect(db.db_path)) as raw:
        raw.execute("PRAGMA foreign_keys=OFF")
        raw.execute(f"PRAGMA recursive_triggers={recursive}")
        for sql in (
            "INSERT INTO entry_lines(entry_id,line_no,account_code) VALUES(1,3,'411')",
            "UPDATE entry_lines SET tiers_id=NULL WHERE line_no=2",
            "UPDATE entry_lines SET tiers_id='' WHERE line_no=2",
            "UPDATE entry_lines SET tiers_id=2 WHERE line_no=2",
            "UPDATE entry_lines SET account_code='401' WHERE line_no=1",
            "UPDATE entries SET company_id=2",
            "UPDATE entries SET rowid=3",
            "UPDATE accounts SET company_id=2 WHERE code='411'",
            "UPDATE accounts SET is_tiers_required=0 WHERE code='411'",
            "UPDATE accounts SET is_tiers_required=1 WHERE code='512'",
            "UPDATE accounts SET is_tiers_required=2 WHERE code='411'",
            "UPDATE OR REPLACE accounts SET is_tiers_required=NULL WHERE code='411'",
            "REPLACE INTO accounts(company_id,code,class_num) VALUES(1,'411',4)",
            "UPDATE tiers SET company_id=2 WHERE id=1",
            "UPDATE tiers SET rowid=9 WHERE id=1",
            "DELETE FROM tiers WHERE id=1",
        ):
            with pytest.raises(sqlite3.IntegrityError), raw:
                raw.execute(sql)
        with pytest.raises(sqlite3.DatabaseError), raw:
            raw.execute("INSERT INTO pending_party_reversal VALUES(1,2,'fake')")
        # A client with FKs off cannot hide usage by orphaning the year
        # or attach existing lines to a replacement header.
        with pytest.raises(sqlite3.IntegrityError, match="err_party_configuration"), raw:
            raw.execute("UPDATE fiscal_years SET id=9 WHERE id=1")
            raw.execute("UPDATE accounts SET is_tiers_required=0 WHERE code='411'")
        with pytest.raises(sqlite3.IntegrityError, match="err_invalid_posting"), raw:
            raw.execute("DELETE FROM entries WHERE id=1")
            raw.execute("""INSERT INTO entries(id,company_id,fiscal_year_id,journal_id,
                entry_number,entry_date,status) VALUES(1,1,1,1,'FAKE','2026-01-01','draft')""")
        assert snapshot(db.db_path) == before
        with raw:
            raw.execute("UPDATE entries SET status='validated'")
    assert db.get_entry(1)["status"] == "validated"


def incomplete_v6(path, status):
    migrate.migrate(path, target_version=6)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("PRAGMA recursive_triggers=ON")
        conn.execute("UPDATE audit_meta SET operation_id='synthetic'")
        conn.execute("UPDATE fiscal_years SET is_closed=0")
        conn.execute("UPDATE accounts SET is_tiers_required=1 WHERE code='530'")
        conn.execute("INSERT INTO journals(company_id,code,journal_type) VALUES(5,'AN','opening')")
        conn.execute("UPDATE entries SET status=?", (status,))
        conn.execute("UPDATE audit_meta SET operation_id=NULL")


def test_incomplete_draft_requires_repair_before_save_and_post(legacy):
    incomplete_v6(legacy, "draft")
    migrate.migrate(legacy)
    with closing(Database(legacy)) as db:
        before = snapshot(legacy)
        lines = db.get_entry(31)["lines"]
        args = (5, 9, 8, "2026-01-05", "TEST", "Vente", lines, "draft", 31)
        with pytest.raises(LinePartyError, match="530"):
            db.save_entry(*args)
        with pytest.raises(LinePartyError, match="530"):
            db.validate_entry(31)
        for sql in ("UPDATE entries SET status='validated'", "UPDATE entries SET reference='changed'",
                    "UPDATE entry_lines SET label='change' WHERE id=24"):
            with pytest.raises(sqlite3.IntegrityError, match="err_party_required"), db.conn:
                db.conn.execute(sql)
        assert snapshot(legacy) == before
        lines[1]["tiers_id"] = 7
        assert db.save_entry(*args) == 31
        db.validate_entry(31)
        assert not db.conn.execute("SELECT * FROM missing_required_parties").fetchall()
        assert db.get_entry(31)["entry_number"] == "OD-2026-0001"


def test_historical_inverse_and_unresolved_closing(legacy, tmp_path):
    incomplete_v6(legacy, "validated")
    before = snapshot(legacy)
    saved = BackupService(legacy).create_backup(tmp_path)
    assert snapshots.verify(saved.path).schema == 6
    with pytest.raises(SchemaError, match="Migration required"):
        Database(legacy)
    assert snapshot(migrate.migrate(legacy)) == before
    migrated = snapshot(legacy)[2]
    assert all(migrated[name] == data for name, data in before[2].items())
    with closing(Database(legacy)) as db:
        original = db.get_entry(31)
        issue, = db.conn.execute("SELECT * FROM missing_required_parties")
        assert (issue["line_id"], issue["account_code"], issue["debit_centimes"]) == (24, "530", 1)
        unchanged = snapshot(legacy)
        for action in (preflight, close):
            with pytest.raises(ClosingError, match="530"):
                action(db, 5, 9)
        with pytest.raises(LinePartyError):
            db.save_entry(5, 9, 8, "2026-01-05", "", "", original["lines"])
        with pytest.raises(sqlite3.IntegrityError), db.conn:
            db.conn.execute("UPDATE entry_lines SET tiers_id=7 WHERE id=24")
        # Even the correct source, target header and operation ID cannot
        # authorize an ordinary writer to copy the NULL dimension.
        with pytest.raises(sqlite3.IntegrityError, match="err_reversal_invalid"), db.conn:
            db.conn.execute("UPDATE audit_meta SET operation_id='fake'")
            db.conn.execute("""INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_number,
                entry_date,reference,description,status,total_debit_centimes,total_credit_centimes)
                SELECT company_id,fiscal_year_id,journal_id,'OD-2026-0002','2026-02-01',reference,
                    'Correction','draft',total_credit_centimes,total_debit_centimes FROM entries WHERE id=31""")
            db.conn.execute("INSERT INTO pending_party_reversal VALUES(31,83,'fake')")
        assert snapshot(legacy) == unchanged and db.can_reverse_entry(5, 9, 31)
        db.conn.execute("""CREATE TRIGGER fail BEFORE INSERT ON entry_reversals
                            BEGIN SELECT RAISE(ABORT,'link failure'); END""")
        with pytest.raises(AccountingValidationError, match="link failure"):
            db.reverse_entry(5, 9, 31, "2026-02-01", "Correction")
        db.conn.execute("DROP TRIGGER fail")
        assert snapshot(legacy) == unchanged and db._pending_reversal is None
        rid = db.reverse_entry(5, 9, 31, "2026-02-01", "Correction")
        assert rid == 83 and db.reversal_link(31)["reversal_entry_id"] == rid
        for line, inv in zip(original["lines"], db.get_entry(rid)["lines"], strict=True):
            for key in ("account_code", "line_no", "label", "tiers_id"):
                assert line[key] == inv[key]
            assert (line["debit"], line["credit"]) == (inv["credit"], inv["debit"])
        assert db.conn.execute("SELECT count(*) FROM missing_required_parties").fetchone()[0] == 2
        assert not db.conn.execute("SELECT * FROM pending_party_reversal").fetchall()
        assert db.conn.execute("SELECT count(*) FROM tiers").fetchone()[0] == 1
        assert db.conn.execute("SELECT count(*) FROM audit_log WHERE event_type='entry.reversed'").fetchone()[0] == 1
        assert not db.can_reverse_entry(5, 9, rid)
        assert not preflight(db, 5, 9).balances
        close(db, 5, 9)
        assert db.get_entry(31) == original
        current = db.create_backup(tmp_path)
        assert snapshots.verify(current.path).schema == 7
        with pytest.raises(SchemaError, match="Legacy v6"):
            db.restore_backup(saved, confirmed=True)
        db.restore_backup(current, confirmed=True)
    with closing(Database(legacy)) as restored:
        assert restored.get_entry(31) == original and restored.reversal_link(rid)


@pytest.mark.parametrize("source", range(7))
def test_v7_migration_failure_recovery_and_idempotence(legacy, source, monkeypatch):
    if source:
        migrate.migrate(legacy, target_version=source)
    original = migrate.party_statements

    def fault():
        yield from original()
        raise sqlite3.OperationalError("v7 fault")

    with closing(sqlite3.connect(legacy)) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        with writer:
            writer.execute("INSERT INTO settings VALUES('wal','retained')")
        before = snapshot(legacy)
        with monkeypatch.context() as patch:
            patch.setattr(migrate, "party_statements", fault)
            with pytest.raises(migrate.MigrationError, match="v7 fault"):
                migrate.migrate(legacy)
        retained, = legacy.parent.glob("*.pre-v7-*.bak")
        assert snapshot(retained) == snapshot(legacy) == before
        assert snapshot(migrate.migrate(legacy)) == before
    after = snapshot(legacy)
    assert after[0] == 7 and after[2]["pending_party_reversal"] == []
    assert migrate.migrate(legacy) is None and snapshot(legacy) == after
    if source:
        assert all(after[2][name] == rows for name, rows in before[2].items())
    with closing(Database(legacy)) as db:
        assert db.get_entry(31)["total_debit"] == Decimal("123.45")
        assert db.conn.execute("SELECT * FROM missing_required_parties").fetchall() == []
        with pytest.raises(SchemaError, match="unexpected third-party"), db.conn:
            db.conn.execute("BEGIN")
            db.conn.execute("PRAGMA user_version=6")
            inspect_schema(db.conn)
        db.conn.execute("DROP TRIGGER phase1e3_entry")
    with pytest.raises(SchemaError, match="phase1e3_entry"):
        Database(legacy)
    with pytest.raises(SchemaError, match="phase1e3_entry"):
        snapshots.inspect_file(legacy)


def test_valid_party_balances_close_and_protect_account(isolated_env):
    db, _, company, year, _ = isolated_env
    party = db.create_tiers(company, "A", "Local")
    save(isolated_env, "411", party)
    destination = close(db, company, year)
    opening, = db.get_entries(destination)
    assert [(line["account_code"], line["tiers_id"], line["debit"], line["credit"])
            for line in db.get_entry(opening["id"])["lines"]] == [
        ("411", party, Decimal("1.01"), 0), ("512", None, 0, Decimal("1.01"))]
    with pytest.raises(AccountingValidationError, match="err_party_configuration"):
        db.upsert_account(company, "411", "", "", "Customer", is_tiers_required=0)


@pytest.mark.parametrize("status", ["draft", "validated"])
def test_excel_recheck_and_corrected_repeated_voucher(isolated_env, tmp_path, status):
    db, _, company, year, _ = isolated_env
    db.create_tiers(company, "A", "Local")
    first = voucher("V1")
    a, b = voucher("V2", account="51209", key="second")
    db.upsert_account(company, "51209", "", "", "Custom")
    path = excel(tmp_path, *first, a, a, b, b)
    plan = preview_import(db, "entries", company, path, year, status=status)
    db.upsert_account(company, "51209", "", "", "Custom", is_tiers_required=1)
    before = snapshot(db.db_path)
    with pytest.raises(ExcelError, match="Row 4 .*51209"):
        commit_batch(db, plan)
    with pytest.raises(ExcelError, match="Row 4 .*51209"):
        preview_import(db, "entries", company, path, year, status=status)
    assert import_excel(db, "entries", company, path, year, status=status)[0] == 0
    assert snapshot(db.db_path) == before
    a[7] = "A"
    excel(tmp_path, *first, a, a, b, b)
    assert import_excel(db, "entries", company, path, year, status=status) == (2, [])
    assert [line["tiers_id"] for line in db.get_entry(2)["lines"]] == [1, 1, None, None]
    after = snapshot(db.db_path)
    assert len(after[2]["import_vouchers"]) == 2
    assert import_excel(db, "entries", company, path, year, status=status)[0] == 0
    assert snapshot(db.db_path) == after


def test_excel_rollback_if_requirement_changes_during_write(isolated_env, tmp_path, monkeypatch):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher("A"), *voucher("B", account="700"))
    before = snapshot(db.db_path)
    original = db._save_entry

    def after_first(*args):
        eid = original(*args)
        db.conn.execute("UPDATE accounts SET is_tiers_required=1 WHERE code='700'")
        return eid

    monkeypatch.setattr(db, "_save_entry", after_first)
    count, errors = import_excel(db, "entries", company, path, year)
    assert count == 0 and "700" in errors[0]
    assert snapshot(db.db_path) == before


def test_master_import_preserves_flags_and_blocks_unsafe_changes(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    db.upsert_account(company, "411", "", "", "Customers")
    assert db.get_account(company, "411")["is_tiers_required"] == 1
    path = excel(tmp_path, ["411", "Clients"], header=["code", "label_fr"])
    assert import_excel(db, "accounts", company, path) == (1, [])
    assert db.get_account(company, "411")["is_tiers_required"] == 1
    header = ["code", "label_fr", "is_tiers_required"]
    excel(tmp_path, ["51209", "Custom", 1], header=header)
    assert import_excel(db, "accounts", company, path) == (1, [])
    with pytest.raises(LinePartyError):
        save(isolated_env, "51209")
    party = db.create_tiers(company, "A", "Local")
    save(isolated_env, "411", party)
    for code, flag in (("411", 0), ("512", 1)):
        excel(tmp_path, ["51208", "Other", 0], [code, "Change", flag], header=header)
        before = snapshot(db.db_path)
        with pytest.raises(ExcelError, match=f"Row 3 .*{code}"):
            preview_import(db, "accounts", company, path)
        assert import_excel(db, "accounts", company, path)[0] == 0
        assert snapshot(db.db_path) == before


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_journal_and_excel_dialogs(isolated_env, tmp_path, qapp, monkeypatch, lang):
    from PySide6.QtWidgets import QMessageBox
    from app.ui.import_dialog import ExcelImportDialog
    from app.ui.journals_entry_view import JournalsEntryView

    db, _, company, year, _ = isolated_env
    party = db.create_tiers(company, "A", "Local")
    foreign = db.create_tiers(db.create_company("B", "Other"), "B", "Foreign")
    eid = save(isolated_env, "411", party, status="draft")
    warnings, successes = [], []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    monkeypatch.setattr(QMessageBox, "information", lambda *args: successes.append(args[2]))
    with closing(JournalsEntryView(db)) as view:
        view.set_context(company, year, lang)
        view._load_entry(eid)
        account, combo = (view.lines_table.cellWidget(1, i) for i in (0, 1))
        assert combo.currentData() == party and combo.findData(foreign) == -1
        assert tr("tiers_required", lang) in account.currentText()
        account.setEditText("530")
        assert combo.itemText(0) == "—" and combo.currentData() == party
        account.setEditText("401")
        assert tr("tiers_required", lang) in combo.itemText(0)
        combo.setCurrentIndex(0)
        view.save_draft_btn.click()
        assert not successes and tr("err_party_required", lang) in warnings[-1]
        assert "401" in warnings[-1] and "2" in warnings[-1]
        assert db.get_entry(eid)["lines"][1]["tiers_id"] == party
        combo.setCurrentIndex(combo.findData(party))
        view.save_draft_btn.click()
        assert successes == [tr("msg_saved", lang)]
        assert db.get_entry(eid)["lines"][1]["account_code"] == "401"
    with closing(ExcelImportDialog(db, company, year, mode="entries", lang=lang)) as dialog:
        dialog.selected_path = str(excel(tmp_path, *voucher(account="411")))
        dialog._reload_preview()
        assert not dialog.import_btn.isEnabled()
        assert tr("err_party_required", lang) in dialog.summary_lbl.text()
        assert "411" in dialog.summary_lbl.text() and tr("excel_row", lang) in dialog.summary_lbl.text()
