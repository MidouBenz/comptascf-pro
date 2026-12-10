"""Excel (.xlsx) template generation and import utilities for Accounts, Tiers, and Journal Entries."""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.database import AccountingValidationError, Database


def _norm(text: object) -> str:
    return str(text or "").strip().lower().replace("_", " ").replace("-", " ")


def _as_str(val: object) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def _as_float(val: object) -> float:
    if val is None or val == "":
        return 0.0
    if isinstance(val, (int, float)):
        return round(float(val), 2)
    cleaned = str(val).replace(" ", "").replace("\u202f", "").replace(",", ".").strip()
    if not cleaned:
        return 0.0
    return round(float(cleaned), 2)


def _as_date_str(val: object, fallback: str) -> str:
    if val is None or val == "":
        return fallback
    if isinstance(val, (dt.datetime, dt.date)):
        return val.strftime("%Y-%m-%d")
    s = str(val).strip()
    if len(s) >= 10 and s[4] in ("-", "/") and s[7] in ("-", "/"):
        return s[:10].replace("/", "-")
    return s


def _read_sheet_rows(filepath: str | Path) -> tuple[list[str], list[list[object]]]:
    wb = load_workbook(filepath, data_only=True, read_only=True)
    try:
        ws = wb.active
        all_rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()

    # Find first non-empty row as header
    header_idx = None
    for idx, row in enumerate(all_rows):
        if any(cell is not None and str(cell).strip() != "" for cell in row):
            header_idx = idx
            break
    if header_idx is None:
        return [], []

    headers = [str(c or "").strip() for c in all_rows[header_idx]]
    data_rows: list[list[object]] = []
    for row in all_rows[header_idx + 1 :]:
        if any(cell is not None and str(cell).strip() != "" for cell in row):
            padded = list(row) + [None] * max(0, len(headers) - len(row))
            data_rows.append(padded[: len(headers)])
    return headers, data_rows


