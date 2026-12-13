"""Company-scoped Excel preflight and the single writer for a complete batch."""

from dataclasses import dataclass
from hashlib import sha256
import json
import sqlite3
from unicodedata import normalize

from app import chart_policy as chart, posting_policy
from app.context import AccountingValidationError, require_company, require_year, scoped_read
from app.database import LinePartyError, _atomic_write
from app.excel_rows import ExcelError
from app.import_history import consistent_history
from app.money import to_centimes
from app.party_guards import missing_party


@dataclass(frozen=True)
class Bindings:
    company: dict
    year: dict | None
    records: list
    chart_revision: int


def _canonical(value):
    return normalize("NFC", " ".join((value or "").split()))


def fingerprint(voucher):
    # Sort whole lines, retaining multiplicity. An ID groups lines in one file
    # but never authorizes reimport by changing the ID, status or line order.
    lines = sorted((line["account_code"], (line["tiers_code"] or "").upper(),
                    _canonical(line["label"]), to_centimes(line["debit"]), to_centimes(line["credit"]))
                   for line in voucher["lines"])
    fields = (voucher["journal_code"].upper(), voucher["entry_date"], _canonical(voucher["reference"]),
              _canonical(voucher["description"]), lines)
    return sha256(json.dumps(fields, separators=(",", ":")).encode()).hexdigest()


def _by_code(records):
    lookup = {}
    for record in records:
        code = record["code"].upper()
        lookup[code] = None if code in lookup else record
    return lookup


def _entries(db, company, year, rows, digest, accounts, status):
    scope = (company, year["id"])
    if db.conn.execute("""SELECT 1 FROM import_batches
            WHERE company_id=? AND fiscal_year_id=? AND file_sha256=?""", (*scope, digest)).fetchone():
        raise ExcelError("excel_repeat")
    journals = _by_code(db.get_journals(company))
    tiers = _by_code(db.get_tiers(company))
    rollover = db.conn.execute("SELECT 1 FROM fiscal_closings WHERE destination_id=?", (year["id"],)).fetchone()
    seen = set()
    records = []
    for n, v in rows:
        journal = journals.get(v["journal_code"])
        if not journal:
            raise ExcelError("excel_journal", v["journal_code"], n)
        if not year["start_date"] <= v["entry_date"] <= year["end_date"]:
            raise ExcelError("err_date_range", v["entry_date"], n)
        if rollover and (journal["journal_type"] == "opening" or journal["code"] == "AN"
                         or v["reference"] == "AN-" + year["year_label"]):
            raise ExcelError("err_duplicate_opening", v["reference"], n)
        lines = []
        for line in v["lines"]:
            account = accounts.get(line["account_code"])
            if not account or account["account_type"] != "detail" or account["is_active"] != 1:
                raise ExcelError("err_account_invalid", line["account_code"], line["row"])
            try:
                chart.eligible(account, accounts, company)
            except AccountingValidationError as exc:
                raise ExcelError(str(exc), line["account_code"], line["row"]) from exc
            code = line["tiers_code"]
            party = tiers.get(code)
            if code and not party:
                raise ExcelError("excel_tiers", f"{code} / {line['account_code']}", line["row"])
            party_id = party["id"] if code else None
            if missing_party(account, party_id):
                raise ExcelError("err_party_required", line["account_code"], line["row"])
            lines.append({**line, "tiers_id": party_id})
        if status == "validated" or posting_policy.is_opening(journal):
            try:
                if status == "validated":
                    posting_policy.final_validation(journal, v["reference"], lines)
                else:
                    posting_policy.positions(journal, lines)
            except AccountingValidationError as exc:
                raise ExcelError(str(exc), row=n) from exc
        identity = fingerprint(v)
        if identity in seen or db.conn.execute("""SELECT 1 FROM import_vouchers
                WHERE company_id=? AND fiscal_year_id=? AND fingerprint=?""", (*scope, identity)).fetchone():
            raise ExcelError("excel_duplicate", v["reference"], n)
        seen.add(identity)
        records.append((identity, journal["id"], lines))

    # Also flag matching live records (manual, pre-v6, or edited drafts).
    # Narrow candidates by date and journal, never by totals alone.
    candidates = {(v["entry_date"], journal, _canonical(v["reference"]))
                  for (_, v), (_, journal, _) in zip(rows, records, strict=True)}
    for entry in db.conn.execute("""SELECT id,entry_date,journal_id,reference FROM entries
            WHERE company_id=? AND fiscal_year_id=?""", scope):
        if (entry["entry_date"], entry["journal_id"], _canonical(entry["reference"])) in candidates:
            if fingerprint(db.get_entry(entry["id"], company_id=company, fiscal_year_id=year["id"])) in seen:
                raise ExcelError("excel_conflict", f"#{entry['id']} {entry['reference']}")
    return records


