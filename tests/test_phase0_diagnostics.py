"""Phase 0 isolated diagnostic and regression-reproduction tests.

IMPORTANT:
- Uses isolated temporary databases (`tmp_path`) and synthetic data only.
- Production accounting code is NOT modified.
- Tests marked `@pytest.mark.xfail(strict=True, ...)` assert the EXPECTED
  correct behavior and fail against the current baseline, reproducing
  confirmed defects without concealing failures or weakening assertions.
"""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import Workbook

from app.accounting_engine import AccountingEngine
from app.database import AccountingValidationError, Database
from app.importers import import_entries_from_excel


@pytest.fixture()
def isolated_env(tmp_path: Path):
    """Create an isolated temporary database with synthetic company & fiscal year."""
    db = Database(tmp_path / "phase0_diag.db")
    cid = db.create_company(code="DIAG01", name="SARL Synthetic Audit", nif="000116000000001")
    db.seed_scf_accounts(cid)
    db.seed_default_journals(cid)
    fy_id = db.create_fiscal_year(cid, "2026", "2026-01-01", "2026-12-31")
    engine = AccountingEngine(db)
    journals = {j["code"]: j["id"] for j in db.get_journals(cid)}
    yield db, engine, cid, fy_id, journals
    db.close()


def test_iss001_validated_entry_immutable(isolated_env):
    db, _eng, cid, fy_id, journals = isolated_env
    eid = db.save_entry(
        cid,
        fy_id,
        journals["OD"],
        "2026-02-01",
        "V-001",
        "Posted entry",
        [
            {"account_code": "530", "debit": 1000.0, "credit": 0.0},
            {"account_code": "512", "debit": 0.0, "credit": 1000.0},
        ],
        status="validated",
    )
    # Expected: validated entry cannot be modified or deleted
    with pytest.raises(AccountingValidationError):
        db.save_entry(
            cid,
            fy_id,
            journals["OD"],
            "2026-02-01",
            "V-001",
            "Tampered",
            [
                {"account_code": "530", "debit": 5000.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 5000.0},
            ],
            status="draft",
            entry_id=eid,
        )
    with pytest.raises(AccountingValidationError):
        db.delete_entry(eid)


def test_iss002_audit_trail_exists(isolated_env):
    db, _eng, cid, fy_id, journals = isolated_env
    eid = db.save_entry(
        cid,
        fy_id,
        journals["OD"],
        "2026-02-01",
        "AUD-1",
        "Audit check",
        [
            {"account_code": "530", "debit": 100.0, "credit": 0.0},
            {"account_code": "512", "debit": 0.0, "credit": 100.0},
        ],
    )
    tables = {
        r["name"]
        for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    assert "audit_log" in tables or "audit_logs" in tables
    rows = db.conn.execute(
        "SELECT * FROM audit_log WHERE company_id=? AND fiscal_year_id=? AND entity_type='entry' "
        "AND entity_id=? ORDER BY event_id", (cid, fy_id, eid)
    ).fetchall()
    assert [row["event_type"] for row in rows] == ["entry.created", "entry.validated"]
    assert rows[0]["after_json"] == rows[1]["before_json"]
    assert json.loads(rows[1]["after_json"])["total_debit_centimes"] == 10000
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute("DELETE FROM audit_log")
    count = db.conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]
    db.conn.execute("UPDATE companies SET name='Rollback' WHERE id=?", (cid,))
    assert db.conn.execute("SELECT count(*) FROM audit_log").fetchone()[0] == count + 1
    db.conn.rollback()
    assert db.conn.execute("SELECT count(*) FROM audit_log").fetchone()[0] == count


def test_iss003_backup_and_restore_supported(isolated_env, tmp_path):
    db, _eng, _cid, _fy_id, _journals = isolated_env
    assert hasattr(db, "create_backup") and hasattr(db, "restore_backup")
    db.set_setting("snapshot", "selected")
    selected = db.create_backup(tmp_path / "backups")
    db.set_setting("snapshot", "newer")
    before = db.restore_backup(selected, confirmed=True)
    from contextlib import closing
    with closing(Database(db.db_path)) as restored, closing(Database(before.path)) as retained:
        assert restored.get_setting("snapshot") == "selected"
        assert retained.get_setting("snapshot") == "newer"


