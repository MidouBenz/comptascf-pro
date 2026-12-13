"""SCFC authorization and isolated SCFD journal service boundary."""
from contextlib import contextmanager
from dataclasses import dataclass

from app import rbac_store, journal, journal_store
from app.authentication import Denied, PendingEvidence
from app.candidate import digest, exclusive, writer
from app.candidate_schema import JOURNAL, revision
from app.context import identifier
from app.permissions import ADMIN, CATALOG, ROLES
from app.rbac_schema import RBAC
from app.schema import SchemaError


def require(condition):
    if not condition:
        raise Denied()


def template(role, permission, scope, expected="A"):
    require(type(permission) is str and permission in CATALOG and role in ROLES)
    domain, grants = CATALOG[permission]
    require(domain == scope and grants[ROLES.index(role)] == expected)


def administrator(conn, user, permission, expected="A"):
    require(conn.execute("""SELECT 1 FROM global_roles JOIN users USING(user_id)
        WHERE user_id=? AND role_key=? AND status='enrolled'""", (user, ADMIN)).fetchone())
    template(ADMIN, permission, "global", expected)


@dataclass(frozen=True)
class Scope:
    company: int
    year: int | None = None
    entry: int | None = None
    party: int | None = None
    journal: int | None = None
    account: int | None = None


def _role(conn, user, company):
    row = conn.execute("""SELECT role FROM memberships m JOIN companies c ON c.id=m.company_id
        WHERE user_id=? AND active=1 AND company_id=?""", (user, identifier(company))).fetchone()
    require(row)
    return row[0]


def _scope(conn, user, permission, scope):
    require(type(scope) is Scope)
    role = _role(conn, user, scope.company)
    domain = "company" if scope.year is None else "year"
    template(role, permission, domain)
    if scope.year is not None:
        require(conn.execute("SELECT 1 FROM fiscal_years WHERE company_id=? AND id=?",
                             (scope.company, identifier(scope.year))).fetchone())
    for table, key in (("tiers", scope.party), ("journals", scope.journal), ("accounts", scope.account)):
        if key is not None:
            require(conn.execute(f"SELECT 1 FROM {table} WHERE company_id=? AND id=?",
                                 (scope.company, identifier(key))).fetchone())
    if scope.entry is not None:
        row = conn.execute("""SELECT e.status,e.journal_id FROM entries e JOIN journals j
            ON e.journal_id=j.id AND j.company_id=e.company_id
            WHERE e.id=? AND e.company_id=? AND e.fiscal_year_id=?""",
            (identifier(scope.entry), scope.company, identifier(scope.year))).fetchone()
        require(row and (scope.journal is None or scope.journal == row[1]))
        if permission in ("draft.edit", "draft.delete", "entry.validate"):
            # Only verified SCFD commits can establish draft ownership.
            require(row[0] == "draft")
            if revision(conn) == JOURNAL:
                from app.rehearsal import _owners
                preparer, editor = _owners(conn, scope)
                require(preparer and editor)
                maker_check(permission, user, preparer, editor, supervisor=role == "Accounting_supervisor")
            elif permission == "entry.validate":
                require(role == "Accounting_supervisor")  # conditional review only
            else:
                maker_check(permission, user, None, None, supervisor=role == "Accounting_supervisor")
        if permission == "entry.reverse":
            require(row[0] == "validated")
    elif permission in ("draft.edit", "draft.delete", "entry.validate", "entry.reverse"):
        raise Denied()


def maker_check(permission, actor, preparer, editor, *, supervisor):
    """Policy for future trusted persisted attribution. Never accept UI actor facts."""
    require(actor and permission in ("draft.edit", "draft.delete", "entry.validate"))
    if permission == "entry.validate":
        require(supervisor and preparer and editor and actor not in (preparer, editor))
    else:
        require(supervisor or actor == preparer)


