"""Prospective voucher rules and source locators. No posting or approval capability."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import re
import unicodedata

from app.chart_policy import check
from app.context import require_year, snapshot
from app.money import to_centimes


def meaningful(value, limit=160):
    return (type(value) is str and 0 < len(value) <= limit and value == value.strip()
            and any(ch.isalnum() for ch in value)
            and not any(unicodedata.category(ch).startswith("C") for ch in value))


def documentary_reference(value):
    """Reject known generated markers without changing the stored document identity."""
    if not meaningful(value, 171):  # up to 160 characters after the protected date prefix
        return False
    normalized = unicodedata.normalize("NFKC", value).casefold()
    day, separator, suffix = normalized.partition(" ")
    if separator and calendar_day(day):
        normalized = suffix.strip()
    token = "".join(ch for ch in normalized if ch.isalnum())
    return (bool(token) and token not in {"imp001", "copy", "placeholder", "na", "none", "null"}
            and not normalized.endswith("-copy"))


def final_validation(journal, reference, lines):
    """Shared prospective rule. Call only after resolving company and line ownership."""
    check(documentary_reference(reference), "err_document_reference")
    positions(journal, lines)


def calendar_day(value):
    try:
        return type(value) is str and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


@dataclass(frozen=True)
class Source:
    category: str
    reference: str
    document_date: str
    source_id: str
    origin: str | None = None
    batch: str | None = None
    rows: tuple[int, ...] = ()
    sha256: str | None = None
    original: int | None = None
    operation: str | None = None

    def validate(self):
        check(self.category in ("voucher", "import", "reversal", "initial", "rollover", "correction"),
              "err_source")
        check(calendar_day(self.document_date) and meaningful(self.reference)
              and documentary_reference(self.reference)
              and meaningful(self.source_id),
              "err_source")
        check(self.origin is None or meaningful(self.origin), "err_source")
        check(self.sha256 is None or (type(self.sha256) is str and re.fullmatch("[a-f0-9]{64}", self.sha256)), "err_source")
        check(self.operation is None or meaningful(self.operation), "err_source")
        if self.category == "import":
            check(meaningful(self.batch) and self.rows and all(type(n) is int and n >= 2 for n in self.rows)
                  and len(set(self.rows)) == len(self.rows), "err_source")
        else:
            check(self.batch is None and not self.rows, "err_source")
        if self.category in ("correction", "reversal", "rollover"):
            check(type(self.original) is int and self.original > 0, "err_source")
        else:
            check(self.original is None, "err_source")


def locator(day, reference):
    """SCFD supports only ordinary dated references. The locator is the document ID."""
    if day == reference == "":
        return ""  # unfinished draft
    Source("voucher", reference, day, reference).validate()
    return f"{day} {reference}"


def verify_locator(value, description):
    day, _, reference = value.partition(" ")
    check(value and locator(day, reference) == value and meaningful(description, 240), "err_source")


def is_opening(journal):
    return journal["journal_type"] == "opening" or journal["code"].strip().upper() == "AN"


def positions(journal, lines):
    """Net individual positions in Python integers. Retain every original line."""
    net = defaultdict(int)
    for line in lines:
        code = line["account_code"]
        debit, credit = to_centimes(line.get("debit", 0)), to_centimes(line.get("credit", 0))
        check(min(debit, credit) == 0 and max(debit, credit) > 0, "err_invalid_posting")
        if is_opening(journal):
            check(code[0] not in "67", "err_opening_performance")
        net[code, line.get("tiers_id")] += debit - credit
    check(sum(net.values()) == 0, "err_unbalanced")
    check(any(net.values()), "err_empty_positions")


def opening_origin(journal, year, day, lines, source):
    """Check proposed facts only. Corrections cannot execute without a reviewed workflow."""
    check(type(source) is Source and is_opening(journal) and journal["company_id"] == year["company_id"]
          and year["is_closed"] == 0 and day == year["start_date"], "err_opening_origin")
    source.validate()
    check(source.category in ("initial", "rollover"), "err_opening_origin")
    positions(journal, lines)


def trace(db, company, year, *, entry=None, reference=None):
    """Find matching immutable accounting images in either direction, including deleted drafts."""
    with snapshot(db.conn):
        require_year(db.conn, year, company)
        check((entry is None) != (reference is None), "err_source")
        return [dict(row) for row in db.conn.execute("""
            SELECT a.event_id,a.entity_id AS entry_id,a.operation_id,a.event_type,
              json_extract(coalesce(a.after_json,a.before_json),'$.reference') AS locator,
              v.operation_id AS batch,b.file_sha256,v.fingerprint,r.original_entry_id,
              r.reversal_entry_id,c.source_id AS rollover_year
            FROM audit_log a
            LEFT JOIN import_vouchers v ON v.company_id=a.company_id AND v.fiscal_year_id=a.fiscal_year_id
              AND v.entry_id=a.entity_id
            LEFT JOIN import_batches b ON b.operation_id=v.operation_id
            LEFT JOIN entry_reversals r ON a.entity_id IN (r.original_entry_id,r.reversal_entry_id)
            LEFT JOIN fiscal_closings c ON c.opening_id=a.entity_id AND c.destination_id=a.fiscal_year_id
            WHERE a.company_id=? AND a.fiscal_year_id=? AND a.event_type IN
              ('entry.created','entry.updated','entry.validated','entry.deleted')
              AND (a.entity_id=? OR locator=?) ORDER BY a.event_id""", (company, year, entry, reference))]
