"""Recognize production schemas and the isolated, non-runnable v8 candidate."""

from pathlib import Path
import re

from app.audit import audit_statements, install_audit
from app.closing_guards import closing_statements
from app.import_history import import_statements
from app.integrity_guards import guard_statements
from app.party_guards import party_statements
from app.posting_guards import posting_statements
from app.reversals import reversal_statements

VERSION = 7
CANDIDATE = 8
MONEY_FIELDS = {"entries": ("total_debit", "total_credit"), "entry_lines": ("debit", "credit")}
# This file contains only table and index definitions. Execute each in the caller's transaction.
DDL = {
    sql.split()[2]: sql.strip()
    for sql in Path(__file__).with_suffix(".sql").read_text(encoding="utf-8").split(";")
    if sql.strip()
}


class SchemaError(ValueError):
    """Unsupported, inconsistent or unmigrated database."""


def legacy_definition(table):
    sql = DDL[table]
    for field in MONEY_FIELDS.get(table, ()):
        col = field + "_centimes"
        current = f"{col} INTEGER NOT NULL DEFAULT 0 CHECK(typeof({col}) = 'integer' AND {col} >= 0)"
        sql = sql.replace(current, f"{field} REAL NOT NULL DEFAULT 0.0")
    return sql


def _tokens(sql):
    # Frozen pre-v1 tables have different indentation. Preserve quoted whitespace.
    return re.findall(r"'(?:''|[^'])*'|[^'\s]+", sql)


def inspect_schema(conn, *, allow_missing_guards=False, exact=False):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 1, 2, 3, 4, 5, 6, VERSION, CANDIDATE):
        raise SchemaError(f"Unsupported database schema version {version}.")
    objects = dict(conn.execute("SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL"))
    if version == CANDIDATE:
        if "installation_state" not in objects:
            raise SchemaError("Unsupported v8 database.")
        exact = True
    elif "installation_state" in objects or any(name.startswith("candidate_") for name in objects):
        raise SchemaError("Inconsistent candidate version.")
    if version == 0 and not objects:
        return "empty"
    expected = {name: legacy_definition(name) if version == 0 else sql for name, sql in DDL.items()}
    missing_guard = False
    for sql in guard_statements():
        name = sql.split()[2]
        if version == VERSION and allow_missing_guards and name not in objects:
            missing_guard = True
            continue
        expected[name] = sql
    if version >= 2:
        for sql in posting_statements():
            expected[sql.split()[2]] = sql
    elif any(name.lower().startswith("phase1b1_") for name in objects):
        raise SchemaError(f"Inconsistent schema version {version}: unexpected v2 triggers.")
    if version >= 3:
        for sql in audit_statements(version=version):
            expected[sql.split()[2]] = sql
    elif any(name.lower().startswith(("phase1b2_", "idx_audit_")) or
             name.lower() in ("audit_log", "audit_meta") for name in objects):
        raise SchemaError(f"Inconsistent schema version {version}: unexpected audit objects.")
    if version >= 4:
        for sql in reversal_statements():
            expected[sql.split()[2]] = sql
    elif any(name.lower().startswith("phase1b3_") or name.lower() == "entry_reversals" for name in objects):
        raise SchemaError(f"Inconsistent schema version {version}: unexpected reversal objects.")
    if version >= 5:
        for sql in closing_statements():
            expected[sql.split()[2]] = sql
    elif any(name.lower().startswith("phase1d_") or name.lower() == "fiscal_closings" for name in objects):
        raise SchemaError(f"Inconsistent schema version {version}: unexpected closing objects.")
    if version >= 6:
        for sql in import_statements():
            expected[sql.split()[2]] = sql
    elif any(name.lower().startswith(("phase1e1_", "idx_import_")) or
             name.lower() in ("import_batches", "import_vouchers") for name in objects):
        raise SchemaError(f"Inconsistent schema version {version}: unexpected import objects.")
    if version >= 7:
        for sql in party_statements():
            expected[sql.split()[2]] = sql
    elif any(name.lower().startswith("phase1e3_") or
             name.lower() in ("pending_party_reversal", "missing_required_parties") for name in objects):
        raise SchemaError(f"Inconsistent schema version {version}: unexpected third-party objects.")
    if version == CANDIDATE:
        from app.candidate_schema import revision, statements
        for sql in statements(revision(conn)):
            expected[sql.split()[2]] = sql
    if exact:
        expected["sqlite_sequence"] = "CREATE TABLE sqlite_sequence(name,seq)"
        if (objects.keys() != expected.keys()
                or len(objects) != conn.execute("SELECT count(*) FROM sqlite_schema WHERE sql IS NOT NULL").fetchone()[0]):
            raise SchemaError("Inconsistent or extended schema. Review isolated copy.")
    for name, definition in expected.items():
        if exact:
            if (objects[name] != definition.strip() and
                    (definition.startswith("CREATE TRIGGER") or _tokens(objects[name]) != _tokens(definition))):
                raise SchemaError("Altered candidate or source definition.")
        # Compare the complete constraints, references and guard bodies with the approved DDL.
        elif objects.get(name, "").split() != definition.split():
            raise SchemaError(f"Inconsistent schema version {version}: missing or altered {name}.")
    if version >= 7:
        if conn.execute("SELECT 1 FROM pending_party_reversal").fetchone():
            raise SchemaError("Unfinished third-party reversal.")
        if conn.execute("SELECT 1 FROM accounts WHERE is_tiers_required NOT IN (0,1)").fetchone():
            raise SchemaError("Invalid is_tiers_required flag. Review the isolated copy.")
    if version >= 3 and not conn.execute(
        "SELECT 1 FROM audit_meta WHERE id=1 AND writing=0 AND operation_id IS NULL"
    ).fetchone():
        raise SchemaError("Missing or inconsistent audit metadata.")
    if version == CANDIDATE:
        from app.candidate_schema import validate
        return "candidate_" + validate(conn)
    if missing_guard:
        return "missing_guards"
    return {0: "legacy", 1: "v1", 2: "v2", 3: "v3", 4: "v4", 5: "v5", 6: "v6", VERSION: "current"}[version]


