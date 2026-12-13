"""Phase 2B.4.1 prospective controls and retained v7 evidence."""
import csv
from decimal import Decimal
from pathlib import Path

import pytest

from app import chart_policy, chart_review, event_format as fmt, posting_policy, reference_chart as catalog
from app.accounting_engine import AccountingEngine
from app.candidate import Quarantine
from app.context import AccountingValidationError as Invalid
from app.excel_rows import ExcelError
from app.i18n import tr
from app.import_batches import commit_batch
from app.import_history import consistent_history
from app.importers import import_excel, preview_import, source_rows
from app.money import MAX_CENTIMES, to_centimes
from tests.historical_vouchers import historical_books
from tests.test_phase0_diagnostics import isolated_env
from tests.test_phase1a3_migration import snapshot
from tests.test_phase1e1_import import excel, voucher
from tests.test_phase2b4_chart_posting import lines, post


@pytest.mark.parametrize("code", "17 18 22 29 33 34 36 37 47 52 54 59 67 77".split())
def test_missing_family(code):
    definition, = catalog.prepare_template(catalog.VERSION, [code]).selections
    source = Path(__file__).parents[1]/"docs/phase2a/01_EXECUTIVE_AUDIT.md"
    row = next(s for s in source.read_text(encoding="utf8").splitlines() if s.startswith("|"+code[0]+"|"))
    assert code+" "+definition.reference_scope in row.split("|")[3]
    assert row.split("|")[-2] in definition.source
    assert definition.source_status == "named family confirmed"
    assert definition.structure == "summary" and definition.v7_posting == "no"
    assert definition.seed == "no" and definition.activation == "blocked"
    assert code not in chart_policy.SEED


def test_template(isolated_env):
    db, _, c, *_ = isolated_env
    before = snapshot(db.db_path)
    rows = catalog.dictionary()
    assert len(rows) == len({r.code for r in rows}) == 178
    assert {r.code for r in rows if r.seed == "yes"} == set(chart_policy.SEED)
    assert {r.code for r in rows if r.structure == "summary" and r.seed == "yes"} == {
        k for k, a in chart_policy.SEED.items() if a[6] == "summary"}
    assert all(r.sector_review and r.source and r.activation == "blocked" for r in rows)
    plan = catalog.prepare_template(catalog.VERSION, ["18", "51", "512"])
    assert [r.code for r in plan.selections] == ["18", "51", "512"]
    assert plan.selections[-1].structure == "detail" and plan.source_digest == catalog.DIGEST
    for codes in ([], ["512"], ["18", "18"], ["18", "181"], [" 18"], ["18", 18]):
        with pytest.raises(Invalid):
            catalog.prepare_template(catalog.VERSION, codes)
    for row in rows:
        if row.preparation != "available for preparation":
            with pytest.raises(Invalid, match="err_chart_review"):
                catalog.prepare_template(catalog.VERSION, [row.code])
    with pytest.raises(Invalid, match="stale"):
        catalog.prepare_template(chart_policy.REFERENCE, ["18"])
    assert not db.get_account(c, "18") and len(db.get_accounts(c)) == 154
    assert db.get_account(c, "104")["label_en"] == "Share Premium"
    assert snapshot(db.db_path) == before


def test_transition_register():
    path = Path(__file__).parents[1]/"docs/phase2b4_1/HISTORICAL_SEMANTIC_TRANSITIONS.csv"
    with path.open(encoding="utf8") as f:
        records = {row["code"]: row for row in csv.DictReader(f)}
    assert set("103 104 106 109 48 44 502 519".split()) <= records.keys()
    assert {r.code for r in catalog.dictionary() if r.preparation == "pending review"} <= records.keys()
    assert all(all(r.values()) and r["approval"] == "pending" for r in records.values())
    assert records["104"]["existing_meaning"] == "Share Premium"
    assert "évaluation" in records["104"]["proposed_scope"]
    assert "E1/L5" in records["106"]["demo_entry_line_signed_centimes"]


@pytest.mark.parametrize("ref", [None, "", "  ", "---", "IMP-001", " imp-001 ", "ＩＭＰ－００１",
                                  "IMP-001-COPY", "A-COPY", "placeholder", "N/A", "A\u202eB", "A\nB"])
def test_invalid_direct_validation(isolated_env, ref):
    db, *_ = isolated_env
    before = snapshot(db.db_path)
    with pytest.raises(Invalid, match="err_document_reference"):
        post(isolated_env, ref=ref)
    assert not db.conn.in_transaction and snapshot(db.db_path) == before
    with pytest.raises(Invalid):
        posting_policy.locator("2026-04-01", ref)


@pytest.mark.parametrize("ref,account,key", [("", "101", "err_document_reference"),
    ("IMP-001", "101", "err_document_reference"), ("Exercise", "512", "err_empty_positions")])
