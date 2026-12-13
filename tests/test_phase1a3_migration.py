"""Only temporary databases, from the frozen, approved Phase 1A.2 DDL."""

from contextlib import closing
from decimal import Decimal
from pathlib import Path
import sqlite3

import pytest

from app import migrate as migration
from app.accounting_engine import AccountingEngine
from app.database import AccountingValidationError, Database
from app.money import MAX_CENTIMES, from_centimes
from app.schema import SchemaError


@pytest.fixture
def legacy(tmp_path):
    path = tmp_path / "synthetic.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(Path(__file__).with_name("fixtures").joinpath("phase1a2_schema.sql").read_text())
        conn.executescript("""
            INSERT INTO settings VALUES('language','fr');
            INSERT INTO companies(id,code,name) VALUES(5,'TEST','Synthetic'),(6,'B','Second');
            INSERT INTO fiscal_years(id,company_id,year_label,start_date,end_date,is_closed)
                VALUES(9,5,'2026','2026-01-01','2026-12-31',1);
            INSERT INTO accounts(company_id,code,class_num) VALUES(5,'530',5),(5,'700',7);
            INSERT INTO tiers(id,company_id,code,name) VALUES(7,5,'T','Tiers');
            INSERT INTO journals(id,company_id,code) VALUES(8,5,'OD');
            INSERT INTO entries(id,company_id,fiscal_year_id,journal_id,entry_number,entry_date,
                reference,description,status,total_debit,total_credit)
                VALUES(31,5,9,8,'OD-2026-0001','2026-01-05','TEST','Vente','draft',123.45,123.45);
            INSERT INTO entry_lines(id,entry_id,line_no,account_code,tiers_id,label,debit,credit)
                VALUES(21,31,1,'530',7,'First',123.44,0),(24,31,2,'530',NULL,'Second',0.01,0),
                      (42,31,3,'700',NULL,'Third',0,123.45);
            UPDATE sqlite_sequence SET seq=82 WHERE name IN ('entries','entry_lines');
            CREATE INDEX extra_by_amount ON entry_lines(debit DESC, label COLLATE NOCASE);
            CREATE TABLE notes(id INTEGER PRIMARY KEY, content BLOB);
            INSERT INTO notes VALUES(2,x'ff00');
        """)
    return path


def snapshot(path):
    with closing(sqlite3.connect(path)) as conn:
        schema = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
        tables = {name: conn.execute(f'SELECT rowid,* FROM "{name}" ORDER BY rowid').fetchall()
                  for kind, name, _, _ in schema if kind == "table"}
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        return version, schema, tables


