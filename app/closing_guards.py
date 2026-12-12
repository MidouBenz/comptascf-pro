"""Persistent v5 protections for completed rollovers, including empty openings."""


def closing_statements():
    yield """CREATE TABLE fiscal_closings (
        source_id INTEGER PRIMARY KEY REFERENCES fiscal_years(id),
        destination_id INTEGER NOT NULL UNIQUE REFERENCES fiscal_years(id),
        opening_id INTEGER UNIQUE REFERENCES entries(id),
        operation_id TEXT NOT NULL UNIQUE,
        CHECK(source_id<>destination_id)
    )"""
    for op in ("UPDATE", "DELETE"):
        yield f"""CREATE TRIGGER phase1d_link_{op.lower()} BEFORE {op} ON fiscal_closings
            BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""

    # Also protect REPLACE with recursive triggers disabled. Like reversals,
    # permit only the exact tuple prepared by the transaction owner.
    yield """CREATE TRIGGER phase1d_link BEFORE INSERT ON fiscal_closings BEGIN
        SELECT RAISE(ABORT,'err_closed_year') WHERE
            closing_allowed(NEW.source_id,NEW.destination_id,NEW.opening_id,NEW.operation_id) IS NOT 1
            OR NEW.operation_id IS NOT (SELECT operation_id FROM audit_meta WHERE id=1 AND writing=0)
            OR EXISTS (SELECT 1 FROM fiscal_closings WHERE source_id=NEW.source_id
                OR destination_id=NEW.destination_id OR opening_id=NEW.opening_id OR operation_id=NEW.operation_id)
            OR EXISTS (SELECT 1 FROM pragma_index_list('fiscal_closings') WHERE origin='c' AND "unique"=1)
            OR NOT EXISTS (SELECT 1 FROM fiscal_years s JOIN fiscal_years d ON d.company_id=s.company_id
                WHERE s.id=NEW.source_id AND d.id=NEW.destination_id AND s.is_closed=0 AND d.is_closed=0
                  AND date(s.end_date,'+1 day')=d.start_date)
            OR EXISTS (SELECT 1 FROM entries WHERE fiscal_year_id=NEW.source_id AND status<>'validated');
    END"""

    # A legacy status flag on an empty year or one with drafts was never a
    # completed rollover. Preserve its existing audited lifecycle only there.
    yield """CREATE TRIGGER phase1d_year BEFORE UPDATE ON fiscal_years BEGIN
        SELECT RAISE(ABORT,'err_closed_year') WHERE
            NEW.is_closed IS NULL OR NEW.is_closed NOT IN (0,1)
            OR ((OLD.is_closed=1 OR EXISTS (SELECT 1 FROM fiscal_closings
                    WHERE OLD.id IN (source_id,destination_id))) AND (
                NEW.id<>OLD.id OR NEW.company_id<>OLD.company_id OR NEW.year_label<>OLD.year_label
                OR NEW.start_date<>OLD.start_date OR NEW.end_date<>OLD.end_date
                OR NEW.created_at IS NOT OLD.created_at))
            OR (OLD.is_closed=1 AND EXISTS (SELECT 1 FROM fiscal_closings WHERE source_id=OLD.id))
            OR (NEW.is_closed<>OLD.is_closed
                AND NOT EXISTS (SELECT 1 FROM fiscal_closings WHERE source_id=OLD.id)
                AND (EXISTS (SELECT 1 FROM fiscal_closings WHERE destination_id=OLD.id)
                    OR (OLD.is_closed=1 AND (SELECT operation_id FROM audit_meta WHERE id=1) IS NULL)
                    OR (EXISTS (SELECT 1 FROM entries WHERE fiscal_year_id=OLD.id)
                        AND NOT EXISTS (SELECT 1 FROM entries WHERE fiscal_year_id=OLD.id AND status='draft'))));
    END"""
    yield """CREATE TRIGGER phase1d_destination BEFORE DELETE ON fiscal_years
        WHEN EXISTS (SELECT 1 FROM fiscal_closings WHERE destination_id=OLD.id)
        BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""
    yield """CREATE TRIGGER phase1d_company BEFORE UPDATE ON companies
        WHEN NEW.id<>OLD.id AND EXISTS (SELECT 1 FROM fiscal_years WHERE company_id=OLD.id AND is_closed=1)
        BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""
    for op in ("INSERT", "UPDATE"):
        other = "AND y.id<>OLD.id" if op == "UPDATE" else ""
        invalid = "NEW.is_closed IS NOT 0 OR " if op == "INSERT" else ""
        yield f"""CREATE TRIGGER phase1d_period_{op.lower()} BEFORE {op} ON fiscal_years
            WHEN {invalid}EXISTS (SELECT 1 FROM fiscal_years y JOIN fiscal_closings c
                ON y.id IN (c.source_id,c.destination_id) WHERE y.company_id=NEW.company_id
                AND y.start_date<=NEW.end_date AND NEW.start_date<=y.end_date {other})
            BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""
        yield f"""CREATE TRIGGER phase1d_opening_{op.lower()} BEFORE {op} ON entries
            WHEN EXISTS (SELECT 1 FROM fiscal_closings c JOIN fiscal_years y ON y.id=c.destination_id
                JOIN journals j ON j.id=NEW.journal_id WHERE c.destination_id=NEW.fiscal_year_id
                AND (j.journal_type='opening' OR j.code='AN' OR NEW.reference='AN-'||y.year_label))
            BEGIN SELECT RAISE(ABORT,'err_duplicate_opening'); END"""

    for op, years, parents in (("INSERT", "NEW.fiscal_year_id", "NEW.entry_id"),
                               ("UPDATE", "OLD.fiscal_year_id,NEW.fiscal_year_id", "OLD.entry_id,NEW.entry_id"),
                               ("DELETE", "OLD.fiscal_year_id", "OLD.entry_id")):
        yield f"""CREATE TRIGGER phase1d_entry_{op.lower()} BEFORE {op} ON entries
            WHEN EXISTS (SELECT 1 FROM fiscal_years WHERE id IN ({years}) AND is_closed=1)
            BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""
        yield f"""CREATE TRIGGER phase1d_line_{op.lower()} BEFORE {op} ON entry_lines
            WHEN EXISTS (SELECT 1 FROM entries e JOIN fiscal_years y ON y.id=e.fiscal_year_id
                         WHERE e.id IN ({parents}) AND y.is_closed=1)
            BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""

    # Journal type determines trial-balance opening vs movement. Inactive
    # accounts would disappear from the trial balance altogether.
    yield """CREATE TRIGGER phase1d_journal BEFORE UPDATE ON journals
        WHEN (NEW.code<>OLD.code OR NEW.journal_type IS NOT OLD.journal_type) AND EXISTS (
            SELECT 1 FROM entries e JOIN fiscal_years y ON y.id=e.fiscal_year_id
            WHERE e.journal_id=OLD.id AND (y.is_closed=1 OR
                EXISTS (SELECT 1 FROM fiscal_closings WHERE destination_id=y.id)))
        BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""
    yield """CREATE TRIGGER phase1d_account BEFORE UPDATE ON accounts
        WHEN (NEW.class_num<>OLD.class_num OR NEW.is_active<>OLD.is_active
              OR NEW.account_type<>OLD.account_type OR NEW.normal_side IS NOT OLD.normal_side)
        AND EXISTS (SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id
                    JOIN fiscal_years y ON y.id=e.fiscal_year_id
                    WHERE e.company_id=OLD.company_id AND l.account_code=OLD.code AND
                    (y.is_closed=1 OR EXISTS (SELECT 1 FROM fiscal_closings WHERE opening_id=e.id)))
        BEGIN SELECT RAISE(ABORT,'err_closed_year'); END"""
