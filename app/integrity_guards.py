"""Additive SQLite guards for existing and new databases (no table rebuild).
Existing records are not rewritten. Full schema migration is deferred.
"""

def install_guards(conn):
    rules = [
        ('company_delete', 'DELETE', 'companies', 'EXISTS(SELECT 1 FROM entries WHERE company_id=OLD.id) OR EXISTS(SELECT 1 FROM fiscal_years WHERE company_id=OLD.id AND is_closed=1)'),
        ('year_delete', 'DELETE', 'fiscal_years', 'OLD.is_closed=1 OR EXISTS(SELECT 1 FROM entries WHERE fiscal_year_id=OLD.id)'),
        ('account_delete', 'DELETE', 'accounts', 'EXISTS(SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id WHERE e.company_id=OLD.company_id AND l.account_code=OLD.code)'),
        ('account_update', 'UPDATE', 'accounts', "(NEW.account_type='summary' OR NEW.company_id<>OLD.company_id OR NEW.code<>OLD.code) AND EXISTS(SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id WHERE e.company_id=OLD.company_id AND l.account_code=OLD.code)"),
        ('tiers_delete', 'DELETE', 'tiers', 'EXISTS(SELECT 1 FROM entry_lines WHERE tiers_id=OLD.id)'),
        ('tiers_owner', 'UPDATE', 'tiers', 'NEW.company_id<>OLD.company_id AND EXISTS(SELECT 1 FROM entry_lines WHERE tiers_id=OLD.id)'),
        ('journal_owner', 'UPDATE', 'journals', 'NEW.company_id<>OLD.company_id AND EXISTS(SELECT 1 FROM entries WHERE journal_id=OLD.id)'),
        ('year_owner', 'UPDATE', 'fiscal_years', 'NEW.company_id<>OLD.company_id AND EXISTS(SELECT 1 FROM entries WHERE fiscal_year_id=OLD.id)'),
        ('entry_owner', 'UPDATE', 'entries', 'NEW.company_id<>OLD.company_id OR NEW.fiscal_year_id<>OLD.fiscal_year_id'),
    ]
    def bad_date(field):
        return f"({field} IS NULL OR length({field})<>10 OR substr({field},1,4)='0000' OR date({field},'+0 days') IS NULL OR date({field},'+0 days')<>{field})"
    for op in ('INSERT','UPDATE'):
        suffix=op.lower()
        rules.extend([
            ('entry_'+suffix, op, 'entries', f"NEW.status NOT IN ('draft','validated') OR {bad_date('NEW.entry_date')} OR NOT EXISTS(SELECT 1 FROM fiscal_years WHERE id=NEW.fiscal_year_id AND company_id=NEW.company_id AND NEW.entry_date BETWEEN start_date AND end_date) OR NOT EXISTS(SELECT 1 FROM journals WHERE id=NEW.journal_id AND company_id=NEW.company_id)"),
            ('year_'+suffix, op, 'fiscal_years', f"{bad_date('NEW.start_date')} OR {bad_date('NEW.end_date')} OR NEW.start_date>NEW.end_date"),
            ('line_'+suffix, op, 'entry_lines', "NOT EXISTS(SELECT 1 FROM entries e JOIN accounts a ON a.company_id=e.company_id AND a.code=NEW.account_code WHERE e.id=NEW.entry_id AND a.account_type='detail') OR (NEW.tiers_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM entries e JOIN tiers t ON t.company_id=e.company_id WHERE e.id=NEW.entry_id AND t.id=NEW.tiers_id))"),
        ])
    with conn:
        conn.execute('BEGIN IMMEDIATE')
        for name, op, table, condition in rules:
            conn.execute(f"CREATE TRIGGER IF NOT EXISTS phase1a1_{name} BEFORE {op} ON {table} WHEN {condition} BEGIN SELECT RAISE(ABORT, 'Integrity guard: {name}'); END")