def _masters(db, mode, company, rows, accounts):
    current = accounts if mode == "accounts" else _by_code(db.get_tiers(company))
    parents = {code: a["parent_code"] for code, a in accounts.items()}
    if mode == "accounts":
        parents.update({item["code"]: item["parent_code"] for _, item in rows})
    seen = set()
    prior = []
    for n, item in rows:
        code = item["code"]
        old = current.get(code)
        if code in seen or (code in current and (not old or old["code"] != code)):
            raise ExcelError("excel_master_duplicate", code, n)
        seen.add(code)
        prior.append(old)
        if mode == "tiers":
            linked = accounts.get(item["account_code"])
            if not linked or linked["account_type"] != "detail" or linked["is_active"] != 1:
                raise ExcelError("err_account_invalid", item["account_code"], n)
            continue
        path = {code}
        parent = parents[code]
        while parent:
            if parent in path or parent not in parents:
                raise ExcelError("excel_parent", parent, n)
            path.add(parent)
            parent = parents[parent]
        if old:
            if item["is_tiers_required"] is None:
                item["is_tiers_required"] = old["is_tiers_required"]
            usage, missing = db.conn.execute("""
                SELECT max(y.is_closed=1 OR c.opening_id IS NOT NULL), max(l.tiers_id IS NULL)
                FROM entry_lines l
                JOIN entries e ON e.id=l.entry_id JOIN fiscal_years y ON y.id=e.fiscal_year_id
                LEFT JOIN fiscal_closings c ON c.opening_id=e.id
                WHERE e.company_id=? AND l.account_code=?""", (company, code)).fetchone()
            if (item["is_tiers_required"] != old["is_tiers_required"] and usage is not None
                    and (usage or missing or not item["is_tiers_required"])):
                raise ExcelError("err_party_configuration", code, n)
            if usage is not None and item["account_type"] == "summary":
                raise ExcelError("err_account_invalid", code, n)
            if usage and (old["class_num"] != int(code[0]) or old["is_active"] != 1
                          or old["normal_side"] != item["normal_side"] or old["account_type"] != item["account_type"]):
                raise ExcelError("err_closed_year", code, n)
    if mode == "accounts":
        prospective = projected_accounts(company, accounts, rows)
        for (n, item), old in zip(rows, prior, strict=True):
            code = item["code"]
            try:
                chart.check_master(code, item["account_type"], item["parent_code"], item["is_tiers_required"])
                if item["parent_code"] and not code.startswith(item["parent_code"]):
                    # Preserve v7 intra-file aliases only. Posting never accepts these links.
                    chart.check(item["parent_code"] in seen, "err_chart_parent")
                flag = chart.party_policy(company, code, item["parent_code"], item["is_tiers_required"],
                                          prospective, legacy_links=True)
                item["is_tiers_required"] = flag
                prospective[code]["is_tiers_required"] = flag
                chart.check_change(db.conn, old, prospective[code])
            except AccountingValidationError as exc:
                raise ExcelError(str(exc), code, n) from exc
    return prior


def projected_accounts(company, accounts, rows):
    result = accounts.copy()
    for _, item in rows:
        code = item["code"]
        proposed = dict(item, company_id=company, class_num=int(code[0]), is_active=1)
        if item["is_tiers_required"] is None and code in accounts:
            proposed["is_tiers_required"] = accounts[code]["is_tiers_required"]
        result[code] = proposed
    return result