def test_iss004_year_closing_preserves_tiers_balances(isolated_env):
    db, engine, cid, fy_id, journals = isolated_env
    c1 = db.create_tiers(cid, "C001", "Client Alpha", "client", account_code="411")
    c2 = db.create_tiers(cid, "C002", "Client Beta", "client", account_code="411")

    db.save_entry(
        cid,
        fy_id,
        journals["VT"],
        "2026-03-01",
        "FV-1",
        "Sale Alpha",
        [
            {"account_code": "411", "tiers_id": c1, "debit": 10000.0, "credit": 0.0},
            {"account_code": "700", "tiers_id": None, "debit": 0.0, "credit": 10000.0},
        ],
    )
    db.save_entry(
        cid,
        fy_id,
        journals["VT"],
        "2026-03-02",
        "FV-2",
        "Sale Beta",
        [
            {"account_code": "411", "tiers_id": c2, "debit": 25000.0, "credit": 0.0},
            {"account_code": "700", "tiers_id": None, "debit": 0.0, "credit": 25000.0},
        ],
    )
    next_fy_id = engine.close_fiscal_year(cid, fy_id)
    an_entries = db.get_entries(next_fy_id)
    assert len(an_entries) == 1
    an_full = db.get_entry(an_entries[0]["id"])
    tiers_on_411 = {ln["tiers_id"]: ln["debit"] for ln in an_full["lines"] if ln["account_code"] == "411"}
    assert tiers_on_411.get(c1) == pytest.approx(10000.0)
    assert tiers_on_411.get(c2) == pytest.approx(25000.0)


def test_iss005_g50_monthly_ending_credit_isolated(isolated_env):
    db, engine, cid, fy_id, journals = isolated_env
    supplier = db.create_tiers(cid, "S", "Supplier", "supplier", account_code="401")
    client = db.create_tiers(cid, "C", "Client")
    # Month 1: Deductible VAT 19,000 -> Credit 19,000
    db.save_entry(
        cid,
        fy_id,
        journals["AC"],
        "2026-01-10",
        "FA-1",
        "Purchase Jan",
        [
            {"account_code": "607", "debit": 100000, "credit": 0},
            {"account_code": "44566", "debit": 19000, "credit": 0},
            {"account_code": "401", "tiers_id": supplier, "debit": 0, "credit": 119000},
        ],
    )
    before = engine.get_g50_summary(fy_id, month=1)
    # Month 12: Collected VAT 50,000 -> consumes credit and owes 31,000, ending_credit becomes 0
    db.save_entry(
        cid,
        fy_id,
        journals["VT"],
        "2026-12-10",
        "FV-12",
        "Sale Dec",
        [
            {"account_code": "411", "tiers_id": client, "debit": "313157.89", "credit": 0},
            {"account_code": "700", "debit": 0, "credit": "263157.89"},
            {"account_code": "4457", "debit": 0, "credit": 50000},
        ],
    )
    jan = engine.get_g50_summary(fy_id, month=1)
    assert jan["rows"][0]["tva_credit_out"] == Decimal("19000.00")
    # Expected: January's ending_credit should be 19,000, NOT December's 0.0
    assert jan["totals"]["ending_credit"] == Decimal("19000.00")
    assert jan == before
    dec = engine.get_g50_summary(fy_id, month=12)
    assert dec["rows"][0]["tva_precompte_in"] == Decimal("19000.00")
    assert dec["totals"]["tva_net_payable"] == Decimal("31000.00")
    assert dec["totals"]["ending_credit"] == Decimal("0.00")
    assert engine.get_g50_summary(fy_id)["totals"]["ending_credit"] == Decimal("0.00")


