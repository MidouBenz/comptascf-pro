"""Transaction-local accounting scope. This module makes no authorization decisions."""

from contextlib import contextmanager
from functools import wraps


class AccountingValidationError(ValueError):
    """Raised when an accounting rule or constraint is violated."""


class ContextError(AccountingValidationError):
    """A requested accounting context or resource is invalid or stale."""

    def __init__(self):
        super().__init__("err_context")


# Only legacy ID-only APIs may derive an owner. Explicit None is never an ID.
DERIVE = object()


def identifier(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ContextError()
    return value


def require_company(conn, company_id):
    row = conn.execute("SELECT * FROM companies WHERE id=?", (identifier(company_id),)).fetchone()
    if row is None:
        raise ContextError()
    return dict(row)


def require_year(conn, fiscal_year_id, company_id=DERIVE):
    sql = """SELECT y.* FROM fiscal_years y JOIN companies c ON c.id=y.company_id
             WHERE y.id=?"""
    params = [identifier(fiscal_year_id)]
    if company_id is not DERIVE:
        sql += " AND y.company_id=?"
        params.append(identifier(company_id))
    row = conn.execute(sql, params).fetchone()
    if row is None:
        raise ContextError()
    return dict(row)


def require_owner(conn, table, record_id, company_id=DERIVE):
    if table not in ("journals", "tiers"):
        raise ValueError("Unsupported master table")
    row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (identifier(record_id),)).fetchone()
    if row is None or (company_id is not DERIVE and row["company_id"] != identifier(company_id)):
        raise ContextError()
    require_company(conn, row["company_id"])
    return dict(row)


@contextmanager
def snapshot(conn):
    """Nest inside the caller's snapshot or writer without ending its transaction."""
    if conn.in_transaction:
        yield
    else:
        conn.execute("BEGIN")
        try:
            yield
        finally:
            conn.rollback()


def scoped_read(method):
    """Keep a database or engine read and its nested reads on one SQLite snapshot."""
    @wraps(method)
    def read(self, *args, **kwargs):
        with snapshot(getattr(self, "db", self).conn):
            return method(self, *args, **kwargs)
    return read
