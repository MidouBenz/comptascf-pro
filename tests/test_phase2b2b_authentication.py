"""Disposable, signed candidates only. Exercise real SQLite and Qt boundaries."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
import os
from pathlib import Path
import shutil
import sqlite3
from threading import Event

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from app import authentication, auth_store, enrollment, identity, snapshots
from app.authentication import Authentication, Denied, PasswordPolicy, Retry
from app.backup import BackupService
from app.candidate import Quarantine, prepare
from app.candidate_schema import AUTH_REVISION
from app.context import ContextError
from app.maintenance import CANDIDATE_HOLD, control_dir, lock, startup_pin
from app.schema import SchemaError
from app.ui.security import SecurityWindow
from tests.test_phase2b2a_identity import (AccountingEngine, Database, ReadOnlyBooks, excel,
    fresh, import_entries_from_excel, keys, pins, preserved, reconcile_demo, scalar, snapshot,
    vault, voucher)
from tests.test_phase2b1_company_isolation import books

NAME = dict(login="محاسب.١", display_name="مستخدم تجريبي")
LOGIN = "محاسب.1"
PASSWORD = "  Synthetic محاسبة épreuve  "
NEW = "Another synthetic passphrase محاسب"


def signed(keys, message):
    return dict(owner_signature=keys[0].sign(message), operator_signature=keys[1].sign(message))


def enroll(path, vault, keys):
    challenge = enrollment.issue(path, vault, **NAME)
    return enrollment.enroll(path, vault, **NAME, secret=challenge.secret, password=PASSWORD,
                             **signed(keys, challenge.request))


def upgrade(path, vault, keys):
    return auth_store.upgrade(path, vault, **signed(keys, auth_store.upgrade_request(path, vault)))


@pytest.fixture
def ready(fresh, vault, keys):
    enroll(fresh, vault, keys)
    upgrade(fresh, vault, keys)
    return fresh


@pytest.fixture
def auth(ready):
    with closing(Authentication(ready)) as instance:
        yield instance


def login(auth):
    return auth.login(LOGIN, PASSWORD)


def events(auth):
    return [event.kind for event in auth.events()]


def test_signed_revision(fresh, vault, keys):
    with pytest.raises(Quarantine):
        Authentication(fresh)
    enroll(fresh, vault, keys)
    before = snapshot(fresh)
    with pytest.raises(Quarantine):
        Authentication(fresh)
    with pytest.raises(Quarantine):
        auth_store.upgrade(fresh, vault, **signed(keys[::-1], auth_store.upgrade_request(fresh, vault)))
    assert snapshot(fresh) == before
    # Old installations predate the independent startup pin.
    startup_pin(fresh).unlink()
    copy = upgrade(fresh, vault, keys)
    assert snapshots.verify(copy.path) == copy and snapshot(copy.path) == before
    assert scalar(fresh, "PRAGMA application_id") == AUTH_REVISION
    assert snapshot(fresh)[2] == before[2]
    assert scalar(fresh, "SELECT count(*) FROM sqlite_schema WHERE type='trigger'") == 167
    with pytest.raises(Quarantine):
        upgrade(fresh, vault, keys)
    with closing(sqlite3.connect(fresh)) as conn:
        for sql in ("UPDATE credentials SET credential_revision=2, verifier='x'",
                    "INSERT OR REPLACE INTO credentials SELECT * FROM credentials",
                    "UPDATE users SET status='disabled'", "INSERT INTO settings VALUES('demo','1')"):
            with pytest.raises(sqlite3.DatabaseError):
                conn.execute(sql)
    assert login(Authentication(fresh))


def test_uniform_failures_and_exact_input(auth, monkeypatch):
    calls = []
    verify = identity.verify_password

    def count(*args, **kwargs):
        calls.append(kwargs["revision"])
        return verify(*args, **kwargs)

    monkeypatch.setattr(identity, "verify_password", count)
    for name, secret in (("Unknown", PASSWORD), (" ", PASSWORD), (LOGIN, PASSWORD.strip()),
                         (LOGIN, PASSWORD.replace("é", "é"))):
        with pytest.raises(Denied) as failure:
            auth.login(name, secret)
        assert type(failure.value) is Denied and str(failure.value) == ""
    assert auth.validate(login(auth)) == NAME["display_name"]
    assert calls == [1] * 5 and events(auth).count("login.failed") == 4


@pytest.mark.parametrize("mutation", [
    ("users", "status='disabled'"), ("users", "authorization_revision=2"),
    ("credentials", "credential_revision=2"), ("credentials", "verifier='bad'"),
    ("installation_state", "lineage=lower(hex(randomblob(16)))"),
    ("users", None)])
def test_invalidated_identity(ready, auth, mutation):
    token = login(auth)
    tamper(ready, *mutation)
    with pytest.raises(Denied):
        auth.validate(token)
    with pytest.raises(Denied):
        login(auth)
    with pytest.raises(Quarantine):
        Authentication(ready)


def tamper(path, table, change):
    # Simulate an externally damaged store. Restore the exact DDL before reopening.
    with closing(sqlite3.connect(path)) as conn, conn:
        triggers = conn.execute("SELECT name,sql FROM sqlite_schema WHERE type='trigger' AND tbl_name=?",
                                (table,)).fetchall()
        for name, _ in triggers:
            conn.execute(f"DROP TRIGGER {name}")
        conn.execute(f"UPDATE {table} SET {change}" if change else f"DELETE FROM {table}")
        for _, sql in triggers:
            conn.execute(sql)


def test_concurrent_disable_after_verification(auth, ready, monkeypatch):
    verify = identity.verify_password

    def disable(*args, **kwargs):
        result = verify(*args, **kwargs)
        # A separate SQLite writer can commit while Argon2 runs.
        tamper(ready, "users", "status='disabled'")
        return result

    monkeypatch.setattr(identity, "verify_password", disable)
    with pytest.raises(Denied):
        login(auth)
    assert "session.created" not in events(auth)


@pytest.fixture
def clock(monkeypatch):
    times = [1000, 1700000000]
    monkeypatch.setattr(authentication, "_now", lambda: tuple(t * 10**9 for t in times))

    def advance(seconds, wall=None):
        times[0] += seconds
        times[1] += seconds if wall is None else wall

    return advance


def test_throttle_restart_bounds_clock(auth, ready, vault, clock, monkeypatch):
    calls = []
    verify = identity.verify_password
    monkeypatch.setattr(identity, "verify_password", lambda *a, **k: calls.append(True))
    for index in range(5):
        with pytest.raises(Denied):
            auth.login(f"Unknown{index}", PASSWORD)
    files = set(vault.iterdir())
    restarted = Authentication(ready)
    for delay in (1, 2, 4, 8, 16, 32, 64, 128, 256, 300, 300):
        with pytest.raises(Retry) as retry:
            login(restarted)
        assert retry.value.seconds == delay
        clock(delay)
        with pytest.raises(Denied):
            restarted.login(f"New{delay}", PASSWORD)
    assert len(calls) == 16 and set(vault.iterdir()) == files
    state = snapshots.read_json(vault / auth_store.STATE)
    assert state["failures"] == 14 and len(state) == 3 and "Unknown" not in str(state)
    for offset in (3600, -7200):
        clock(0, offset)
        with pytest.raises(Retry):
            login(restarted)
    assert "clock.regression" in events(restarted)
    clock(300)
    monkeypatch.setattr(identity, "verify_password", verify)
    assert login(Authentication(ready))
    assert snapshots.read_json(vault / auth_store.STATE)["failures"] == 0


def test_attempt_exclusion_and_stale_work(auth, ready, vault, monkeypatch):
    second = Authentication(ready)
    entered, release = Event(), Event()
    verify = identity.verify_password

    def held(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        return verify(*args, **kwargs)

    monkeypatch.setattr(identity, "verify_password", held)
    queued = auth.queued_login()
    with ThreadPoolExecutor(1) as pool:
        job = pool.submit(login, auth)
        try:
            assert entered.wait(10)
            with pytest.raises(Retry):
                login(second)
            auth.lock()
        finally:
            release.set()
        with pytest.raises(Denied):
            job.result()
    with pytest.raises(Denied):
        queued(LOGIN, PASSWORD)
    with lock(vault / "verification.lock"), pytest.raises(Denied):
        login(second)
    assert "session.created" not in events(auth)


def test_session_ownership_restart_and_secrets(auth, ready, vault, caplog):
    token = login(auth)
    user = scalar(ready, "SELECT user_id FROM users")
    assert type(token) is bytes and len(token) == 32
    other = Authentication(ready)
    for obj, invalid in ((auth, None), (auth, user), (auth, bytearray(token)), (auth, os.urandom(32)),
                         (other, token), (other, user)):
        with pytest.raises(Denied):
            obj.validate(invalid)
        with pytest.raises(Denied):
            obj.change_password(invalid, PASSWORD, NEW)
    with pytest.raises(Denied):
        auth.reject_recovery()
    assert "recovery.rejected" in events(auth)
    assert auth.validate(token) == NAME["display_name"]
    for path in ready.parent.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert token not in data and token.hex().encode() not in data and PASSWORD.encode() not in data
    for secret in (PASSWORD, scalar(ready, "SELECT verifier FROM credentials"), repr(token), token.hex(), user):
        assert secret not in caplog.text + repr(auth.events())
    auth.close()
    with pytest.raises(Denied):
        login(auth)
    with pytest.raises(Denied):
        auth.validate(token)


@pytest.mark.parametrize("method", ["lock", "logout", "revoke"])
def test_lock_logout_revocation(auth, method):
    old = login(auth)
    getattr(auth, method)()
    with pytest.raises(Denied):
        auth.validate(old)
    with pytest.raises(Denied):
        auth.login(LOGIN, "incorrect")
    fresh_token = login(auth)
    assert old != fresh_token and auth.validate(fresh_token) == NAME["display_name"]
    with pytest.raises(Denied):
        auth.change_password(old, PASSWORD, NEW)
    assert ("session.unlocked" in events(auth)) == (method == "lock")
    assert "session.revoked" in events(auth)


@pytest.mark.parametrize("mode", ["idle", "absolute", "suspend", "rollback"])
def test_expiry(auth, mode, clock):
    token = login(auth)
    if mode == "absolute":
        for _ in range(35):
            clock(800)
            auth.validate(token, activity=True)
        clock(800)
    elif mode == "idle":
        clock(899)
        auth.validate(token)
        clock(1)
    else:
        clock(1, 30 if mode == "suspend" else -1)
    with pytest.raises(Denied):
        auth.validate(token, activity=True)
    assert "session.expired" in events(auth)
    assert login(auth) != token


def test_password_change_and_cross_instance_revocation(auth, ready):
    other = Authentication(ready)
    first, second = login(auth), login(other)
    before = snapshot(ready)
    with pytest.raises(Denied):
        auth.change_password(first, "wrong", NEW)
    for new in (PASSWORD, "short", "passwordpassword"):
        with pytest.raises(PasswordPolicy):
            auth.change_password(first, PASSWORD, new)
    assert snapshot(ready) == before
    auth.change_password(first, PASSWORD, NEW)
    assert "password.changed" in events(auth)
    after = snapshot(ready)
    old, new = (item[2]["credentials"][0] for item in (before, after))
    assert old[:2] == new[:2] and old[2].split("$")[4] != new[2].split("$")[4]
    assert old[3] == 1 and new[3] == 2
    assert {name for name in before[2] if before[2][name] != after[2][name]} == {"credentials"}
    for client, token in ((auth, first), (other, second)):
        with pytest.raises(Denied):
            client.validate(token)
        with pytest.raises(Denied):
            client.change_password(token, PASSWORD, NEW)
    with pytest.raises(Denied):
        login(auth)
    assert auth.validate(auth.login(LOGIN, NEW)) == NAME["display_name"]


def test_concurrent_password_changes(auth, ready, monkeypatch):
    other = Authentication(ready)
    first, second = login(auth), login(other)
    original = identity.hash_password

    def concurrent(new):
        with pytest.raises(Retry):
            other.change_password(second, PASSWORD, NEW + "x")
        return original(new)

    monkeypatch.setattr(identity, "hash_password", concurrent)
    auth.change_password(first, PASSWORD, NEW)
    assert scalar(ready, "SELECT credential_revision FROM credentials") == 2
    with pytest.raises(Denied):
        other.validate(second)


@pytest.mark.parametrize("stage", ["rollback", "acknowledgment"])
def test_password_interruption(auth, ready, vault, monkeypatch, stage):
    token = login(auth)
    before = snapshot(ready)
    write = snapshots.write_json

    def fail(path, data, **kwargs):
        if path == vault / auth_store.STATE and (
                ("pending" in data if stage == "rollback" else data.get("failures") == 0)):
            raise OSError("disk unavailable")
        write(path, data, **kwargs)

    monkeypatch.setattr(snapshots, "write_json", fail)
    with pytest.raises(Denied):
        auth.change_password(token, PASSWORD, NEW)
    with pytest.raises(Denied):
        auth.validate(token)
    if stage == "rollback":
        assert snapshot(ready) == before and login(Authentication(ready))
    else:
        assert scalar(ready, "SELECT credential_revision FROM credentials") == 2
        with pytest.raises(Quarantine):
            Authentication(ready)


def test_restored_credential_quarantine(auth, ready):
    backup = BackupService(ready).create_backup(ready.parent)
    auth.change_password(login(auth), PASSWORD, NEW)
    token = auth.login(LOGIN, NEW)
    with pytest.raises(SchemaError):
        BackupService(ready).restore_backup(backup, confirmed=True)
    shutil.copyfile(backup.path, ready)
    with pytest.raises(Denied):
        auth.validate(token)
    with pytest.raises(Denied):
        login(auth)
    with pytest.raises(Quarantine):
        Authentication(ready)
    assert snapshots.verify(backup.path) == backup


@pytest.fixture
def qt():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("damage", ["pin", "hold", "checkpoint", "receipt", "installation", "restore",
                                    "replacement", "legacy", "unsupported", "missing"])
def test_startup_quarantine(ready, vault, auth, monkeypatch, qt, damage):
    import main
    token = login(auth)
    root = control_dir(ready)
    if damage in ("checkpoint", "receipt", "installation"):
        (vault / (damage + ".json")).unlink()
    elif damage == "hold":
        (root / CANDIDATE_HOLD).unlink()
    elif damage == "pin":
        startup_pin(ready).unlink()
    elif damage == "restore":
        snapshots.write_json(root / "restore.json", {"stage": "replacing"})
    elif damage == "replacement":
        copy = ready.with_name("other.db")
        shutil.copy2(ready, copy)
        os.replace(copy, ready)
    elif damage == "legacy":
        (root / CANDIDATE_HOLD).unlink()
        ready.unlink()
        with closing(Database(ready.with_name("old.db"))) as legacy:
            source = Path(legacy.db_path)
        shutil.copyfile(source, ready)
    elif damage == "unsupported":
        with closing(sqlite3.connect(ready)) as conn:
            conn.execute("PRAGMA application_id=123")
    else:
        ready.unlink()
    with pytest.raises(Denied):
        auth.validate(token)
    with pytest.raises(SchemaError):
        Database(ready)
    monkeypatch.setattr(main, "QApplication", lambda _: qt)
    monkeypatch.setattr(main, "DEFAULT_DATABASE", ready)
    monkeypatch.setattr(main, "Database", lambda: Database(ready))
    monkeypatch.setattr(main, "MainWindow", lambda _: pytest.fail("unrestricted fallback"))
    monkeypatch.setattr(main.QMessageBox, "critical", lambda *_: None)
    assert main.main() == main.main(["--security", str(ready)]) == 1
    assert main.main(["--security", str(ready), "--skip-login"]) == 1
    assert ready.exists() == (damage != "missing")


def test_controlled_startup(fresh, vault, keys, monkeypatch, qt):
    import main
    monkeypatch.setattr(main, "QApplication", lambda _: qt)
    monkeypatch.setattr(main, "Database", lambda: pytest.fail("legacy route"))
    monkeypatch.setattr(main, "MainWindow", lambda _: pytest.fail("ordinary window"))
    monkeypatch.setattr(main.QMessageBox, "critical", lambda *_: None)
    monkeypatch.setattr(main, "DEFAULT_DATABASE", fresh)
    assert main.main() == 1
    enroll(fresh, vault, keys)
    assert main.main() == 1
    upgrade(fresh, vault, keys)
    seen = []

    def inspect():
        window, = [w for w in qt.topLevelWidgets() if isinstance(w, SecurityWindow) and w.isVisible()]
        assert not window.actions.isVisible() and window.username.isVisible()
        seen.append(window)
        window.close()
        return 0

    monkeypatch.setattr(qt, "exec", inspect)
    assert main.main() == main.main(["--security", str(fresh)]) == 0
    assert len(seen) == 2 and scalar(fresh, "SELECT count(*) FROM companies") == 0


def test_legacy_startup(tmp_path, monkeypatch, qt):
    import main
    path = tmp_path / "legacy.db"
    monkeypatch.setattr(main, "QApplication", lambda _: qt)
    monkeypatch.setattr(main, "DEFAULT_DATABASE", path)
    monkeypatch.setattr(main, "Database", lambda: Database(path))
    monkeypatch.setattr(main.QMessageBox, "critical", lambda *_: None)
    monkeypatch.setattr(qt, "exec", lambda: 0)
    assert main.main() == 0
    assert scalar(path, "PRAGMA user_version") == 7
    assert scalar(path, "SELECT count(*) FROM companies") > 0
    assert main.main(["--security", str(path)]) == 1


@pytest.fixture
def window(qt, auth):
    widget = SecurityWindow(auth)
    widget.show()
    qt.processEvents()
    yield widget
    widget.close()
    qt.processEvents()


def submit(window, secret=PASSWORD):
    window.username.setText(LOGIN)
    window.password.setText(secret)
    QTest.keyClick(window.password, Qt.Key_Return)
    job = window._job
    window.submit()
    assert job and window._job is job and not window.submit_button.isEnabled()
    assert not window.password.text() and not window.new.text()


def finish(window, qt):
    assert window._job.wait(10000)
    qt.processEvents()
    assert not window._job


def test_localization_worker_lock_logout(window, qt, auth, clock):
    for index, title in enumerate(("تسجيل الدخول", "Connexion", "Sign in")):
        window.language.setCurrentIndex(index)
        assert window.title.text() == title
        assert window.isRightToLeft() == (index == 0)
        assert window.username.accessibleName() and window.labels[1].buddy() is window.password
        assert window.password.echoMode() == QLineEdit.Password
    window.visible_control.click()
    assert window.password.echoMode() == QLineEdit.Normal
    submit(window)
    finish(window, qt)
    token = window._token
    assert token and window.actions.isVisible() and window.title.text() == NAME["display_name"]
    assert not hasattr(window, "db") and not hasattr(window, "navigate")
    assert window.password.echoMode() == QLineEdit.Password
    window.lock_button.click()
    assert not window._token and not window.actions.isVisible() and window.title.text() == "Unlock"
    with pytest.raises(Denied):
        auth.validate(token)
    submit(window, "wrong")
    finish(window, qt)
    assert not window._token
    submit(window)
    finish(window, qt)
    assert window._token != token and "session.unlocked" in events(auth)
    clock(900)
    window._poll()
    assert not window._token and "session.expired" in events(auth)
    submit(window)
    finish(window, qt)
    window.logout_button.click()
    assert window.title.text() == "Sign in" and not window.actions.isVisible()
    assert "session.logout" in events(auth)


def test_password_form(window, qt, auth):
    submit(window)
    finish(window, qt)
    window.new.setText(NEW)
    submit(window)
    finish(window, qt)
    assert not window._token and window._message == "changed"
    assert auth.login(LOGIN, NEW)


@pytest.mark.parametrize("action", ["lock", "close"])
def test_worker_completion_after_lock_or_close(window, qt, auth, action):
    submit(window)
    job = window._job
    assert job.wait(10000)
    token = job.result
    assert token
    getattr(window, action)()
    qt.processEvents()
    assert not window._token and not window.actions.isVisible() and job.result is None
    with pytest.raises(Denied):
        auth.validate(token)


def test_shutdown_during_hash(window, qt, auth, monkeypatch):
    entered = Event()
    original = identity.verify_password

    def hashing(*args, **kwargs):
        entered.set()
        return original(*args, **kwargs)

    monkeypatch.setattr(identity, "verify_password", hashing)
    submit(window)
    assert entered.wait(10)
    window.close()
    qt.processEvents()
    assert "session.created" not in events(auth) and not window._job


def revise_and_compare(path, vault, keys):
    before = snapshot(path)
    backup = prepare(path, vault, origin="migration", **pins(keys))
    enroll(path, vault, keys)
    upgrade(path, vault, keys)
    with closing(Authentication(path)) as service:
        service.change_password(login(service), PASSWORD, NEW)
        service.validate(service.login(LOGIN, NEW))
    preserved(path, before, backup)
    with pytest.raises(SchemaError):
        Database(path)
    assert snapshots.verify(BackupService(path).create_backup(path.parent).path).schema == 8


def test_financial_reconciliation(tmp_path, vault, keys):
    path = tmp_path / "demo.db"
    with closing(Database(path)) as db:
        c, y = db.ensure_initial_data()
    reconcile_demo(path, c, y)
    revise_and_compare(path, vault, keys)
    reconcile_demo(path, c, y)
    assert [scalar(path, f"SELECT count(*) FROM {t}") for t in
            ("entries", "entry_lines", "audit_log")] == [13, 38, 232]


def test_historical_preservation(tmp_path, vault, keys):
    path = tmp_path / "books.db"
    with closing(Database(path)) as db:
        db.conn.execute("PRAGMA journal_mode=WAL")
        company = db.create_company("A", "A")
        db.seed_scf_accounts(company)
        db.seed_default_journals(company)
        year = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
        assert import_entries_from_excel(db, company, year, excel(tmp_path, *voucher(), *voucher("B"))) == (2, [])
        db.reverse_entry(company, year, 2, "2026-12-31", "Correction")
        engine = AccountingEngine(db)
        engine.close_fiscal_year(company, year, confirmed=engine.closing_preflight(company, year))
    revise_and_compare(path, vault, keys)
    assert all(snapshot(path)[2][name] for name in ("entry_reversals", "fiscal_closings", "import_batches",
                                                    "import_vouchers", "audit_log", "sqlite_sequence"))


def test_company_isolation(books, vault, keys):
    db, _ = books
    path = Path(db.db_path)
    db.close()
    revise_and_compare(path, vault, keys)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        engine = AccountingEngine(ReadOnlyBooks(conn))
        for c, y, value in ((1, 1, "10.01"), (2, 2, "99.07"), (1, 3, "7.23")):
            assert engine.get_trial_balance(c, y)["totals"]["period_debit"] == Decimal(value)
            with pytest.raises(ContextError):
                engine.get_trial_balance(3 - c, y)


def test_interrupted_revision_preserves_enrollment(fresh, vault, keys, monkeypatch):
    enroll(fresh, vault, keys)
    before = snapshot(fresh)
    check = snapshots.check_connection

    def fail(conn):
        result = check(conn)
        if conn.execute("PRAGMA application_id").fetchone()[0] == AUTH_REVISION:
            raise OSError("interrupted revision")
        return result

    monkeypatch.setattr(snapshots, "check_connection", fail)
    with pytest.raises(OSError):
        upgrade(fresh, vault, keys)
    assert snapshot(fresh) == before and scalar(fresh, "PRAGMA application_id") == 0
    assert snapshot(next(control_dir(fresh).glob("*.scf.bak"))) == before
    with pytest.raises(Quarantine):
        Authentication(fresh)
    with pytest.raises(Quarantine):
        upgrade(fresh, vault, keys)


def test_maintenance_does_not_revive_session(ready, auth):
    token = login(auth)
    marker = control_dir(ready) / "restore.json"
    snapshots.write_json(marker, {"stage": "staging"})
    with pytest.raises(Denied):
        auth.validate(token)
    marker.unlink()
    with pytest.raises(Denied):
        auth.validate(token)


def test_lock_during_password_change(ready, auth, monkeypatch):
    original = identity.hash_password
    before = snapshot(ready)

    def interrupted(password):
        auth.lock()
        return original(password)

    monkeypatch.setattr(identity, "hash_password", interrupted)
    token = login(auth)
    with pytest.raises(Denied):
        auth.change_password(token, PASSWORD, NEW)
    assert before == snapshot(ready)
    with pytest.raises(Denied):
        auth.validate(token)


def test_hash_resource_failure(auth, monkeypatch, vault, caplog):
    def unavailable(*args, **kwargs):
        raise MemoryError(PASSWORD)

    with monkeypatch.context() as patch:
        patch.setattr(identity, "verify_password", unavailable)
        with pytest.raises(Denied) as failure:
            login(auth)
        assert not str(failure.value) and PASSWORD not in caplog.text + repr(auth.events())
        assert snapshots.read_json(vault / auth_store.STATE)["failures"] == 1
    assert login(auth)


def test_feedback_and_suspend(window, qt, auth, clock, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(identity, "verify_password", lambda *a, **k: False)
        for _ in range(5):
            with pytest.raises(Denied):
                login(auth)
    submit(window)
    finish(window, qt)
    assert window._message == "retry" and "1" in window.message.text()
    clock(1)
    submit(window)
    finish(window, qt)
    token = window._token
    assert token
    window._state(Qt.ApplicationSuspended)
    assert window._locked and not window._token
    with pytest.raises(Denied):
        auth.validate(token)


def test_disposable_demonstration(tmp_path, monkeypatch):
    from tests import security_demo
    monkeypatch.setattr(security_demo.sys,
                        "stdin", type("Terminal", (), {"isatty": lambda self: True})())
    monkeypatch.setattr(security_demo, "getpass", lambda _: PASSWORD)
    monkeypatch.setattr(security_demo.tempfile, "mkdtemp", lambda **kw: str(tmp_path))
    path = security_demo.create()
    assert scalar(path, "SELECT count(*) FROM companies") == 0
    service = Authentication(path)
    assert service.validate(service.login("demo.1", PASSWORD)) == "Test SCF"