def test_repair_draft(isolated_env, ref, account, key):
    db, _, c, y, j = isolated_env
    eid = post(isolated_env, "512", account, ref=ref, status="draft")
    before = snapshot(db.db_path)
    with pytest.raises(Invalid, match=key):
        db.validate_entry(eid, company_id=c, fiscal_year_id=y)
    with pytest.raises(Invalid, match=key):
        db.save_entry(c, y, j["OD"], "2026-04-01", ref, "Attempt", lines("512", account), entry_id=eid)
    assert snapshot(db.db_path) == before
    db.save_entry(c, y, j["OD"], "2026-04-01", "Exercise worksheet", "Repaired", lines(), "draft", eid)
    db.validate_entry(eid)
    assert db.get_entry(eid)["status"] == "validated"


def test_all_positions(isolated_env):
    db, _, c, y, j = isolated_env
    before = snapshot(db.db_path)
    with pytest.raises(Invalid, match="empty_positions"):
        db.save_entry(c, y, j["OD"], "2026-04-01", "Offset worksheet", "Different labels",
                      lines("512", "101") + lines("101", "512"))
    assert snapshot(db.db_path) == before
    a, b = [db.create_tiers(c, name, name) for name in ("Left", "Right")]
    with pytest.raises(Invalid, match="empty_positions"):
        post(isolated_env, "411", "411", a, a)
    eid = post(isolated_env, "411", "411", a, b, amount="0.01")
    assert [r["tiers_id"] for r in db.get_entry(eid)["lines"]] == [a, b]


@pytest.mark.parametrize("ref", ["", None, "IMP-001", "A-COPY"])
def test_excel_evidence(isolated_env, tmp_path, ref):
    db, _, c, y, _ = isolated_env
    path = excel(tmp_path, *voucher("Supported"), *voucher(ref, key="B"))
    before = snapshot(db.db_path)
    with pytest.raises(ExcelError) as exc:
        preview_import(db, "entries", c, path, y)
    assert exc.value.key == "err_document_reference" and exc.value.row == 4
    assert import_excel(db, "entries", c, path, y)[0] == 0
    assert snapshot(db.db_path) == before


def test_excel_draft(isolated_env, tmp_path):
    db, _, c, y, _ = isolated_env
    path = excel(tmp_path, ["530", "0.01", None], ["512", None, "0.01"],
                 header=["account_code", "debit", "credit"])
    with pytest.raises(ExcelError, match="supporting document"):
        preview_import(db, "entries", c, path, y)
    plan = preview_import(db, "entries", c, path, y, status="draft")
    commit_batch(db, plan)
    entry, = db.get_entries(y)
    assert entry["reference"] == "" and entry["status"] == "draft"
    assert source_rows(db, c, y, entry["id"], path)["rows"] == (2, 3)
    before = snapshot(db.db_path)
    with pytest.raises(Invalid, match="err_document_reference"):
        db.validate_entry(entry["id"])
    assert snapshot(db.db_path) == before


def test_excel_positions(isolated_env, tmp_path):
    db, _, c, y, _ = isolated_env
    before = snapshot(db.db_path)
    with pytest.raises(ExcelError, match="Distinct accounting"):
        preview_import(db, "entries", c, excel(tmp_path, *voucher(account="512")), y)
    assert snapshot(db.db_path) == before
    path = excel(tmp_path, *(voucher("Repeat", key="B")*2))
    assert import_excel(db, "entries", c, path, y) == (1, [])
    assert len(db.get_entry(1)["lines"]) == 4
    assert source_rows(db, c, y, 1, path)["rows"] == (2, 3, 4, 5)


def test_history():
    with historical_books() as db:
        before = snapshot(db.db_path)
        assert len(db.get_entries(1)) == 8 and len(before[2]["audit_log"]) == 43
        assert db.get_entry(2)["reference"] == ""
        assert [l["account_code"] for l in db.get_entry(3)["lines"]] == ["530", "530"]
        assert db.get_entry(3)["total_debit"] == Decimal("0.01")
        imported = db.get_entry(7)
        assert imported["reference"] == "IMP-001" and to_centimes(imported["total_debit"]) == MAX_CENTIMES
        assert db.get_entry(8)["total_debit"] == Decimal("10000000000000000.01")
        assert all(e["status"] == "validated" for e in db.get_entries(1))
        assert consistent_history(db.conn) and posting_policy.trace(db, 1, 1, reference="IMP-001")[0]["batch"]
        totals = AccountingEngine(db).get_trial_balance(1, 1)["totals"]
        assert totals["period_debit"] == totals["period_credit"] == Decimal("102233720368547808.09")
        assert not db.conn.execute("SELECT count(actor_id) FROM audit_log").fetchone()[0]
        assert snapshot(db.db_path) == before


