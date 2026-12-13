"""Narrow, isolated SCFD voucher service. No caller-selected permission or SQL."""
from contextlib import contextmanager
import sqlite3

from app import audit, journal_schema
from app.accounting_engine import AccountingEngine
from app.authorization import Authorization, Scope, _scope, require
from app.candidate import digest
from app.candidate_schema import JOURNAL, cutoff, revision
from app.database import Database, prepare_entry_amounts
from app.event_format import check


class _Books:
    """Use the existing business rules inside the already reserved transaction."""
    get_accounts = Database.get_accounts
    get_entry = Database.get_entry
    _check_entry_owners = Database._check_entry_owners
    _check_line_owners = Database._check_line_owners
    _check_posting = Database._check_posting
    _entry_context = Database._entry_context
    _missing_parties = Database._missing_parties
    _next_entry_number = Database._next_entry_number

    def __init__(self, conn):
        self.conn = conn


def _owners(conn, scope):
    rows = conn.execute("""SELECT json_extract(body,'$.kind'),json_extract(body,'$.actor')
        FROM operations WHERE json_extract(body,'$.params.entry')=?
        AND json_extract(body,'$.company')=? AND json_extract(body,'$.years[0]')=? ORDER BY seq""",
        (scope.entry, scope.company, scope.year)).fetchall()
    if not rows or rows[0][0] != "draft.create" or any(k != "draft.edit" for k, _ in rows[1:]):
        return None, None
    return rows[0][1], rows[-1][1]


def _next(conn, table):
    return conn.execute("""SELECT coalesce((SELECT seq FROM sqlite_sequence WHERE name=?),0)+1""",
                        (table,)).fetchone()[0]


@contextmanager
def _authority(conn, intent, entry, old, count):
    kind, operation = intent["kind"], intent["operation"]
    company, year = intent["company"], intent["years"][0]
    action, status = {"draft.create": ("INSERT", "draft"), "draft.edit": ("UPDATE", "draft"),
                      "draft.delete": ("DELETE", "draft"), "entry.validate": ("UPDATE", "validated")}[kind]
    identity = journal_schema.scope(conn)
    check(identity == (intent["installation"], intent["lineage"], intent["generation"]))
    check(conn.in_transaction and conn.row_factory is None and intent["actor"] and intent["session"])
    check(conn.execute("PRAGMA foreign_keys").fetchone() == (1,)
          and conn.execute("PRAGMA recursive_triggers").fetchone() == (1,))

    def allowed(table, change, c, y, key, value):
        if table == "audit_meta":
            return (key, value) in ((None, operation), (operation, operation), (operation, None))
        if table == "audit_log":
            return (c, y, value) == (company, year, operation)
        if table == "entries":
            return (change, c, y, key, value) == (action, company, year, -1 if action == "INSERT" else entry, status)
        if table == "entry_lines" and key == entry:
            return (change == "DELETE" and value in old or change == "INSERT" and 1 <= value <= count)
        return False

    conn.set_authorizer(audit.authorize)
    conn.create_function("journal_gate", 6, allowed)
    conn.create_function("journal_link", 3, lambda *row: row == (operation, *identity[1:]))
    try:
        check(conn.execute("UPDATE audit_meta SET operation_id=? WHERE operation_id IS NULL", (operation,)).rowcount == 1)
        conn.row_factory = sqlite3.Row
        yield _Books(conn)
        check(conn.execute("UPDATE audit_meta SET operation_id=NULL WHERE operation_id=? AND writing=0",
                           (operation,)).rowcount == 1)
    finally:
        conn.row_factory = None
        conn.create_function("journal_gate", 6, None)
        conn.create_function("journal_link", 3, None)
        conn.set_authorizer(None)


def _expected(kind, entry, old, inserted):
    event = {"draft.create": "entry.created", "draft.edit": "entry.updated",
             "draft.delete": "entry.deleted", "entry.validate": "entry.validated"}[kind]
    return [(event, entry), *(("entry_line.deleted", i) for i in old),
            *(("entry_line.created", i) for i in inserted)]


