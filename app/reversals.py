"""Full reversal invariants for SQLite schema v4."""

from app.audit import _NOW, reversal_event


def valid_reason(reason):
    return isinstance(reason, str) and "\x00" not in reason and any(c.isalnum() for c in reason)


def reversal_statements():
    yield f"""CREATE TABLE entry_reversals (
        original_entry_id INTEGER PRIMARY KEY REFERENCES entries(id) ON DELETE RESTRICT,
        reversal_entry_id INTEGER NOT NULL UNIQUE REFERENCES entries(id) ON DELETE RESTRICT,
        reason TEXT NOT NULL CHECK(typeof(reason)='text' AND length(trim(reason))>0),
        created_at TEXT NOT NULL DEFAULT ({_NOW}),
        operation_id TEXT NOT NULL UNIQUE,
        CHECK(original_entry_id<>reversal_entry_id)
    )"""
    for action in ("UPDATE", "DELETE"):
        yield f"""CREATE TRIGGER phase1b3_{action.lower()} BEFORE {action} ON entry_reversals
            BEGIN SELECT RAISE(ABORT,'err_reversal_locked'); END"""

    # REPLACE can delete silently with recursion off. Cover the rowid alias,
    # both unique keys, both directions of a chain and any added unique index.
    yield """CREATE TRIGGER phase1b3_conflict BEFORE INSERT ON entry_reversals BEGIN
        SELECT RAISE(ABORT,'err_reversal_locked') WHERE
            EXISTS (SELECT 1 FROM entry_reversals
                WHERE original_entry_id IN (NEW.original_entry_id,NEW.reversal_entry_id)
                   OR reversal_entry_id IN (NEW.original_entry_id,NEW.reversal_entry_id)
                   OR operation_id=NEW.operation_id)
            OR EXISTS (SELECT 1 FROM pragma_index_list('entry_reversals') WHERE origin='c' AND "unique"=1);
    END"""

    # Check the final row (including its actual rowid and defaults). The
    # connection function authorizes only the tuple being posted by reverse_entry.
    original = """SELECT line_no,account_code,tiers_id,label,debit_centimes,credit_centimes
                  FROM entry_lines WHERE entry_id=NEW.original_entry_id"""
    inverse = """SELECT line_no,account_code,tiers_id,label,credit_centimes,debit_centimes
                 FROM entry_lines WHERE entry_id=NEW.reversal_entry_id"""
    yield f"""CREATE TRIGGER phase1b3_record AFTER INSERT ON entry_reversals BEGIN
        SELECT RAISE(ABORT,'err_reversal_invalid') WHERE
            reversal_allowed(NEW.original_entry_id,NEW.reversal_entry_id,NEW.reason,NEW.operation_id) IS NOT 1
            OR NEW.created_at IS NOT {_NOW}
            OR NEW.operation_id IS NOT (SELECT operation_id FROM audit_meta WHERE id=1 AND writing=0)
            OR NOT EXISTS (
                SELECT 1 FROM entries o JOIN entries r ON r.id=NEW.reversal_entry_id
                JOIN fiscal_years y ON y.id=o.fiscal_year_id AND y.company_id=o.company_id
                WHERE o.id=NEW.original_entry_id AND o.id<>r.id
                  AND o.status='validated' AND r.status='validated' AND y.is_closed=0
                  AND r.company_id=o.company_id AND r.fiscal_year_id=o.fiscal_year_id
                  AND r.journal_id=o.journal_id AND r.reference IS o.reference
                  AND o.entry_date BETWEEN y.start_date AND r.entry_date AND r.entry_date<=y.end_date
                  AND r.total_debit_centimes=o.total_credit_centimes
                  AND r.total_credit_centimes=o.total_debit_centimes)
            OR EXISTS ({original} EXCEPT {inverse}) OR EXISTS ({inverse} EXCEPT {original});
        SELECT RAISE(ABORT,'Missing reversal audit history') WHERE
            NOT EXISTS (SELECT 1 FROM audit_log WHERE event_type='entry.created'
                        AND entity_id=NEW.reversal_entry_id AND operation_id=NEW.operation_id)
            OR NOT EXISTS (SELECT 1 FROM audit_log WHERE event_type='entry.validated'
                           AND entity_id=NEW.reversal_entry_id AND operation_id=NEW.operation_id)
            OR EXISTS (SELECT 1 FROM entry_lines l WHERE l.entry_id=NEW.reversal_entry_id AND NOT EXISTS (
                SELECT 1 FROM audit_log WHERE event_type='entry_line.created'
                AND entity_id=l.id AND operation_id=NEW.operation_id));
        {reversal_event()}
    END"""

    # Even an external client toggling audit_meta.writing cannot backfill a
    # reversal event for a non-existent relationship or append a second one.
    yield """CREATE TRIGGER phase1b3_event BEFORE INSERT ON audit_log
        WHEN NEW.event_type='entry.reversed' BEGIN
        SELECT RAISE(ABORT,'err_reversal_invalid') WHERE NOT EXISTS (
            SELECT 1 FROM entry_reversals WHERE original_entry_id=NEW.entity_id
              AND operation_id=NEW.operation_id)
            OR EXISTS (SELECT 1 FROM audit_log WHERE event_type='entry.reversed' AND entity_id=NEW.entity_id);
    END"""
