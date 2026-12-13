"""Read-only v7 review. Findings retain signed centimes and the exact lines to investigate."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import partial

from app import chart_policy as chart, posting_policy as policy
from app.context import AccountingValidationError, require_year, snapshot


@dataclass(frozen=True)
class Finding:
    company: int
    year: int
    reason: str
    code: str
    lines: tuple[int, ...] = ()
    centimes: int = 0
    disposition: str = "review"
    age_days: int | None = None


def inventory(db, company, year):
    with snapshot(db.conn):
        require_year(db.conn, year, company)
        accounts = {a["code"]: a for a in db.get_accounts(company)}
        finding = partial(Finding, company, year)
        findings = []
        for code, a in accounts.items():
            if code not in chart.SEED:
                findings.append(finding("local_or_unknown", code))
            if code.startswith(chart.REVIEW) or (code in chart.SEED and
                    tuple(a[k] for k in chart.FIELDS) != chart.SEED[code]):
                findings.append(finding("semantic_review", code))
            try:
                chart.validate_code(code)
                chart.inheritance(code, a["parent_code"], accounts, company)
                chart.check(a["class_num"] == int(code[0]), "err_chart_code")
            except AccountingValidationError as exc:
                findings.append(finding(str(exc), code, disposition="hold"))
        inactive = defaultdict(list)
        vouchers = defaultdict(list)
        rows = db.conn.execute("""SELECT e.id,e.status,e.reference,j.code,j.journal_type,c.source_id,
            l.id,l.account_code,l.tiers_id,l.debit_centimes-l.credit_centimes
            FROM entries e JOIN entry_lines l ON e.id=l.entry_id
            JOIN journals j ON e.journal_id=j.id AND j.company_id=e.company_id
            LEFT JOIN fiscal_closings c ON c.opening_id=e.id AND c.destination_id=e.fiscal_year_id
            WHERE e.company_id=? AND e.fiscal_year_id=? ORDER BY e.id,l.id""", (company, year))
        for entry, status, ref, journal, kind, source, line, code, party, cents in rows:
            vouchers[entry].append((line, code, party, cents))
            account = accounts.get(code)
            if not account:
                findings.append(finding("missing_account", code, (line,), cents, "hold"))
                continue
            if not account["is_active"] and status == "validated":
                inactive[code].append((line, cents))
            if party is None and (account["is_tiers_required"] or code.startswith(chart.MANDATORY)):
                findings.append(finding("missing_party", code, (line,), cents, "hold"))
            if not policy.documentary_reference(ref):
                findings.append(finding("missing_reference", code, (line,), cents))
            if (journal == "AN" or kind == "opening") and source is None:
                reason = "opening_performance" if code.startswith(("6", "7")) else "unverified_opening"
                findings.append(finding(reason, code, (line,), cents))
        for lines in vouchers.values():
            net = defaultdict(int)
            for line, code, party, amount in lines:
                net[code, party] += amount
            if not any(net.values()):
                findings.append(finding("empty_positions", lines[0][1], tuple(r[0] for r in lines)))
        for code, positions in inactive.items():
            findings.append(finding("inactive_history", code, tuple(i for i, _ in positions),
                                    sum(v for _, v in positions)))
        return tuple(findings)


def clearance(db, company, year, cutoff, *, age_days):
    """Group by scoped document, code and party. No implicit FIFO or clearance decision."""
    with snapshot(db.conn):
        fy = require_year(db.conn, year, company)
        chart.check(policy.calendar_day(cutoff) and fy["start_date"] <= cutoff <= fy["end_date"],
                    "err_date_range")
        chart.check(type(age_days) is int and age_days > 0, "err_date_range")
        db._check_entry_owners(company, year)
        items = defaultdict(list)
        finding = partial(Finding, company, year)
        findings = []
        for line, entry, day, ref, code, party, amount in db.conn.execute("""
            SELECT l.id,e.id,e.entry_date,e.reference,l.account_code,l.tiers_id,
                   l.debit_centimes-l.credit_centimes FROM entries e JOIN entry_lines l ON e.id=l.entry_id
            WHERE e.company_id=? AND e.fiscal_year_id=? AND e.status='validated' AND e.entry_date<=?
            ORDER BY e.entry_date,e.id,l.line_no""", (company, year, cutoff)):
            family = code[:2]
            if family not in ("18", "47", "58", "53"):
                continue
            if family == "53":
                key = (code, None, None)
            elif policy.documentary_reference(ref):
                key = (code, party, ref)
            else:
                age = (date.fromisoformat(cutoff) - date.fromisoformat(day)).days
                findings.append(finding("unsupported_clearance", code, (line,), amount, "hold", age))
                key = (code, party, line)  # blank references cannot cancel one another
            items[key].append((line, entry, day, amount))
        for (code, _, _), group in items.items():
            family = code[:2]
            value = sum(r[3] for r in group)
            ids = tuple(r[0] for r in group)
            age = (date.fromisoformat(cutoff) - date.fromisoformat(group[0][2])).days
            if family == "53":
                if value < 0:
                    findings.append(finding("credit_cash", code, ids, value, "review", age))
                continue
            if not value:
                if len({r[1] for r in group}) == 1:
                    findings.append(finding("unsupported_clearance", code, ids, 0, "hold", age))
                else:
                    findings.append(finding("matched_candidate", code, ids, 0, "verify", age))
                continue
            reason = {"18": "liaison", "47": "suspense", "58": "transfer"}[family]
            if family == "47" and age >= age_days:
                reason = "aged_suspense"
            disposition = "pending_close" if cutoff == fy["end_date"] else "warning"
            findings.append(finding(reason, code, ids, value, disposition, age))
        return tuple(findings)


def inverse_review(db, company, year, original, day, reason):
    """Exact source-derived proposal even when inactive. No authority to execute it."""
    with snapshot(db.conn):
        fy = require_year(db.conn, year, company)
        entry = db.get_entry(original, company_id=company, fiscal_year_id=year)
        chart.check(not fy["is_closed"] and entry["status"] == "validated" and policy.calendar_day(day)
                    and fy["start_date"] <= entry["entry_date"] <= day <= fy["end_date"]
                    and policy.meaningful(reason) and not db.reversal_link(original, company_id=company,
                                                                          fiscal_year_id=year)
                    and db.opening_entry_id(company, year) != original, "err_reversal_invalid")
        return tuple((l["id"], l["account_code"], l["tiers_id"], l["credit"], l["debit"])
                     for l in entry["lines"])