def _startup_schema(conn):
    if conn.execute("PRAGMA user_version").fetchone()[0] == CANDIDATE:
        raise SchemaError("Unsupported for accounting. Schema v8 candidate is quarantined.")
    kind = inspect_schema(conn, allow_missing_guards=True)
    if kind in ("legacy", "v1", "v2", "v3", "v4", "v5", "v6"):
        raise SchemaError("Migration required. Close the application and run "
                          'python -m app.migrate "PATH_TO_ISOLATED_COPY" (see docs/phase1e3/THIRD_PARTY_ENFORCEMENT.md).')
    return kind


def initialize(conn):
    with conn:
        conn.execute("BEGIN")
        if _startup_schema(conn) == "current":
            return
    # Recheck after taking the writer lock in case another process initialized it.
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if _startup_schema(conn) == "empty":
            create_current(conn)
            return
        for sql in guard_statements():
            conn.execute(sql.replace("CREATE TRIGGER ", "CREATE TRIGGER IF NOT EXISTS ", 1))
        inspect_schema(conn)


def create_current(conn):
    """Install the production base inside the caller's transaction."""
    for sql in DDL.values():
        conn.execute(sql)
    for sql in posting_statements():
        conn.execute(sql)
    install_audit(conn, version=VERSION)
    for sql in reversal_statements():
        conn.execute(sql)
    for sql in closing_statements():
        conn.execute(sql)
    for sql in import_statements():
        conn.execute(sql)
    for sql in party_statements():
        conn.execute(sql)
    conn.execute(f"PRAGMA user_version = {VERSION}")
    for sql in guard_statements():
        conn.execute(sql)
    inspect_schema(conn)
