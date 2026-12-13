"""Excel (.xlsx) template generation and import utilities for Accounts, Tiers, and Journal Entries."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha256
from math import gcd
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app import chart_policy as chart
from app.context import AccountingValidationError, ContextError, identifier, snapshot
from app.database import Database, prepare_entry_amounts
from app.excel_rows import ExcelError, calendar_date, norm, read_rows, text
from app.import_batches import Bindings, commit_batch, fingerprint, import_scope, validate_batch
from app.money import ZERO, exact_calculation, parse_amount_cell


def _write_template(filepath: str | Path, sheet_name: str, headers: list[str], sample_rows: list[list[object]]) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font = hdr_font
        cell.fill = hdr_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[cell.column_letter].width = max(len(h) + 6, 16)
    ws.row_dimensions[1].height = 24
    for r_idx, row in enumerate(sample_rows, start=2):
        for c_idx, val in enumerate(row, start=1):
            ws.cell(row=r_idx, column=c_idx, value=val)
    out = Path(filepath)
    wb.save(out)
    return out


# ==============================================================================
# 1. PLAN COMPTABLE (ACCOUNTS)
# ==============================================================================
ACCOUNT_ALIASES: dict[str, set[str]] = {
    "code": {"code", "account code", "n° compte", "no compte", "numero", "numéro", "رقم الحساب", "الحساب"},
    "label_ar": {"label ar", "libelle ar", "libellé (ar)", "libelle (ar)", "التسمية بالعربية", "العربية"},
    "label_fr": {"label fr", "libelle fr", "libellé (fr)", "libelle (fr)", "libelle", "libellé", "التسمية بالفرنسية", "الفرنسية"},
    "label_en": {"label en", "libelle en", "libellé (en)", "label", "التسمية بالإنجليزية", "الإنجليزية"},
    "account_type": {"account type", "type", "النوع"},
    "normal_side": {"normal side", "sens", "sens normal", "الطبيعة"},
    "parent_code": {"parent code", "parent", "الحساب الأب", "collectif"},
    "is_tiers_required": {"tiers required", "tiers", "auxiliaire", "يتطلب متعامل"},
}


def generate_accounts_template(filepath: str | Path) -> Path:
    headers = ["code", "label_ar", "label_fr", "label_en", "account_type", "normal_side", "parent_code", "is_tiers_required"]
    samples = [
        ["401001", "مورد الخدمات - سونلغاز", "Fournisseur SONELGAZ", "Supplier SONELGAZ", "detail", "C", "401", 1],
        ["401002", "مورد الاتصالات - اتصالات الجزائر", "Fournisseur Algérie Télécom", "Supplier Algérie Télécom", "detail", "C", "401", 1],
        ["5121", "بنك BNA الحساب الجاري", "Banque BNA Compte Courant", "BNA Bank Current Account", "detail", "D", "512", 0],
    ]
    return _write_template(filepath, "Plan_Comptable", headers, samples)


def _choice(value, choices, default, field, row):
    if not text(value):
        return default
    for key, aliases in choices.items():
        if norm(value) in aliases:
            return key
    raise ExcelError("excel_invalid", f"{field} = {value}", row)


def _accounts(source):
    rows = []
    for n, data in read_rows(source, ACCOUNT_ALIASES, ["code"]):
        code = text(data["code"])
        if code != data["code"] or (data.get("parent_code") and data["parent_code"] != text(data["parent_code"])):
            raise ExcelError("excel_invalid", "code / parent", n)
        try:
            chart.validate_code(code)
        except AccountingValidationError as exc:
            raise ExcelError(str(exc), "code", n) from exc
        ar, fr, en = (text(data.get("label_" + lang)) for lang in ("ar", "fr", "en"))
        if not (ar or fr or en):
            raise ExcelError("excel_missing", "label_ar / label_fr / label_en", n)
        kind = _choice(data.get("account_type"), {
            "summary": ("summary", "تجميعي", "collectif", "regroupement"),
            "detail": ("detail", "détail", "تفصيلي"),
        }, "detail", "account_type", n)
        credit = code[0] in ("1", "7") or code.startswith(("28", "29", "39", "40", "42", "43", "44", "49"))
        side = _choice(data.get("normal_side"), {
            "C": ("c", "credit", "crédit", "crediteur", "créditeur", "دائن"),
            "D": ("d", "debit", "débit", "debiteur", "débiteur", "مدين"),
        }, "C" if credit else "D", "normal_side", n)
        tiers = _choice(data.get("is_tiers_required"), {
            1: ("1", "true", "yes", "oui", "نعم"), 0: ("0", "false", "no", "non", "لا"),
        }, None, "is_tiers_required", n)
        rows.append((n, dict(code=code, label_ar=ar or fr or en, label_fr=fr or ar or en,
                             label_en=en or fr or ar, account_type=kind, normal_side=side,
                             parent_code=text(data.get("parent_code")), is_tiers_required=tiers)))
    return rows


# ==============================================================================
# 2. TIERS (CLIENTS / SUPPLIERS)
# ==============================================================================
TIERS_ALIASES: dict[str, set[str]] = {
    "code": {"code", "tiers code", "code tiers", "رمز المتعامل"},
    "name": {"name", "tiers name", "raison sociale", "nom", "nom / raison sociale", "الاسم", "الاسم / المؤسسة"},
    "tiers_type": {"tiers type", "type", "categorie", "catégorie", "النوع"},
    "account_code": {"account code", "linked account", "compte", "compte rattache", "compte rattaché", "الحساب المرتبط"},
    "nif": {"nif", "الرقم الجبائي", "الرقم الجبائي (nif)"},
    "rc": {"rc", "registre commerce", "السجل التجاري", "السجل التجاري (rc)"},
    "phone": {"phone", "telephone", "téléphone", "الهاتف"},
    "address": {"address", "adresse", "العنوان"},
}


def generate_tiers_template(filepath: str | Path) -> Path:
    headers = ["code", "name", "tiers_type", "account_code", "nif", "rc", "phone", "address"]
    samples = [
        ["F-SONELGAZ", "SONELGAZ Distribution", "supplier", "401", "000116000778899", "16/00-778899B01", "021 80 00 00", "Alger"],
        ["C-010", "SARL El Baraka", "client", "411", "002116000112233", "16/00-112233B21", "023 11 22 33", "Blida"],
    ]
    return _write_template(filepath, "Tiers", headers, samples)


def _tiers(source):
    rows = []
    for n, data in read_rows(source, TIERS_ALIASES, ["code", "name", "account_code"]):
        item = {field: text(data.get(field)) for field in TIERS_ALIASES}
        item["code"] = item["code"].upper()
        for field in ("code", "name", "account_code"):
            if not item[field]:
                raise ExcelError("excel_missing", field, n)
        item["tiers_type"] = _choice(item["tiers_type"], {
            "client": ("client", "customer", "زبون", "عميل"),
            "supplier": ("supplier", "fournisseur", "مورد"),
            "employee": ("employee", "salarie", "salarié", "أجير"),
            "other": ("other", "autre", "آخر"),
        }, "client", "tiers_type", n)
        rows.append((n, item))
    return rows


# ==============================================================================
# 3. JOURNAL ENTRIES & OPENING BALANCES (AN / ECRITURES)
# ==============================================================================
ENTRY_ALIASES: dict[str, set[str]] = {
    "voucher_id": {"voucher id", "id pièce", "معرف القيد"},
    "journal_code": {"journal code", "journal", "code journal", "اليومية", "رمز اليومية"},
    "entry_date": {"entry date", "date", "التاريخ"},
    "reference": {"reference", "référence", "ref", "piece", "pièce", "المرجع", "المرجع / الفاتورة"},
    "description": {"description", "libelle piece", "libellé pièce", "البيان العام"},
    "account_code": {"account code", "account", "compte", "n° compte", "رقم الحساب", "الحساب"},
    "tiers_code": {"tiers code", "tiers", "code tiers", "المتعامل", "رمز المتعامل"},
    "label": {"label", "memo", "line memo", "libelle", "libellé", "libellé ligne", "البيان"},
    "debit": {"debit", "débit", "مدين"},
    "credit": {"credit", "crédit", "دائن"},
}


def generate_entries_template(filepath: str | Path) -> Path:
    headers = ["journal_code", "entry_date", "reference", "description", "account_code", "tiers_code", "label", "debit", "credit", "voucher_id"]
    samples = [
        ["AC", "2026-04-10", "FT-SONELGAZ-04", "Facture Electricité SONELGAZ", "607", "", "Consommation électricité", 20000.00, 0.00],
        ["AC", "2026-04-10", "FT-SONELGAZ-04", "Facture Electricité SONELGAZ", "44566", "", "TVA déductible 19%", 3800.00, 0.00],
        ["AC", "2026-04-10", "FT-SONELGAZ-04", "Facture Electricité SONELGAZ", "401", "F003", "SONELGAZ TTC", 0.00, 23800.00],
    ]
    return _write_template(filepath, "Ecritures", headers, samples)


@exact_calculation()
def _entries(source, default_journal, default_date, *, recorded_reference=""):
    groups = {}
    explicit = {}
    last_key = None
    for n, data in read_rows(source, ENTRY_ALIASES, ["account_code", "debit", "credit"]):
        code = text(data["account_code"])
        journal = (text(data.get("journal_code")) or text(default_journal)).upper()
        if not code or not journal:
            raise ExcelError("excel_missing", "account_code" if not code else "journal_code", n)
        raw_date = data.get("entry_date")
        day = calendar_date(raw_date if text(raw_date) else default_date, n)
        if code != data["account_code"]:
            raise ExcelError("err_chart_code", row=n)
        # Only the read-only trace can supply a reference from an original audit image.
        ref = text(data.get("reference", recorded_reference))
        desc = text(data.get("description", f"Import {ref}"))
        voucher_id = text(data.get("voucher_id"))
        header = (journal, day, ref)
        if explicit.setdefault(header, bool(voucher_id)) != bool(voucher_id):
            raise ExcelError("excel_group", ref, n)
        key = (voucher_id,) if voucher_id else header
        if key not in groups:
            groups[key] = (n, dict(journal_code=journal, entry_date=day, reference=ref,
                                   description=desc, voucher_id=voucher_id,
                                   lines=[], total_debit=ZERO, total_credit=ZERO))
        _, voucher = groups[key]
        if voucher["lines"]:
            original = (voucher["journal_code"], voucher["entry_date"], voucher["reference"])
            if (original != header or voucher["description"] != desc or
                    (not voucher_id and (last_key != key or voucher["total_debit"] == voucher["total_credit"]))):
                raise ExcelError("excel_group", voucher_id or ref, n)
        last_key = key
        try:
            debit, credit = (parse_amount_cell(data[field]) for field in ("debit", "credit"))
        except ValueError as exc:
            raise ExcelError("excel_amount", str(exc), n) from exc
        if bool(debit) == bool(credit):
            raise ExcelError("excel_side", row=n)
        voucher["lines"].append(dict(row=n, account_code=code, tiers_code=text(data.get("tiers_code")).upper(),
                                     label=text(data.get("label")) or desc, debit=debit, credit=credit))
        voucher["total_debit"] += debit
        voucher["total_credit"] += credit

    for n, voucher in groups.values():
        if voucher["total_debit"] != voucher["total_credit"]:
            raise ExcelError("excel_balance", f"{voucher['reference']} ({voucher['total_debit']} / "
                             f"{voucher['total_credit']})", n)
        lines = voucher["lines"]
        try:
            prepare_entry_amounts(lines)
        except ValueError as exc:
            raise ExcelError("excel_amount", str(exc), n) from exc
        # Only infer ambiguous boundaries when the workbook supplies no voucher ID.
        if not voucher["voucher_id"]:
            counts = Counter((line["account_code"], line["tiers_code"], line["label"],
                              line["debit"], line["credit"]) for line in lines)
            debits = {line["debit"] for line in lines if line["debit"]}
            credits = {line["credit"] for line in lines if line["credit"]}
            if gcd(*counts.values()) > 1 or (len(lines) > 2 and debits & credits):
                raise ExcelError("excel_group", voucher["reference"], n)
    return list(groups.values())


def _parse(filepath, parser, *args):
    try:
        return [item for _, item in parser(Path(filepath).read_bytes(), *args)], []
    except (OSError, ValueError) as exc:
        return [], [str(exc)]


def parse_accounts_excel(filepath: str | Path):
    return _parse(filepath, _accounts)


def parse_tiers_excel(filepath: str | Path):
    return _parse(filepath, _tiers)


def parse_entries_excel(filepath: str | Path, default_journal: str = "OD", default_date: str = ""):
    return _parse(filepath, _entries, default_journal, default_date)


class _Confirmation:
    """Lifetime key for the database's private copy of a pending preview."""


