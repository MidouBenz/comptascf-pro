"""SQLite v2 posting rules. All checks run inside the writer's statement."""


def _guard(name, operation, table, condition, message):
    return (f"CREATE TRIGGER phase1b1_{name} BEFORE {operation} ON {table} WHEN {condition} "
            f"BEGIN SELECT RAISE(ABORT, '{message}'); END")


# A conflict on any of these keys can delete a different row during REPLACE.
# With recursive triggers enabled SQLite invokes our ordinary DELETE guards.
# With them disabled, refuse a potential collision before SQLite resolves it.
_BUSINESS_KEYS = {
    "companies": ("code",), "fiscal_years": ("company_id", "year_label"),
    "accounts": ("company_id", "code"), "tiers": ("company_id", "code"),
    "journals": ("company_id", "code"), "entries": ("fiscal_year_id", "entry_number"),
    "entry_lines": (),
}


def _conflict_guards():
    for table, business_key in _BUSINESS_KEYS.items():
        keys = ["victim.id = NEW.id"]
        if business_key:
            keys.append("(" + " AND ".join(f"victim.{col} = NEW.{col}" for col in business_key) + ")")
        for op in ("INSERT", "UPDATE"):
            other = "AND victim.id <> OLD.id" if op == "UPDATE" else ""
            condition = f"""(SELECT recursive_triggers FROM pragma_recursive_triggers) = 0 AND (
                EXISTS (SELECT 1 FROM {table} victim WHERE ({" OR ".join(keys)}) {other})
                OR EXISTS (SELECT 1 FROM pragma_index_list('{table}') WHERE origin='c' AND "unique"=1)
            )"""
            yield _guard(f"{table}_conflict_{op.lower()}", op, table, condition,
                         "Enable PRAGMA recursive_triggers=ON for writes with a possible key conflict.")


# Subtract each non-negative line from the remaining header amounts. An
# oversized draft fails without overflowing SQLite SUM or falling back to REAL.
_BALANCED = """
    WITH RECURSIVE ordered AS (
        SELECT row_number() OVER (ORDER BY id) AS n, debit_centimes AS d, credit_centimes AS c
        FROM entry_lines WHERE entry_id=OLD.id
    ), remaining(n,d,c) AS (
        SELECT 0, NEW.total_debit_centimes, NEW.total_credit_centimes
        UNION ALL
        SELECT l.n, r.d-l.d, r.c-l.c FROM remaining r JOIN ordered l ON l.n=r.n+1
        WHERE l.d<=r.d AND l.c<=r.c
    )
    SELECT 1 FROM remaining
    WHERE n>=2 AND n=(SELECT count(*) FROM ordered) AND d=0 AND c=0
"""

_INVALID_LINE = """
    SELECT 1 FROM entry_lines l WHERE l.entry_id=OLD.id AND (
        typeof(l.debit_centimes)<>'integer' OR typeof(l.credit_centimes)<>'integer'
        OR l.debit_centimes<0 OR l.credit_centimes<0 OR (l.debit_centimes>0)=(l.credit_centimes>0)
        OR typeof(l.line_no)<>'integer' OR l.line_no<1
        OR NOT EXISTS (SELECT 1 FROM accounts a WHERE a.company_id=NEW.company_id
                       AND a.code=l.account_code AND a.account_type='detail' AND a.is_active=1)
        OR (l.tiers_id IS NOT NULL AND NOT EXISTS
            (SELECT 1 FROM tiers t WHERE t.id=l.tiers_id AND t.company_id=NEW.company_id))
    )
"""


def posting_statements():
    locked = "err_validated_readonly"
    yield _guard("entry_insert", "INSERT", "entries", "NEW.status IS NOT 'draft'", "err_insert_draft")
    yield _guard("entry_update", "UPDATE", "entries", "OLD.status='validated'", locked)
    yield _guard("entry_delete", "DELETE", "entries", "OLD.status='validated'", locked)
    # OR REPLACE can substitute the column default for an explicitly NULL status.
    yield _guard("null_status", "UPDATE", "entries", "NEW.status IS NULL", "err_invalid_posting")

    for op, parents in (("INSERT", "NEW.entry_id"), ("DELETE", "OLD.entry_id"),
                        ("UPDATE", "OLD.entry_id, NEW.entry_id")):
        condition = f"EXISTS (SELECT 1 FROM entries WHERE id IN ({parents}) AND status='validated')"
        yield _guard("line_" + op.lower(), op, "entry_lines", condition, locked)

    fields = ("id", "company_id", "fiscal_year_id", "journal_id", "entry_number", "entry_date",
              "reference", "description", "total_debit_centimes", "total_credit_centimes", "created_at")
    changed = " OR ".join(f"NEW.{col} IS NOT OLD.{col}" for col in fields)
    yield f"""CREATE TRIGGER phase1b1_validate BEFORE UPDATE ON entries
        WHEN OLD.status='draft' AND NEW.status='validated' BEGIN
        SELECT RAISE(ABORT,'err_invalid_posting') WHERE {changed};
        SELECT RAISE(ABORT,'err_closed_year') WHERE NOT EXISTS
            (SELECT 1 FROM fiscal_years WHERE id=NEW.fiscal_year_id AND company_id=NEW.company_id AND is_closed=0);
        SELECT RAISE(ABORT,'err_invalid_posting') WHERE
            NOT EXISTS (SELECT 1 FROM companies WHERE id=NEW.company_id)
            OR EXISTS ({_INVALID_LINE})
            OR EXISTS (SELECT line_no FROM entry_lines WHERE entry_id=OLD.id GROUP BY line_no HAVING count(*)>1)
            OR NEW.total_debit_centimes<>NEW.total_credit_centimes OR NOT EXISTS ({_BALANCED});
        END"""

    # Phase 1A.1 already protects parent deletion, ownership, and account codes.
    # Also protect parent identities for clients whose foreign keys are off.
    for table, key in (("companies", "company_id"), ("fiscal_years", "fiscal_year_id"),
                       ("journals", "journal_id")):
        used = f"EXISTS (SELECT 1 FROM entries WHERE {key}=OLD.id AND status='validated')"
        yield _guard(table + "_identity", "UPDATE", table, "NEW.id<>OLD.id AND " + used, locked)
        if table == "journals":
            yield _guard("journal_delete", "DELETE", table, used, locked)
    yield _guard("tiers_identity", "UPDATE", "tiers", """NEW.id<>OLD.id AND EXISTS (
        SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id
        WHERE l.tiers_id=OLD.id AND e.status='validated')""", locked)
    yield from _conflict_guards()
