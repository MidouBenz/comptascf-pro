"""Minimized SCFD projections. Raw snapshots and the privacy register stay closed."""
from datetime import date
import json

from app import event_format as fmt, journal_store
from app.authorization import Authorization, Scope, _scope, administrator, require
from app.candidate import digest
from app.candidate_schema import JOURNAL, revision
from app.context import identifier


def _project(event):
    return {k: event[k] for k in ("timestamp", "category", "kind", "actor", "source", "company", "years",
                                   "outcome", "operation", "correlation", "sequence", "digest")}


def _security(vault, scope):
    # The integrity reader checks the complete chain. Select only minimized,
    # installation-level security metadata for a global administrator.
    with journal_store._store(vault, scope) as (conn, events, _):
        cursor = conn.execute("""SELECT body FROM events
            WHERE json_extract(body,'$.category') IN ('security','administration')
            AND json_extract(body,'$.company') IS NULL ORDER BY seq""")
        return [_project(json.loads(body)) for body, in cursor]


def _company(conn, company):
    cutoff = conn.execute("SELECT audit_cutoff FROM installation_state").fetchone()[0]
    rows = []
    for seq, stamp, kind, year, actor in conn.execute("""SELECT event_id,occurred_at,event_type,
            fiscal_year_id,actor_id FROM audit_log WHERE company_id=? AND event_id<=? ORDER BY event_id""",
            (company, cutoff)):
        rows.append(dict(sequence=seq, timestamp=stamp, category="historical", kind=kind, actor=actor,
                         source="historical", company=company, years=[] if year is None else [year],
                         outcome="recorded", operation=None, correlation=None, digest=None))
    rows.extend(_project(json.loads(body)) for body, in conn.execute("""SELECT body FROM operations
        WHERE json_extract(body,'$.category')='accounting'
        AND json_extract(body,'$.company')=? ORDER BY seq""", (company,)))
    return rows


class Consultation(Authorization):
    def view(self, token, *, company=None, start="", end="", actor="", category="", outcome="", operation=""):
        context, evidence = {}, {}
        read = "journal.security" if company is None else "journal.company"
        with self._operation(token, read=read, context=context, details=evidence) as (conn, user):
            require(revision(conn) == JOURNAL)
            for day in (start, end):
                require(not day or date.fromisoformat(day).isoformat() == day)
            require(not start or not end or start <= end)
            filters = dict(actor=actor, category=category, outcome=outcome, operation=operation)
            require(all(type(v) is str and len(v) <= 32 for v in filters.values()))
            if company is None:
                administrator(conn, user, "security.history_view")
                rows = _security(self._auth._vault, self._auth._journal)
            else:
                _scope(conn, user, "audit.view", Scope(identifier(company)))
                context.update(company=company)
                rows = _company(conn, company)
            # Cutoffs and fingerprints are for the authorized subset only.
            cut = {}
            for row in rows:
                source = "historical" if row["source"] == "historical" else (
                    "operations" if company else "events")
                bounds = cut.setdefault(source, [row["sequence"], row["sequence"], None])
                bounds[1:] = [row["sequence"], row["digest"]]
            selected = [r for r in reversed(rows) if (not start or r["timestamp"][:10] >= start)
                        and (not end or r["timestamp"][:10] <= end)
                        and all(not v or r[k] == v for k, v in filters.items())]
            evidence.update(selection=digest([cut, filters, start, end]), count=len(selected))
            return dict(cut=cut, fingerprint=digest(rows), generation=self._auth._journal[2],
                        verified=True, pending=False, rows=selected)
