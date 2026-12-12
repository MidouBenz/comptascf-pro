"""SQLite v3 accounting history. All DDL runs in the caller's transaction."""

import sqlite3
from datetime import date

from app.context import ContextError, identifier, snapshot


# Explicit allowlist and JSON key order. Never serialize settings or arbitrary columns.
_FIELDS = {
    "companies": ("company", "id code name nif nis rc ai address activity currency created_at"),
    "fiscal_years": ("fiscal_year", "id company_id year_label start_date end_date is_closed created_at"),
    "accounts": ("account", "id company_id code label_ar label_fr label_en class_num parent_code "
                 "account_type normal_side is_tiers_required is_active"),
    "journals": ("journal", "id company_id code name_ar name_fr name_en journal_type counterpart_account"),
    "tiers": ("third_party", "id company_id code name tiers_type nif rc phone address account_code"),
    "entries": ("entry", "id company_id fiscal_year_id journal_id entry_number entry_date reference "
                "description status total_debit_centimes total_credit_centimes created_at"),
    "entry_lines": ("entry_line", "id entry_id line_no account_code tiers_id label debit_centimes credit_centimes"),
}
_ACTIONS = {"INSERT": "created", "UPDATE": "updated", "DELETE": "deleted"}
V3_EVENT_TYPES = tuple(f"{entity}.{action}" for entity, _ in _FIELDS.values() for action in _ACTIONS.values()) + (
    "entry.validated", "fiscal_year.closed", "fiscal_year.reopened",
)
EVENT_TYPES = V3_EVENT_TYPES + ("entry.reversed",)
_NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')"


def _snapshot(table, row):
    # Strip a transient SQLite JSON subtype from SQL expressions such as
    # SET label=json_object(...). The stored column contains ordinary text.
    def pair(field):
        value = f"{row}.{field}"
        return f"'{field}', CASE WHEN typeof({value})='text' THEN {value}||'' ELSE {value} END"

    pairs = ", ".join(pair(field) for field in _FIELDS[table][1].split())
    return f"json_object({pairs})"


def _scope(table, row):
    if table == "companies":
        return f"{row}.id", "NULL"
    if table == "fiscal_years":
        return f"{row}.company_id", f"{row}.id"
    if table == "entries":
        return f"{row}.company_id", f"{row}.fiscal_year_id"
    if table == "entry_lines":
        # During ON DELETE CASCADE SQLite has already removed the header.
        # Its BEFORE DELETE event is visible even for a pre-v3 draft.
        def parent(field):
            live = f"(SELECT {field} FROM entries WHERE id={row}.entry_id)"
            if row == "NEW":
                return live
            return f"""coalesce({live}, (SELECT {field} FROM audit_log
                WHERE event_type='entry.deleted' AND entity_id=OLD.entry_id ORDER BY event_id DESC LIMIT 1))"""
        return parent("company_id"), parent("fiscal_year_id")
    return f"{row}.company_id", "NULL"


def _event_trigger(table, op):
    entity = _FIELDS[table][0]
    event = f"'{entity}.{_ACTIONS[op]}'"
    if table == "entries" and op == "UPDATE":
        event = "CASE WHEN NEW.status='validated' THEN 'entry.validated' ELSE 'entry.updated' END"
    if table == "fiscal_years" and op == "UPDATE":
        event = """CASE WHEN OLD.is_closed=0 AND NEW.is_closed=1 THEN 'fiscal_year.closed'
                        WHEN OLD.is_closed=1 AND NEW.is_closed=0 THEN 'fiscal_year.reopened'
                        ELSE 'fiscal_year.updated' END"""
    row = "OLD" if op == "DELETE" else "NEW"
    company, year = _scope(table, row)
    before = "NULL" if op == "INSERT" else _snapshot(table, "OLD")
    after = "NULL" if op == "DELETE" else _snapshot(table, "NEW")
    timing = "BEFORE" if table == "entries" and op == "DELETE" else "AFTER"
    append = _append(event, entity, f"{row}.id", company, year, before, after)
    return f"""CREATE TRIGGER phase1b2_{table}_{op.lower()} {timing} {op} ON {table} BEGIN
        {append}
    END"""


def _append(event, entity, entity_id, company, year, before, after):
    # The outer conflict policy can override the inner INSERT. Abort on a skipped append.
    return f"""UPDATE audit_meta SET writing=1 WHERE id=1;
        INSERT INTO audit_log(event_type,entity_type,entity_id,company_id,fiscal_year_id,
                              before_json,after_json,operation_id)
        VALUES({event},'{entity}',{entity_id},{company},{year},{before},{after},
               (SELECT operation_id FROM audit_meta WHERE id=1));
        SELECT RAISE(ABORT,'Missing audit event') WHERE changes()<>1;
        UPDATE audit_meta SET writing=0 WHERE id=1;"""


def reversal_event():
    snapshot = """json_object('original_entry_id',NEW.original_entry_id,
        'reversal_entry_id',NEW.reversal_entry_id,'reason',NEW.reason||'','created_at',NEW.created_at)"""
    return _append("'entry.reversed'", "entry", "NEW.original_entry_id",
                   "(SELECT company_id FROM entries WHERE id=NEW.original_entry_id)",
                   "(SELECT fiscal_year_id FROM entries WHERE id=NEW.original_entry_id)", "NULL", snapshot)