def _execute(conn, scope, evidence, *, date=None, lines=None, reason=None):
    intent, details = evidence
    kind = intent["kind"]
    entry = _next(conn, "entries") if kind == "draft.create" else scope.entry
    old, inserted = [], []
    if kind in ("draft.edit", "draft.delete"):
        old = [i for i, in conn.execute("SELECT id FROM entry_lines WHERE entry_id=? ORDER BY id", (entry,))]
    if kind in ("draft.create", "draft.edit"):
        require(type(date) is str and type(lines) is list and 2 <= len(lines) <= 100)
        for line in lines:
            require(type(line) is dict and line.keys() <= {"account_code", "tiers_id", "debit", "credit"}
                    and type(line.get("account_code")) is str
                    and all(type(v) in (str, int, type(None)) for v in line.values()))
        prepared, _ = prepare_entry_amounts(lines)
        require(len(lines) == len(prepared))
        first = _next(conn, "entry_lines")
        inserted = list(range(first, first + len(lines)))
    if kind == "draft.delete":
        require(reason in ("correction", "duplicate", "replaced_draft"))
        details["reason"] = reason
    if kind != "draft.create":
        require(conn.execute("""SELECT 1 FROM entries e JOIN journals j ON j.id=e.journal_id
            WHERE e.id=? AND j.journal_type!='opening' AND j.code!='AN'""", (entry,)).fetchone())
    if scope.journal is not None:
        require(conn.execute("SELECT 1 FROM journals WHERE id=? AND journal_type!='opening' AND code!='AN'",
                             (scope.journal,)).fetchone())
    start = cutoff(conn)
    expected = _expected(kind, entry, old, inserted)
    with _authority(conn, intent, entry, old, len(inserted)) as db:
        if kind == "entry.validate":
            Database._post_draft(db, entry, company_id=scope.company, fiscal_year_id=scope.year)
        elif kind == "draft.delete":
            check(conn.execute("DELETE FROM entries WHERE id=? AND status='draft'", (entry,)).rowcount == 1)
        else:
            check(entry == Database._save_entry(db, scope.company, scope.year, scope.journal, date,
                                                "", "SCFD", lines, "draft", scope.entry))
    rows = journal_schema.effects(conn, start)
    check([(r[1], r[2]) for r in rows] == expected)
    for r in rows:
        check(r[3:] == (scope.company, scope.year, intent["operation"], intent["operation"],
                        intent["lineage"], intent["generation"]))
    details.update(entry=entry, count=len(rows), effects=digest(rows))
    return entry


class Rehearsal(Authorization):
    def create(self, token, company, year, journal, date, lines):
        scope = Scope(company, year, journal=journal)
        with self._operation(token, book=("draft.create", scope)) as (conn, _, evidence):
            return _execute(conn, scope, evidence, date=date, lines=lines)

    def edit(self, token, company, year, entry, journal, date, lines):
        scope = Scope(company, year, entry, journal=journal)
        with self._operation(token, book=("draft.edit", scope)) as (conn, _, evidence):
            return _execute(conn, scope, evidence, date=date, lines=lines)

    def delete(self, token, company, year, entry, reason):
        scope = Scope(company, year, entry)
        with self._operation(token, book=("draft.delete", scope)) as (conn, _, evidence):
            return _execute(conn, scope, evidence, reason=reason)

    def validate_entry(self, token, company, year, entry):
        scope = Scope(company, year, entry)
        with self._operation(token, book=("entry.validate", scope)) as (conn, _, evidence):
            return _execute(conn, scope, evidence)

    def trial_totals(self, token, company, year, comparison=None):
        years = [year] if comparison is None else [year, comparison]
        context = dict(company=company, years=years)
        with self._operation(token, read="trial.balance", context=context) as (conn, user):
            require(revision(conn) == JOURNAL)
            for key in years:
                _scope(conn, user, "books.statements_g50_view", Scope(company, key))
            try:
                conn.row_factory = sqlite3.Row
                engine = AccountingEngine(_Books(conn))
                return tuple(engine.get_trial_balance(company, key)["totals"] for key in years)
            finally:
                conn.row_factory = None
