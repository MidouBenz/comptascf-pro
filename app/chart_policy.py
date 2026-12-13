"""Dossier-local chart observations. No inferred historical effective date or remapping."""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re

from app.context import AccountingValidationError, ContextError, require_company, snapshot
from app.scf_seed import SCF_ACCOUNTS

REFERENCE = "SCF-03/2009-phase2a.1"
SEED = {row[0]: row for row in SCF_ACCOUNTS}
MANDATORY = tuple(code for code, row in SEED.items() if row[-1])
AVAILABLE = {"14", "19", "24", "25", "55", "56", "57", "79"}
# Phase 2A 01, named pairs missing from the seed. Never seed these implicitly.
ABSENT = {
    "17": "participation debt", "18": "liaison", "22": "concession", "29": "impairment",
    "33": "goods in progress", "34": "services in progress", "36": "recovered stock",
    "37": "outside stock", "47": "suspense", "52": "derivatives", "54": "advances/accreditives",
    "59": "impairment", "67": "extraordinary expenses", "77": "extraordinary income",
}
NAMED = frozenset(ABSENT) | {c for c in SEED if len(c) == 2}
REVIEW = ("103", "104", "106", "107", "109", "138", "269", "279", "44", "48", "498", "502", "519")
FIELDS = ("code", "label_ar", "label_fr", "label_en", "class_num", "parent_code",
          "account_type", "normal_side", "is_tiers_required")


def check(condition, reason):
    if not condition:
        raise AccountingValidationError(reason)


def validate_code(code):
    check(type(code) is str and re.fullmatch("[1-7][0-9]+", code), "err_chart_code")
    check(code[:2] in NAMED, "err_chart_review")


def check_master(code, kind, parent, flag):
    validate_code(code)
    check(type(parent) is str, "err_chart_parent")
    check(kind == "summary" or (kind == "detail" and len(code) > 2), "err_chart_review")
    if code in MANDATORY:
        check(flag != 0, "err_party_configuration")


def inheritance(code, parent, accounts, company, *, legacy_links=False):
    """Mandatory trade roots survive even a skipped intermediate node."""
    validate_code(code)
    required = code not in MANDATORY and code.startswith(MANDATORY)
    child = code
    seen = {child}
    while parent:
        if parent in seen or parent not in accounts or accounts[parent]["company_id"] != company:
            raise ContextError()
        check(child.startswith(parent) or (legacy_links and child[:2] == parent[:2]), "err_chart_parent")
        validate_code(parent)
        seen.add(parent)
        node = accounts[parent]
        required |= bool(node["is_tiers_required"])
        child, parent = parent, node["parent_code"]
    return required


def party_policy(company, code, parent, flag, accounts, *, legacy_links=False):
    required = inheritance(code, parent, accounts, company, legacy_links=legacy_links)
    if flag is None:
        flag = accounts.get(code, {}).get("is_tiers_required")
        if flag is None:
            flag = int(required or code in MANDATORY)
    check(flag in (0, 1), "err_party_flag")
    check(not required or flag, "err_party_configuration")
    return int(flag)


def eligible(account, accounts, company, *, protected=False):
    check(account and account["company_id"] == company and account["account_type"] == "detail"
          and account["is_active"] == 1, "err_account_invalid")
    code = account["code"]
    flag = party_policy(company, code, account["parent_code"], account["is_tiers_required"], accounts)
    check(len(code) > 2 and account["class_num"] == int(code[0]), "err_chart_review")
    if protected:
        # No approved local interpretation register in SCFD. Require exact seed semantics.
        check(code in SEED and not code.startswith(REVIEW), "err_chart_review")
        node = account
        while node:
            check(tuple(node[k] for k in FIELDS) == SEED.get(node["code"]), "err_chart_review")
            node = accounts.get(node["parent_code"])
    return flag


def historical_details(accounts):
    return [a for a in accounts if a["account_type"] == "detail"]


def used_codes(conn, company):
    """Include deleted drafts and their earlier revisions even after line replacement."""
    return {r[0] for r in conn.execute("""
        SELECT account_code FROM entry_lines l JOIN entries e ON e.id=l.entry_id WHERE e.company_id=?
        UNION SELECT json_extract(before_json,'$.account_code') FROM audit_log
          WHERE company_id=? AND event_type IN ('entry_line.updated','entry_line.deleted')
        UNION SELECT json_extract(after_json,'$.account_code') FROM audit_log
          WHERE company_id=? AND event_type IN ('entry_line.created','entry_line.updated')
    """, (company, company, company))}


