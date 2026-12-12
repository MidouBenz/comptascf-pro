"""Explicit, transactional migration of monetary storage, posting, history, reversals, closing and imports."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile

from app.audit import audit_statements, install_audit
from app.closing_guards import closing_statements
from app.import_history import import_statements
from app.integrity_guards import guard_rules, guard_statements
from app.maintenance import database_session
from app.money import MAX_CENTIMES, MoneyError, from_centimes, to_centimes
from app.party_guards import party_statements
from app.posting_guards import posting_statements
from app.reversals import reversal_statements
from app.schema import DDL, MONEY_FIELDS, VERSION, SchemaError, inspect_schema


class MigrationError(ValueError):
    """Migration was refused or rolled back."""


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def _connect(path, mode, timeout=5):
    return sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=timeout)


def _check_database(conn):
    integrity = [r[0] for r in conn.execute("PRAGMA integrity_check")]
    if integrity != ["ok"]:
        raise MigrationError(f"SQLite integrity_check: {integrity}")
    broken = conn.execute("PRAGMA foreign_key_check").fetchone()
    if broken:
        raise MigrationError(f"Foreign key violation in {broken[0]} row {broken[1]} referencing {broken[2]}.")


def _legacy_centimes(value):
    if not isinstance(value, float):
        raise MoneyError(f"Unexpected legacy storage type {type(value).__name__}; expected SQLite REAL.")
    cents = to_centimes(value)
    if cents < 0:
        raise MoneyError("Negative legacy amount.")
    # A shortest decimal spelling can round-trip even when two different centime
    # amounts map to the very same binary64 value. Require a unique preimage.
    for neighbor in (cents - 1, cents + 1):
        if 0 <= neighbor <= MAX_CENTIMES and float(from_centimes(neighbor)) == value:
            raise MoneyError("Ambiguous REAL: adjacent centimes have the same stored value.")
    return cents


def _reconcile(conn, *, legacy):
    suffix = "" if legacy else "_centimes"

    def amount(value, location):
        try:
            if legacy:
                return _legacy_centimes(value)
            if type(value) is not int or not 0 <= value <= MAX_CENTIMES:
                raise MoneyError("Expected non-negative signed 64-bit integer centimes.")
            return value
        except MoneyError as exc:
            raise MigrationError(f"{location}: {value!r}: {exc}") from exc

    headers = f"SELECT id, total_debit{suffix}, total_credit{suffix} FROM entries ORDER BY id"
    lines = f"SELECT id, debit{suffix}, credit{suffix} FROM entry_lines WHERE entry_id=? ORDER BY id"
    for entry_id, debit, credit in conn.execute(headers):
        location = f"Entry {entry_id}"
        expected = (amount(debit, location + " total_debit"), amount(credit, location + " total_credit"))
        debit_sum = credit_sum = count = 0
        for line_id, raw_d, raw_c in conn.execute(lines, (entry_id,)):
            line = f"{location}, line {line_id}"
            d = amount(raw_d, line + " debit")
            c = amount(raw_c, line + " credit")
            if bool(d) == bool(c):
                raise MigrationError(f"{line}: expected exactly one positive side.")
            debit_sum += d
            credit_sum += c
            count += 1
        if count < 2 or debit_sum != credit_sum or expected != (debit_sum, credit_sum):
            raise MigrationError(f"{location}: {count} lines, header centimes {expected}, "
                                 f"line totals ({debit_sum}, {credit_sum}); reconcile this entry.")


def _preflight(conn, *, legacy):
    _check_database(conn)
    for name, op, table, condition in guard_rules():
        if op == "INSERT":
            row = conn.execute(f"SELECT id FROM {table} AS NEW WHERE {condition} LIMIT 1").fetchone()
            if row:
                raise MigrationError(f"{table} id {row[0]} violates the {name} integrity guard.")
    invalid = conn.execute("""
        SELECT entry_id, id, line_no FROM entry_lines
        WHERE typeof(line_no) <> 'integer' OR line_no < 1 LIMIT 1
    """).fetchone()
    if invalid:
        raise MigrationError(f"Entry {invalid[0]}, line {invalid[1]}: invalid line number {invalid[2]!r}.")
    duplicate = conn.execute("""
        SELECT entry_id, min(id), max(id), line_no FROM entry_lines
        GROUP BY entry_id, line_no HAVING count(*) > 1 LIMIT 1
    """).fetchone()
    if duplicate:
        raise MigrationError(f"Entry {duplicate[0]}, lines {duplicate[1]} and {duplicate[2]} "
                             f"share line number {duplicate[3]}.")
    _reconcile(conn, legacy=legacy)


def _backup(path, source_kind, target_version):
    fd, name = tempfile.mkstemp(prefix=f"{path.name}.pre-v{target_version}-", suffix=".bak", dir=path.parent)
    os.close(fd)
    dest = Path(name)
    try:
        # The migration connection holds BEGIN IMMEDIATE. A second connection can
        # read its committed snapshot (including WAL) without blocking on itself.
        with closing(_connect(path, "ro")) as reader, closing(_connect(dest, "rw")) as backup:
            reader.backup(backup)
            backup.execute("PRAGMA journal_mode=DELETE")
        with closing(_connect(dest, "ro")) as verified:
            _check_database(verified)
            if inspect_schema(verified) != source_kind:
                raise MigrationError("Backup schema differs from the source.")
        return dest
    except BaseException:
        dest.unlink(missing_ok=True)
        raise


def _indexes_and_dependencies(conn):
    """Retain plain indexes, including user indexes on renamed money columns."""
    guards = {sql.split()[2] for sql in guard_statements()}
    for kind, name in conn.execute("SELECT type, name FROM sqlite_schema WHERE type IN ('view','trigger','table')"):
        if kind == "view" or (kind == "trigger" and name not in guards):
            raise MigrationError(f"Review custom {kind} {name} before migrating.")
        if kind == "table" and name not in MONEY_FIELDS:
            for fk in conn.execute(f"PRAGMA foreign_key_list({_quote(name)})"):
                if fk[2].lower() in MONEY_FIELDS:
                    raise MigrationError(f"Review {name}'s foreign key to {fk[2]} before migrating.")

    indexes = []
    for table, fields in MONEY_FIELDS.items():
        for _, name, unique, origin, partial in conn.execute(f"PRAGMA index_list({table})"):
            if origin != "c":
                continue  # Table DDL recreates UNIQUE constraints.
            keys = [r for r in conn.execute(f"PRAGMA index_xinfo({_quote(name)})") if r[5]]
            if partial or any(key[1] < 0 for key in keys):
                raise MigrationError(f"Review partial or expression index {name} before migrating.")
            if any(key[2] in fields for key in keys):
                columns = []
                for _, _, col, descending, collation, _ in keys:
                    target = col + "_centimes" if col in fields else col
                    columns.append(f"{_quote(target)} COLLATE {_quote(collation)} {'DESC' if descending else 'ASC'}")
                indexes.append(f"CREATE {'UNIQUE ' if unique else ''}INDEX {_quote(name)} ON {table} "
                               f"({', '.join(columns)})")
            else:
                indexes.append(conn.execute("SELECT sql FROM sqlite_schema WHERE name=?", (name,)).fetchone()[0])
    return indexes


def _copy_table(conn, table):
    fields = MONEY_FIELDS[table]
    columns = [r[1] for r in conn.execute(f"PRAGMA temp.table_info(old_{table})")]
    expressions = [f"legacy_centimes({col})" if col in fields else _quote(col) for col in columns]
    projection = f"SELECT {', '.join(expressions)} FROM temp.old_{table}"
    conn.execute(f"INSERT INTO main.{table} {projection}")
    # The projection contains the primary key and all fields. Check both directions.
    for left, right in ((projection, f"SELECT * FROM main.{table}"), (f"SELECT * FROM main.{table}", projection)):
        if conn.execute(f"{left} EXCEPT {right} LIMIT 1").fetchone():
            raise MigrationError(f"Copied records differ in {table}.")


def _rebuild(conn, indexes):
    sequences = conn.execute("SELECT rowid,name,seq FROM sqlite_sequence WHERE name IN ('entries','entry_lines')").fetchall()
    for sql in guard_statements():
        conn.execute(f"DROP TRIGGER {sql.split()[2]}")
    for table in MONEY_FIELDS:
        conn.execute(f"CREATE TEMP TABLE old_{table} AS SELECT * FROM main.{table}")
    # Drop children first so foreign-key enforcement stays enabled throughout.
    conn.execute("DROP TABLE main.entry_lines")
    conn.execute("DROP TABLE main.entries")
    conn.create_function("legacy_centimes", 1, _legacy_centimes, deterministic=True)
    for table in MONEY_FIELDS:
        conn.execute(DDL[table])
        _copy_table(conn, table)
    conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('entries','entry_lines')")
    conn.executemany("INSERT INTO sqlite_sequence(rowid,name,seq) VALUES(?,?,?)", sequences)
    for sql in indexes:
        conn.execute(sql)
    for sql in guard_statements():
        conn.execute(sql)


def _install_v4(conn):
    # SQLite cannot extend the event_type CHECK in place. Only rebuild the
    # log, preserving its sequence and every attached index and trigger.
    for (table,) in conn.execute("SELECT name FROM sqlite_schema WHERE type='table'"):
        for fk in conn.execute(f"PRAGMA foreign_key_list({_quote(table)})"):
            if fk[2].lower() == "audit_log":
                raise MigrationError(f"Review {table}'s foreign key to audit_log before migrating.")
    attached = conn.execute("""SELECT sql FROM sqlite_schema WHERE tbl_name='audit_log'
        AND type IN ('index','trigger') AND sql IS NOT NULL ORDER BY rowid""").fetchall()
    sequence = conn.execute("SELECT rowid,name,seq FROM sqlite_sequence WHERE name='audit_log'").fetchall()
    conn.execute("CREATE TEMP TABLE old_log AS SELECT * FROM main.audit_log")
    conn.execute("DROP TABLE main.audit_log")
    conn.execute(next(sql for sql in audit_statements(version=4) if sql.startswith("CREATE TABLE audit_log ")))
    conn.execute("INSERT INTO main.audit_log SELECT * FROM temp.old_log")
    for left, right in (("temp.old_log", "main.audit_log"), ("main.audit_log", "temp.old_log")):
        if conn.execute(f"SELECT * FROM {left} EXCEPT SELECT * FROM {right} LIMIT 1").fetchone():
            raise MigrationError("Audit history differs after migration.")
    conn.execute("DROP TABLE temp.old_log")
    conn.execute("DELETE FROM sqlite_sequence WHERE name='audit_log'")
    conn.executemany("INSERT INTO sqlite_sequence(rowid,name,seq) VALUES(?,?,?)", sequence)
    for (sql,) in attached:
        conn.execute(sql)
    for sql in reversal_statements():
        conn.execute(sql)


def migrate(database, *, timeout=5, target_version=VERSION):
    """Migrate an existing isolated copy. Return its backup path, or None if current."""
    if target_version not in (1, 2, 3, 4, 5, 6, VERSION):
        raise MigrationError(f"Unsupported migration target {target_version}.")
    path = Path(database).resolve(strict=True)
    backup = None
    try:
        with database_session(path), closing(_connect(path, "rw", timeout)) as conn, conn:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("BEGIN IMMEDIATE")
            kind = inspect_schema(conn)
            source = conn.execute("PRAGMA user_version").fetchone()[0]
            if kind == "empty" or source > target_version:
                raise MigrationError(f"Cannot migrate {kind} schema to v{target_version}.")
            if source == target_version:
                return None
            _preflight(conn, legacy=(source == 0))
            indexes = _indexes_and_dependencies(conn) if source == 0 else []
            backup = _backup(path, kind, target_version)
            if source == 0:
                _rebuild(conn, indexes)
                conn.execute("PRAGMA user_version=1")
                inspect_schema(conn)
                _check_database(conn)
                _reconcile(conn, legacy=False)
            if source < 2 <= target_version:
                for sql in posting_statements():
                    conn.execute(sql)
                conn.execute("PRAGMA user_version=2")
                inspect_schema(conn)
                _check_database(conn)
            if source < 3 <= target_version:
                install_audit(conn)
                conn.execute("PRAGMA user_version=3")
                inspect_schema(conn)
                _check_database(conn)
            if source < 4 <= target_version:
                _install_v4(conn)
                conn.execute("PRAGMA user_version=4")
                inspect_schema(conn)
                _check_database(conn)
            if source < 5 <= target_version:
                for sql in closing_statements():
                    conn.execute(sql)
                conn.execute("PRAGMA user_version=5")
                inspect_schema(conn)
                _check_database(conn)
            if source < 6 <= target_version:
                for sql in import_statements():
                    conn.execute(sql)
                conn.execute("PRAGMA user_version=6")
                inspect_schema(conn)
                _check_database(conn)
            if source < 7 <= target_version:
                for sql in party_statements():
                    conn.execute(sql)
                conn.execute("PRAGMA user_version=7")
                inspect_schema(conn)
                _check_database(conn)
        return backup
    except (sqlite3.Error, OSError, SchemaError, MigrationError) as exc:
        detail = f" Verified backup: {backup}." if backup else ""
        raise MigrationError(f"Migration aborted: {exc}.{detail}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Path to the isolated database copy to migrate")
    parser.add_argument("--target-version", type=int, choices=(1, 2, 3, 4, 5, 6, VERSION), default=VERSION)
    args = parser.parse_args(argv)
    try:
        backup = migrate(args.database, target_version=args.target_version)
    except (MigrationError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Migrated to schema v{args.target_version}. Verified backup: {backup}" if backup else
          f"Already at schema v{args.target_version}.")


if __name__ == "__main__":
    main()
