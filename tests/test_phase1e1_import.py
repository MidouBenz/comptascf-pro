"""Synthetic Excel batches, transactions, fingerprints and desktop confirmation."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from hashlib import sha256
import sqlite3
from threading import Barrier
from xml.etree import ElementTree
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
import pytest

from app import importers, migrate, snapshots
from app.backup import BackupService
from app.database import AccountingValidationError, Database
from app.i18n import tr
from app.importers import import_entries_from_excel as load
from app.schema import SchemaError, inspect_schema
from tests.test_phase0_diagnostics import isolated_env
from tests.test_phase1a3_migration import legacy, snapshot


HEADER = ["reference", "account_code", "debit", "credit", "entry_date", "journal_code",
          "description", "tiers_code", "label", "voucher_id"]


def voucher(ref="A", *, amount="12.34", day=None, journal="OD", description="Petty cash",
            party="", key="", account="530"):
    return [[ref, account, amount, None, day, journal, description, party, "Cash", key],
            [ref, "512", None, amount, day, journal, description, "", "Bank", key]]


def excel(folder, *rows, header=HEADER, name="test.xlsx"):
    book = Workbook()
    book.active.append(header)
    for row in rows:
        book.active.append(row)
    path = folder / name
    book.save(path)
    return path


def change_xml(path, coordinate, new):
    with ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    sheet = "xl/worksheets/sheet1.xml"
    root = ElementTree.fromstring(files[sheet])
    cell = root.find(f".//{{*}}c[@r='{coordinate}']/{{*}}v")
    assert cell is not None
    cell.text = new
    files[sheet] = ElementTree.tostring(root)
    with ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)


def reject(result, message):
    count, errors = result
    assert count == 0 and errors and message.lower() in errors[0].lower(), errors


def test_atomic_opening_audit_and_reversal(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher(journal="AN"), *voucher("B", day=date(2026, 12, 31)))
    assert load(db, company, year, path) == (2, [])
    batch, = db.conn.execute("SELECT * FROM import_batches")
    assert batch["record_count"] == 2 and batch["file_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert batch["created_at"].endswith("Z") and batch["import_type"] == "entries"
    links = list(db.conn.execute("SELECT * FROM import_vouchers ORDER BY entry_id"))
    assert len(links) == 2 and {r["operation_id"] for r in links} == {batch["operation_id"]}
    events = list(db.conn.execute("SELECT * FROM audit_log WHERE operation_id=?", (batch["operation_id"],)))
    assert len(events) == 8 and all(row["actor_id"] is None for row in events)
    assert {row["entity_id"] for row in events if row["event_type"] == "entry.validated"} == {1, 2}
    assert db.get_entry(1)["entry_date"] == "2026-01-01"
    assert db.get_entry(2)["entry_date"] == "2026-12-31"
    with pytest.raises(AccountingValidationError):
        db.delete_entry(2)
    assert db.reverse_entry(company, year, 2, "2026-12-31", "Correction") == 3
    reject(load(db, company, year, path, status="draft"), "duplicate file")
    for table in ("audit_log", "import_batches", "import_vouchers"):
        with pytest.raises(sqlite3.IntegrityError), db.conn:
            db.conn.execute(f"DELETE FROM {table}")


@pytest.mark.parametrize("stage,condition", [
    ("INSERT ON entry_lines", "NEW.entry_id=2"),
    ("UPDATE ON entries", "NEW.status='validated' AND NEW.reference='B'"),
    ("INSERT ON audit_log", "NEW.entity_id=2 AND NEW.event_type='entry.validated'"),
    ("INSERT ON import_batches", "1"),
    ("INSERT ON import_vouchers", "NEW.entry_id=2"),
])
def test_late_failure_retry_entire_state(isolated_env, tmp_path, stage, condition):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher(), *voucher("B"))
    db.conn.execute(f"""CREATE TEMP TRIGGER fault BEFORE {stage} WHEN {condition}
                       BEGIN SELECT RAISE(ABORT,'injected'); END""")
    before = snapshot(db.db_path)
    reject(load(db, company, year, path), "injected")
    assert not db.conn.in_transaction and snapshot(db.db_path) == before
    db.conn.execute("DROP TRIGGER fault")
    assert load(db, company, year, path) == (2, [])
    assert db.get_entry(1)["entry_number"] == "OD-2026-0001"
    assert db.get_entry(2)["entry_number"] == "OD-2026-0002"


@pytest.mark.parametrize("mode", ["accounts", "tiers"])
def test_master_rollback_and_legitimate_upsert(isolated_env, tmp_path, mode):
    db, _, company, _, _ = isolated_env
    if mode == "accounts":
        header = ["code", "label_fr", "parent_code"]
        rows = [["530", "New name", "53"], ["5301", "Child", "5302"], ["5302", "Parent", "530"]]
    else:
        db.create_tiers(company, "A", "Old", "client")
        header = ["code", "name", "account_code"]
        rows = [["A", "New name", "411"], ["B", "Second", "401"], ["C", "Third", "401"]]
    path = excel(tmp_path, *rows, header=header)
    db.conn.execute(f"""CREATE TEMP TRIGGER fault BEFORE INSERT ON {mode} WHEN NEW.code='{rows[-1][0]}'
                        BEGIN SELECT RAISE(ABORT,'late failure'); END""")
    before = snapshot(db.db_path)
    reject(importers.import_excel(db, mode, company, path), "Row 4")
    assert snapshot(db.db_path) == before
    db.conn.execute("DROP TRIGGER fault")
    for _ in range(2):
        assert importers.import_excel(db, mode, company, path) == (3, [])
    assert db.conn.execute(f"SELECT count(*) FROM {mode} WHERE code=?", (rows[0][0],)).fetchone()[0] == 1
    assert db.conn.execute(f"SELECT {'name' if mode == 'tiers' else 'label_fr'} FROM {mode} WHERE code=?",
                           (rows[0][0],)).fetchone()[0] == "New name"
    assert [tuple(r) for r in db.conn.execute("""SELECT b.fiscal_year_id,count(a.event_id)
        FROM import_batches b JOIN audit_log a USING(operation_id) GROUP BY b.operation_id""")] == [(None, 3)] * 2
    assert snapshots.verify(db.create_backup(tmp_path).path).schema == 7


def test_reopen_copies_metadata_line_order_and_mixed_batch(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher())
    assert load(db, company, year, path) == (1, [])
    renamed = path.rename(tmp_path / "renamed.xlsx")
    before = snapshot(db.db_path)
    db.close()
    with closing(Database(db.db_path)) as reopened:
        reject(load(reopened, company, year, renamed), "duplicate file")
        book = load_workbook(renamed)
        book.properties.title = "Changed metadata"
        book.save(path)
        assert renamed.read_bytes() != path.read_bytes()
        reject(load(reopened, company, year, path), "duplicate voucher")
        alternate = voucher(description="Petty   cash", key="X", journal="od", amount="12,340")
        reject(load(reopened, company, year, excel(tmp_path, *reversed(alternate))), "duplicate voucher")
        reject(load(reopened, company, year, excel(tmp_path, *voucher("B"), *alternate)), "duplicate voucher")
        assert snapshot(db.db_path) == before


def test_distinct_and_ambiguous_vouchers(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env

    def attempt(*rows):
        return load(db, company, year, excel(tmp_path, *rows))

    reject(attempt(*voucher(), *voucher()), "ambiguous")
    debit, credit = voucher()
    reject(attempt(debit, debit, credit, credit), "ambiguous")
    reject(attempt(*voucher(), *voucher(key="2")), "ambiguous")
    reject(attempt(*voucher(), *voucher("B"), *voucher(account="531")), "ambiguous")
    reject(attempt(voucher()[0], voucher(description="Different")[1]), "ambiguous")
    reject(attempt(*voucher(key="1"), *voucher(key="2")), "duplicate voucher")
    reject(attempt(*voucher(key="1"), *voucher("B", key="1")), "ambiguous")
    assert not db.get_entries(year)
    first, second = voucher(key="1"), voucher(key="2", description="Taxi")
    assert attempt(first[0], second[0], second[1], first[1], *voucher("B")) == (3, [])
    assert len(db.get_entries(year)) == 3


def test_explicit_compound_preserves_repeated_lines_and_rejects_replay(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    debit, credit = voucher(key="V-1")
    path = excel(tmp_path, debit, debit, credit, credit)
    assert load(db, company, year, path) == (1, [])
    entry, = db.get_entries(year)
    assert tuple(db.conn.execute("""SELECT total_debit_centimes, total_credit_centimes
        FROM entries WHERE id=?""", (entry["id"],)).fetchone()) == (2468, 2468)
    lines = db.conn.execute("""SELECT line_no, account_code, label, debit_centimes, credit_centimes
        FROM entry_lines WHERE entry_id=? ORDER BY line_no""", (entry["id"],))
    assert [tuple(line) for line in lines] == [
        (1, "530", "Cash", 1234, 0), (2, "530", "Cash", 1234, 0),
        (3, "512", "Bank", 0, 1234), (4, "512", "Bank", 0, 1234),
    ]
    before = snapshot(db.db_path)
    reject(load(db, company, year, path), "duplicate file")
    debit, credit = voucher(key="V-2")
    reordered = excel(tmp_path, debit, credit, debit, credit)
    reject(load(db, company, year, reordered), "duplicate voucher")
    assert snapshot(db.db_path) == before


def test_duplicate_compound_vouchers_with_different_ids_reject_whole_batch(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    first = voucher(key="V-1") * 2
    second = voucher(key="V-2") * 2
    path = excel(tmp_path, *voucher("NEW", key="V-0"), *first, *second)
    before = snapshot(db.db_path)
    reject(load(db, company, year, path), "duplicate voucher")
    assert snapshot(db.db_path) == before


def test_legacy_repeated_compound_without_matching_amounts_is_ambiguous(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    # Two copies of a split debit. No balanced prefix or equal debit/credit pair.
    small = voucher(amount="1.01")[0]
    large = voucher(amount="2.02")[0]
    credit = voucher(amount="3.03")[1]
    rows = [small, small, large, large, credit, credit]
    path = excel(tmp_path, *(line[:-1] for line in rows), header=HEADER[:-1])
    reject(load(db, company, year, path), "ambiguous")
    assert not db.get_entries(year)


def test_compound_fingerprint_distinguishes_line_multiplicity(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    # The same unique lines occur twice in one voucher and three times in the other.
    path = excel(tmp_path, *(voucher(key="V-1") * 2), *(voucher(key="V-2") * 3))
    assert load(db, company, year, path) == (2, [])
    assert db.conn.execute("SELECT count(DISTINCT fingerprint) FROM import_vouchers").fetchone()[0] == 2
    totals = db.conn.execute("""SELECT count(*), sum(debit_centimes), sum(credit_centimes)
        FROM entry_lines GROUP BY entry_id ORDER BY entry_id""")
    assert [tuple(row) for row in totals] == [(4, 2468, 2468), (6, 3702, 3702)]


def test_scope_and_historical_conflict(isolated_env, tmp_path):
    db, _, company, year, journals = isolated_env
    other = db.create_company("OTHER", "Other")
    db.seed_scf_accounts(other)
    db.seed_default_journals(other)
    other_year = db.create_fiscal_year(other, "2026", "2026-01-01", "2026-12-31")
    later = db.create_fiscal_year(company, "2027", "2027-01-01", "2027-12-31")
    path = excel(tmp_path, *voucher())
    reject(load(db, company, other_year, path), "fiscal year")
    reject(load(db, 999, year, path), "company")
    assert load(db, other, other_year, path) == (1, [])
    assert load(db, company, later, path) == (1, [])
    db.save_entry(company, year, journals["OD"], "2026-01-01", "A", "Petty cash",
                  [dict(account_code="530", debit="12.34", label="Cash"),
                   dict(account_code="512", credit="12.34", label="Bank")])
    reject(load(db, company, year, path), "possible duplicate")
    assert db.conn.execute("SELECT count(*) FROM import_batches").fetchone()[0] == 2
    db.create_tiers(other, "FOREIGN", "Other", "client")
    db.upsert_account(other, "54321", "A", "A", "A")
    db.upsert_journal(other, "FOREIGN", "J", "J", "J")
    for field in ({"account": "54321"}, {"party": "foreign"}, {"journal": "foreign"}):
        reject(load(db, company, year, excel(tmp_path, *voucher(**field))), next(iter(field.values())))


def test_concurrent_same_previews(isolated_env, tmp_path, monkeypatch):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher(), *voucher("B"))
    original = importers.commit_batch
    barrier = Barrier(2, timeout=10)

    def simultaneous(conn, plan):
        barrier.wait()
        return original(conn, plan)

    monkeypatch.setattr(importers, "commit_batch", simultaneous)

    def attempt(_):
        with closing(Database(db.db_path)) as worker:
            return load(worker, company, year, path)

    with ThreadPoolExecutor(max_workers=2) as pool:
        rejected, accepted = sorted(pool.map(attempt, range(2)))
    assert accepted == (2, [])
    reject(rejected, "duplicate")
    assert len(db.get_entries(year)) == 2
    assert db.conn.execute("SELECT count(*) FROM import_batches").fetchone()[0] == 1


def test_hash_matches_bytes_parsed_and_draft_deletion(isolated_env, tmp_path, monkeypatch):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher())
    data = path.read_bytes()
    original = importers._entries

    def change_file(*args):
        excel(tmp_path, *voucher("Changed"))
        return original(*args)

    monkeypatch.setattr(importers, "_entries", change_file)
    assert load(db, company, year, path, status="draft") == (1, [])
    assert db.get_entry(1)["reference"] == "A"
    assert db.conn.execute("SELECT file_sha256 FROM import_batches").fetchone()[0] == sha256(data).hexdigest()
    db.delete_entry(1)
    path.write_bytes(data)
    reject(load(db, company, year, path), "duplicate file")
    assert snapshots.verify(db.create_backup(tmp_path).path).schema == 7


@pytest.mark.parametrize("field,value,error", [
    ("journal_code", "UNKNOWN", "journal"),
    ("tiers_code", "unknown", "third party"),
    ("account_code", "99999", "99999"),
    ("account_code", "5", "detail account"),
    ("account_code", "", "account_code"),
    ("entry_date", "2026-02-29", "calendar"),
    ("entry_date", "2026-02-01extra", "calendar"),
    ("entry_date", "2026-01-01 12:00", "calendar"),
    ("entry_date", "2025-12-31", "outside"),
    ("entry_date", "2027-01-01", "outside"),
    ("debit", 0, "positive"),
    ("debit", "-12.34", "non-negative"),
    ("debit", "12.345", "fractional"),
    ("debit", True, "amount"),
    ("debit", "1e90", "range"),
    ("debit", "?", "amount"),
    ("debit", 10, "unbalanced"),
    ("credit", 1, "positive"),
    ("debit", "=6+6.34", "formula"),
    ("debit", "#N/A", "formula"),
])
def test_invalid_later_voucher_never_starts_writer(isolated_env, tmp_path, field, value, error):
    db, _, company, year, _ = isolated_env
    bad = voucher("B")
    bad[0][HEADER.index(field)] = value
    if field in ("journal_code", "entry_date"):
        bad[1][HEADER.index(field)] = value
    path = excel(tmp_path, *voucher(), [], *bad)
    statements = []
    db.conn.set_trace_callback(statements.append)
    result = load(db, company, year, path)
    reject(result, error)
    assert "5" in result[1][0]
    assert "BEGIN IMMEDIATE" not in statements and not db.get_entries(year)


@pytest.mark.parametrize("case", ["empty", "no rows", "missing", "duplicate column", "unnamed",
                                  "broken", "merged", "two sheets", "cached", "fraction", "overflow"])
def test_workbook_rejections(isolated_env, tmp_path, case):
    db, _, company, year, _ = isolated_env
    path = tmp_path / "test.xlsx"
    if case == "empty":
        Workbook().save(path)
    elif case == "no rows":
        excel(tmp_path)
    elif case == "missing":
        excel(tmp_path, ["530", 1], header=["account", "debit"])
    elif case == "duplicate column":
        excel(tmp_path, *voucher(), header=HEADER + ["débit"])
    elif case == "unnamed":
        excel(tmp_path, *voucher(), [None] * len(HEADER) + ["bad"])
    elif case == "broken":
        path.write_bytes(b"invalid")
    elif case in ("merged", "two sheets"):
        book = load_workbook(excel(tmp_path, *voucher()))
        if case == "merged":
            book.active.merge_cells("A2:A3")
        else:
            book.create_sheet("Other")
        book.save(path)
    elif case == "cached":
        rows = voucher()
        rows[0][2] = "=12+0.34"
        excel(tmp_path, *rows)
        change_xml(path, "C2", "12.34")
        assert load_workbook(path, data_only=True).active["C2"].value == 12.34
    elif case == "fraction":
        excel(tmp_path, *voucher(amount=12.34))
        change_xml(path, "C2", "12.340000000000000001")
    else:
        a, b = voucher(amount="92233720368547758.07")
        c, d = voucher(amount="0.01")
        excel(tmp_path, a, c, b, d)
    result = load(db, company, year, path)
    reject(result, {"cached": "formula", "fraction": "fractional", "overflow": "64-bit"}.get(case, ""))
    assert not db.get_entries(year)


@pytest.mark.parametrize("mode,rows,error", [
    ("accounts", [["5121", "Label", "XYZ"]], "parent"),
    ("accounts", [["5121", "Label", "5122"], ["5122", "Label", "5121"]], "circular"),
    ("accounts", [["5121", "Label", ""], ["5121", "Other", ""]], "duplicate"),
    ("accounts", [[None, "Label", ""]], "code"),
    ("tiers", [["t", "T", "411"], ["T", "TT", "401"]], "duplicate"),
    ("tiers", [["t", "T", "99999"]], "99999"),
    ("tiers", [["t", "T", None]], "account_code"),
])
def test_invalid_masters(isolated_env, tmp_path, mode, rows, error):
    db, _, company, _, _ = isolated_env
    header = ["code", "label_fr", "parent_code"] if mode == "accounts" else ["code", "name", "account_code"]
    path = excel(tmp_path, *rows, header=header)
    before = snapshot(db.db_path)
    reject(importers.import_excel(db, mode, company, path), error)
    assert snapshot(db.db_path) == before


def test_year_status_and_in_transaction_revalidation(isolated_env, tmp_path, monkeypatch):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher())
    reject(load(db, company, year, path, status="posted"), "status")
    db.conn.execute("BEGIN")
    reject(load(db, company, year, path), "pending")
    assert db.conn.in_transaction
    db.conn.rollback()
    original = importers.commit_batch

    def close_between_checks(conn, plan):
        with closing(Database(db.db_path)) as other:
            other.set_fiscal_year_closed(year, True)
        return original(conn, plan)

    monkeypatch.setattr(importers, "commit_batch", close_between_checks)
    reject(load(db, company, year, path), "closed")
    reject(load(db, company, year, path, status="draft"), "closed")
    assert not db.get_entries(year)


def test_rollover_and_restore(isolated_env, tmp_path):
    db, engine, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher(journal="AN"))
    assert load(db, company, year, path) == (1, [])
    dest = engine.close_fiscal_year(company, year)
    saved = db.create_backup(tmp_path)
    assert saved.schema == 7 and snapshots.verify(saved.path) == saved
    before = snapshot(db.db_path)
    reject(load(db, company, dest, path), tr("err_duplicate_opening", "en"))
    reject(load(db, company, year, path), "closed")
    assert snapshot(db.db_path) == before
    assert load(db, company, dest, excel(tmp_path, *voucher("New"))) == (1, [])
    db.restore_backup(saved, confirmed=True)
    assert snapshot(db.db_path) == before
    with closing(Database(db.db_path)) as restored:
        assert restored.conn.execute("SELECT count(*) FROM import_vouchers").fetchone()[0] == 1
        assert restored.conn.execute("SELECT destination_id FROM fiscal_closings").fetchone()[0] == dest


@pytest.mark.parametrize("version", range(6))
def test_v6_migrate_or_rollback_without_backfill(legacy, version, monkeypatch, tmp_path):
    if version:
        migrate.migrate(legacy, target_version=version)
    before = snapshot(legacy)
    if version == 5:
        with pytest.raises(SchemaError, match="Migration required"):
            Database(legacy)
        saved = BackupService(legacy).create_backup(tmp_path)
        assert snapshots.verify(saved.path) == saved and saved.schema == 5

    def fault():
        yield from statements()
        raise sqlite3.OperationalError("v6 fault")

    statements = migrate.import_statements
    with monkeypatch.context() as patch:
        patch.setattr(migrate, "import_statements", fault)
        with pytest.raises(migrate.MigrationError, match="v6 fault"):
            migrate.migrate(legacy)
    retained, = tmp_path.glob("*.pre-v7-*.bak")
    assert snapshot(retained) == snapshot(legacy) == before
    assert snapshot(migrate.migrate(legacy)) == before
    after = snapshot(legacy)
    assert after[0] == 7 and after[2]["import_batches"] == after[2]["import_vouchers"] == []
    if version:
        assert all(after[2][table] == data for table, data in before[2].items())
    assert migrate.migrate(legacy) is None and snapshot(legacy) == after
    if version == 5:
        with pytest.raises(SchemaError, match="Legacy v5"):
            BackupService(legacy).restore_backup(saved, confirmed=True)
    with closing(Database(legacy)) as db:
        assert db.get_entry(31)["lines"][1]["id"] == 24
        assert db.conn.execute("SELECT total_debit_centimes FROM entries").fetchone()[0] == 12345
        with pytest.raises(SchemaError, match="unexpected import"), db.conn:
            db.conn.execute("BEGIN")
            db.conn.execute("PRAGMA user_version=5")
            inspect_schema(db.conn)
        db.conn.execute("DROP INDEX idx_import_operation")
    with pytest.raises(SchemaError, match="idx_import_operation"):
        Database(legacy)
    with pytest.raises(SchemaError, match="idx_import_operation"):
        snapshots.inspect_file(legacy)


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_preview_cancel_change_confirm_duplicate(isolated_env, tmp_path, lang, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from app.ui.import_dialog import ExcelImportDialog

    app = QApplication.instance() or QApplication([])
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher(), *voucher("B"))
    dialog = ExcelImportDialog(db, company, year, "entries", lang)
    dialog.selected_path = str(path)
    dialog._reload_preview()
    assert dialog.import_btn.isEnabled() and dialog.table.rowCount() == 4
    assert "2026" in dialog.scope_lbl.text() and "DIAG01" in dialog.scope_lbl.text()
    assert dialog.summary_lbl.text().count("24.68") == 2
    assert tr("excel_counts", lang).format(count=2, lines=4) in dialog.summary_lbl.text()
    decisions = iter([QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Yes,
                      QMessageBox.StandardButton.Yes])
    warnings, successes = [], []

    def decide(*args):
        assert not dialog.import_btn.isEnabled()
        dialog._run_import()  # no reentrant submission
        return next(decisions)

    monkeypatch.setattr(QMessageBox, "question", decide)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    monkeypatch.setattr(QMessageBox, "information", lambda *args: successes.append(args[2]))
    dialog._run_import()
    assert not db.get_entries(year) and dialog.import_btn.isEnabled()
    excel(tmp_path, *voucher("C"))
    dialog._run_import()
    assert warnings == [tr("excel_changed", lang)] and dialog.imported_count == 0 and not successes
    assert dialog.table.rowCount() == 2
    dialog._run_import()
    assert dialog.imported_count == 1 and len(successes) == len(db.get_entries(year)) == 1
    dialog._reload_preview()
    assert not dialog.import_btn.isEnabled() and tr("excel_repeat", lang) in dialog.summary_lbl.text()
    dialog.close()


def test_inactive_detail_and_locked_master_changes(isolated_env, tmp_path):
    db, engine, company, year, _ = isolated_env
    db.upsert_account(company, "5301", "A", "A", "A", is_active=0)
    reject(load(db, company, year, excel(tmp_path, *voucher(account="5301"))), "5301")
    assert load(db, company, year, excel(tmp_path, *voucher())) == (1, [])
    engine.close_fiscal_year(company, year)
    path = excel(tmp_path, ["530", "Changed", "C"], header=["code", "label", "normal_side"])
    reject(importers.import_accounts_from_excel(db, company, path), "closed")
    assert db.get_account(company, "530")["normal_side"] == "D"


def test_multiline_and_exact_cash_limits(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    debit, credit = voucher(amount="92233720368547758.07")
    first = [*debit]
    first[2] = "92233720368547758.05"
    small = voucher(amount="0.01")[0]
    path = excel(tmp_path, first, small, small, credit)
    assert load(db, company, year, path) == (1, [])
    assert db.conn.execute("SELECT total_debit_centimes FROM entries").fetchone()[0] == 2**63 - 1
    assert len(db.get_entry(1)["lines"]) == 4
    reject(load(db, company, year, excel(tmp_path, credit, small, first, small)), "duplicate voucher")


def test_missing_draft_line_and_ignored_metadata_rollback(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher())
    for table in ("entry_lines", "import_batches", "import_vouchers"):
        db.conn.execute(f"CREATE TEMP TRIGGER ignored BEFORE INSERT ON {table} BEGIN SELECT RAISE(IGNORE); END")
        before = snapshot(db.db_path)
        reject(load(db, company, year, path, status="draft"), "history")
        assert snapshot(db.db_path) == before
        db.conn.execute("DROP TRIGGER ignored")


def test_restore_preserves_duplicate_protection(isolated_env, tmp_path):
    db, _, company, year, _ = isolated_env
    path = excel(tmp_path, *voucher())
    assert load(db, company, year, path) == (1, [])
    saved = db.create_backup(tmp_path)
    db.set_setting("later", "yes")
    db.restore_backup(saved, confirmed=True)
    with closing(Database(db.db_path)) as reopened:
        reject(load(reopened, company, year, path), "duplicate file")
        reject(load(reopened, company, year, excel(tmp_path, *voucher(key="x"))), "duplicate voucher")
