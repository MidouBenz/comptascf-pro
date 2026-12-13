"""Unreleased v8 identity and authentication formats. No business DML or ordinary startup."""
from hashlib import sha256
import struct
from uuid import UUID

from app.identity import login_key, needs_rehash, validate_name
from app.schema import SchemaError
from app import rbac_schema as rbac

# Keep the signed 2A enrollment format intact. Only the sealed 2B revision
# carries this SQLite header and a connection-gated credential update trigger.
AUTH_REVISION = 0x53434642  # SCFB
JOURNAL = 0x53434644  # SCFD
FORMAT = "v8-2B.2A"
TABLES = ("users", "credentials", "global_roles", "installation_state")
BOOKS = ("settings", "companies", "fiscal_years", "accounts", "tiers", "journals",
         "entries", "entry_lines", "audit_meta", "audit_log", "entry_reversals",
         "fiscal_closings", "import_batches", "import_vouchers", "pending_party_reversal")


def revision(conn):
    value = conn.execute("PRAGMA application_id").fetchone()[0]
    if value not in (0, AUTH_REVISION, rbac.RBAC, JOURNAL):
        raise SchemaError("Unsupported v8 revision.")
    return value


def statements(revision_id=0):
    yield """CREATE TABLE users (
        user_id TEXT PRIMARY KEY NOT NULL CHECK(length(user_id)=32),
        login TEXT NOT NULL, login_key TEXT NOT NULL UNIQUE,
        display_name TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('pending','enrolled','disabled','retired')),
        authorization_revision INTEGER NOT NULL CHECK(authorization_revision>0)
    ) STRICT"""
    yield """CREATE TABLE credentials (
        user_id TEXT PRIMARY KEY NOT NULL REFERENCES users(user_id),
        verifier TEXT NOT NULL CHECK(length(verifier) BETWEEN 1 AND 128),
        credential_revision INTEGER NOT NULL CHECK(credential_revision>0)
    ) STRICT"""
    yield """CREATE TABLE global_roles (
        user_id TEXT NOT NULL REFERENCES users(user_id),
        role_key TEXT NOT NULL CHECK(role_key='Administrator'),
        PRIMARY KEY(user_id,role_key)
    ) STRICT"""
    yield f"""CREATE TABLE installation_state (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        format TEXT NOT NULL CHECK(format='{FORMAT}'),
        installation_id TEXT NOT NULL CHECK(length(installation_id)=32),
        lineage TEXT NOT NULL CHECK(length(lineage)=32),
        origin TEXT NOT NULL CHECK(origin IN ('new','migration')),
        source_version INTEGER CHECK(source_version BETWEEN 0 AND 7),
        backup_digest TEXT CHECK(length(backup_digest)=64),
        audit_cutoff INTEGER NOT NULL CHECK(audit_cutoff>=0),
        history_digest TEXT NOT NULL CHECK(length(history_digest)=64),
        custody_digest TEXT NOT NULL CHECK(length(custody_digest)=64),
        enrollment TEXT NOT NULL CHECK(enrollment IN ('pending','sealed')),
        consumed_id TEXT UNIQUE CHECK(length(consumed_id)=32),
        first_user_id TEXT REFERENCES users(user_id),
        CHECK((origin='new' AND source_version IS NULL AND backup_digest IS NULL)
           OR (origin='migration' AND source_version IS NOT NULL AND backup_digest IS NOT NULL)),
        CHECK((enrollment='pending' AND consumed_id IS NULL AND first_user_id IS NULL)
           OR (enrollment='sealed' AND consumed_id IS NOT NULL AND first_user_id IS NOT NULL))
    ) STRICT"""
    yield """CREATE TRIGGER candidate_boundary BEFORE UPDATE OF singleton,format,installation_id,
        lineage,origin,source_version,backup_digest,audit_cutoff,history_digest,custody_digest
        ON installation_state BEGIN SELECT RAISE(ABORT,'Immutable historical boundary'); END"""
    extra = ()
    if revision_id in (rbac.RBAC, JOURNAL):
        yield from rbac.tables()
        extra = rbac.EXTRA
    if revision_id == JOURNAL:
        from app import journal_schema
        yield from journal_schema.statements()
    for table in (*BOOKS, *TABLES, *extra):
        for action in ("INSERT", "UPDATE", "DELETE"):
            condition = journal_schema.guard(table, action) if revision_id == JOURNAL else ""
            if revision_id in (rbac.RBAC, JOURNAL) and table in (*TABLES[:3], *extra) and (
                    action == "INSERT" or (action == "UPDATE" and table in ("memberships", "users"))
                    or (action == "DELETE" and table == "global_roles")):
                condition = rbac.guard(table, action)
            elif table in TABLES and action == "INSERT":
                # Also reject implicit deletes through OR REPLACE with recursion off.
                condition = f"WHEN EXISTS(SELECT 1 FROM {table}) OR bootstrap_allowed() IS NOT 1"
            elif table == "installation_state" and action == "UPDATE":
                condition = "WHEN OLD.enrollment!='pending' OR NEW.enrollment!='sealed' OR bootstrap_allowed() IS NOT 1"
            elif table == "credentials" and action == "UPDATE" and revision_id in (AUTH_REVISION, rbac.RBAC, JOURNAL):
                condition = """WHEN NEW.user_id IS NOT OLD.user_id OR NEW.rowid IS NOT OLD.rowid
                    OR NEW.credential_revision != OLD.credential_revision + 1
                    OR NEW.verifier IS OLD.verifier
                    OR credential_change(OLD.user_id, OLD.credential_revision, NEW.verifier) IS NOT 1"""
            yield f"""CREATE TRIGGER candidate_{table}_{action.lower()} BEFORE {action} ON {table}
                {condition} BEGIN SELECT RAISE(ABORT,'Candidate write blocked'); END"""