@dataclass(frozen=True)
class ImportPreview:
    mode: str
    company_id: int
    fiscal_year_id: int | None
    status: str
    file_sha256: str
    rows: list[tuple[int, dict[str, Any]]]
    context: Bindings
    default_journal: str
    default_date: str
    token: _Confirmation = field(default_factory=_Confirmation, compare=False, repr=False, init=False)


def preview_import(db, mode, company_id, filepath, fiscal_year_id=None, default_journal="OD",
                   default_date="", status="validated"):
    """Hash and parse a single snapshot. Bind mutable scope and resolved records for confirmation."""
    if db.conn.in_transaction:
        raise ExcelError("excel_pending")
    _, year = import_scope(db, mode, company_id, fiscal_year_id)
    source = Path(filepath).read_bytes()
    if mode == "entries":
        rows = _entries(source, default_journal, default_date or year["start_date"])
    else:
        rows = {"accounts": _accounts, "tiers": _tiers}[mode](source)
    digest = sha256(source).hexdigest()
    with db.conn:
        db.conn.execute("BEGIN")
        context = validate_batch(db, mode, company_id, fiscal_year_id, status, digest, rows)
        if mode == "entries" and year != context.year:
            raise ExcelError("excel_changed")
    plan = ImportPreview(mode, company_id, fiscal_year_id, status, digest, rows, context,
                         default_journal, default_date)
    db._import_previews[plan.token] = deepcopy(plan)
    return plan


