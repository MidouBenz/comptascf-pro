"""Whole-database backups, daily retention and offline replacement."""
from contextlib import closing, contextmanager
from datetime import date
import os
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from app.maintenance import check_startup, control_dir, lock, regular, reject_candidate, present, startup_pin
from app.migrate import _connect
from app.schema import CANDIDATE, VERSION, SchemaError
from app.snapshots import (Snapshot, check_connection, check_copy, create_snapshot,
                           manifest, read_json, sidecars, stage, standalone,
                           sync_directory, temporary, utc, verify, write_json)


class BackupService:
    def __init__(self, database):
        if str(database) == ":memory:":
            raise ValueError("Backups require a file database.")
        self.path = Path(database).resolve()
        self.root = control_dir(self.path)
        self.marker = self.root / "restore.json"
        self.events = self.root / "history"
        self.events.mkdir(mode=0o700, exist_ok=True)
        self.preferences = self.root / "settings.json"

    def _separate(self, path):
        resolved = Path(path).resolve()
        for protected in (self.path, *sidecars(self.path)):
            if (resolved == protected.resolve() or protected in resolved.parents or
                    (resolved.exists() and protected.exists() and resolved.samefile(protected))):
                raise ValueError("Choose a location separate from the live database and sidecars.")
        return resolved

    def _record(self, action, source, destination, **details):
        when = utc()
        name = when.replace(":", "") + "-" + uuid4().hex + ".json"
        event = dict(time=when, action=action, source=str(source), destination=str(destination), **details)
        write_json(self.events / name, event, replace=False)

    def history(self):
        reject_candidate(self.root)
        for path in sorted(self.events.glob("*.json"), reverse=True):
            event = read_json(path)
            if not isinstance(event, dict) or not all(isinstance(event.get(key), str) for key in
                    ("action", "source", "destination", "time", "status")):
                raise ValueError(f"Review damaged operation history: {path}")
            if any(not isinstance(event.get(key, ""), str) for key in ("error", "recovery", "created")):
                raise ValueError(f"Review damaged operation history: {path}")
            yield event

    @contextmanager
    def _operation(self, action, source, destination=""):
        pin = startup_pin(self.path)
        if present(pin) and "journal" in read_json(pin):
            # Never write arbitrary paths or error text to legacy history on SCFD.
            from app import auth_store, candidate, journal_schema, journal_store
            vault = Path(candidate.read_record(pin)["custody"])
            with candidate.exclusive(self.path, vault) as args, candidate.writer(self.path) as conn:
                auth_store._current(conn, *args)
                kind = {"restore": "restore.blocked", "integrity": "maintenance.blocked"}.get(
                    action, "backup.blocked")
                journal_store._append(vault, journal_schema.scope(conn), kind, "denied",
                                      source="unverified", params={"reason": "refused"})
            raise SchemaError("SCFD requires protected offline custody.")
        failure = dict(action=action, source=source, destination=destination)
        try:
            with lock(self.root / "operation.lock"):
                check_startup(self.root)
                regular(self.path)
                yield failure
        except Exception as exc:
            # Never serialize arbitrary SQLite messages, SQL or accounting data.
            if self.marker.exists():
                failure["recovery"] = str(self.marker)
            self._record(**failure, status="failed", error=type(exc).__name__)
            raise

    def _create(self, directory, kind):
        directory = self._separate(directory)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        result = create_snapshot(self.path, directory, kind)
        tracking = {}
        if kind == "automatic":
            info = regular(result.path)
            tracking = dict(day=date.today().isoformat(), inode=info.st_ino, modified=info.st_mtime_ns)
        self._record(kind, self.path, result.path, status="verified", **tracking, **result.metadata())
        return result

    def create_backup(self, directory):
        with self._operation("manual", self.path, directory):
            return self._create(directory, "manual")

    def pre_closing(self):
        directory = self.root / "pre-closing"
        with self._operation("pre-closing", self.path, directory):
            return self._create(directory, "pre-closing")

    def verify_current(self):
        with self._operation("integrity", self.path):
            with closing(_connect(self.path, "ro", 2)) as conn:
                check_connection(conn)
            self._record("integrity", self.path, "", status="verified")

    def verify_backup(self, path):
        with self._operation("verify", path):
            result = verify(self._separate(path))
            self._record("verify", result.path, "", status="verified", **result.metadata())
            return result

    def restore_backup(self, selected, *, confirmed=False, close=None):
        """Confirmation is tied to the exact bytes and metadata shown to the user."""
        if confirmed is not True or not isinstance(selected, Snapshot):
            raise ValueError("Verify the backup and confirm whole-database replacement first.")
        with self._operation("restore", selected.path, self.path) as failure:
            if verify(self._separate(selected.path)) != selected:
                raise ValueError("Backup changed since confirmation. Verify it again.")
            reject_candidate(self.root)
            if selected.schema == CANDIDATE:
                raise SchemaError("Candidate recovery is quarantined. Installation is blocked.")
            if selected.schema != VERSION:
                raise SchemaError(f"Legacy v{selected.schema}. Migrate an isolated copy and create a new backup.")
            if close:
                close()  # must run on the connection owner's thread
            with lock(self.root / "users.lock"):
                # No application handle may survive into the exchange.
                with closing(_connect(self.path, "rw", 2)) as guard:
                    if guard.execute("PRAGMA user_version").fetchone()[0] != VERSION:
                        raise SchemaError("Restore requires a v7 destination.")
                    before = self._pre_restore(guard)
                    failure["recovery"] = str(before.path)
                    self._install(selected, before, guard)
                    return before

    def _pre_restore(self, guard):
        # SQLite alone resolves hot journals and checkpoints committed WAL.
        # Hold the writer reservation across both snapshot creation and staging.
        if guard.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise ValueError("Cannot checkpoint database. Close all SQLite clients.")
        guard.execute("BEGIN IMMEDIATE")
        try:
            return self._create(self.root / "pre-restore", "pre-restore")
        except Exception as exc:
            self._record("pre-restore", self.path, self.root / "pre-restore",
                         status="failed", error=type(exc).__name__)
            raise

    def _install(self, selected, before, guard):
        with temporary(self.path.parent) as candidate:
            state = dict(database=str(self.path), candidate=str(candidate), source=str(selected.path),
                         sha256=selected.sha256, before=str(before.path), before_sha256=before.sha256)

            def mark(phase):
                write_json(self.marker, dict(state, stage=phase))
                sync_directory(self.path.parent)

            mark("staging")
            replaced = False
            try:
                stage(selected, candidate)
                mark("replacing")
                version = guard.execute("PRAGMA data_version").fetchone()
                guard.commit()
                guard.execute("BEGIN EXCLUSIVE")
                if guard.execute("PRAGMA data_version").fetchone() != version:
                    raise ValueError("Database changed during maintenance. Close all clients.")
                guard.close()
                standalone(self.path)
                os.replace(candidate, self.path)
                replaced = True
                mark("installed")
                check_copy(self.path, selected)
                self._record("restore", selected.path, self.path, status="verified",
                             recovery=str(before.path), **selected.metadata())
            except Exception:
                if replaced:
                    # Leave the marker intact on *any* rollback failure.
                    if verify(before.path) != before:
                        raise ValueError(f"Pre-restore backup changed. Preserve {self.marker}.")
                    with temporary(self.path.parent) as rollback:
                        stage(before, rollback)
                        standalone(self.path)
                        os.replace(rollback, self.path)
                        sync_directory(self.path.parent)
                        check_copy(self.path, before)
                    self._record("rollback", before.path, self.path, status="verified", **before.metadata())
                self._clear_marker()
                raise
            self._clear_marker()

    def _clear_marker(self):
        self.marker.unlink()
        sync_directory(self.root)

    def settings(self):
        reject_candidate(self.root)
        try:
            settings = read_json(self.preferences)
        except FileNotFoundError:
            return dict(enabled=False, directory=str(self.root / "automatic"), keep=7)
        if (not isinstance(settings, dict) or set(settings) != {"enabled", "directory", "keep"}
                or type(settings["enabled"]) is not bool or type(settings["keep"]) is not int
                or not 1 <= settings["keep"] <= 365 or not isinstance(settings["directory"], str)
                or not Path(settings["directory"]).is_absolute()):
            raise ValueError(f"Review backup preferences in {self.preferences}.")
        return settings

    def configure(self, enabled, directory, keep):
        if type(enabled) is not bool or type(keep) is not int or not 1 <= keep <= 365 or not directory:
            raise ValueError("Choose a destination and retain 1–365 backups.")
        directory = self._separate(directory)
        with lock(self.root / "operation.lock"):
            reject_candidate(self.root)
            write_json(self.preferences, dict(enabled=enabled, directory=str(directory), keep=keep))

    def _managed(self, folder):
        for event in self.history():
            path = Path(event["destination"])
            if (event["action"] == "automatic" and event["status"] == "verified"
                    and event["source"] == str(self.path) and path.parent == folder
                    and re.fullmatch(r"comptascf-automatic-[a-f0-9]{32}\.scf\.bak", path.name)):
                yield event

    @staticmethod
    def _verified_managed(event):
        """Require the original automatic file and its verified, recorded contents."""
        path = Path(event["destination"])
        try:
            item = verify(path)
            info = regular(path)
        except (FileNotFoundError, ValueError, sqlite3.DatabaseError):
            return None
        if (item.schema != VERSION or item.kind != "automatic" or info.st_ino != event.get("inode")
                or info.st_mtime_ns != event.get("modified")
                or any(event.get(k) != v for k, v in item.metadata().items())):
            return None
        return item

    def run_daily(self):
        with self._operation("automatic", self.path, self.preferences) as failure:
            reject_candidate(self.root)
            settings = self.settings()
            if not settings["enabled"]:
                return None
            failure["destination"] = settings["directory"]
            directory = self._separate(settings["directory"])
            today = date.today().isoformat()
            previous = []
            for event in self._managed(directory):
                if event.get("day") != today:
                    previous.append(event)
                    continue
                # Unverifiable same-day files neither suppress creation nor enter retention.
                try:
                    if self._verified_managed(event) is not None:
                        return None
                except OSError:
                    continue
            result = self._create(directory, "automatic")
            failure["action"] = "retention"
            self._retain(previous, settings["keep"] - 1, result)
            return result

    def _retain(self, previous, remaining, newest):
        for event in previous:
            item = self._verified_managed(event)
            if item is None or item.created >= newest.created or item.path == newest.path:
                continue
            if remaining:
                remaining -= 1
                continue
            item.path.unlink()
            manifest(item.path).unlink()
            self._record("retention", item.path, "", status="removed")