def _map_columns(headers: list[str], aliases: dict[str, set[str]]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for col_idx, h in enumerate(headers):
        nh = _norm(h)
        for field, candidates in aliases.items():
            if field in mapping:
                continue
            if nh in candidates or any(c == nh for c in candidates):
                mapping[field] = col_idx
    return mapping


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


def parse_accounts_excel(filepath: str | Path) -> tuple[list[dict[str, Any]], list[str]]:
    headers, raw_rows = _read_sheet_rows(filepath)
    col = _map_columns(headers, ACCOUNT_ALIASES)
    if "code" not in col:
        return [], ["Missing required column: code / رقم الحساب / N° Compte"]

    parsed: list[dict[str, Any]] = []
    errors: list[str] = []
    for idx, row in enumerate(raw_rows, start=2):
        code = _as_str(row[col["code"]])
        if not code:
            continue
        if not code[0].isdigit() or int(code[0]) not in range(1, 8):
            errors.append(f"Row {idx}: invalid SCF account code '{code}' (must start with 1-7).")
            continue

        ar = _as_str(row[col["label_ar"]]) if "label_ar" in col else ""
        fr = _as_str(row[col["label_fr"]]) if "label_fr" in col else ""
        en = _as_str(row[col["label_en"]]) if "label_en" in col else ""
        if not (ar or fr or en):
            errors.append(f"Row {idx}: account '{code}' has no label.")
            continue
        ar = ar or fr or en
        fr = fr or ar or en
        en = en or fr or ar

        raw_type = _norm(row[col["account_type"]]) if "account_type" in col else "detail"
        acc_type = "summary" if raw_type in ("summary", "تجميعي", "collectif", "regroupement") else "detail"

        raw_side = _norm(row[col["normal_side"]]) if "normal_side" in col else ""
        if raw_side in ("c", "credit", "crédit", "crediteur", "créditeur", "دائن"):
            side = "C"
        elif raw_side in ("d", "debit", "débit", "debiteur", "débiteur", "مدين"):
            side = "D"
        else:
            side = "C" if code[0] in ("1", "7") or code.startswith(("28", "29", "39", "40", "42", "43", "44", "49")) else "D"

        parent = _as_str(row[col["parent_code"]]) if "parent_code" in col else ""
        raw_tiers = _norm(row[col["is_tiers_required"]]) if "is_tiers_required" in col else "0"
        tiers_req = 1 if raw_tiers in ("1", "true", "yes", "oui", "نعم") else 0

        parsed.append({
            "code": code,
            "label_ar": ar,
            "label_fr": fr,
            "label_en": en,
            "account_type": acc_type,
            "normal_side": side,
            "parent_code": parent,
            "is_tiers_required": tiers_req,
        })
    return parsed, errors


def import_accounts_from_excel(db: Database, company_id: int, filepath: str | Path) -> tuple[int, list[str]]:
    parsed, errors = parse_accounts_excel(filepath)
    if errors:
        return 0, errors
    count = 0
    for item in parsed:
        db.upsert_account(company_id, **item)
        count += 1
    return count, []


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


def parse_tiers_excel(filepath: str | Path) -> tuple[list[dict[str, Any]], list[str]]:
    headers, raw_rows = _read_sheet_rows(filepath)
    col = _map_columns(headers, TIERS_ALIASES)
    if "code" not in col or "name" not in col:
        return [], ["Missing required columns: code, name"]

    parsed: list[dict[str, Any]] = []
    errors: list[str] = []
    for idx, row in enumerate(raw_rows, start=2):
        code = _as_str(row[col["code"]]).upper()
        name = _as_str(row[col["name"]])
        if not code or not name:
            errors.append(f"Row {idx}: code and name are required.")
            continue
        raw_type = _norm(row[col["tiers_type"]]) if "tiers_type" in col else "client"
        if raw_type in ("supplier", "fournisseur", "مورد"):
            t_type = "supplier"
            def_acc = "401"
        elif raw_type in ("employee", "salarie", "salarié", "أجير"):
            t_type = "employee"
            def_acc = "421"
        elif raw_type in ("other", "autre", "آخر"):
            t_type = "other"
            def_acc = "467"
        else:
            t_type = "client"
            def_acc = "411"

        acc_code = (_as_str(row[col["account_code"]]) if "account_code" in col else "") or def_acc
        parsed.append({
            "code": code,
            "name": name,
            "tiers_type": t_type,
            "account_code": acc_code,
            "nif": _as_str(row[col["nif"]]) if "nif" in col else "",
            "rc": _as_str(row[col["rc"]]) if "rc" in col else "",
            "phone": _as_str(row[col["phone"]]) if "phone" in col else "",
            "address": _as_str(row[col["address"]]) if "address" in col else "",
        })
    return parsed, errors


def import_tiers_from_excel(db: Database, company_id: int, filepath: str | Path) -> tuple[int, list[str]]:
    parsed, errors = parse_tiers_excel(filepath)
    if errors:
        return 0, errors
    count = 0
    for item in parsed:
        db.upsert_tiers(company_id, **item)
        count += 1
    return count, []


# ==============================================================================
# 3. JOURNAL ENTRIES & OPENING BALANCES (AN / ECRITURES)
# ==============================================================================
ENTRY_ALIASES: dict[str, set[str]] = {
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
    headers = ["journal_code", "entry_date", "reference", "description", "account_code", "tiers_code", "label", "debit", "credit"]
    samples = [
        ["AC", "2026-04-10", "FT-SONELGAZ-04", "Facture Electricité SONELGAZ", "607", "", "Consommation électricité", 20000.00, 0.00],
        ["AC", "2026-04-10", "FT-SONELGAZ-04", "Facture Electricité SONELGAZ", "44566", "", "TVA déductible 19%", 3800.00, 0.00],
        ["AC", "2026-04-10", "FT-SONELGAZ-04", "Facture Electricité SONELGAZ", "401", "F003", "SONELGAZ TTC", 0.00, 23800.00],
    ]
    return _write_template(filepath, "Ecritures", headers, samples)


def parse_entries_excel(
    filepath: str | Path,
    default_journal: str = "OD",
    default_date: str = "2026-01-01",
) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse Excel rows into grouped voucher dicts ready for preview or saving."""
    headers, raw_rows = _read_sheet_rows(filepath)
    col = _map_columns(headers, ENTRY_ALIASES)
    if "account_code" not in col or ("debit" not in col and "credit" not in col):
        return [], ["Missing required columns: account_code, debit, credit"]

    groups: dict[tuple[str, str, str], dict[str, Any]] = {}
    order: list[tuple[str, str, str]] = []
    errors: list[str] = []

    for idx, row in enumerate(raw_rows, start=2):
        acc = _as_str(row[col["account_code"]])
        if not acc:
            continue
        try:
            debit = _as_float(row[col["debit"]]) if "debit" in col else 0.0
            credit = _as_float(row[col["credit"]]) if "credit" in col else 0.0
        except ValueError:
            errors.append(f"Row {idx}: invalid numeric value in debit/credit.")
            continue
        if debit == 0.0 and credit == 0.0:
            continue

        j_code = (_as_str(row[col["journal_code"]]) if "journal_code" in col else "").upper() or default_journal
        e_date = _as_date_str(row[col["entry_date"]] if "entry_date" in col else None, default_date)
        ref = _as_str(row[col["reference"]]) if "reference" in col else "IMP-001"
        desc = _as_str(row[col["description"]]) if "description" in col else f"Import {ref}"
        tiers_code = (_as_str(row[col["tiers_code"]]) if "tiers_code" in col else "").upper()
        lbl = (_as_str(row[col["label"]]) if "label" in col else "") or desc

        key = (j_code, e_date, ref)
        if key not in groups:
            groups[key] = {
                "journal_code": j_code,
                "entry_date": e_date,
                "reference": ref,
                "description": desc,
                "lines": [],
                "total_debit": 0.0,
                "total_credit": 0.0,
            }
            order.append(key)

        g = groups[key]
        g["lines"].append({
            "account_code": acc,
            "tiers_code": tiers_code,
            "label": lbl,
            "debit": debit,
            "credit": credit,
        })
        g["total_debit"] = round(g["total_debit"] + debit, 2)
        g["total_credit"] = round(g["total_credit"] + credit, 2)

    return [groups[k] for k in order], errors


def import_entries_from_excel(
    db: Database,
    company_id: int,
    fiscal_year_id: int,
    filepath: str | Path,
    default_journal: str = "OD",
    default_date: str = "",
    status: str = "validated",
) -> tuple[int, list[str]]:
    fy = db.get_fiscal_year(fiscal_year_id)
    if not fy:
        return 0, ["Invalid fiscal year."]
    eff_date = default_date or fy["start_date"]
    vouchers, parse_errors = parse_entries_excel(filepath, default_journal=default_journal, default_date=eff_date)
    if parse_errors:
        return 0, parse_errors
    if not vouchers:
        return 0, ["No valid entry lines found in Excel file."]

    journals_by_code = {j["code"].upper(): j["id"] for j in db.get_journals(company_id)}
    tiers_by_code = {t["code"].upper(): t["id"] for t in db.get_tiers(company_id)}

    # Pre-validate all groups before committing so batch is atomic-safe
    prepared: list[dict[str, Any]] = []
    errors: list[str] = []
    for idx, v in enumerate(vouchers, start=1):
        j_id = journals_by_code.get(v["journal_code"])
        if not j_id:
            errors.append(f"Voucher #{idx} ({v['reference']}): unknown journal '{v['journal_code']}'.")
            continue
        if abs(v["total_debit"] - v["total_credit"]) >= 0.005:
            errors.append(
                f"Voucher #{idx} ({v['reference']}): unbalanced (D={v['total_debit']:.2f}, C={v['total_credit']:.2f})."
            )
            continue
        lines_payload = []
        for ln in v["lines"]:
            t_id = tiers_by_code.get(ln["tiers_code"]) if ln["tiers_code"] else None
            lines_payload.append({
                "account_code": ln["account_code"],
                "tiers_id": t_id,
                "label": ln["label"],
                "debit": ln["debit"],
                "credit": ln["credit"],
            })
        prepared.append({
            "journal_id": j_id,
            "entry_date": v["entry_date"],
            "reference": v["reference"],
            "description": v["description"],
            "lines": lines_payload,
        })

    if errors:
        return 0, errors

    saved = 0
    try:
        for p in prepared:
            db.save_entry(
                company_id=company_id,
                fiscal_year_id=fiscal_year_id,
                journal_id=p["journal_id"],
                entry_date=p["entry_date"],
                reference=p["reference"],
                description=p["description"],
                lines=p["lines"],
                status=status,
            )
            saved += 1
    except AccountingValidationError as exc:
        return saved, [str(exc)]
    return saved, []