def import_excel(db, mode, company_id, filepath, fiscal_year_id=None, default_journal="OD",
                 default_date="", status="validated", *, confirmed=None, lang="en"):
    try:
        plan = preview_import(db, mode, company_id, filepath, fiscal_year_id, default_journal, default_date, status)
        if confirmed is not None and (
            confirmed != plan or db._import_previews.get(confirmed.token) != plan
        ):
            raise ExcelError("excel_changed")
        commit_batch(db, plan)
        return len(plan.rows), []
    except ExcelError as exc:
        return 0, [exc.message(lang)]
    except ContextError:
        return 0, [ExcelError("excel_scope").message(lang)]
    except (OSError, AccountingValidationError) as exc:
        return 0, [ExcelError("excel_failed", str(exc)).message(lang)]


def import_accounts_from_excel(db: Database, company_id: int, filepath: str | Path) -> tuple[int, list[str]]:
    return import_excel(db, "accounts", company_id, filepath)


def import_tiers_from_excel(db: Database, company_id: int, filepath: str | Path) -> tuple[int, list[str]]:
    return import_excel(db, "tiers", company_id, filepath)


def import_entries_from_excel(
    db: Database,
    company_id: int,
    fiscal_year_id: int,
    filepath: str | Path,
    default_journal: str = "OD",
    default_date: str = "",
    status: str = "validated",
) -> tuple[int, list[str]]:
    return import_excel(db, "entries", company_id, filepath, fiscal_year_id, default_journal, default_date, status)


