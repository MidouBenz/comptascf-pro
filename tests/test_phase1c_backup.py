"""Phase 1C. Synthetic books and isolated files only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import sqlite3
from threading import Event

import pytest

from app import backup, migrate, snapshots
from app.accounting_engine import AccountingEngine
from app.backup import BackupService
from app.database import AccountingValidationError, Database
from app.maintenance import MaintenanceError, lock
from app.schema import SchemaError
from app.snapshots import manifest, verify
from tests.test_phase1a3_migration import legacy, snapshot
from tests.test_phase1b1_posting import books


@pytest.fixture
def service(books):
    return BackupService(books[0].db_path)


@pytest.fixture
def selected(books, service, tmp_path):
    db, args = books
    db.save_entry(**args)
    result = service.create_backup(tmp_path / "saved")
    db.save_entry(**args)
    return result


@pytest.mark.parametrize("mode", ["wal", "delete"])
def test_snapshot_of_committed_state_only(books, service, tmp_path, mode):
    db, args = books
    assert db.conn.execute(f"PRAGMA journal_mode={mode}").fetchone()[0] == mode
    db.save_entry(**args)
    before = snapshot(service.path)
    db.conn.execute("INSERT INTO settings VALUES('uncommitted','test')")
    if mode == "wal":
        assert Path(str(service.path) + "-wal").stat().st_size > 0
    one = db.create_backup(tmp_path)
    two = db.create_backup(tmp_path)
    assert one != two and one.path != two.path
    assert db.conn.in_transaction
    db.conn.rollback()
    assert snapshot(one.path) == snapshot(two.path) == before == snapshot(service.path)
    assert one == service.verify_backup(one.path)
    assert one.size == one.path.stat().st_size and one.kind == "manual"
    service.verify_current()
    assert not list(tmp_path.rglob("*.scf-part"))


@pytest.mark.parametrize("suffix", ["", "-journal", "-shm", "-wal"])
def test_unsafe_destination(service, suffix):
    with pytest.raises(ValueError):
        service.create_backup(service.path.parent / "." / (service.path.name + suffix))


def test_link_and_collision_safety(service, tmp_path, monkeypatch):
    alias = tmp_path / "alias"
    if os.name != "nt":
        alias.symlink_to(service.path)
        with pytest.raises(ValueError):
            service.create_backup(alias)
        alias.unlink()
    os.link(service.path, alias)
    with pytest.raises(ValueError):
        service.create_backup(alias)
    alias.unlink()
    token = snapshots.uuid4()
    monkeypatch.setattr(snapshots, "uuid4", lambda: token)
    saved = service.create_backup(tmp_path)
    with pytest.raises(FileExistsError):
        service.create_backup(tmp_path)
    assert verify(saved.path) == saved


@pytest.mark.parametrize("damage", ["checksum", "truncated", "corrupt", "missing", "kind", "size",
                                    "created", "extra", "sidecar", "trigger", "index", "fk", "unknown"])
def test_reject_damaged_pairs(service, selected, damage):
    path = selected.path
    data = selected.metadata()
    if damage == "missing":
        manifest(path).unlink()
    elif damage == "sidecar":
        Path(str(path) + "-wal").touch()
    elif damage in ("truncated", "corrupt"):
        path.write_bytes(path.read_bytes()[:2000] if damage == "truncated" else b"x" * selected.size)
    elif damage in ("trigger", "index", "fk", "unknown"):
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute({"trigger": "DROP TRIGGER phase1b3_record",
                          "index": "DROP INDEX idx_audit_company",
                          "fk": "INSERT INTO journals(company_id,code) VALUES(999,'X')",
                          "unknown": "CREATE TRIGGER surprise AFTER INSERT ON settings BEGIN SELECT 1; END"}[damage])
        data.update(sha256=snapshots.checksum(path), size=path.stat().st_size)
        manifest(path).write_text(json.dumps(data))
    else:
        key = "sha256" if damage == "checksum" else damage
        data[key] = {"size": True, "created": "2026-10-01"}.get(key, "../unsafe")
        manifest(path).write_text(json.dumps(data))
    with pytest.raises((ValueError, sqlite3.DatabaseError, OSError)):
        service.verify_backup(path)
    assert next(service.history())["status"] == "failed"


@pytest.mark.parametrize("version", [0, 1, 2, 3, 4])
def test_legacy_isolated_only(service, legacy, version, tmp_path):
    if version:
        migrate.migrate(legacy, target_version=version)
    before = legacy.read_bytes()
    if version == 4:
        result = BackupService(legacy).create_backup(tmp_path)
        assert verify(result.path) == result
    else:
        with pytest.raises(SchemaError, match=f"Legacy v{version}.*isolated copy"):
            service.verify_backup(legacy)
    assert legacy.read_bytes() == before


@pytest.mark.parametrize("version", [0, 4, 5, 6, 7, 8])
def test_foreign_or_future_database(tmp_path, service, version):
    path = tmp_path / "foreign.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE data(value)")
        conn.execute(f"PRAGMA user_version={version}")
    with pytest.raises(SchemaError, match="Unsupported" if version == 8 else "Inconsistent"):
        service.verify_backup(path)


def test_full_restore_and_newer_history(books, service, tmp_path):
    db, args = books
    db.conn.execute("PRAGMA journal_mode=WAL")
    original = db.save_entry(**args)
    reversal = db.reverse_entry(1, 1, original, "2026-02-01", "Duplicate sale")
    db.create_company("TWO", "Another company")
    selected = db.create_backup(tmp_path)
    older = snapshot(selected.path)
    db.save_entry(**args)
    newer = snapshot(service.path)
    assert len(newer[2]["audit_log"]) > len(older[2]["audit_log"])
    before = db.restore_backup(selected, confirmed=True)
    assert before.kind == "pre-restore" and before == verify(before.path)
    assert snapshot(before.path) == newer
    assert snapshot(service.path) == older == snapshot(selected.path)
    with closing(Database(service.path)) as reopened:
        assert reopened.reversal_link(original)["reversal_entry_id"] == reversal
        assert reopened.get_entry(original)["total_debit"] == Decimal("0.30")
        with pytest.raises(AccountingValidationError):
            reopened.delete_entry(reversal)
        assert reopened.get_entry(reopened.save_entry(**args))["entry_number"] == "OD-2026-0003"
    events = list(BackupService(service.path).history())
    assert [r["action"] for r in events] == ["restore", "pre-restore", "manual"]
    assert events[0]["recovery"] == str(before.path)
    assert "Duplicate sale" not in json.dumps(events)


def test_approved_demonstration(tmp_path):
    def reports(path):
        with closing(Database(path)) as db:
            engine = AccountingEngine(db)
            balance = engine.get_bilan(1)
            totals = engine.get_trial_balance(1, 1)["totals"]
            return (engine.get_tcr(1)["net_result"], balance["total_actif_net"], balance["total_passif"],
                    *(totals[f"{period}_{side}"] for period in ("opening", "period", "closing")
                      for side in ("debit", "credit")))

    with closing(Database(tmp_path / "demo.db")) as db:
        db.ensure_initial_data()
        saved = db.create_backup(tmp_path)
        db.set_setting("later", "1")
        db.restore_backup(saved, confirmed=True)
        assert reports(saved.path) == reports(db.db_path) == (
            202200, 3321200, 3321200, 2200000, 2200000, 4307000, 4307000, 4069000, 4069000)
        assert verify(saved.path) == saved


def fail(*args, **kwargs):
    raise OSError("simulated disk full")


@pytest.mark.parametrize("failure", ["pre", "staging", "replace", "post", "rollback"])
def test_restore_faults(books, service, selected, monkeypatch, failure):
    db, _ = books
    newer = snapshot(service.path)
    real_replace = os.replace
    real_check = backup.check_copy

    def replace(src, dst):
        if dst == service.path:
            assert src.parent == dst.parent
            with pytest.raises(sqlite3.ProgrammingError):
                db.conn.execute("SELECT 1")
            raise PermissionError("Sharing violation")
        real_replace(src, dst)

    def post(path, expected):
        if expected == selected or failure == "rollback":
            fail()
        real_check(path, expected)

    if failure == "pre":
        monkeypatch.setattr(backup, "create_snapshot", fail)
    elif failure == "staging":
        monkeypatch.setattr(backup, "stage", fail)
    elif failure == "replace":
        monkeypatch.setattr(os, "replace", replace)
    else:
        monkeypatch.setattr(backup, "check_copy", post)
    with pytest.raises(OSError):
        db.restore_backup(selected, confirmed=True)
    assert service.marker.exists() == (failure == "rollback")
    assert snapshot(service.path) == newer
    assert verify(selected.path) == selected
    assert next(service.history())["status"] == "failed"
    if failure != "pre":
        pre, = (service.root / "pre-restore").glob("*.bak")
        assert snapshot(verify(pre).path) == newer


@pytest.mark.parametrize("phase", ["staging", "replacing", "installed"])
def test_interrupted_restore_blocks_startup(books, service, selected, monkeypatch, phase):
    original = snapshot(service.path)
    real_write = backup.write_json

    def interrupt(path, data, **kwargs):
        real_write(path, data, **kwargs)
        if data.get("stage") == phase:
            raise SystemExit

    monkeypatch.setattr(backup, "write_json", interrupt)
    with pytest.raises(SystemExit):
        books[0].restore_backup(selected, confirmed=True)
    record = json.loads(service.marker.read_text())
    assert record["stage"] == phase and record["database"] == str(service.path)
    assert snapshot(verify(record["before"]).path) == original
    assert snapshot(service.path) == (snapshot(selected.path) if phase == "installed" else original)
    for _ in range(2):
        with pytest.raises(MaintenanceError, match="Interrupted restore"):
            Database(service.path)
        with pytest.raises(migrate.MigrationError, match="Interrupted restore"):
            migrate.migrate(service.path)
    assert record == json.loads(service.marker.read_text())


def test_no_confirmation_or_changed_selection(books, service, selected):
    with pytest.raises(ValueError):
        books[0].restore_backup(selected)
    manifest(selected.path).write_text(json.dumps(dict(selected.metadata(), kind="automatic")))
    with pytest.raises(ValueError, match="changed"):
        books[0].restore_backup(selected, confirmed=True)
    assert len(books[0].get_entries(1)) == 2


def test_busy_application_and_exclusive_maintenance(books, service, selected):
    with closing(Database(service.path)) as other:
        with pytest.raises(MaintenanceError):
            books[0].restore_backup(selected, confirmed=True)
        assert len(other.get_entries(1)) == 2
    with lock(service.root / "users.lock"):
        with pytest.raises(MaintenanceError):
            Database(service.path)
    with closing(sqlite3.connect(service.path)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            service.restore_backup(selected, confirmed=True)


def test_concurrent_requests(service, selected, monkeypatch, tmp_path):
    entered, resume = Event(), Event()
    real_create = backup.create_snapshot

    def pause(*args):
        entered.set()
        assert resume.wait(10)
        return real_create(*args)

    monkeypatch.setattr(backup, "create_snapshot", pause)
    with ThreadPoolExecutor() as pool:
        running = pool.submit(service.create_backup, tmp_path)
        assert entered.wait(5)
        try:
            with pytest.raises(MaintenanceError):
                service.create_backup(tmp_path)
            with pytest.raises(MaintenanceError):
                service.restore_backup(selected, confirmed=True)
        finally:
            resume.set()
        assert running.result().kind == "manual"


def test_daily_intact_pair_prevents_duplicate_after_restart(service, tmp_path):
    service.configure(True, tmp_path, 1)
    saved = service.run_daily()
    assert BackupService(service.path).run_daily() is None
    assert verify(saved.path) == saved
    assert len(list(service.history())) == 1


@pytest.mark.parametrize("damage", [
    "deleted", "corrupt", "missing_manifest", "corrupt_manifest", "replaced", "checksum", "metadata",
])
def test_daily_recreates_unverified_pair_without_touching_evidence(service, tmp_path, damage):
    folder = tmp_path / "daily"
    service.configure(True, folder, 1)
    saved = service.run_daily()
    path, meta = saved.path, manifest(saved.path)
    if damage == "deleted":
        path.unlink()
    elif damage == "corrupt":
        path.write_bytes(b"invalid SQLite")
    elif damage == "missing_manifest":
        meta.unlink()
    elif damage == "corrupt_manifest":
        meta.write_bytes(b"{")
    elif damage == "replaced":
        # Same bytes, checksum and mtime, different file identity.
        replacement = tmp_path / "replacement"
        shutil.copy2(path, replacement)
        os.replace(replacement, path)
        assert verify(path) == saved
    elif damage == "checksum":
        # Keep the file identity, size and structure intact.
        info = path.stat()
        with closing(sqlite3.connect(path)) as conn:
            conn.execute("PRAGMA application_id=123")
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
        with pytest.raises(ValueError, match="Checksum"):
            verify(path)
    else:
        meta.write_text(json.dumps(dict(saved.metadata(), created="2000-01-01T00:00:00.000000+00:00")))
        assert verify(path) != saved

    evidence = {p: p.read_bytes() if p.exists() else None for p in (path, meta)}
    fresh = service.run_daily()
    assert fresh is not None and fresh.path != path and fresh.kind == "automatic"
    assert verify(fresh.path) == fresh
    assert service.run_daily() is None
    for original, contents in evidence.items():
        assert (original.read_bytes() if original.exists() else None) == contents


def test_daily_failed_recreation_preserves_older_valid_backup(service, tmp_path, monkeypatch):
    class Yesterday(date):
        @classmethod
        def today(cls):
            return date.today() - timedelta(days=1)

    service.configure(True, tmp_path, 2)
    with monkeypatch.context() as patch:
        patch.setattr(backup, "date", Yesterday)
        older = service.run_daily()
    today = service.run_daily()
    manifest(today.path).unlink()
    service.configure(True, tmp_path, 1)
    monkeypatch.setattr(backup, "create_snapshot", fail)
    with pytest.raises(OSError, match="disk full"):
        service.run_daily()
    assert verify(older.path) == older
    assert snapshots.checksum(today.path) == today.sha256
    assert next(service.history())["status"] == "failed"


def test_daily_finds_valid_same_day_pair_behind_invalid_latest_record(service, tmp_path):
    service.configure(True, tmp_path, 1)
    first = service.run_daily()
    meta = manifest(first.path)
    held = meta.rename(tmp_path / "held.json")
    second = service.run_daily()
    assert second is not None and second.path != first.path
    held.rename(meta)
    second.path.unlink()
    assert service.run_daily() is None
    assert verify(first.path) == first
    assert len(list(service.history())) == 2


def test_daily_retention(books, service, selected, tmp_path, monkeypatch):
    folder = selected.path.parent
    assert service.run_daily() is None
    service.configure(True, folder, 2)
    today = date.today()

    class Calendar(date):
        @classmethod
        def today(cls):
            return today

    monkeypatch.setattr(backup, "date", Calendar)
    first = service.run_daily()
    assert BackupService(service.path).run_daily() is None
    foreign = folder / "comptascf-automatic-00000000000000000000000000000000.scf.bak"
    shutil.copyfile(first.path, foreign)
    shutil.copyfile(manifest(first.path), manifest(foreign))
    migration = folder / "books.db.pre-v4-a.bak"
    migration.write_bytes(b"keep")
    before = books[0].restore_backup(selected, confirmed=True)
    today += timedelta(days=1)
    second = service.run_daily()
    today += timedelta(days=1)
    with monkeypatch.context() as patch:
        patch.setattr(snapshots, "inspect_file", fail)
        with pytest.raises(OSError):
            service.run_daily()
    assert verify(first.path) and verify(second.path)
    assert not list(folder.glob("*.scf-part"))
    third = service.run_daily()
    assert not first.path.exists() and not manifest(first.path).exists()
    assert verify(second.path) and verify(third.path)
    service.configure(True, folder, 1)
    second.path.write_bytes(b"damaged")
    today += timedelta(days=1)
    newest = service.run_daily()
    assert verify(newest.path) == newest and not third.path.exists()
    assert second.path.exists() and verify(foreign) and migration.read_bytes() == b"keep"
    assert verify(selected.path) and verify(before.path)
    service.configure(False, folder, 1)
    assert service.run_daily() is None


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_desktop_restore_confirmation_and_cancel(books, service, selected, monkeypatch, lang):
    from PySide6.QtCore import QElapsedTimer
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
    from app.i18n import TRANSLATIONS
    from app.ui.backup_view import BackupView

    app = QApplication.instance() or QApplication([])
    db, _ = books
    widget = BackupView(db)
    widget.set_context(1, 1, lang)
    widget.show()
    prompts, notices = [], []
    for key, values in TRANSLATIONS.items():
        if key.startswith("bk_"):
            assert values[lang] and widget.label(key[3:]) == values[lang]
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(selected.path), ""))

    def confirm(parent, title, text, buttons, default):
        prompts.append(text)
        assert default == QMessageBox.StandardButton.No
        return QMessageBox.StandardButton.Yes if len(prompts) > 1 else default

    monkeypatch.setattr(QMessageBox, "warning", confirm)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: notices.append(args[2]))
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: notices.append(args[2]))

    def wait():
        clock = QElapsedTimer()
        clock.start()
        while widget.busy and clock.elapsed() < 10000:
            app.processEvents()
        assert not widget.busy

    widget.labels["restore"].click()
    assert widget.busy and not widget.labels["restore"].isEnabled()
    wait()
    assert len(prompts) == 1 and widget.label("warning") in prompts[0]
    assert selected.created in prompts[0] and selected.sha256 in prompts[0] and "v7" in prompts[0]
    assert widget.isVisible() and len(db.get_entries(1)) == 2
    assert not (service.root / "pre-restore").exists()
    widget.labels["restore"].click()
    wait()
    assert not widget.isVisible() and widget.label("restart") in notices[0]
    assert widget.label("pre-restore") in notices[0]
    assert snapshot(service.path) == snapshot(selected.path)
    widget.close()


def test_no_restore_with_pending_changes(books, service, selected):
    db, _ = books
    db.conn.execute("INSERT INTO settings VALUES('pending','1')")
    with pytest.raises(AccountingValidationError, match="pending"):
        db.restore_backup(selected, confirmed=True)
    assert db.conn.in_transaction and db.get_setting("pending") == "1"
    db.conn.rollback()


def test_unexpected_sidecar_blocks_replacement(books, service, selected, monkeypatch):
    real_stage = backup.stage
    stray = Path(str(service.path) + "-shm")

    def stage_with_sidecar(*args):
        real_stage(*args)
        stray.write_bytes(b"do not delete")

    monkeypatch.setattr(backup, "stage", stage_with_sidecar)
    original = service.path.read_bytes()
    with pytest.raises(ValueError, match="sidecar"):
        books[0].restore_backup(selected, confirmed=True)
    assert service.path.read_bytes() == original and stray.read_bytes() == b"do not delete"


def test_automatic_worker_and_history(books, service, tmp_path):
    from PySide6.QtCore import QElapsedTimer
    from PySide6.QtWidgets import QApplication
    from app.ui.backup_view import BackupView

    app = QApplication.instance() or QApplication([])
    widget = BackupView(books[0])
    widget.set_context(1, 1, "en")
    widget.directory.setText(str(tmp_path / "daily"))
    widget.daily.setChecked(True)
    widget.save.click()
    clock = QElapsedTimer()
    clock.start()
    while not widget.table.rowCount() and clock.elapsed() < 10000:
        app.processEvents()
    assert widget.table.item(0, 1).text() == "Automatic"
    assert widget.table.item(0, 2).text() == "Verified"
    assert next(service.history())["time"] in widget.last.text()
    widget.daily.setChecked(False)
    widget.save.click()
    assert not widget.timer.isActive() and not service.settings()["enabled"]
    widget.close()


@pytest.mark.parametrize("stage_name", ["replacing", "installed"])
def test_abrupt_process_exit(books, service, selected, stage_name):
    import subprocess
    import sys
    books[0].close()
    original = snapshot(service.path)
    code = """
import os, sys
from app import backup
service = backup.BackupService(sys.argv[1])
write = backup.write_json
def interrupt(path, data, **kwargs):
    write(path, data, **kwargs)
    if data.get("stage") == sys.argv[3]:
        os._exit(42)
backup.write_json = interrupt
service.restore_backup(service.verify_backup(sys.argv[2]), confirmed=True)
"""
    result = subprocess.run([sys.executable, "-c", code, str(service.path), str(selected.path), stage_name],
                            timeout=20)
    assert result.returncode == 42
    with pytest.raises(MaintenanceError, match="Interrupted restore"):
        Database(service.path)
    state = json.loads(service.marker.read_text())
    assert state["stage"] == stage_name and snapshot(verify(state["before"]).path) == original
    assert snapshot(service.path) == (original if stage_name == "replacing" else snapshot(selected.path))
