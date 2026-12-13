"""SCFD positive write gates and exact accounting evidence validation."""
from app import candidate_schema as schema, event_format as fmt, rbac_schema
from app.candidate import digest

GATES = {
    ("entries", "INSERT"): "NEW.company_id,NEW.fiscal_year_id,NEW.id,NEW.status",
    ("entries", "UPDATE"): "OLD.company_id,OLD.fiscal_year_id,OLD.id,NEW.status",
    ("entries", "DELETE"): "OLD.company_id,OLD.fiscal_year_id,OLD.id,OLD.status",
    ("entry_lines", "INSERT"): "NULL,NULL,NEW.entry_id,NEW.line_no",
    ("entry_lines", "DELETE"): "NULL,NULL,OLD.entry_id,OLD.id",
    ("audit_log", "INSERT"): "NEW.company_id,NEW.fiscal_year_id,NEW.entity_id,NEW.operation_id",
    ("audit_meta", "UPDATE"): "NULL,NULL,OLD.operation_id,NEW.operation_id",
}


def guard(table, action):
    fields = GATES.get((table, action))
    if fields:
        return f"WHEN journal_gate('{table}','{action}',{fields}) IS NOT 1"
    return ""


def statements():
    yield """CREATE TABLE generation (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        id TEXT UNIQUE NOT NULL, audit_digest TEXT NOT NULL, approval TEXT NOT NULL
    ) STRICT"""
    yield """CREATE TRIGGER candidate_generation_insert BEFORE INSERT ON generation
        WHEN EXISTS(SELECT 1 FROM generation) OR journal_install(NEW.id,NEW.audit_digest,NEW.approval) IS NOT 1
        BEGIN SELECT RAISE(ABORT,'Immutable boundary'); END"""
    yield from fmt.immutable("generation")
    yield from fmt.definitions("operations")
    yield """CREATE TABLE audit_links (
        event_id INTEGER PRIMARY KEY REFERENCES audit_log(event_id),
        operation TEXT NOT NULL REFERENCES operations(operation) DEFERRABLE INITIALLY DEFERRED,
        lineage TEXT NOT NULL, generation TEXT NOT NULL REFERENCES generation(id)
    ) STRICT"""
    yield "CREATE INDEX candidate_operation_links ON audit_links(operation)"
    yield from fmt.immutable("audit_links")
    yield """CREATE TRIGGER candidate_link_guard BEFORE INSERT ON audit_links
        WHEN EXISTS(SELECT 1 FROM audit_links WHERE event_id=NEW.event_id)
        OR journal_link(NEW.operation,NEW.lineage,NEW.generation) IS NOT 1
        BEGIN SELECT RAISE(ABORT,'Unapproved link'); END"""
    yield """CREATE TRIGGER candidate_link AFTER INSERT ON audit_log BEGIN
        INSERT INTO audit_links SELECT NEW.event_id,NEW.operation_id,lineage,g.id
            FROM installation_state CROSS JOIN generation g;
        SELECT RAISE(ABORT,'Missing audit link') WHERE changes()<>1;
    END"""


def boundary_digest(conn, cutoff):
    return schema.digest_rows(conn, ("audit_log",), audit_cutoff=cutoff)


def scope(conn):
    return conn.execute("""SELECT installation_id,lineage,g.id
        FROM installation_state CROSS JOIN generation g""").fetchone()


def security(conn):
    return schema.digest_rows(conn, schema.TABLES + rbac_schema.EXTRA)


def effects(conn, after):
    return conn.execute("""SELECT a.event_id,a.event_type,a.entity_id,a.company_id,a.fiscal_year_id,
        a.operation_id,l.operation,l.lineage,l.generation
        FROM audit_log a LEFT JOIN audit_links l USING(event_id)
        WHERE a.event_id>? ORDER BY a.event_id""", (after,)).fetchall()


def validate(conn, cutoff, history):
    boundary = conn.execute("SELECT audit_digest,approval FROM generation").fetchone()
    fmt.check(boundary and boundary[0] == boundary_digest(conn, cutoff))
    identity = scope(conn)
    headers = fmt.chain(conn, identity, "operations")
    fmt.check(headers and headers[0]["kind"] == "migration.scfd"
              and headers[0]["params"]["proof"] == boundary[1]
              and headers[0]["params"]["history"] == history
              and headers[-1]["params"]["history"] == schema.history_digest(conn)
              and headers[-1]["params"]["security"] == security(conn))
    rows = effects(conn, cutoff)
    fmt.check(len(rows) == conn.execute("SELECT count(*) FROM audit_links").fetchone()[0])
    index = 0
    for header in headers:
        if header["kind"] not in fmt.BOOKS:
            continue
        params = header["params"]
        group = rows[index:index + params["count"]]
        index += params["count"]
        operation = header["operation"]
        fmt.check(len(group) == params["count"] and digest(group) == params["effects"])
        for row in group:
            fmt.check(row[3:] == (header["company"], *header["years"], operation, operation, *identity[1:]))
    fmt.check(index == len(rows))