def source_rows(db, company, year, entry, workbook, *, default_journal="OD", default_date=""):
    """Reconstruct original v7 worksheet coordinates, even after a draft was edited or deleted."""
    with snapshot(db.conn):
        _, fy = import_scope(db, "entries", company, year)
        row = db.conn.execute("""SELECT v.operation_id,v.fingerprint,b.file_sha256,
            json_extract(a.after_json,'$.reference') AS original_reference FROM import_vouchers v
            JOIN import_batches b USING(operation_id,company_id,fiscal_year_id)
            JOIN audit_log a ON a.operation_id=v.operation_id AND a.event_type='entry.created'
                AND a.entity_id=v.entry_id AND a.company_id=v.company_id AND a.fiscal_year_id=v.fiscal_year_id
            WHERE v.company_id=? AND v.fiscal_year_id=? AND v.entry_id=?""",
            (company, year, identifier(entry))).fetchone()
        if not row:
            raise ExcelError("excel_history")
    source = Path(workbook).read_bytes()
    if sha256(source).hexdigest() != row["file_sha256"]:
        raise ExcelError("excel_changed")
    parsed = _entries(source, default_journal, default_date or fy["start_date"],
                      recorded_reference=row["original_reference"])
    matches = [v for _, v in parsed if fingerprint(v) == row["fingerprint"]]
    if len(matches) != 1:
        raise ExcelError("excel_history")
    return dict(batch=row["operation_id"], entry=entry, sha256=row["file_sha256"],
                rows=tuple(line["row"] for line in matches[0]["lines"]))
