"""Disposable candidates only. No desktop connection is allowed to v8."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import shutil
import sqlite3
from threading import Barrier
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from app import candidate, enrollment, identity, migrate, snapshots
from app.accounting_engine import AccountingEngine
from app.backup import BackupService
from app.candidate import Quarantine, prepare
from app.context import ContextError
from app.database import Database
from app.importers import import_entries_from_excel
from app.maintenance import CANDIDATE_HOLD, MaintenanceError, control_dir
from app.schema import SchemaError, inspect_schema
from tests.test_phase1a3_migration import snapshot
from tests.test_phase1e1_import import excel, voucher
from tests.test_phase2b1_company_isolation import books

PASSWORD = "  écho محاسبة secure phrase  "
NAME = dict(login="Élève.1", display_name="أحمد Laurent")


@pytest.fixture
def keys():
    return Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()


def pins(keys):
    return dict(zip(("owner_key", "operator_key"),
                    (k.public_key().public_bytes_raw() for k in keys), strict=True))


@pytest.fixture
def vault(tmp_path):
    folder = tmp_path / "custody"
    folder.mkdir(mode=0o700)
    return folder


@pytest.fixture
def fresh(tmp_path, vault, keys):
    path = tmp_path / "candidate.db"
    prepare(path, vault, origin="new", **pins(keys))
    return path


@pytest.fixture
def approved(fresh, vault, keys):
    challenge = enrollment.issue(fresh, vault, **NAME)
    assert challenge.secret.hex() not in repr(challenge)
    return dict(**NAME, password=PASSWORD, secret=challenge.secret,
                owner_signature=keys[0].sign(challenge.request),
                operator_signature=keys[1].sign(challenge.request))


def scalar(path, sql):
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute(sql).fetchone()[0]


def assert_pending(path):
    with closing(sqlite3.connect(path)) as conn:
        assert inspect_schema(conn) == "candidate_pending"
        assert conn.execute("SELECT consumed_id, first_user_id FROM installation_state").fetchone() == (None, None)
        for table in ("users", "credentials", "global_roles"):
            assert conn.execute(f"SELECT * FROM {table}").fetchall() == []


def test_logins():
    assert identity.login_key("Élève") == identity.login_key("E\u0301LÈVE") == "élève"
    assert identity.login_key("Ａlice") == identity.login_key("alice")
    assert identity.login_key("Straße") == "strasse"
    assert identity.login_key("محاسب.١") == identity.login_key("محاسب.1")
    for login in ("", " Alice", "Joe ", ".name", "a\x00b", "x\u202ey", "aa\u200bb", "AА",
                  "aح", "x" * 129, "a\nb", "123", None):
        with pytest.raises(identity.IdentityError):
            identity.login_key(login)
    with pytest.raises(identity.IdentityError):
        identity.validate_name("John\u2066")


def test_argon_profile_and_revisions():
    first, second = (identity.hash_password(PASSWORD) for _ in range(2))
    assert first.startswith("$argon2id$v=19$m=65536,t=3,p=1$")
    assert first.split("$")[4] != second.split("$")[4]
    assert not identity.needs_rehash(first)
    assert identity.needs_rehash(first.replace("t=3", "t=2"))
    for password in (PASSWORD.strip(), PASSWORD + "x", PASSWORD.replace("é", "e\u0301"), ""):
        assert not identity.verify_password(password, first, revision=1, expected_revision=1)
    for rev in (2, True, 1.0, 0):
        assert not identity.verify_password(PASSWORD, first, revision=rev, expected_revision=1)
    for password in ("ع " * 1365 + "x", "aB" * 2048, PASSWORD, "my long phrase\0trailing"):
        encoded = identity.hash_password(password)
        assert identity.verify_password(password, encoded, revision=2, expected_revision=2)
    for password in ("", "12345678901234", "passwordpassword", " " * 25, "aB" * 2049, "ع" * 2049, "\ud800"):
        with pytest.raises(identity.IdentityError) as error:
            identity.hash_password(password)
        assert not password or password not in str(error.value)


def test_reject_before_argon(monkeypatch):
    encoded = identity.hash_password(PASSWORD)
    monkeypatch.setattr(identity.PasswordHasher, "verify", lambda *a: pytest.fail("expensive verification"))
    for value in (None, "", "not-a-hash", encoded[:-1], encoded + "A", encoded.replace("id", "i"),
                  encoded.replace("65536", "4294967295"), encoded.replace("p=1", "p=256"),
                  encoded.replace("t=3", "t=4000"), encoded.replace("v=19", "v=16"), "x" * 4096):
        with pytest.raises(identity.IdentityError) as exc:
            identity.verify_password(PASSWORD, value, revision=1, expected_revision=1)
        assert PASSWORD not in str(exc.value) and encoded not in str(exc.value)


def test_new_enrollment_and_secret_handling(fresh, vault, approved, caplog):
    assert_pending(fresh)
    assert scalar(fresh, "SELECT count(*) FROM companies") == 0
    user = enrollment.enroll(fresh, vault, **approved)
    assert UUID(user).version == 4
    assert enrollment.reconcile(fresh, vault) == user
    with closing(sqlite3.connect(fresh)) as conn:
        assert inspect_schema(conn) == "candidate_sealed"
        assert conn.execute("SELECT * FROM users").fetchall() == [
            (user, NAME["login"], "élève.1", NAME["display_name"], "enrolled", 1)]
        assert conn.execute("SELECT * FROM global_roles").fetchall() == [(user, "Administrator")]
        verifier, revision = conn.execute("SELECT verifier,credential_revision FROM credentials").fetchone()
        assert identity.verify_password(PASSWORD, verifier, revision=revision, expected_revision=1)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        for sql in ("UPDATE users SET user_id='other'", "DELETE FROM users",
                    "UPDATE users SET status='active'", "DELETE FROM credentials", "DELETE FROM global_roles",
                    "UPDATE installation_state SET enrollment='pending'", "INSERT OR REPLACE INTO users SELECT * FROM users",
                    "INSERT INTO settings VALUES('x','y')", "INSERT INTO companies(code,name) VALUES('A','A')"):
            with pytest.raises(sqlite3.DatabaseError):
                conn.execute(sql)
        # Exercise the UNIQUE constraint separately from the single-principal guard.
        conn.rollback()
        conn.execute("BEGIN")
        conn.execute("DROP TRIGGER candidate_users_insert")
        with pytest.raises(sqlite3.IntegrityError, match="users.login_key"):
            conn.execute("INSERT INTO users VALUES(?,?,?,?,'pending',1)",
                         ("a" * 32, "ÉLÈVE.1", identity.login_key("ÉLÈVE.1"), "Other"))
        conn.rollback()
    for action in (lambda: enrollment.enroll(fresh, vault, **approved),
                   lambda: enrollment.issue(fresh, vault, **NAME), lambda: Database(fresh)):
        with pytest.raises(SchemaError):
            action()
    backup = BackupService(fresh).create_backup(fresh.parent)
    assert snapshots.verify(backup.path).schema == 8
    for path in fresh.parent.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert PASSWORD.encode() not in data and approved["secret"] not in data
            if path.suffix == ".json":
                assert verifier.encode() not in data
    assert all(s not in caplog.text for s in (PASSWORD, verifier, repr(approved["secret"])))


def test_independent_authorization_and_expiry(fresh, vault, approved, monkeypatch):
    for change in (dict(login="other"), dict(display_name="Other"), dict(secret=os.urandom(32)),
                   dict(owner_signature=b""), dict(operator_signature=approved["owner_signature"]),
                   dict(password="")):
        with pytest.raises((Quarantine, identity.IdentityError)):
            enrollment.enroll(fresh, vault, **(approved | change))
        assert_pending(fresh)
    challenge = snapshots.read_json(vault / "challenge.json")
    monkeypatch.setattr(enrollment, "time", type("Clock", (), {"time": lambda: challenge["expires"]}))
    with pytest.raises(Quarantine):
        enrollment.enroll(fresh, vault, **approved)
    assert_pending(fresh)


def test_race(fresh, vault, approved):
    barrier = Barrier(2)

    def run(_):
        barrier.wait(timeout=10)
        try:
            return enrollment.enroll(fresh, vault, **approved)
        except SchemaError:
            return None

    with ThreadPoolExecutor(2) as pool:
        winners = [x for x in pool.map(run, range(2)) if x]
    assert winners == [scalar(fresh, "SELECT first_user_id FROM installation_state")]
    assert scalar(fresh, "SELECT count(*) FROM users") == 1
    assert snapshots.read_json(vault / "receipt.json")["consumed"] == scalar(
        fresh, "SELECT consumed_id FROM installation_state")


def test_interrupted_before_commit(fresh, vault, approved, monkeypatch):
    original = enrollment._seal

    def crash(*args):
        original(*args)
        raise OSError("interruption")

    monkeypatch.setattr(enrollment, "_seal", crash)
    with pytest.raises(OSError):
        enrollment.enroll(fresh, vault, **approved)
    assert_pending(fresh)
    assert (vault / "intent.json").is_file()
    with pytest.raises(Quarantine):
        enrollment.enroll(fresh, vault, **approved)
    with pytest.raises(Quarantine):
        enrollment.reconcile(fresh, vault)


def test_interrupted_receipt(fresh, vault, approved, monkeypatch):
    original = enrollment.record

    def crash(path, data):
        if path.name == "receipt.json":
            raise OSError("receipt failure")
        original(path, data)

    with monkeypatch.context() as patch:
        patch.setattr(enrollment, "record", crash)
        with pytest.raises(OSError):
            enrollment.enroll(fresh, vault, **approved)
    assert not (vault / "receipt.json").exists()
    before = snapshot(fresh)
    assert enrollment.reconcile(fresh, vault) == scalar(fresh, "SELECT user_id FROM users")
    assert snapshot(fresh) == before
    with pytest.raises(Quarantine):
        enrollment.enroll(fresh, vault, **approved)


@pytest.mark.parametrize("damage", ["missing", "marker", "lineage", "installation", "verification", "copy"])
def test_external_state(fresh, vault, approved, damage):
    if damage == "missing":
        (vault / "installation.json").unlink()
    elif damage == "marker":
        snapshots.write_json(control_dir(fresh) / CANDIDATE_HOLD, {})
    elif damage == "verification":
        (vault / "verified.json").unlink()
    elif damage == "copy":
        copy = fresh.with_name("clone.db")
        shutil.copyfile(fresh, copy)
        shutil.copyfile(control_dir(fresh) / CANDIDATE_HOLD, control_dir(copy) / CANDIDATE_HOLD)
        fresh = copy
    else:
        request = snapshots.read_json(vault / "challenge.json")
        request[damage] = "b" * 32
        snapshots.write_json(vault / "challenge.json", request)
    with pytest.raises((FileNotFoundError, Quarantine)):
        enrollment.enroll(fresh, vault, **approved)
    with pytest.raises(SchemaError):
        Database(fresh)
    assert_pending(fresh)


def test_missing_or_replaced_database(fresh, vault, keys):
    fresh.unlink()
    with pytest.raises(SchemaError):
        Database(fresh)
    assert not fresh.exists()
    with pytest.raises(MaintenanceError, match="development hold"):
        prepare(fresh, vault, **pins(keys), origin="new")
    with pytest.raises(FileNotFoundError):
        prepare(fresh, vault, **pins(keys), origin="migration")
    assert not fresh.exists()


def test_obsolete_restore_and_no_downgrade(fresh, vault, approved):
    service = BackupService(fresh)
    pending = service.create_backup(fresh.parent)
    enrollment.enroll(fresh, vault, **approved)
    old = fresh.with_name("production.db")
    with closing(Database(old)) as db:
        baseline = db.create_backup(fresh.parent)
    for target, source in ((fresh, baseline), (old, pending), (fresh, pending)):
        before = snapshot(target)
        with pytest.raises(SchemaError):
            BackupService(target).restore_backup(source, confirmed=True)
        assert snapshot(target) == before
    # Simulate an out-of-band, in-place rewind, including reuse of the inode.
    shutil.copyfile(pending.path, fresh)
    with pytest.raises(Quarantine):
        enrollment.enroll(fresh, vault, **approved)
    with pytest.raises(Quarantine):
        enrollment.reconcile(fresh, vault)
    with pytest.raises(Quarantine):
        enrollment.issue(fresh, vault, **NAME)
    (control_dir(fresh) / CANDIDATE_HOLD).unlink()
    with pytest.raises(SchemaError):
        Database(fresh)
    with pytest.raises(SchemaError):
        service.restore_backup(baseline, confirmed=True)
    with pytest.raises(migrate.MigrationError):
        migrate.migrate(fresh)
    assert_pending(fresh)
    assert snapshots.verify(baseline.path) == baseline


def test_corrupted_candidate_backup(fresh, vault, approved):
    enrollment.enroll(fresh, vault, **approved)
    backup = BackupService(fresh).create_backup(fresh.parent)
    with closing(sqlite3.connect(backup.path)) as conn, conn:
        trigger = conn.execute("SELECT sql FROM sqlite_schema WHERE name='candidate_credentials_update'").fetchone()[0]
        conn.execute("DROP TRIGGER candidate_credentials_update")
        conn.execute("UPDATE credentials SET verifier='invalid'")
        conn.execute(trigger)
    with pytest.raises(SchemaError, match="Inconsistent v8"):
        snapshots.inspect_file(backup.path)
    with closing(sqlite3.connect(fresh)) as conn:
        conn.execute("DROP TRIGGER candidate_settings_insert")
    with pytest.raises(SchemaError):
        BackupService(fresh).create_backup(fresh.parent)


@pytest.mark.parametrize("source", range(7))
def test_approved_legacy_paths(tmp_path, vault, keys, source):
    path = tmp_path / "legacy.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript((Path(__file__).parent / "fixtures/phase1a2_schema.sql").read_text())
        conn.executescript("""
            INSERT INTO companies(id,code,name) VALUES(5,'T','Synthetic');
            INSERT INTO fiscal_years(id,company_id,year_label,start_date,end_date)
                VALUES(9,5,'2026','2026-01-01','2026-12-31');
            INSERT INTO journals(id,company_id,code) VALUES(8,5,'OD');
            INSERT INTO accounts(company_id,code,class_num) VALUES(5,'530',5),(5,'700',7);
            INSERT INTO entries(id,company_id,fiscal_year_id,journal_id,entry_number,entry_date,
                                total_debit,total_credit) VALUES(31,5,9,8,'OD-1','2026-01-05',12.34,12.34);
            INSERT INTO entry_lines(id,entry_id,line_no,account_code,debit,credit)
                VALUES(21,31,1,'530',12.34,0),(42,31,2,'700',0,12.34);
            UPDATE sqlite_sequence SET seq=82 WHERE name IN ('entries','entry_lines');
        """)
    if source:
        migrate.migrate(path, target_version=source)
    before = snapshot(path)
    backup = prepare(path, vault, **pins(keys), origin="migration")
    assert snapshot(backup) == before
    assert_pending(path)
    assert scalar(path, "SELECT total_debit_centimes FROM entries WHERE id=31") == 1234
    assert scalar(path, "SELECT credit_centimes FROM entry_lines WHERE id=42") == 1234
    assert scalar(path, "SELECT seq FROM sqlite_sequence WHERE name='entries'") == 82
    assert scalar(path, "SELECT source_version FROM installation_state") == source


@pytest.mark.parametrize("damage", ["empty", "unknown", "trigger", "extra", "backup", "late"])
def test_migration_failure(tmp_path, vault, keys, monkeypatch, damage):
    path = tmp_path / "failure.db"
    if damage != "empty":
        with closing(Database(path)) as db:
            db.create_company("A", "Synthetic")
    with closing(sqlite3.connect(path)) as conn:
        if damage == "unknown":
            conn.execute("PRAGMA user_version=99")
        if damage == "trigger":
            conn.execute("DROP TRIGGER phase1b2_append")
        if damage == "extra":
            conn.execute("CREATE TRIGGER extra BEFORE DELETE ON companies BEGIN SELECT 1; END")
    before = snapshot(path)
    if damage == "backup":
        original = migrate._backup

        def change(*args):
            result = original(*args)
            with closing(sqlite3.connect(result)) as backup, backup:
                backup.execute("INSERT INTO settings VALUES('wrong','value')")
            return result

        monkeypatch.setattr(migrate, "_backup", change)
    if damage == "late":
        original = candidate._install

        def fail(*args):
            original(*args)
            raise OSError("injected after validation")

        monkeypatch.setattr(candidate, "_install", fail)
    with pytest.raises((SchemaError, OSError)):
        prepare(path, vault, **pins(keys), origin="migration")
    assert snapshot(path) == before
    if damage == "late":
        assert snapshot(next(tmp_path.glob("*.pre-v8-*.bak"))) == before
    with pytest.raises(SchemaError):
        Database(path)


def preserved(path, before, backup):
    assert before == snapshot(backup)
    version, objects, rows = snapshot(path)
    assert version == 8 and before[0] == 7
    assert {table: rows[table] for table in before[2]} == before[2]
    assert set(before[1]).issubset(objects)
    original = [sql for kind, name, _, sql in objects if kind == "trigger" and not name.startswith("candidate_")]
    assert len(original) == 109
    assert sha256("\n".join(original).encode()).hexdigest() == (
        "4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2")
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert conn.execute("SELECT count(actor_id) FROM audit_log").fetchone() == (0,)
        assert conn.execute("SELECT audit_cutoff,backup_digest FROM installation_state").fetchone() == (
            conn.execute("SELECT max(event_id) FROM audit_log").fetchone()[0], snapshots.checksum(backup))


def test_import_reversal_closing_history(tmp_path, vault, keys):
    path = tmp_path / "history.db"
    with closing(Database(path)) as db:
        db.conn.execute("PRAGMA journal_mode=WAL")
        c = db.create_company("A", "A")
        db.seed_scf_accounts(c)
        db.seed_default_journals(c)
        y = db.create_fiscal_year(c, "2026", "2026-01-01", "2026-12-31")
        assert import_entries_from_excel(db, c, y, excel(tmp_path, *voucher(), *voucher("B"))) == (2, [])
        db.reverse_entry(c, y, 2, "2026-12-31", "Correction")
        engine = AccountingEngine(db)
        engine.close_fiscal_year(c, y, confirmed=engine.closing_preflight(c, y))
    before = snapshot(path)
    assert all(before[2][t] for t in ("audit_log", "entry_reversals", "fiscal_closings",
                                      "import_batches", "import_vouchers", "sqlite_sequence"))
    backup = prepare(path, vault, origin="migration", **pins(keys))
    preserved(path, before, backup)
    after = snapshot(path)
    assert prepare(path, vault, origin="migration", **pins(keys)) is None
    assert snapshot(path) == after and list(tmp_path.glob("*.pre-v8-*.bak")) == [backup]


class ReadOnlyBooks:
    """Test-only adapter to the existing scoped reporting methods."""
    get_accounts = Database.get_accounts
    _check_entry_owners = Database._check_entry_owners

    def __init__(self, conn):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row


def reconcile_demo(path, c, y):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        engine = AccountingEngine(ReadOnlyBooks(conn))
        totals = engine.get_trial_balance(c, y)["totals"]
        for period, amount in (("opening", 2200000), ("period", 4307000), ("closing", 4069000)):
            assert totals[period + "_debit"] == totals[period + "_credit"] == Decimal(amount)
        bilan = engine.get_bilan(y, company_id=c)
        assert bilan["total_actif_net"] == bilan["total_passif"] == Decimal("3321200.00")
        assert engine.get_tcr(y, company_id=c)["net_result"] == Decimal("202200.00")


def test_demo_reconciliation(tmp_path, vault, keys):
    path = tmp_path / "demo.db"
    with closing(Database(path)) as db:
        c, y = db.ensure_initial_data()
    reconcile_demo(path, c, y)
    before = snapshot(path)
    backup = prepare(path, vault, origin="migration", **pins(keys))
    preserved(path, before, backup)
    reconcile_demo(path, c, y)
    assert_pending(path)


def test_isolation_after_conversion(books, vault, keys):
    db, _ = books
    path = Path(db.db_path)
    db.close()
    before = snapshot(path)
    backup = prepare(path, vault, origin="migration", **pins(keys))
    preserved(path, before, backup)
    challenge = enrollment.issue(path, vault, **NAME)
    user = enrollment.enroll(path, vault, **NAME, password=PASSWORD, secret=challenge.secret,
                             owner_signature=keys[0].sign(challenge.request),
                             operator_signature=keys[1].sign(challenge.request))
    preserved(path, before, backup)
    assert set(snapshot(path)[2]) - set(before[2]) == {
        "users", "credentials", "global_roles", "installation_state"}
    assert scalar(path, "SELECT user_id FROM global_roles WHERE role_key='Administrator'") == user
    with pytest.raises(SchemaError):
        Database(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        engine = AccountingEngine(ReadOnlyBooks(conn))
        for c, y, value in ((1, 1, "10.01"), (2, 2, "99.07"), (1, 3, "7.23")):
            assert engine.get_trial_balance(c, y)["totals"]["period_debit"] == Decimal(value)
            with pytest.raises(ContextError):
                engine.get_trial_balance(3 - c, y)


def test_wrong_installation_signed_request(fresh, vault, keys, approved, tmp_path):
    second = tmp_path / "second.db"
    other = tmp_path / "other"
    other.mkdir(mode=0o700)
    prepare(second, other, origin="new", **pins(keys))
    assert scalar(second, "SELECT installation_id FROM installation_state") != scalar(
        fresh, "SELECT installation_id FROM installation_state")
    assert scalar(second, "SELECT lineage FROM installation_state") != scalar(
        fresh, "SELECT lineage FROM installation_state")
    shutil.copy2(vault / "challenge.json", other / "challenge.json")
    with pytest.raises(Quarantine, match="Mismatched"):
        enrollment.enroll(second, other, **approved)
    assert_pending(second)
    with pytest.raises(Quarantine):
        prepare(second, other, origin="migration", **pins(keys[::-1]))
    shutil.copy2(vault / "installation.json", other / "installation.json")
    with pytest.raises(Quarantine, match="Wrong installation"):
        enrollment.enroll(second, other, **approved)


def test_protect_backups_and_distinct_approvers(tmp_path, vault, keys):
    with closing(Database(tmp_path / "source.db")) as db:
        backup = db.create_backup(tmp_path)
    with pytest.raises(Quarantine):
        prepare(backup.path, vault, origin="migration", **pins(keys))
    assert snapshots.verify(backup.path) == backup
    with pytest.raises(Quarantine):
        prepare(tmp_path / "other.db", vault, origin="new", **pins([keys[0]] * 2))


def test_main_never_constructs_window(fresh, vault, approved, monkeypatch):
    import main
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    messages = []
    monkeypatch.setattr(main, "QApplication", lambda args: app)
    monkeypatch.setattr(main, "Database", lambda: Database(fresh))
    monkeypatch.setattr(main, "MainWindow", lambda _: pytest.fail("unauthenticated startup"))
    monkeypatch.setattr(main.QMessageBox, "critical", lambda *args: messages.append(args[-1]))
    assert main.main() == 1
    enrollment.enroll(fresh, vault, **approved)
    assert main.main() == 1
    (control_dir(fresh) / CANDIDATE_HOLD).unlink()
    assert main.main() == 1
    with closing(sqlite3.connect(fresh)) as conn:
        conn.execute("PRAGMA user_version=7")
    assert main.main() == 1
    assert len(messages) == 4
    assert scalar(fresh, "SELECT count(*) FROM companies") == 0


def test_mismatched_candidate_capture(fresh, vault, approved, monkeypatch):
    enrollment.enroll(fresh, vault, **approved)
    original = snapshots.inspect_file

    def substitute(path):
        # Plausible, structurally valid replacement during staging.
        with closing(sqlite3.connect(path)) as conn, conn:
            trigger = conn.execute("SELECT sql FROM sqlite_schema WHERE name='candidate_users_update'").fetchone()[0]
            conn.execute("DROP TRIGGER candidate_users_update")
            conn.execute("UPDATE users SET display_name='Other'")
            conn.execute(trigger)
        return original(path)

    monkeypatch.setattr(snapshots, "inspect_file", substitute)
    with pytest.raises(SchemaError, match="contents differ"):
        BackupService(fresh).create_backup(fresh.parent)
    assert not list(fresh.parent.glob("*.scf.bak"))
    assert scalar(fresh, "SELECT display_name FROM users") == NAME["display_name"]


def test_restricted_custody_and_lock(tmp_path, vault, keys):
    path = tmp_path / "isolated.db"
    with closing(Database(path)):
        with pytest.raises(MaintenanceError):
            prepare(path, vault, origin="migration", **pins(keys))
    if os.name == "posix":
        vault.chmod(0o755)
        with pytest.raises(Quarantine):
            prepare(path, vault, origin="migration", **pins(keys))
    assert scalar(path, "PRAGMA user_version") == 7
    assert not (control_dir(path) / CANDIDATE_HOLD).exists()
