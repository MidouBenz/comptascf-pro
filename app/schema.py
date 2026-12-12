"""Recognize the legacy, integer-centime and immutable-entry schemas."""

from pathlib import Path

from app.integrity_guards import guard_statements
from app.posting_guards import posting_statements

VERSION = 2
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


def inspect_schema(conn, *, allow_missing_guards=False):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 1, VERSION):
        raise SchemaError(f"Unsupported database schema version {version}.")
    objects = dict(conn.execute("SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL"))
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
    if version == VERSION:
        for sql in posting_statements():
            expected[sql.split()[2]] = sql
    elif any(name.lower().startswith("phase1b1_") for name in objects):
        raise SchemaError(f"Inconsistent schema version {version}: unexpected v2 triggers.")
    for name, definition in expected.items():
        # Compare the complete constraints, references and guard bodies with the approved DDL.
        if objects.get(name, "").split() != definition.split():
            raise SchemaError(f"Inconsistent schema version {version}: missing or altered {name}.")
    if missing_guard:
        return "missing_guards"
    return {0: "legacy", 1: "v1", VERSION: "current"}[version]


def _startup_schema(conn):
    kind = inspect_schema(conn, allow_missing_guards=True)
    if kind in ("legacy", "v1"):
        raise SchemaError("Migration required. Close the application and run "
                          'python -m app.migrate "PATH_TO_ISOLATED_COPY" (see docs/phase1b1/POSTING.md).')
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
            for sql in DDL.values():
                conn.execute(sql)
            for sql in posting_statements():
                conn.execute(sql)
            conn.execute(f"PRAGMA user_version = {VERSION}")
        for sql in guard_statements():
            conn.execute(sql.replace("CREATE TRIGGER ", "CREATE TRIGGER IF NOT EXISTS ", 1))
        inspect_schema(conn)