def test_iss006_excel_import_is_atomic(isolated_env, tmp_path: Path):
    db, _eng, cid, fy_id, _journals = isolated_env
    xlsx = tmp_path / "partial_fail.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["journal_code", "entry_date", "reference", "description", "account_code", "label", "debit", "credit"])
    # Voucher 1: Valid
    ws.append(["OD", "2026-02-01", "OK-1", "Valid voucher", "530", "Cash", 1000.0, 0.0])
    ws.append(["OD", "2026-02-01", "OK-1", "Valid voucher", "512", "Bank", 0.0, 1000.0])
    # Voucher 2: Fails prevalidation because account 99999 does not exist
    ws.append(["OD", "2026-02-02", "BAD-2", "Invalid account", "99999", "Unknown", 500.0, 0.0])
    ws.append(["OD", "2026-02-02", "BAD-2", "Invalid account", "512", "Bank", 0.0, 500.0])
    wb.save(xlsx)

    before_count = len(db.get_entries(fy_id))
    count, errs = import_entries_from_excel(db, cid, fy_id, xlsx)
    after_count = len(db.get_entries(fy_id))
    assert errs and "99999" in errs[0]  # failed on Voucher 2
    assert count == 0
    assert after_count == before_count  # Expected rollback: 0 committed


def test_iss007_duplicate_excel_import_rejected(isolated_env, tmp_path: Path):
    db, _eng, cid, fy_id, _journals = isolated_env
    db.create_tiers(cid, "S", "Supplier", "supplier", account_code="401")
    xlsx = tmp_path / "dup.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["journal_code", "entry_date", "reference", "description", "account_code", "label", "debit", "credit", "tiers_code"])
    ws.append(["AC", "2026-03-05", "DUP-REF-1", "Duplicate test", "607", "Elec", 1000.0, 0.0])
    ws.append(["AC", "2026-03-05", "DUP-REF-1", "Duplicate test", "401", "Supp", 0.0, 1000.0, "S"])
    wb.save(xlsx)

    c1, e1 = import_entries_from_excel(db, cid, fy_id, xlsx)
    assert c1 == 1 and e1 == []
    c2, e2 = import_entries_from_excel(db, cid, fy_id, xlsx)
    assert c2 == 0 and len(e2) > 0
    assert len(db.get_entries(fy_id)) == 1


def test_iss008_invalid_calendar_date_rejected(isolated_env):
    db, _eng, cid, fy_id, journals = isolated_env
    with pytest.raises(AccountingValidationError):
        db.save_entry(
            cid,
            fy_id,
            journals["OD"],
            "2026-02-30",
            "BAD-DATE",
            "Feb 30th",
            [
                {"account_code": "530", "debit": 100.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 100.0},
            ],
        )


def test_iss009_invalid_entry_status_rejected(isolated_env):
    db, _eng, cid, fy_id, journals = isolated_env
    with pytest.raises((AccountingValidationError, Exception)):
        db.save_entry(
            cid,
            fy_id,
            journals["OD"],
            "2026-03-10",
            "BAD-STAT",
            "Invalid status",
            [
                {"account_code": "530", "debit": 100.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 100.0},
            ],
            status="arbitrary_status",
        )


def test_iss010_monetary_storage_uses_exact_decimal_or_centimes(isolated_env):
    """Expected: monetary columns use exact integer minor units / Decimal, not IEEE-754 REAL."""
    db, _eng, cid, fy_id, journals = isolated_env
    col_types = {
        r["name"]: r["type"]
        for r in db.conn.execute("PRAGMA table_info(entry_lines)").fetchall()
    }
    eid = db.save_entry(
        cid,
        fy_id,
        journals["OD"],
        "2026-03-15",
        "FLT-1",
        "Float check",
        [
            {"account_code": "530", "debit": 19.99, "credit": 0.0},
            {"account_code": "512", "debit": 0.0, "credit": 19.99},
        ],
    )
    entry = db.get_entry(eid)
    assert col_types["debit_centimes"] == "INTEGER"
    assert col_types["credit_centimes"] == "INTEGER"
    assert isinstance(entry["total_debit"], Decimal)
    assert entry["total_debit"] == entry["total_credit"] == Decimal("19.99")
    stored = db.conn.execute("SELECT debit_centimes, credit_centimes FROM entry_lines WHERE entry_id=? ORDER BY line_no", (eid,))
    assert [tuple(r) for r in stored] == [(1999, 0), (0, 1999)]


