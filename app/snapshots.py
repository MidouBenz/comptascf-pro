"""Standalone v4–v7 and quarantined candidate snapshot pairs. No initialization or migration on verification."""
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time
from uuid import uuid4

from app.maintenance import regular
from app.migrate import _check_database, _connect
from app.audit import audit_statements
from app.closing_guards import closing_statements
from app.import_history import consistent_history, import_statements
from app.integrity_guards import guard_statements
from app.party_guards import party_statements
from app.posting_guards import posting_statements
from app.reversals import reversal_statements
from app.schema import CANDIDATE, VERSION, SchemaError, inspect_schema


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def sync_directory(directory):
    if os.name != "nt":
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


@contextmanager
def temporary(directory):
    fd, name = tempfile.mkstemp(dir=directory, suffix=".scf-part")
    os.close(fd)
    path = Path(name)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def publish(source, target):
    # Atomic no-clobber. Windows rename fails if the destination exists.
    if os.name == "nt":
        os.rename(source, target)
    else:
        os.link(source, target)
        source.unlink()


def write_json(path, data, *, replace=True):
    with temporary(path.parent) as part:
        with part.open("w", encoding="utf8") as stream:
            json.dump(data, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        (os.replace if replace else publish)(part, path)
        sync_directory(path.parent)


def read_json(path):
    if regular(path).st_size > 16384:
        raise ValueError("Oversized metadata.")

    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Duplicate metadata keys.")
        return dict(pairs)

    try:
        return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError("Invalid nested metadata.") from exc


def checksum(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def sidecars(path):
    return [Path(str(path) + suffix) for suffix in ("-wal", "-shm", "-journal")]


def standalone(path):
    regular(path)
    for item in sidecars(path):
        try:
            item.lstat()
        except FileNotFoundError:
            continue
        raise ValueError(f"SQLite sidecar present. Close all clients and review {item}.")


def check_connection(conn):
    if not conn.in_transaction:
        conn.execute("BEGIN")
    kind = inspect_schema(conn)
    if kind == "empty":
        raise SchemaError("Empty database.")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if kind not in ("v4", "v5", "v6", "current", "candidate_pending", "candidate_sealed"):
        raise SchemaError(f"Legacy v{version}. Run python -m app.migrate on an isolated copy, "
                          "then create a new v7 backup. See docs/phase1c/BACKUP_RESTORE.md.")
    # Custom trigger bodies could run on the first write after reopening.
    statements = (*guard_statements(), *posting_statements(), *audit_statements(version=version),
                  *reversal_statements(), *(closing_statements() if version >= 5 else ()),
                  *(import_statements() if version >= 6 else ()),
                  *(party_statements() if version >= 7 else ()))
    if version == CANDIDATE:
        from app.candidate_schema import revision, statements as candidate_statements
        statements += tuple(candidate_statements(revision(conn)))
    expected = {sql.strip() for sql in statements if sql.strip().startswith("CREATE TRIGGER")}
    actual = {row[0] for row in conn.execute("SELECT sql FROM sqlite_schema WHERE type='trigger'")}
    if actual != expected:
        raise SchemaError("Unrecognized database triggers.")
    _check_database(conn)
    if conn.execute("""
        SELECT 1 FROM entry_reversals r LEFT JOIN audit_log a
          ON a.entity_id=r.original_entry_id AND a.event_type='entry.reversed'
         AND a.operation_id=r.operation_id AND a.occurred_at=r.created_at
         AND json_extract(a.after_json,'$.reversal_entry_id')=r.reversal_entry_id
        WHERE a.event_id IS NULL
        UNION ALL
        SELECT 1 FROM audit_log a LEFT JOIN entry_reversals r
          ON r.original_entry_id=a.entity_id AND r.operation_id=a.operation_id
        WHERE a.event_type='entry.reversed' AND r.original_entry_id IS NULL LIMIT 1
    """).fetchone():
        raise SchemaError("Missing reversal history.")
    if version >= 5 and conn.execute("""
        SELECT 1 FROM fiscal_closings c
        JOIN fiscal_years s ON s.id=c.source_id JOIN fiscal_years d ON d.id=c.destination_id
        LEFT JOIN entries e ON e.id=c.opening_id
        WHERE s.is_closed<>1 OR s.company_id<>d.company_id OR date(s.end_date,'+1 day') IS NOT d.start_date
        OR NOT EXISTS (SELECT 1 FROM audit_log a WHERE a.operation_id=c.operation_id
            AND a.event_type='fiscal_year.closed' AND a.entity_id=s.id)
        OR NOT EXISTS (SELECT 1 FROM audit_log a WHERE a.operation_id=c.operation_id
            AND a.event_type='fiscal_year.created' AND a.entity_id=d.id)
        OR (c.opening_id IS NOT NULL AND (e.status<>'validated' OR e.fiscal_year_id<>d.id
            OR e.company_id<>s.company_id OR e.entry_date<>d.start_date
            OR NOT EXISTS (SELECT 1 FROM audit_log a WHERE a.operation_id=c.operation_id
                AND a.event_type='entry.validated' AND a.entity_id=e.id)))
        LIMIT 1
    """).fetchone():
        raise SchemaError("Inconsistent fiscal closing history.")
    if version >= 6 and not consistent_history(conn):
        raise SchemaError("Inconsistent import history.")
    return version


def inspect_file(path):
    standalone(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
        version = check_connection(conn)
        pages = conn.execute("PRAGMA page_count").fetchone()[0]
        size = conn.execute("PRAGMA page_size").fetchone()[0]
    with path.open("rb") as stream:
        if stream.read(20)[18:20] != b"\x01\x01" or pages * size != path.stat().st_size:
            raise ValueError("Expected a complete standalone SQLite snapshot.")
    return version


@dataclass(frozen=True)
class Snapshot:
    path: Path
    created: str
    kind: str
    size: int
    sha256: str
    schema: int = VERSION

    def metadata(self):
        data = asdict(self)
        del data["path"]
        return data


def manifest(path):
    return path.with_suffix(path.suffix + ".json")


def verify(path):
    path = Path(path).absolute()
    version = inspect_file(path)
    data = read_json(manifest(path))
    if (not isinstance(data, dict) or data.get("kind") not in ("manual", "automatic", "pre-restore", "pre-closing")
            or type(data.get("size")) is not int or type(data.get("schema")) is not int
            or not isinstance(data.get("created"), str)):
        raise ValueError("Invalid backup metadata.")
    created = datetime.fromisoformat(data["created"])
    if created.tzinfo != timezone.utc or created.isoformat(timespec="microseconds") != data["created"]:
        raise ValueError("Invalid UTC timestamp.")
    result = Snapshot(path, data["created"], data["kind"], path.stat().st_size, checksum(path), version)
    if result.metadata() != data:
        raise ValueError("Checksum or metadata mismatch.")
    return result


def create_snapshot(source, directory, kind):
    """Read a pinned committed view, including WAL frames. Only modify a new file."""
    target = directory / f"comptascf-{kind}-{uuid4().hex}.scf.bak"
    with temporary(directory) as part:
        with closing(_connect(source, "ro", 2)) as reader, closing(_connect(part, "rw")) as dest:
            reader.execute("BEGIN")
            reader.execute("SELECT count(*) FROM sqlite_schema").fetchone()
            version = reader.execute("PRAGMA user_version").fetchone()[0]
            if version == CANDIDATE:
                from app.candidate_schema import BOOKS, TABLES, digest_rows
                from app.rbac_schema import RBAC
                from app.candidate_schema import JOURNAL, revision
                if revision(reader) in (RBAC, JOURNAL):
                    raise SchemaError("Authorization candidate backup requires protected custody.")
                if kind != "manual":
                    raise SchemaError("Only isolated manual candidate backups are supported.")
                check_connection(reader)
                tables = (*BOOKS, "sqlite_sequence", *TABLES)
                source_digest = digest_rows(reader, tables)
            started = time.monotonic()

            def progress(status, remaining, total):
                if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) and time.monotonic() - started > 3:
                    raise sqlite3.OperationalError("Snapshot busy. Close other clients and retry.")

            reader.backup(dest, pages=256, progress=progress, sleep=0.05)
            dest.execute("PRAGMA journal_mode=DELETE")
        if inspect_file(part) != version:
            raise SchemaError("Snapshot version differs from its source.")
        if version == CANDIDATE:
            with closing(_connect(part, "ro")) as copy:
                if digest_rows(copy, tables) != source_digest:
                    raise SchemaError("Candidate snapshot contents differ from source.")
        with part.open("r+b") as stream:
            os.fsync(stream.fileno())
        result = Snapshot(target, utc(), kind, part.stat().st_size, checksum(part), version)
        # Publish the database last. A manifest alone is never a usable backup.
        write_json(manifest(target), result.metadata(), replace=False)
        try:
            publish(part, target)
        except BaseException:
            manifest(target).unlink()
            raise
        sync_directory(directory)
        if verify(target) != result:
            raise ValueError("Published backup changed during verification.")
        return result


def check_copy(path, expected):
    inspect_file(path)
    if checksum(path) != expected.sha256:
        raise ValueError("Staged or installed database differs from verified backup.")


def stage(snapshot, candidate):
    # The source here is a closed standalone snapshot, never the live database.
    with snapshot.path.open("rb") as source, candidate.open("wb") as dest:
        shutil.copyfileobj(source, dest)
        dest.flush()
        os.fsync(dest.fileno())
    check_copy(candidate, snapshot)
