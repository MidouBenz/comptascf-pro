"""Read-only closing proposal and a single audited, reconciled rollover."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from app.chart_policy import historical_details
from app.backup import BackupService
from app.context import require_year
from app.database import AccountingValidationError, _atomic_write, _valid_date
from app.i18n import tr
from app.money import MAX_CENTIMES, from_centimes
from app.party_guards import missing_party
from app.schema import VERSION
from app.snapshots import verify


class ClosingError(AccountingValidationError):
    def __init__(self, key, detail=""):
        self.key = key
        self.detail = detail
        super().__init__(self.message("en"))

    def message(self, lang):
        return tr(self.key, lang).format(detail=self.detail)


@dataclass(frozen=True)
class Proposal:
    company_id: int
    company_name: str
    source_id: int
    source_label: str
    start: str
    end: str
    journal_id: int
    # Signed centimes, positive for debit. Keep annual result separate.
    balances: tuple[tuple[str, int | None, int], ...]
    result: int
    total: int
    revision: tuple[int, int]

    @property
    def label(self):
        return self.end[:4]

    @property
    def number(self):
        return f"AN-{self.label}-0001" if self.balances else ""


def next_period(end):
    """Contiguous year, also for non-January starts."""
    try:
        start = date.fromisoformat(end) + timedelta(days=1)
        # Last day before the anniversary, including Feb 28 for Feb 29 starts.
        last = date(start.year + 1, start.month, 1) + timedelta(days=start.day - 2)
        return start.isoformat(), last.isoformat()
    except (ValueError, TypeError, OverflowError):
        raise ClosingError("close_dates", end) from None


def _period(db, company, source):
    fy = require_year(db.conn, source, company)
    if fy["is_closed"] != 0 or db.conn.execute(
        "SELECT 1 FROM fiscal_closings WHERE source_id=?", (source,)
    ).fetchone():
        raise ClosingError("err_closed_year")
    start, end = next_period(fy["end_date"])
    for other in db.get_fiscal_years(company):
        first, last = other["start_date"], other["end_date"]
        _valid_date(first)
        _valid_date(last)
        if first > last:
            raise ClosingError("close_dates", other["year_label"])
        if other["year_label"] == end[:4] or (
            other["id"] != source and first <= end and last >= fy["start_date"]
        ):
            raise ClosingError("close_overlap", other["year_label"])
    return fy, start, end


def _records(conn, source):
    """Include every header and line, even those missing a master reference."""
    headers = conn.execute("SELECT * FROM entries WHERE fiscal_year_id=? ORDER BY id", (source,))
    return [(row, conn.execute("SELECT * FROM entry_lines WHERE entry_id=? ORDER BY line_no,id",
                               (row["id"],)).fetchall()) for row in headers]


def _balances(db, company, fy, records):
    accounts = {a["code"]: a for a in historical_details(db.get_accounts(company))}
    parties = {t["id"] for t in db.get_tiers(company)}
    journals = {j["id"] for j in db.get_journals(company)}
    drafts = sum(e["status"] == "draft" for e, _ in records)
    if drafts:
        raise ClosingError("close_drafts", drafts)

    net = defaultdict(int)
    result = 0
    for entry, lines in records:
        number = entry["entry_number"]
        _valid_date(entry["entry_date"])
        if (entry["status"] != "validated" or entry["company_id"] != company
                or entry["journal_id"] not in journals
                or not fy["start_date"] <= entry["entry_date"] <= fy["end_date"]):
            raise ClosingError("close_entry", number)
        debit = credit = previous = 0
        for line in lines:
            code, party = line["account_code"], line["tiers_id"]
            account = accounts.get(code)
            if (not account or not isinstance(code, str) or not code or code != code.strip()
                    or code[0] not in "1234567" or account["class_num"] != int(code[0])):
                raise ClosingError("close_account", code)
            if party is not None and party not in parties:
                raise ClosingError("close_party", f"{code} / {party}")
            d, c, index = line["debit_centimes"], line["credit_centimes"], line["line_no"]
            if (type(d) is not int or type(c) is not int or min(d, c) != 0 or max(d, c) <= 0
                    or type(index) is not int or index <= previous):
                raise ClosingError("close_entry", number)
            previous = index
            debit += d
            credit += c
            if code[0] in "12345":
                net[code, party] += d - c
            else:
                # Same net as get_tcr: all class 7 income less all class 6 expenses.
                result += c - d
        if (len(lines) < 2 or debit != credit or debit != entry["total_debit_centimes"]
                or credit != entry["total_credit_centimes"]):
            raise ClosingError("close_entry", number)

    balances = [(code, party, value) for (code, party), value in net.items() if value]
    balances.sort(key=lambda row: (row[0], row[1] is not None, row[1]))
    unresolved = [code for code, party, _ in balances if missing_party(accounts[code], party)]
    if unresolved:
        raise ClosingError("close_missing_party", ", ".join(unresolved))
    if result:
        code, side = ("120", "C") if result > 0 else ("129", "D")
        mapping = accounts.get(code)
        if (not mapping or mapping["normal_side"] != side or mapping["class_num"] != 1
                or mapping["is_tiers_required"]):
            raise ClosingError("close_account", code)
        balances.append((code, None, -result))
    total = sum(v for _, _, v in balances if v > 0)
    if sum(v for _, _, v in balances) != 0:
        raise ClosingError("err_unbalanced")
    if total > MAX_CENTIMES:
        raise ClosingError("close_limit")
    return tuple(balances), result, total


def _revision(conn):
    return conn.execute("PRAGMA data_version").fetchone()[0], conn.total_changes


def _plan(db, company, source, revision):
    fy, start, end = _period(db, company, source)
    owner = db.get_company(company)
    db._check_entry_owners(company, source)
    journal = db.conn.execute("""
        SELECT id FROM journals WHERE company_id=? AND code='AN' AND journal_type='opening'
    """, (company,)).fetchone()
    if not journal:
        raise ClosingError("close_journal")
    records = _records(db.conn, source)
    balances, result, total = _balances(db, company, fy, records)
    return Proposal(company, owner["name"], source, fy["year_label"], start, end,
                    journal[0], balances, result, total, revision), fy, records


def preflight(db, company, source):
    if db.conn.in_transaction or db.db_path == ":memory:":
        raise ClosingError("close_pending")
    with db.conn:
        db.conn.execute("BEGIN")
        plan, _, _ = _plan(db, company, source, _revision(db.conn))
        return plan


def close(db, company, source, confirmed=None):
    plan = preflight(db, company, source)
    if confirmed is not None and confirmed != plan:
        raise ClosingError("close_changed")
    # Historical preflight shows all positions. Rollover is a new posting.
    for code, _, _ in plan.balances:
        if not db.get_account(company, code)["is_active"]:
            raise ClosingError("close_account", code)
    backup = BackupService(db.db_path).pre_closing()
    if _revision(db.conn) != plan.revision:
        raise ClosingError("close_changed")
    return _commit(db, plan, backup)


def _opening(db, plan, destination):
    if not plan.balances:
        return None
    lines = []
    for i, (code, party, value) in enumerate(plan.balances):
        label = "À-nouveaux"
        if plan.result and i == len(plan.balances) - 1:
            label = "Résultat bénéficiaire" if plan.result > 0 else "Résultat déficitaire"
        lines.append(dict(account_code=code, tiers_id=party, label=f"{label} {plan.source_label}",
                          debit=from_centimes(max(value, 0)), credit=from_centimes(max(-value, 0))))
    return db._save_entry(plan.company_id, destination, plan.journal_id, plan.start, f"AN-{plan.label}",
                          f"À-nouveaux de clôture {plan.source_label}", lines, status="validated")


def _reconcile(db, plan, destination, opening):
    year = db.get_fiscal_year(destination)
    if not year or (year["company_id"], year["year_label"], year["start_date"], year["end_date"],
                    year["is_closed"]) != (plan.company_id, plan.label, plan.start, plan.end, 0):
        raise ClosingError("close_mismatch")
    actual = _records(db.conn, destination)
    if not plan.balances and not actual and opening is None:
        return []
    if len(actual) != 1:
        raise ClosingError("close_mismatch")
    entry, lines = actual[0]
    # Compare each stored dimension and side in order, a stronger test than
    # equality of account nets (opposite auxiliary balances can cancel).
    if (entry["id"] != opening or entry["company_id"] != plan.company_id
            or entry["status"] != "validated" or entry["journal_id"] != plan.journal_id
            or entry["entry_date"] != plan.start or entry["entry_number"] != plan.number
            or entry["reference"] != f"AN-{plan.label}"
            or entry["total_debit_centimes"] != plan.total or entry["total_credit_centimes"] != plan.total
            or [(l["line_no"], l["account_code"], l["tiers_id"], l["debit_centimes"], l["credit_centimes"])
                for l in lines] != [(i, code, party, max(v, 0), max(-v, 0))
                                    for i, (code, party, v) in enumerate(plan.balances, 1)]):
        raise ClosingError("close_mismatch")
    return [line["id"] for line in lines]


def _finish(db, plan, destination, opening, line_ids):
    conn = db.conn
    operation = conn.execute("SELECT operation_id FROM audit_meta WHERE id=1").fetchone()[0]
    db._pending_closing = (plan.source_id, destination, opening, operation)
    try:
        if conn.execute("INSERT INTO fiscal_closings VALUES(?,?,?,?)", db._pending_closing).rowcount != 1:
            raise ClosingError("close_mismatch")
    finally:
        db._pending_closing = None
    if conn.execute("UPDATE fiscal_years SET is_closed=1 WHERE id=? AND is_closed=0",
                    (plan.source_id,)).rowcount != 1:
        raise ClosingError("close_mismatch")

    expected = [("fiscal_year.created", destination, destination)]
    if opening is not None:
        expected.append(("entry.created", opening, destination))
        expected.extend(("entry_line.created", line_id, destination) for line_id in line_ids)
        expected.append(("entry.validated", opening, destination))
    expected.append(("fiscal_year.closed", plan.source_id, plan.source_id))
    events = conn.execute("""SELECT event_type,entity_id,fiscal_year_id FROM audit_log
        WHERE operation_id=? AND company_id=? ORDER BY event_id""", (operation, plan.company_id))
    if [tuple(e) for e in events] != expected:
        raise ClosingError("close_history")


@_atomic_write
def _commit(db, preview, backup):
    # BEGIN IMMEDIATE now excludes writers. data_version changes for commits
    # by other connections, including WAL commits during backup preparation.
    if _revision(db.conn)[0] != preview.revision[0]:
        raise ClosingError("close_changed")
    plan, fy, records = _plan(db, preview.company_id, preview.source_id, preview.revision)
    if plan != preview:
        raise ClosingError("close_changed")
    destination = db._create_fiscal_year(plan.company_id, plan.label, plan.start, plan.end)
    opening = _opening(db, plan, destination)
    line_ids = _reconcile(db, plan, destination, opening)
    _finish(db, plan, destination, opening, line_ids)
    if (db.get_fiscal_year(plan.source_id) != {**fy, "is_closed": 1}
            or _records(db.conn, plan.source_id) != records):
        raise ClosingError("close_mismatch")
    if backup.kind != "pre-closing" or backup.schema != VERSION or verify(backup.path) != backup:
        raise ClosingError("close_backup")
    return destination
