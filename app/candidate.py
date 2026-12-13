"""Exclusive, isolated preparation only. Never invoked by desktop startup."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app import migrate, snapshots
from app.candidate_schema import FORMAT, cutoff, digest_rows, history_digest, statements
from app.maintenance import CANDIDATE_HOLD, check_startup, control_dir, lock, regular, reject_candidate, startup_pin
from app.schema import CANDIDATE, VERSION, SchemaError, create_current, inspect_schema


class Quarantine(SchemaError):
    """Stop provisioning. Preserve the original, staging and all custody evidence."""


def canonical(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(record):
    return sha256(canonical(record)).hexdigest()


def _private(path):
    info = path.stat()
    if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise Quarantine("Restricted custody directory required.")


def read_record(path):
    _private(path)
    data = snapshots.read_json(path)
    if type(data) is not dict:
        raise Quarantine("Invalid custody evidence.")
    return data


def record(path, data):
    snapshots.write_json(path, data, replace=False)


def _location(path, vault):
    info = regular(path)
    return digest([str(path), info.st_dev, info.st_ino, str(vault)])


@contextmanager
def exclusive(database, custody):
    path, vault = Path(database).absolute(), Path(custody).absolute()
    if (path != path.resolve() or vault != vault.resolve() or not vault.is_dir()
            or vault in path.parents or not path.parent.is_dir()):
        raise Quarantine("Use separate canonical local storage.")
    _private(vault)
    root = control_dir(path)
    if vault == root or root in vault.parents:
        raise Quarantine("Keep custody outside maintenance.")
    with lock(root / "operation.lock"), lock(root / "users.lock"), lock(vault / "custody.lock"):
        check_startup(root)
        yield path, vault, root / CANDIDATE_HOLD


@contextmanager
def writer(path):
    regular(path)
    with closing(migrate._connect(path, "rw")) as conn, conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA recursive_triggers=ON")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        yield conn


def verify_binding(conn, path, vault, hold, *, preparing=False):
    if snapshots.check_connection(conn) != CANDIDATE:
        raise Quarantine("Candidate required.")
    anchor = read_record(vault / "installation.json")
    pin, installation, lineage = conn.execute(
        "SELECT custody_digest,installation_id,lineage FROM installation_state").fetchone()
    if (digest(anchor) != pin or read_record(hold) != {"anchor": pin}
            or anchor["location"] != _location(path, vault)
            or (anchor["installation"], anchor["lineage"]) != (installation, lineage)):
        raise Quarantine("Wrong installation, location or lineage.")
    if not preparing:
        backup = conn.execute("SELECT backup_digest FROM installation_state").fetchone()[0]
        if read_record(vault / "verified.json") != {"anchor": pin, "backup": backup}:
            raise Quarantine("Unverified candidate.")
    return anchor


def _image(conn):
    tables = [name for name, in conn.execute("SELECT name FROM sqlite_schema WHERE type='table'")]
    objects = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
    return objects, digest_rows(conn, tables)


def _convert(conn, path):
    kind = inspect_schema(conn, exact=True)
    source = conn.execute("PRAGMA user_version").fetchone()[0]
    if kind == "empty" or source > VERSION:
        raise Quarantine("Unsupported migration source.")
    migrate._preflight(conn, legacy=source == 0)
    indexes = migrate._indexes_and_dependencies(conn) if source == 0 else []
    backup = migrate._backup(path, kind, CANDIDATE)
    snapshots.sync_directory(path.parent)
    with closing(migrate._connect(backup, "ro")) as copy:
        if _image(copy) != _image(conn):
            raise Quarantine("Source backup comparison failed.")
    checksum = snapshots.checksum(backup)
    migrate._upgrade(conn, source, VERSION, indexes)
    return backup, source, checksum


def _install(conn, anchor, origin, source, checksum):
    inspect_schema(conn, exact=True)
    snapshots.check_connection(conn)
    history, boundary = history_digest(conn), cutoff(conn)
    for sql in statements():
        conn.execute(sql)
    conn.create_function("bootstrap_allowed", 0, lambda: 1)
    conn.execute("""INSERT INTO installation_state VALUES
        (1,?,?,?,?,?,?,?,?,?,'pending',NULL,NULL)""",
        (FORMAT, anchor["installation"], anchor["lineage"], origin, source, checksum,
         boundary, history, digest(anchor)))
    conn.execute(f"PRAGMA user_version={CANDIDATE}")
    snapshots.check_connection(conn)


def prepare(database, custody, *, owner_key: bytes, operator_key: bytes, origin: str):
    """Trusted installer supplies independently pinned raw public keys. Return backup or None."""
    if (origin not in ("new", "migration") or owner_key == operator_key
            or any(type(key) is not bytes or len(key) != 32 for key in (owner_key, operator_key))):
        raise Quarantine("Specify origin and distinct owner and operator keys.")
    for key in (owner_key, operator_key):
        Ed25519PublicKey.from_public_bytes(key)
    with exclusive(database, custody) as (path, vault, hold):
        if path.suffix.lower() == ".bak" or os.path.lexists(snapshots.manifest(path)):
            raise Quarantine("Preserve backups. Use an isolated working copy.")
        if origin == "migration":
            regular(path)
            with closing(migrate._connect(path, "ro")) as reader:
                if reader.execute("PRAGMA user_version").fetchone()[0] == CANDIDATE:
                    anchor = verify_binding(reader, path, vault, hold)
                    if (anchor["owner"], anchor["operator"]) != (owner_key.hex(), operator_key.hex()):
                        raise Quarantine("Mismatched trust anchors.")
                    return None
        elif os.path.lexists(path) or any(os.path.lexists(p) for p in snapshots.sidecars(path)):
            raise Quarantine("New installation requires an unused target.")
        reject_candidate(hold.parent)
        if any(p.name != "custody.lock" for p in vault.iterdir()):
            raise Quarantine("Custody already established or interrupted.")
        record(startup_pin(path), {"custody": str(vault)})
        if origin == "new":
            record(hold, {"stage": "creating"})
            path.touch(mode=0o600, exist_ok=False)
        anchor = dict(format=FORMAT, installation=uuid4().hex, lineage=uuid4().hex,
                      owner=owner_key.hex(), operator=operator_key.hex(), created=snapshots.utc(),
                      location=_location(path, vault), origin=origin)
        snapshots.write_json(hold, {"anchor": digest(anchor)}, replace=origin == "new")
        record(vault / "installation.json", anchor)
        backup = source = checksum = None
        with writer(path) as conn:
            if origin == "new":
                create_current(conn)
            else:
                backup, source, checksum = _convert(conn, path)
            _install(conn, anchor, origin, source, checksum)
        with closing(migrate._connect(path, "ro")) as reader:
            verify_binding(reader, path, vault, hold, preparing=True)
        record(vault / "verified.json", {"anchor": digest(anchor), "backup": checksum})
        return backup
