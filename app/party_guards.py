"""Schema v7. Require company-owned third parties without rewriting legacy lines."""


def missing_party(account, party):
    return account["is_tiers_required"] == 1 and party is None


def party_statements():
    yield """CREATE VIEW missing_required_parties AS
        SELECT e.company_id,e.fiscal_year_id,e.id AS entry_id,e.entry_number,e.status,
               l.id AS line_id,l.line_no,l.account_code,l.debit_centimes,l.credit_centimes
        FROM entries e JOIN entry_lines l ON l.entry_id=e.id
        JOIN accounts a ON a.company_id=e.company_id AND a.code=l.account_code
        WHERE a.is_tiers_required=1 AND l.tiers_id IS NULL"""

    # Ordinary SQL clients need no connection functions for normal writes.
    # Only reverse_entry can open this uncommitted window. The v4 record
    # trigger still proves the full inverse and its audit history before commit.
    yield """CREATE TABLE pending_party_reversal (
        original_id INTEGER NOT NULL, reversal_id INTEGER PRIMARY KEY, operation_id TEXT NOT NULL
    )"""
    yield """CREATE TRIGGER phase1e3_authorize AFTER INSERT ON pending_party_reversal BEGIN
        SELECT RAISE(ABORT,'err_reversal_invalid') WHERE NOT EXISTS (
            SELECT 1 FROM missing_required_parties m JOIN entries r ON r.id=NEW.reversal_id
            WHERE m.entry_id=NEW.original_id AND m.status='validated' AND r.status='draft'
              AND r.company_id=m.company_id AND r.fiscal_year_id=m.fiscal_year_id
              AND NEW.operation_id=(SELECT operation_id FROM audit_meta WHERE id=1)
              AND reversal_allowed(NEW.original_id,r.id,r.description,NEW.operation_id)=1
              AND NOT EXISTS (SELECT 1 FROM entry_reversals
                  WHERE NEW.original_id IN (original_entry_id,reversal_entry_id)));
    END"""
    yield """CREATE TRIGGER phase1e3_pending_update BEFORE UPDATE ON pending_party_reversal
        BEGIN SELECT RAISE(ABORT,'err_reversal_locked'); END"""

    for action in ("INSERT", "UPDATE"):
        exception = "" if action == "UPDATE" else """AND NOT EXISTS (
            SELECT 1 FROM pending_party_reversal p JOIN entry_lines l ON l.entry_id=p.original_id
            WHERE p.reversal_id=NEW.entry_id AND p.operation_id=(SELECT operation_id FROM audit_meta WHERE id=1)
              AND l.line_no=NEW.line_no AND l.account_code=NEW.account_code AND l.tiers_id IS NULL
              AND l.label=NEW.label AND l.credit_centimes=NEW.debit_centimes
              AND l.debit_centimes=NEW.credit_centimes)"""
        yield f"""CREATE TRIGGER phase1e3_line_{action.lower()} BEFORE {action} ON entry_lines
            WHEN NEW.tiers_id IS NULL AND EXISTS (
                SELECT 1 FROM entries e JOIN accounts a ON a.company_id=e.company_id
                WHERE e.id=NEW.entry_id AND a.code=NEW.account_code AND a.is_tiers_required=1)
            {exception}
            BEGIN SELECT RAISE(ABORT,'err_party_required'); END"""
        yield f"""CREATE TRIGGER phase1e3_flag_{action.lower()} BEFORE {action} ON accounts
            WHEN NEW.is_tiers_required IS NULL OR NEW.is_tiers_required NOT IN (0,1)
            BEGIN SELECT RAISE(ABORT,'err_party_flag'); END"""

    yield """CREATE TRIGGER phase1e3_entry BEFORE UPDATE ON entries
        WHEN OLD.status='draft' AND EXISTS (SELECT 1 FROM missing_required_parties WHERE entry_id=OLD.id)
          AND NOT EXISTS (SELECT 1 FROM pending_party_reversal WHERE reversal_id=OLD.id
                AND NEW.status='validated' AND operation_id=(SELECT operation_id FROM audit_meta WHERE id=1))
        BEGIN SELECT RAISE(ABORT,'err_party_required'); END"""
    # Foreign keys can be off. Never adopt orphan lines under a new company.
    yield """CREATE TRIGGER phase1e3_adoption AFTER INSERT ON entries
        WHEN EXISTS (SELECT 1 FROM entry_lines WHERE entry_id=NEW.id)
        BEGIN SELECT RAISE(ABORT,'err_invalid_posting'); END"""
    yield """CREATE TRIGGER phase1e3_identity BEFORE UPDATE ON entries
        WHEN NEW.id<>OLD.id AND EXISTS (SELECT 1 FROM entry_lines WHERE entry_id IN (OLD.id,NEW.id))
        BEGIN SELECT RAISE(ABORT,'err_invalid_posting'); END"""
    yield """CREATE TRIGGER phase1e3_tiers BEFORE UPDATE ON tiers
        WHEN NEW.id<>OLD.id AND EXISTS (SELECT 1 FROM entry_lines WHERE tiers_id=OLD.id)
        BEGIN SELECT RAISE(ABORT,'err_invalid_posting'); END"""
    yield """CREATE TRIGGER phase1e3_configuration BEFORE UPDATE ON accounts
        WHEN NEW.is_tiers_required<>OLD.is_tiers_required AND EXISTS (
            SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id
            LEFT JOIN fiscal_years y ON y.id=e.fiscal_year_id
            WHERE e.company_id=OLD.company_id AND l.account_code=OLD.code
              AND (NEW.is_tiers_required=0 OR l.tiers_id IS NULL OR y.is_closed IS NOT 0
                   OR EXISTS (SELECT 1 FROM fiscal_closings WHERE opening_id=e.id)))
        BEGIN SELECT RAISE(ABORT,'err_party_configuration'); END"""