def dependencies(conn, company, code):
    return code in used_codes(conn, company) or bool(conn.execute("""
        SELECT 1 FROM accounts WHERE company_id=? AND parent_code=?
        UNION ALL SELECT 1 FROM tiers WHERE company_id=? AND account_code=?
        UNION ALL SELECT 1 FROM journals WHERE company_id=? AND counterpart_account=?
        UNION ALL SELECT 1 FROM audit_log a JOIN import_batches b USING(operation_id)
          WHERE a.company_id=? AND a.event_type LIKE 'account.%' AND json_extract(a.after_json,'$.code')=?
        LIMIT 1""", (company, code)*4).fetchone())


def check_change(conn, old, proposed):
    if not old:
        return
    company, code = old["company_id"], old["code"]
    changed = {key for key in (*FIELDS, "is_active") if proposed[key] != old[key]}
    if not changed:
        return
    used = used_codes(conn, company)
    check(code not in used, "err_chart_used")
    # Changing a grouping node can reinterpret descendants even without lines on that node.
    if used:
        parents = dict(conn.execute("SELECT code,parent_code FROM accounts WHERE company_id=?", (company,)))
        for child in used:
            seen = set()
            while child in parents and child not in seen:
                seen.add(child)
                child = parents[child]
                check(child != code, "err_chart_used")
    if "is_active" in changed and not proposed["is_active"]:
        check(not dependencies(conn, company, code), "err_chart_used")
    if "is_tiers_required" in changed and proposed["is_tiers_required"]:
        check(not conn.execute("""SELECT 1 FROM accounts WHERE company_id=? AND parent_code=?
            AND is_tiers_required=0""", (company, code)).fetchone(), "err_party_configuration")


def revision(conn, company):
    require_company(conn, company)
    return conn.execute("""SELECT coalesce(max(event_id),0) FROM audit_log
        WHERE company_id=? AND event_type LIKE 'account.%'""", (company,)).fetchone()[0]


@dataclass(frozen=True)
class Observation:
    company: int
    account: int
    event: int
    operation: str | None
    before: str | None
    after: str | None


def history(conn, company, account):
    """Exact snapshots, including deletion. Missing pre-audit facts stay unknown."""
    with snapshot(conn):
        require_company(conn, company)
        return tuple(Observation(*row) for row in conn.execute("""SELECT company_id,entity_id,event_id,
            operation_id,before_json,after_json FROM audit_log WHERE company_id=? AND entity_id=?
            AND event_type LIKE 'account.%' ORDER BY event_id""", (company, account)))


@dataclass(frozen=True)
class Version:
    """Review-only dated dossier projection, never an authorization token."""
    company: int
    start: date
    end: date
    revision: int
    rows: tuple
    origin_operation: str | None
    reference: str = REFERENCE

    @property
    def key(self):
        encoded = json.dumps([self.reference, self.company, self.origin_operation,
                              self.start.isoformat(), self.end.isoformat(),
                              self.revision, self.rows], separators=(",", ":"))
        return sha256(encoded.encode()).hexdigest()

    def resolve(self, company, key, day, code):
        check(company == self.company and key == self.key and self.start <= day <= self.end,
              "err_chart_stale")
        return next((row for row in self.rows if row[1] == code), None)

    def compare(self, successor):
        check(self.company == successor.company and self.origin_operation == successor.origin_operation
              and self.end < successor.start, "err_chart_stale")
        prior = {row[1]: row for row in self.rows}
        # Includes same-code replacement, label, parent, class, side and policy changes.
        return tuple(r[1] for r in successor.rows if r[1] in prior and r[:-1] != prior[r[1]][:-1])


def observe(db, company, start, end):
    check(type(start) is date and type(end) is date and start <= end, "err_chart_stale")
    with snapshot(db.conn):
        rows = tuple(tuple(a[k] for k in ("id", *FIELDS, "is_active")) for a in db.get_accounts(company))
        origin = db.conn.execute("""SELECT operation_id FROM audit_log WHERE company_id=?
            AND event_type='company.created' ORDER BY event_id LIMIT 1""", (company,)).fetchone()
        return Version(company, start, end, revision(db.conn, company), rows, origin[0] if origin else None)