def audit_statements(*, version=3):
    events = V3_EVENT_TYPES if version == 3 else EVENT_TYPES
    yield f"""CREATE TABLE audit_meta (
        id INTEGER PRIMARY KEY CHECK(id=1),
        activated_at TEXT NOT NULL DEFAULT ({_NOW}),
        operation_id TEXT,
        writing INTEGER NOT NULL DEFAULT 0 CHECK(writing IN (0,1))
    )"""
    yield f"""CREATE TABLE audit_log (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(event_id>0),
        occurred_at TEXT NOT NULL DEFAULT ({_NOW}),
        event_type TEXT NOT NULL CHECK(event_type IN {events}),
        entity_type TEXT NOT NULL,
        entity_id INTEGER NOT NULL,
        company_id INTEGER NOT NULL,
        fiscal_year_id INTEGER,
        before_json TEXT CHECK(before_json IS NULL OR json_valid(before_json)),
        after_json TEXT CHECK(after_json IS NULL OR json_valid(after_json)),
        actor_id TEXT CHECK(actor_id IS NULL),
        operation_id TEXT,
        source TEXT NOT NULL DEFAULT 'sqlite' CHECK(source='sqlite'),
        CHECK(before_json IS NOT NULL OR after_json IS NOT NULL)
    )"""
    yield "CREATE INDEX idx_audit_company ON audit_log(company_id,occurred_at,event_id)"
    yield "CREATE INDEX idx_audit_event ON audit_log(event_type,entity_id,event_id)"
    for table, ops in (("audit_log", ("UPDATE", "DELETE")),
                       ("audit_meta", ("INSERT", "DELETE", "UPDATE OF id, activated_at"))):
        for op in ops:
            yield f"""CREATE TRIGGER phase1b2_{table}_{op.split()[0].lower()} BEFORE {op} ON {table}
                BEGIN SELECT RAISE(ABORT,'Audit history is append-only'); END"""
    # REPLACE can skip DELETE triggers. Check the only unique key before
    # resolution and fail closed if someone adds another unique index.
    yield """CREATE TRIGGER phase1b2_append BEFORE INSERT ON audit_log BEGIN
        SELECT RAISE(ABORT,'Audit history is append-only') WHERE
            (SELECT writing FROM audit_meta WHERE id=1) IS NOT 1
            OR EXISTS (SELECT 1 FROM audit_log WHERE event_id=NEW.event_id)
            OR EXISTS (SELECT 1 FROM pragma_index_list('audit_log') WHERE "unique"=1);
    END"""
    for table in _FIELDS:
        for op in _ACTIONS:
            yield _event_trigger(table, op)


def install_audit(conn, *, version=3):
    for sql in audit_statements(version=version):
        conn.execute(sql)
        if sql.startswith("CREATE TABLE audit_meta "):
            conn.execute("INSERT INTO audit_meta(id) VALUES(1)")


def authorize(action, table, column, database, source):
    """Keep ad hoc desktop SQL from opening the trigger-only append window."""
    if action == sqlite3.SQLITE_UPDATE and table == "audit_meta" and column == "writing":
        if source != "phase1b3_record" and not (source and source.startswith("phase1b2_")):
            return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def history(conn, company_id, *, fiscal_year_id=None, event_type=None, entity_id=None,
            from_date="", to_date="", before=None, limit=50):
    """Search one live or historically evidenced dossier, including deleted years."""
    with snapshot(conn):
        identifier(company_id)
        if not conn.execute("""SELECT 1 FROM companies WHERE id=?
                UNION ALL SELECT 1 FROM audit_log WHERE company_id=? LIMIT 1""",
                (company_id, company_id)).fetchone():
            raise ContextError()
        if fiscal_year_id is not None:
            identifier(fiscal_year_id)
            # A never-recorded year is a valid empty history filter (Phase 1B.2).
            if conn.execute("""SELECT 1 FROM fiscal_years WHERE id=? AND company_id<>?
                    UNION ALL SELECT 1 FROM audit_log WHERE fiscal_year_id=? AND company_id<>? LIMIT 1""",
                    (fiscal_year_id, company_id, fiscal_year_id, company_id)).fetchone():
                raise ContextError()
        if entity_id is not None:
            identifier(entity_id)
        if before is not None:
            stamp, event_id = before
            if not conn.execute("""SELECT 1 FROM audit_log WHERE company_id=? AND occurred_at=?
                    AND event_id=? AND (? IS NULL OR fiscal_year_id=?)""",
                    (company_id, stamp, identifier(event_id), fiscal_year_id, fiscal_year_id)).fetchone():
                raise ContextError()
        return _history(conn, company_id, fiscal_year_id=fiscal_year_id, event_type=event_type,
                        entity_id=entity_id, from_date=from_date, to_date=to_date, before=before, limit=limit)


def _history(conn, company_id, *, fiscal_year_id=None, event_type=None, entity_id=None,
            from_date="", to_date="", before=None, limit=50):
    """One company, newest UTC first. Pass the last (occurred_at, event_id) for older rows."""
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError("Expected a page size from 1 to 200.")
    where = ["company_id=?"]
    params = [company_id]
    for column, value in (("fiscal_year_id", fiscal_year_id), ("event_type", event_type),
                          ("entity_id", entity_id)):
        if value is not None:
            where.append(f"{column}=?")
            params.append(value)
    for day in (from_date, to_date):
        if day and date.fromisoformat(day).isoformat() != day:
            raise ValueError("Expected YYYY-MM-DD.")
    if from_date and to_date and from_date > to_date:
        raise ValueError("Invalid date range.")
    if from_date:
        where.append("occurred_at>=?")
        params.append(from_date + "T00:00:00.000Z")
    if to_date:
        where.append("occurred_at<=?")
        params.append(to_date + "T23:59:59.999Z")
    if before:
        where.append("(occurred_at,event_id)<(?,?)")
        params.extend(before)
    sql = f"SELECT * FROM audit_log WHERE {' AND '.join(where)} ORDER BY occurred_at DESC,event_id DESC LIMIT ?"
    cursor = conn.execute(sql, (*params, limit))
    names = [col[0] for col in cursor.description]
    return [dict(zip(names, row)) for row in cursor]