@pytest.mark.parametrize("entry", [1, 2, 3, 7])
def test_history_inverse(entry):
    with historical_books() as db:
        original = db.get_entry(entry)
        reverse = db.reverse_entry(1, 1, entry, "2026-07-01", "Documented synthetic review")
        assert db.get_entry(entry) == original
        assert db.get_entry(reverse)["reference"] == original["reference"]
        assert db.reversal_link(entry)["reversal_entry_id"] == reverse
        assert [(r["account_code"], r["debit"], r["credit"]) for r in db.get_entry(reverse)["lines"]] == [
            (r["account_code"], r["credit"], r["debit"]) for r in original["lines"]]
        assert consistent_history(db.conn)
        with pytest.raises(Invalid):
            db.reverse_entry(1, 1, entry, "2026-07-01", "Repeated")


def test_scoped_findings():
    with historical_books() as db:
        before = snapshot(db.db_path)
        findings = chart_review.clearance(db, 1, 1, "2026-12-31", age_days=30)
        assert {"181", "471", "581"} <= {r.code for r in findings}
        for r in findings:
            assert (r.company, r.year) == (1, 1) and r.age_days == 271
            assert r.lines and r.centimes == 1000 and r.disposition in ("hold", "pending_close")
        assert snapshot(db.db_path) == before


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_feedback(isolated_env, tmp_path, lang):
    db, _, c, y, _ = isolated_env
    for key, rows in [("err_document_reference", voucher("IMP-001")),
                      ("err_empty_positions", voucher(account="512"))]:
        assert len({tr(key, k) for k in ("ar", "fr", "en")}) == 3
        result, errors = import_excel(db, "entries", c, excel(tmp_path, *rows), y, lang=lang)
        assert result == 0 and tr(key, lang) in errors[0] and key not in errors[0]


def test_intermediate_evidence():
    history = []
    scope = [fmt.uid() for _ in range(3)]
    def append(build):
        return fmt._header(scope, "events", history, fmt.uid(), fmt.utc(), "clock.regression",
                           fmt.uid(), fmt.uid(), "observed", None, None, "system", None, [], {}, build=build)
    for build, version in [("2B.3-dev.1","2B.3/1"), ("2B.4-dev.1","2B.4/1"), (fmt.BUILD,"2B.4.1/1")]:
        event = append(build)
        assert event["policy"] == version and event["previous"] == fmt.head(history)[1]
        history.append(event)
    for build in ("2B.3-dev.1", "2B.4-dev.1"):
        with pytest.raises(Quarantine):
            append(build)


def test_historical_inclusion_and_reconciliation(tmp_path):
    from contextlib import closing
    from hashlib import sha256

    from app.database import Database
    from tests.test_phase2b2a_identity import reconcile_demo

    path = tmp_path / "demo.db"
    with closing(Database(path)) as db:
        company, year = db.ensure_initial_data()
        before = snapshot(path)
        assert [len(before[2][t]) for t in ("entries", "entry_lines", "audit_log")] == [13, 38, 232]
        triggers = [sql for kind, _, _, sql in before[1] if kind == "trigger"]
        assert len(triggers) == 109
        assert sha256("\n".join(triggers).encode()).hexdigest() == (
            "4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2")
        reconcile_demo(path, company, year)
        engine = AccountingEngine(db)
        plan = engine.closing_preflight(company, year)
        journal = next(j["id"] for j in db.get_journals(company) if j["code"] == "OD")
        with pytest.raises(Invalid, match="err_document_reference"):
            db.save_entry(company, year, journal, "2026-04-01", "IMP-001", "Exercise", lines())
        assert snapshot(path) == before
        # Isolate an inherited v7 inactive state. All original SQL guards remain active.
        with db.conn:
            db.conn.execute("UPDATE accounts SET is_active=0 WHERE company_id=? AND code='512'", (company,))
        reconcile_demo(path, company, year)
        assert engine.closing_preflight(company, year).balances == plan.balances
        inactive = snapshot(path)
        with pytest.raises(Invalid, match="err_account_invalid"):
            db.save_entry(company, year, journal, "2026-04-01", "Exercise", "Exercise", lines())
        with pytest.raises(Invalid):
            engine.close_fiscal_year(company, year)
        assert inactive == snapshot(path)
        assert inactive[2]["audit_log"][:232] == before[2]["audit_log"]


def test_evidence_cannot_override_party_or_opening(isolated_env):
    db, _, c, *_ = isolated_env
    db.upsert_account(c, "411001", "", "", "Local", parent_code="411")
    before = snapshot(db.db_path)
    assert db.get_account(c, "411001")["is_tiers_required"] == 1
    with pytest.raises(Invalid, match="third party"):
        post(isolated_env, "411001", "700", ref="Customer exercise")
    with pytest.raises(Invalid, match="err_opening_performance"):
        post(isolated_env, "512", "700", ref="Opening exercise", journal="AN")
    assert snapshot(db.db_path) == before