@scoped_read
def import_scope(db, mode, company_id, fiscal_year_id):
    if mode not in ("entries", "accounts", "tiers"):
        raise ExcelError("excel_invalid", "mode")
    company = require_company(db.conn, company_id)
    year = None
    if mode == "entries" or fiscal_year_id is not None:
        year = require_year(db.conn, fiscal_year_id, company_id)
    return company, year


@scoped_read
def validate_batch(db, mode, company_id, fiscal_year_id, status, digest, rows):
    company, year = import_scope(db, mode, company_id, fiscal_year_id)
    accounts = {a["code"]: a for a in db.get_accounts(company_id)}
    if mode == "entries":
        if year["is_closed"]:
            raise ExcelError("err_closed_year")
        if status not in ("draft", "validated"):
            raise ExcelError("excel_invalid", f"status = {status}")
        records = _entries(db, company_id, year, rows, digest, accounts, status)
    else:
        records = _masters(db, mode, company_id, rows, accounts)
    return Bindings(company, year, records, chart.revision(db.conn, company_id))


@_atomic_write
def commit_batch(db, plan):
    """BEGIN IMMEDIATE and one audit token cover revalidation through history persistence."""
    confirmed = db._import_previews.get(plan.token)
    if confirmed != plan:
        raise ExcelError("excel_changed")
    # Use the private copy throughout the writer, never caller-owned mutable rows.
    plan = confirmed
    context = validate_batch(db, plan.mode, plan.company_id, plan.fiscal_year_id, plan.status,
                             plan.file_sha256, plan.rows)
    if context != plan.context:
        raise ExcelError("excel_changed")
    operation = db.conn.execute("SELECT operation_id FROM audit_meta WHERE id=1").fetchone()[0]
    year = plan.fiscal_year_id if plan.mode == "entries" else None
    vouchers = []
    if plan.mode == "accounts":
        accounts = {a["code"]: a for a in db.get_accounts(plan.company_id)}
        projected = projected_accounts(plan.company_id, accounts, plan.rows)
    for (n, item), resolved in zip(plan.rows, context.records, strict=True):
        try:
            if plan.mode == "accounts":
                db._upsert_account(plan.company_id, **item, batch_accounts=projected)
            elif plan.mode == "tiers":
                db._upsert_tiers(plan.company_id, **item)
            else:
                identity, journal, lines = resolved
                entry = db._save_entry(plan.company_id, year, journal, item["entry_date"],
                                       item["reference"], item["description"], lines, plan.status)
                vouchers.append((operation, plan.company_id, year, entry, identity))
        except LinePartyError as exc:
            raise ExcelError(exc.key, exc.code, item["lines"][exc.line - 1]["row"]) from exc
        except (AccountingValidationError, sqlite3.IntegrityError) as exc:
            raise ExcelError("excel_failed", str(exc), n) from exc
    saved = db.conn.execute("""INSERT INTO import_batches
        (operation_id,company_id,fiscal_year_id,import_type,file_sha256,record_count) VALUES(?,?,?,?,?,?)""",
        (operation, plan.company_id, year, plan.mode, plan.file_sha256, len(plan.rows)))
    if saved.rowcount != 1:
        raise ExcelError("excel_history")
    db.conn.executemany("""INSERT INTO import_vouchers
        (operation_id,company_id,fiscal_year_id,entry_id,fingerprint) VALUES(?,?,?,?,?)""", vouchers)
    if vouchers:
        expected = {"entry.created": len(vouchers),
                    "entry_line.created": sum(len(v["lines"]) for _, v in plan.rows)}
        if plan.status == "validated":
            expected["entry.validated"] = len(vouchers)
        audited = dict(db.conn.execute("""SELECT event_type,count(*) FROM audit_log
            WHERE operation_id=? AND company_id=? AND fiscal_year_id=? GROUP BY event_type""",
            (operation, plan.company_id, year)))
        if audited != expected:
            raise ExcelError("excel_history")
    if not consistent_history(db.conn, operation):
        raise ExcelError("excel_history")