def test_migrate_preserves_every_record_and_dependency(legacy):
    before = snapshot(legacy)
    with closing(sqlite3.connect(legacy)) as conn:
        fks = {t: conn.execute(f"PRAGMA foreign_key_list({t})").fetchall() for t in before[2]}
    backup = migration.migrate(legacy, target_version=1)
    assert backup != legacy and snapshot(backup) == before
    version, schema, tables = snapshot(legacy)
    assert version == 1 and tables.keys() == before[2].keys()
    # rowid + every field in the frozen DDL. Independently specify all four conversions.
    expected = before[2].copy()
    header, = before[2]["entries"]
    expected["entries"] = [(*header[:-3], 12345, 12345, header[-1])]
    expected["entry_lines"] = [(*row[:-2], d, c) for row, (d, c) in
                               zip(before[2]["entry_lines"], [(12344, 0), (1, 0), (0, 12345)], strict=True)]
    assert tables == expected
    assert [r[:3] for r in schema] == [r[:3] for r in before[1]]
    assert [r for r in schema if r[0] == "trigger"] == [r for r in before[1] if r[0] == "trigger"]
    with closing(sqlite3.connect(legacy)) as conn:
        assert fks == {t: conn.execute(f"PRAGMA foreign_key_list({t})").fetchall() for t in tables}
        index = conn.execute("PRAGMA index_xinfo(extra_by_amount)").fetchall()
        assert [r[2:5] for r in index if r[5]] == [("debit_centimes", 1, "BINARY"), ("label", 0, "NOCASE")]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert conn.execute("SELECT typeof(total_debit_centimes),typeof(total_credit_centimes) FROM entries").fetchone() == ("integer", "integer")
        assert conn.execute("SELECT DISTINCT typeof(debit_centimes),typeof(credit_centimes) FROM entry_lines").fetchall() == [("integer", "integer")]
    assert migration.migrate(legacy, target_version=1) is None
    assert list(legacy.parent.glob("*.bak")) == [backup]
    migration.migrate(legacy)
    db = Database(legacy)
    try:
        entry = db.get_entry(31)
        assert db.get_entries(9)[0]["total_credit"] == entry["total_debit"] == Decimal("123.45")
        assert entry["lines"][1]["debit"] == Decimal(".01")
        engine = AccountingEngine(db)
        assert engine.get_tcr(9, include_drafts=True)["net_result"] == Decimal("123.45")
        db.set_fiscal_year_closed(9, False)
        eid = db.save_entry(5, 9, 8, "2026-02-01", "Migration sample", "", entry["lines"])
        assert eid == 83 and db.get_entry(eid)["lines"][0]["id"] == 83
    finally:
        db.close()


