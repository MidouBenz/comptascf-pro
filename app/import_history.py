"""Schema v6. Import associations describe the original operation, even after draft edits."""


def import_statements():
    # NULL years deliberately allow repeated master-data upserts.
    yield """CREATE TABLE import_batches (
        operation_id TEXT PRIMARY KEY NOT NULL,
        import_type TEXT NOT NULL CHECK(import_type IN ('entries','accounts','tiers')),
        company_id INTEGER NOT NULL,
        fiscal_year_id INTEGER,
        file_sha256 TEXT NOT NULL CHECK(length(file_sha256)=64),
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        record_count INTEGER NOT NULL CHECK(record_count>0),
        CHECK((import_type='entries')=(fiscal_year_id IS NOT NULL)),
        UNIQUE(company_id,fiscal_year_id,file_sha256),
        UNIQUE(operation_id,company_id,fiscal_year_id)
    )"""
    yield """CREATE TABLE import_vouchers (
        operation_id TEXT NOT NULL,
        company_id INTEGER NOT NULL,
        fiscal_year_id INTEGER NOT NULL,
        entry_id INTEGER NOT NULL UNIQUE,
        fingerprint TEXT NOT NULL CHECK(length(fingerprint)=64),
        PRIMARY KEY(company_id,fiscal_year_id,fingerprint),
        FOREIGN KEY(operation_id,company_id,fiscal_year_id)
            REFERENCES import_batches(operation_id,company_id,fiscal_year_id)
    )"""
    yield "CREATE INDEX idx_import_operation ON import_vouchers(operation_id)"
    yield "CREATE INDEX idx_import_audit ON audit_log(operation_id)"
    for table in ("import_batches", "import_vouchers"):
        for op in ("UPDATE", "DELETE"):
            yield f"""CREATE TRIGGER phase1e1_{table}_{op.lower()} BEFORE {op} ON {table}
                BEGIN SELECT RAISE(ABORT,'Import history is append-only'); END"""
        yield f"""CREATE TRIGGER phase1e1_{table}_insert BEFORE INSERT ON {table}
            WHEN NEW.operation_id IS NOT (SELECT operation_id FROM audit_meta WHERE id=1)
              OR (SELECT recursive_triggers FROM pragma_recursive_triggers)=0
            BEGIN SELECT RAISE(ABORT,'Invalid import operation'); END"""


def consistent_history(conn, operation=None):
    """Check operation membership against immutable audit snapshots, not mutable live records."""
    return not conn.execute("""
        SELECT 1 FROM import_batches b WHERE (? IS NULL OR b.operation_id=?) AND (
            b.record_count <> (SELECT count(*) FROM audit_log a
                WHERE a.operation_id=b.operation_id AND a.company_id=b.company_id
                AND a.fiscal_year_id IS b.fiscal_year_id AND (
                    (b.import_type='entries' AND a.event_type='entry.created') OR
                    (b.import_type='accounts' AND a.event_type IN ('account.created','account.updated')) OR
                    (b.import_type='tiers' AND a.event_type IN ('third_party.created','third_party.updated'))))
            OR (b.import_type='entries' AND b.record_count <> (
                SELECT count(*) FROM import_vouchers v JOIN audit_log a
                  ON a.operation_id=v.operation_id AND a.entity_id=v.entry_id AND a.event_type='entry.created'
                WHERE v.operation_id=b.operation_id AND a.company_id=b.company_id
                  AND a.fiscal_year_id=b.fiscal_year_id))
        ) LIMIT 1
    """, (operation, operation)).fetchone()