@pytest.mark.xfail(strict=True, reason="ISS-011: Unmapped SCF classes/accounts (e.g. 18x, 24x, 67x, 77x) break Bilan/TCR.")
def test_iss011_bilan_handles_all_scf_balance_sheet_classes(isolated_env):
    db, engine, cid, fy_id, journals = isolated_env
    # Add custom SCF Class 18 liaison account (valid SCF class 1)
    db.upsert_account(cid, "181", "حساب الارتباط بين الفروع", "Compte de liaison", "Inter-unit account", "detail", "C")
    db.save_entry(
        cid,
        fy_id,
        journals["OD"],
        "2026-04-01",
        "LIA-1",
        "Inter-branch transfer",
        [
            {"account_code": "512", "debit": 50000.0, "credit": 0.0},
            {"account_code": "181", "debit": 0.0, "credit": 50000.0},
        ],
    )
    bilan = engine.get_bilan(fy_id)
    assert bilan["balanced"] is True


def test_iss012_cascade_deletion_protected_for_posted_data(isolated_env):
    db, engine, cid, fy_id, journals = isolated_env
    db.save_entry(
        cid,
        fy_id,
        journals["OD"],
        "2026-04-05",
        "KEEP-1",
        "Posted entry",
        [
            {"account_code": "530", "debit": 5000.0, "credit": 0.0},
            {"account_code": "101", "debit": 0.0, "credit": 5000.0},
        ],
    )
    engine.close_fiscal_year(cid, fy_id)
    with pytest.raises(AccountingValidationError):
        db.delete_company(cid)


# --- Task 4 Additional Findings Diagnostics ---
def test_add01_prevent_downgrading_posted_account_to_summary(isolated_env):
    db, _eng, cid, fy_id, journals = isolated_env
    db.save_entry(
        cid,
        fy_id,
        journals["OD"],
        "2026-04-10",
        "ACC-1",
        "Use 530",
        [
            {"account_code": "530", "debit": 100.0, "credit": 0.0},
            {"account_code": "512", "debit": 0.0, "credit": 100.0},
        ],
    )
    with pytest.raises(AccountingValidationError):
        db.upsert_account(cid, "530", "الصندوق", "Caisse", "Cash", account_type="summary")


def test_add03_cross_company_entry_update_rejected(isolated_env):
    db, _eng, cid, fy_id, journals = isolated_env
    eid = db.save_entry(
        cid,
        fy_id,
        journals["OD"],
        "2026-04-12",
        "C1-1",
        "Company 1 entry",
        [
            {"account_code": "530", "debit": 200.0, "credit": 0.0},
            {"account_code": "512", "debit": 0.0, "credit": 200.0},
        ],
        status="draft",
    )
    cid2 = db.create_company(code="DIAG02", name="Other Company")
    db.seed_scf_accounts(cid2)
    db.seed_default_journals(cid2)
    fy2 = db.create_fiscal_year(cid2, "2026", "2026-01-01", "2026-12-31")
    j2 = {j["code"]: j["id"] for j in db.get_journals(cid2)}["OD"]

    with pytest.raises(AccountingValidationError):
        db.save_entry(
            cid2,
            fy2,
            j2,
            "2026-04-12",
            "HIJACK",
            "Overwritten from company 2",
            [
                {"account_code": "530", "debit": 999.0, "credit": 0.0},
                {"account_code": "512", "debit": 0.0, "credit": 999.0},
            ],
            status="draft",
            entry_id=eid,
        )


def test_add05_tiers_required_enforced(isolated_env):
    db, _eng, cid, fy_id, journals = isolated_env
    with pytest.raises(AccountingValidationError):
        db.save_entry(
            cid,
            fy_id,
            journals["VT"],
            "2026-04-15",
            "NO-TIERS",
            "Missing customer on 411",
            [
                {"account_code": "411", "tiers_id": None, "debit": 1000.0, "credit": 0.0},
                {"account_code": "700", "tiers_id": None, "debit": 0.0, "credit": 1000.0},
            ],
        )