@pytest.mark.parametrize("target_version", [1, 2])
def test_migrated_database_enforces_all_fifteen_guards(legacy, target_version):
    migration.migrate(legacy, target_version=target_version)
    probes = {
        "company_delete": "DELETE FROM companies WHERE id=5",
        "year_delete": "DELETE FROM fiscal_years WHERE id=9",
        "account_delete": "DELETE FROM accounts WHERE code='530'",
        "account_update": "UPDATE accounts SET account_type='summary' WHERE code='530'",
        "tiers_delete": "DELETE FROM tiers WHERE id=7",
        "tiers_owner": "UPDATE tiers SET company_id=6 WHERE id=7",
        "journal_owner": "UPDATE journals SET company_id=6 WHERE id=8",
        "year_owner": "UPDATE fiscal_years SET company_id=6 WHERE id=9",
        "entry_owner": "UPDATE entries SET fiscal_year_id=10 WHERE id=31",
        "entry_update": "UPDATE entries SET status='bad' WHERE id=31",
        "entry_insert": """INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_number,entry_date,status)
                           VALUES(5,9,8,'bad','2026-02-30','draft')""",
        "line_insert": "INSERT INTO entry_lines(entry_id,line_no,account_code) VALUES(31,4,'missing')",
        "line_update": "UPDATE entry_lines SET account_code='missing' WHERE id=21",
        "year_insert": """INSERT INTO fiscal_years(company_id,year_label,start_date,end_date)
                          VALUES(5,'bad','2026-02-30','2026-12-31')""",
        "year_update": "UPDATE fiscal_years SET end_date='2026-13-01' WHERE id=9",
    }
    with closing(sqlite3.connect(legacy)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("INSERT INTO fiscal_years(id,company_id,year_label,start_date,end_date) "
                     "VALUES(10,5,'FY2','2026-01-01','2026-12-31')")
        for guard, query in probes.items():
            with pytest.raises(sqlite3.IntegrityError, match=f"Integrity guard: {guard}$"):
                conn.execute(query)


@pytest.mark.parametrize(("query", "value", "message"), [
    ("entries SET total_debit=?", 1.001, "Entry 31 total_debit.*fractional"),
    ("entries SET total_credit=?", -1, "Entry 31 total_credit.*Negative"),
    ("entry_lines SET debit=? WHERE id=21", "oops", "line 21 debit.*storage type"),
    ("entry_lines SET credit=? WHERE id=42", b"1", "line 42 credit.*storage type"),
    ("entry_lines SET debit=? WHERE id=21", float("inf"), "line 21 debit.*(finite|Invalid)"),
    ("entries SET total_debit=?", 1e17, "Entry 31.*64-bit"),
    ("entries SET total_credit=?", 1e16, "Entry 31.*Ambiguous"),
    ("entries SET total_credit=?", 123.44, "Entry 31.*line totals"),
    ("entry_lines SET credit=? WHERE id=42", 120, "Entry 31.*line totals"),
    ("entry_lines SET credit=? WHERE id=21", 1, "line 21.*one positive side"),
    ("entry_lines SET line_no=? WHERE id=24", 1, "lines 21 and 24.*line number"),
])
def test_preflight_rejects_without_mutation(legacy, query, value, message):
    with closing(sqlite3.connect(legacy)) as conn, conn:
        conn.execute("UPDATE " + query, (value,))
    before = legacy.read_bytes()
    with pytest.raises(migration.MigrationError, match=message):
        migration.migrate(legacy)
    assert legacy.read_bytes() == before
    assert list(legacy.parent.glob("*.bak")) == []


def test_reject_foreign_key_violation(legacy):
    with closing(sqlite3.connect(legacy)) as conn, conn:
        conn.execute("INSERT INTO accounts(company_id,code,class_num) VALUES(999,'100',1)")
    before = snapshot(legacy)
    with pytest.raises(migration.MigrationError, match="Foreign key violation in accounts row"):
        migration.migrate(legacy)
    assert snapshot(legacy) == before


@pytest.mark.parametrize("change,reason", [
    ("PRAGMA user_version=27", "Unsupported"),
    ("PRAGMA user_version=1", "Inconsistent"),
    ("ALTER TABLE entries RENAME COLUMN total_debit TO total_debit_centimes", "Inconsistent"),
    ("DROP TRIGGER phase1a1_line_update", "Inconsistent"),
    ("DROP INDEX idx_lines_account", "Inconsistent"),
])
def test_schema_mismatch_fails_closed(legacy, change, reason):
    with closing(sqlite3.connect(legacy)) as conn, conn:
        conn.execute(change)
    before = legacy.read_bytes()
    with pytest.raises(SchemaError, match=reason):
        Database(legacy)
    with pytest.raises(migration.MigrationError, match=reason):
        migration.migrate(legacy)
    assert legacy.read_bytes() == before


def test_startup_needs_explicit_migration(legacy):
    before = legacy.read_bytes()
    with pytest.raises(SchemaError, match="Migration required.*python -m app.migrate"):
        Database(legacy)
    assert legacy.read_bytes() == before
    assert not list(legacy.parent.glob("*.bak"))


@pytest.mark.parametrize("stage", ["backup creation", "backup verification", "reconstruction", "conversion", "final validation"])
def test_failures_roll_back_schema_data_version_and_sequence(legacy, monkeypatch, stage):
    before = snapshot(legacy)
    before_bytes = legacy.read_bytes()

    def fail(*args, **kwargs):
        raise sqlite3.OperationalError("injected " + stage)

    if stage == "backup creation":
        monkeypatch.setattr(migration.tempfile, "mkstemp", fail)
    elif stage == "backup verification":
        connect = migration._connect

        def cannot_reopen(path, mode, *args):
            if path.suffix == ".bak" and mode == "ro":
                fail()
            return connect(path, mode, *args)

        monkeypatch.setattr(migration, "_connect", cannot_reopen)
    elif stage in ("conversion", "reconstruction"):
        copy = migration._copy_table

        def fail_mid_copy(conn, table):
            if table == "entry_lines":
                assert conn.execute("SELECT total_debit_centimes FROM entries").fetchone() == (12345,)
                if stage == "reconstruction":
                    fail()
                # Actual SQLite UDF failure on the second converted line.
                conn.create_function("legacy_centimes", 1, lambda v: fail() if v == 0.01 else migration._legacy_centimes(v))
            copy(conn, table)

        monkeypatch.setattr(migration, "_copy_table", fail_mid_copy)
    else:
        reconcile = migration._reconcile

        def after_version(conn, *, legacy):
            if not legacy:
                assert conn.execute("PRAGMA user_version").fetchone() == (1,)
                fail()
            reconcile(conn, legacy=legacy)

        monkeypatch.setattr(migration, "_reconcile", after_version)
    with pytest.raises(migration.MigrationError, match="injected|user-defined function"):
        migration.migrate(legacy)
    assert snapshot(legacy) == before and legacy.read_bytes() == before_bytes
    backups = list(legacy.parent.glob("*.bak"))
    if stage.startswith("backup"):
        assert not backups
    else:
        assert len(backups) == 1 and snapshot(backups[0]) == before


def test_wal_snapshot_writer_lock_and_reader(legacy, monkeypatch):
    with closing(sqlite3.connect(legacy, timeout=0)) as peer:
        assert peer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        peer.execute("PRAGMA wal_autocheckpoint=0")
        peer.execute("INSERT INTO settings VALUES('wal-only','committed')")
        peer.commit()
        before = snapshot(legacy)
        peer.execute("BEGIN IMMEDIATE")
        with pytest.raises(migration.MigrationError, match="locked"):
            migration.migrate(legacy, timeout=0)
        assert not list(legacy.parent.glob("*.bak"))
        peer.rollback()
        rebuild = migration._rebuild

        def competing_writer(conn, indexes):
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                with closing(sqlite3.connect(legacy, timeout=0)) as writer:
                    writer.execute("INSERT INTO settings VALUES('race','write')")
            rebuild(conn, indexes)

        monkeypatch.setattr(migration, "_rebuild", competing_writer)
        peer.execute("BEGIN")
        assert peer.execute("SELECT total_debit FROM entries").fetchone() == (123.45,)
        backup = migration.migrate(legacy)
        assert snapshot(backup) == before
        assert peer.execute("SELECT total_debit FROM entries").fetchone() == (123.45,)
        peer.rollback()
        assert peer.execute("SELECT total_debit_centimes FROM entries").fetchone() == (12345,)
        assert peer.execute("SELECT value FROM settings WHERE key='wal-only'").fetchone() == ("committed",)


def test_unique_backups_and_commit_lock_rollback(legacy):
    before = snapshot(legacy)
    with closing(sqlite3.connect(legacy)) as reader:
        reader.execute("BEGIN")
        reader.execute("SELECT id FROM entries").fetchone()
        with pytest.raises(migration.MigrationError, match="locked"):
            migration.migrate(legacy, timeout=0)
    assert snapshot(legacy) == before
    prior, = legacy.parent.glob("*.bak")
    backup = migration.migrate(legacy)
    assert backup != prior
    assert snapshot(backup) == snapshot(prior) == before


@pytest.mark.parametrize("extension", [
    "CREATE VIEW custom_view AS SELECT debit FROM entry_lines",
    "CREATE INDEX custom_partial ON entries(id) WHERE total_debit>100",
    "CREATE TABLE children(id INTEGER REFERENCES entries(id) ON DELETE CASCADE)",
])
def test_unreviewed_dependency_is_identified(legacy, extension):
    with closing(sqlite3.connect(legacy)) as conn:
        conn.execute(extension)
    before = snapshot(legacy)
    with pytest.raises(migration.MigrationError, match="custom_view|custom_partial|children"):
        migration.migrate(legacy)
    assert snapshot(legacy) == before


def test_fresh_storage_checks_limits_and_exact_large_aggregates(tmp_path):
    db = Database(tmp_path / "fresh.db")
    try:
        cid, year = db.ensure_initial_data()
        journal = db.get_journals(cid)[0]["id"]
        def post(amount):
            return db.save_entry(cid, year, journal, "2026-06-01", "Storage limit worksheet", "",
                                 [{"account_code": "530", "debit": amount}, {"account_code": "700", "credit": amount}])
        max_dzd = from_centimes(MAX_CENTIMES)
        prior = AccountingEngine(db).get_tcr(year)["net_result"]
        eid = post(max_dzd)
        post(max_dzd)
        assert db.get_entry(eid)["total_debit"] == max_dzd
        assert AccountingEngine(db).get_tcr(year)["net_result"] == prior + 2 * max_dzd
        with pytest.raises(AccountingValidationError, match="64-bit"):
            post(max_dzd + Decimal("0.01"))
        with pytest.raises(AccountingValidationError, match="64-bit"):
            AccountingEngine(db).close_fiscal_year(cid, year)
        assert db.get_fiscal_year(year)["is_closed"] == 0
        assert len(db.get_fiscal_years(cid)) == 1
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 7
        draft = db.save_entry(cid, year, journal, "2026-06-01", "", "", db.get_entry(eid)["lines"], status="draft")
        for table, fields in migration.MONEY_FIELDS.items():
            key = "id" if table == "entries" else "entry_id"
            for field in fields:
                for invalid in (-1, "abc", b"42", None, 0.5, "9223372036854775808"):
                    with pytest.raises(sqlite3.IntegrityError), db.conn:
                        db.conn.execute(f"UPDATE {table} SET {field}_centimes=? WHERE {key}=?", (invalid, draft))
                with pytest.raises(sqlite3.OperationalError, match="no such column"):
                    db.conn.execute(f"SELECT {field} FROM {table}")
    finally:
        db.close()


def test_excel_round_trip_and_editor_at_storage_limit(legacy, tmp_path):
    from openpyxl import load_workbook
    from PySide6.QtWidgets import QApplication

    from app.exporters import export_table_to_excel
    from app.i18n import fmt_amount
    from app.importers import import_entries_from_excel
    from app.ui.journals_entry_view import JournalsEntryView

    migration.migrate(legacy)
    maximum = from_centimes(MAX_CENTIMES)
    xlsx = export_table_to_excel(
        tmp_path / "exchange.xlsx", "Entries", [], ["account_code", "debit", "credit"],
        [["530", maximum, Decimal("0.00")], ["700", Decimal("0.00"), maximum]], {1, 2},
    )
    with closing(load_workbook(xlsx, read_only=True)) as workbook:
        assert workbook.active["B3"].value == "92233720368547758.07"
        assert workbook.active["B3"].data_type == "s"
        assert workbook.active["C3"].data_type == "n"
    app = QApplication.instance() or QApplication([])
    with closing(Database(legacy)) as db, closing(JournalsEntryView(db)) as view:
        db.set_fiscal_year_closed(9, False)
        before = snapshot(legacy)
        count, errors = import_entries_from_excel(db, 5, 9, xlsx)
        assert count == 0 and errors and snapshot(legacy) == before
        supported = export_table_to_excel(
            tmp_path / "supported.xlsx", "Entries", [], ["account_code", "debit", "credit", "reference"],
            [["530", maximum, Decimal("0.00"), "Storage limit worksheet"],
             ["700", Decimal("0.00"), maximum, "Storage limit worksheet"]], {1, 2},
        )
        assert import_entries_from_excel(db, 5, 9, supported) == (1, [])
        eid, cents = db.conn.execute("SELECT id,total_debit_centimes FROM entries "
                                    "WHERE reference='Storage limit worksheet'").fetchone()
        assert cents == MAX_CENTIMES
        view.set_context(5, 9, "en")
        view._load_entry(eid)
        assert view.lines_table.item(0, 3).text() == "92233720368547758.07"
        assert view._collect_lines()[1]["credit"] == maximum
        assert fmt_amount(maximum).strip("\u2066\u2069") == "92 233 720 368 547 758.07"