class Authorization:
    def __init__(self, auth):
        self._auth = auth

    @contextmanager
    def _operation(self, token, event=None, *, read=None, details=None, context=None, book=None):
        auth = self._auth
        with auth._guard:
            validated = False
            try:
                with exclusive(auth._path, auth._vault) as args:
                    with writer(auth._path) as conn:
                        actor, state = auth._read(conn, args)
                        auth._check(token, actor)
                        validated = True
                        if revision(conn) == JOURNAL:
                            if book:
                                kind, scope = book
                                require(type(scope) is Scope)
                                _scope(conn, actor.user, kind, scope)
                                with journal.mutation(args, conn, state, kind, actor=actor,
                                                      session=auth._session.reference, company=scope.company,
                                                      years=(scope.year,)) as evidence:
                                    auth._check(token, actor)
                                    _scope(conn, actor.user, kind, scope)
                                    yield conn, actor.user, evidence
                                    auth._check(token, actor)
                            elif event:
                                kind, request = event
                                with journal.mutation(args, conn, state, kind, actor=actor,
                                                      session=auth._session.reference, request=request):
                                    yield conn, actor.user
                                    auth._check(token, actor)
                                auth._emit(*event)
                            else:
                                require(read)
                                yield conn, actor.user
                                auth._check(token, actor)
                                journal_store._append(auth._vault, auth._journal, read, "released",
                                                      actor=actor.user, session=auth._session.reference,
                                                      source="session", params=details, **(context or {}))
                                auth._check(token, actor)
                            return
                        require(revision(conn) == RBAC and not book)
                        yield conn, actor.user
                        auth._check(token, actor)
                        if event:
                            expected = rbac_store._pending(conn, auth._vault)
                    if event:
                        rbac_store._confirm(args, expected, state["buckets"], state["failures"], state["attempted"])
                        auth._emit(*event)
            except journal.Pending:
                auth.pending_evidence = True
                auth._invalidate("session.revoked")
                raise PendingEvidence() from None
            except SchemaError:
                auth._invalidate("session.revoked")
                auth._emit("authorization.failed")
                raise Denied() from None
            except (Denied, ValueError, TypeError):
                attempted = book[0] if book else event[0] if event else read
                auth._emit("authorization.denied", unverified=not validated, attempted=attempted)
                raise Denied() from None
            except Exception:
                auth._invalidate("session.revoked")
                auth._emit("authorization.failed")
                raise Denied() from None

    def choices(self, token):
        """Minimized selector only. Never consult shared v7 preferences."""
        evidence = {}
        with self._operation(token, read="company.choices", details=evidence) as (conn, user):
            choices = []
            for company, name, role in conn.execute("""SELECT c.id,c.name,m.role FROM memberships m
                    JOIN companies c ON c.id=m.company_id WHERE user_id=? AND active=1 ORDER BY c.id""", (user,)):
                template(role, "company.list_select", "company")
                years = tuple(conn.execute("SELECT id,year_label FROM fiscal_years WHERE company_id=? ORDER BY id",
                                           (company,)))
                choices.append((company, name, role, years))
            evidence.update(count=len(choices), selection=digest([(c, [y for y, _ in years])
                                                               for c, _, _, years in choices]))
            return tuple(choices)

    def _evaluate(self, conn, user, permission, scope, comparison):
        _scope(conn, user, permission, scope)
        if comparison is not None:
            require(permission in ("books.statements_g50_view", "report.issue_print_reissue", "accounting.export")
                    and type(comparison) is Scope and comparison.company == scope.company)
            _scope(conn, user, permission, comparison)

    def rehearse(self, token, permission, scope, comparison=None):
        """Check template and scope only. No business result or execution capability."""
        context, details = {}, {}
        with self._operation(token, read="policy.check", details=details, context=context) as (conn, user):
            self._evaluate(conn, user, permission, scope, comparison)
            years = [scope.year] if scope.year else []
            if comparison:
                years.append(comparison.year)
            context.update(company=scope.company, years=years)
            details.update(selection=digest([permission, vars(scope), vars(comparison) if comparison else None]))
            return "conditional-only"

    def rehearse_posting(self, token, scope, status, *, imported=False):
        """Check each voucher, including a combined save/validate or batch item."""
        context, details = {}, {}
        with self._operation(token, read="posting.check", details=details, context=context) as (conn, user):
            require(type(scope) is Scope and type(imported) is bool and status in ("draft", "validated"))
            if imported:
                _scope(conn, user, "excel.preview_commit", Scope(scope.company))
            permission = "draft.create" if scope.entry is None else "draft.edit"
            _scope(conn, user, permission, scope)
            context.update(company=scope.company, years=[scope.year])
            details.update(selection=digest([permission, vars(scope), imported]))
            if status == "validated":
                # A combined save makes this actor the last editor, including
                # for imported items. No caller can supply a different maker.
                role = _role(conn, user, scope.company)
                template(role, "entry.validate", "year")
                maker_check("entry.validate", user, user, user, supervisor=role == "Accounting_supervisor")
            return "conditional-only"

    def accounting(self, token, permission, scope, comparison=None):
        with self._operation(token, read="accounting.blocked") as (conn, user):
            self._evaluate(conn, user, permission, scope, comparison)
            # No trusted preparer, period, issue, mandate or atomic journal yet.
            raise Denied()