def digest_rows(conn, tables, *, audit_cutoff=None):
    """Hash an ordered, typed stream. Preserve rowids, sequences and exact text bytes."""
    digest = sha256()

    def add(value):
        if isinstance(value, float):
            data = struct.pack(">d", value)
        elif isinstance(value, bytes):
            data = value
        else:
            data = str(value).encode("utf-8")
        digest.update(type(value).__name__.encode() + b":" + len(data).to_bytes(8, "big") + data)

    for table in sorted(tables):
        add(table)
        where = " WHERE event_id<=?" if table == "audit_log" and audit_cutoff is not None else ""
        for row in conn.execute(f'SELECT rowid,* FROM "{table}"{where} ORDER BY rowid',
                                (audit_cutoff,) if where else ()):
            digest.update(b"row:")
            for value in row:
                add(value)
        digest.update(b"end:")
    return digest.hexdigest()


def history_digest(conn):
    return digest_rows(conn, (*BOOKS, "sqlite_sequence"))


def cutoff(conn):
    return conn.execute("SELECT coalesce(max(event_id),0) FROM audit_log").fetchone()[0]


def _uuid(value):
    return UUID(hex=value, version=4).hex == value


def validate(conn):
    """Validate even when the caller has not enabled FK enforcement."""
    state = conn.execute("""SELECT installation_id,lineage,backup_digest,audit_cutoff,history_digest,
        custody_digest,enrollment,consumed_id,first_user_id FROM installation_state WHERE singleton=1""").fetchone()
    invalid = SchemaError("Inconsistent v8 candidate state.")
    if state is None:
        raise invalid
    installation, lineage, backup, boundary, history, custody, status, consumed, user_id = state
    try:
        if (not _uuid(installation) or not _uuid(lineage) or installation == lineage
                or any(bytes.fromhex(h).hex() != h for h in (custody, backup) if h is not None)
                or (revision(conn) != JOURNAL and (boundary != cutoff(conn) or history != history_digest(conn)))):
            raise invalid
        if revision(conn) == JOURNAL:
            from app import journal_schema
            journal_schema.validate(conn, boundary, history)
        if revision(conn) in (rbac.RBAC, JOURNAL):
            if status != "sealed" or not _uuid(consumed):
                raise invalid
            rbac.validate_people(conn, user_id, _uuid)
            return status
        authenticated_format = revision(conn) == AUTH_REVISION
        if authenticated_format and status != "sealed":
            raise invalid
        expected = int(status == "sealed")
        for table in ("users", "credentials", "global_roles"):
            if conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != expected:
                raise invalid
        if expected:
            row = conn.execute("""SELECT login,login_key,display_name,verifier
                FROM users JOIN credentials USING(user_id) JOIN global_roles USING(user_id)
                WHERE user_id=? AND status='enrolled' AND authorization_revision=1
                AND (credential_revision=1 OR ?) AND role_key='Administrator'""",
                (user_id, authenticated_format)).fetchone()
            if not row or not _uuid(user_id) or not _uuid(consumed):
                raise invalid
            login, key, display, verifier = row
            validate_name(display)
            if key != login_key(login) or needs_rehash(verifier):
                raise invalid
    except (ValueError, TypeError, AttributeError):
        raise invalid from None
    return status
