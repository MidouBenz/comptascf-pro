"""Phase 2B.4. Disposable v7 books and signed v8 SCFD only."""
from contextlib import closing
import csv
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import pytest
from PySide6.QtWidgets import QApplication

from app import chart_policy as chart, chart_review, event_format, journal_store, posting_policy as policy
from app.authentication import Authentication, Denied
from app.authorization import Scope
from app.candidate import Quarantine, canonical
from app.context import AccountingValidationError as Invalid, ContextError
from app.database import Database, LinePartyError
from app.excel_rows import ExcelError
from app.i18n import tr
from app.import_batches import commit_batch
from app.importers import import_excel, preview_import, source_rows
from app.rehearsal import Rehearsal
from app.ui.accounts_view import AccountDialog, AccountsView
from app.ui.security import SecurityWindow
from tests.event_journal_demo import team, voucher
from tests.historical_vouchers import historical_books
from tests.test_phase0_diagnostics import isolated_env
from tests.test_phase1a3_migration import legacy, migration, snapshot
from tests.test_phase1e3_parties import incomplete_v6
from tests.test_phase1e1_import import excel, voucher as sheet
from tests.test_phase2b2b_authentication import finish
from tests.test_phase2b3_event_journal import rows, stream

DOCS = Path(__file__).parents[1]/"docs/phase2b4"


def lines(left="512", right="101", party=None, other=None, amount="10.00"):
    return [dict(account_code=left, tiers_id=party, debit=amount),
            dict(account_code=right, tiers_id=other, credit=amount)]


def post(env, *args, journal="OD", ref="F-1", day="2026-04-01", status="validated", **kwargs):
    db, _, company, year, journals = env
    return db.save_entry(company, year, journals[journal], day, ref, "Synthetic", lines(*args, **kwargs), status)


def test_reference_inventory(tmp_path):
    with (DOCS/"SCF_REFERENCE_CHART_INVENTORY.csv").open(encoding="utf8") as f:
        reference = list(csv.DictReader(f))
    assert len({r["code"] for r in reference}) == len(reference)
    assert {r["version"] for r in reference} == {chart.REFERENCE}
    family = [r for r in reference if r["level"] == "framework"]
    assert len(family) == 61
    assert {r["code"] for r in family if r["seeded"] == "no"} == set(
        "17 18 22 29 33 34 36 37 47 52 54 59 67 77".split())
    with (DOCS/"LEGACY_ACCOUNT_COMPARISON.csv").open(encoding="utf8") as f:
        legacy = list(csv.DictReader(f))
    with closing(Database(tmp_path/"sample.db")) as db:
        c, y = db.ensure_initial_data()
        usage = dict(db.conn.execute("SELECT account_code,count(*) FROM entry_lines GROUP BY account_code"))
        assert len(legacy) == len(db.get_accounts(c)) == 154 and sum(usage.values()) == 38
        for r, a in zip(legacy, chart.SCF_ACCOUNTS, strict=True):
            assert (r["code"], r["arabic"], r["french"], r["english"], int(r["class"]), r["parent_code"],
                    r["seed_type"], r["seed_side"], int(r["party_flag"] == "required")) == a
            assert usage.get(a[0], 0) == int(r["demo_validated_lines"])
        assert db.get_account(c, "104")["label_en"] == "Share Premium"
        assert not db.get_account(c, "103")
        assert db.conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.conn.execute("PRAGMA foreign_key_check").fetchall()
        sql = [r[0] for r in db.conn.execute("SELECT sql FROM sqlite_schema WHERE type='trigger' ORDER BY name")]
        assert len(sql) == 109 and sha256("\n".join(sql).encode()).hexdigest() == (
            "4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2")


@pytest.mark.parametrize("code", ["7X", "710", "241", "14", "1", "0", "00", "01", "411 1", " 4111",
                                  "4111 ", "٤١١١", "５３０", "512/1", "50\n", "512\0", 512])
def test_malformed_or_unassigned(isolated_env, code):
    db, _, c, *_ = isolated_env
    before = snapshot(db.db_path)
    with pytest.raises(Invalid):
        db.upsert_account(c, code, "", "", "Test")
    assert snapshot(db.db_path) == before


@pytest.mark.parametrize("parent", ["51", "512", "411001", "41100", "411 "])
def test_parent_scope_and_cycle(isolated_env, parent):
    db, _, c, *_ = isolated_env
    other = db.create_company("B", "B")
    db.upsert_account(other, "41100", "", "", "Foreign")
    with pytest.raises(Invalid):
        db.upsert_account(c, "411001", "", "", "Child", parent_code=parent)
    assert db.get_account(c, "411001") is None


def test_version_history_stale_and_lifecycle(isolated_env):
    db, _, c, *_ = isolated_env
    def update(name, **kwargs):
        db.upsert_account(c, "512001", "", "", name, parent_code="512", **kwargs)
    update("First", create_only=True)
    with pytest.raises(Invalid, match="duplicate"):
        update("Other", create_only=True)
    start, end = date(2026, 1, 1), date(2026, 12, 31)
    v = chart.observe(db, c, start, end)
    assert v == chart.observe(db, c, start, end)
    row = v.resolve(c, v.key, end, "512001")
    assert row[4] == "First"
    for args in [(c+1, v.key, end), (c, "wrong", end), (c, v.key, date(2027, 1, 1))]:
        with pytest.raises(Invalid):
            v.resolve(*args, "512001")
    with closing(Database(db.db_path)) as other:
        other.upsert_account(c, "512001", "", "", "Second", parent_code="512", is_active=0)
    with pytest.raises(Invalid, match="stale"):
        update("Stale", expected_revision=v.revision)
    with pytest.raises(Invalid):
        post(isolated_env, "512001")
    v2 = chart.observe(db, c, date(2027, 1, 1), date(2027, 12, 31))
    assert v.compare(v2) == ("512001",)
    with pytest.raises(Invalid):
        v.compare(v)
    update("Second")
    db.delete_account(c, "512001")
    assert json.loads(chart.history(db.conn, c, row[0])[0].after)["label_en"] == "First"
    assert chart.history(db.conn, c, row[0])[-1].after is None
    update("Third")
    assert db.get_account(c, "512001")["id"] != row[0]


@pytest.mark.parametrize("code", ["512", "101", "411"])
def test_inactive_history_and_closing(isolated_env, code):
    db, engine, c, year, _ = isolated_env
    party = db.create_tiers(c, "P", "P")
    entry = post(isolated_env, "411" if code == "411" else "512", party=party)
    def read():
        return (engine.get_grand_livre(c, year), engine.get_trial_balance(c, year),
                engine.get_dashboard_kpis(c, year), engine.get_bilan(year, company_id=c),
                engine.get_tcr(year, company_id=c), engine.closing_preflight(c, year).balances)
    expected = read()
    audit = rows(Path(db.db_path), "SELECT * FROM audit_log")
    with pytest.raises(Invalid):
        db.delete_account(c, code)
    with pytest.raises(Invalid):
        db.upsert_account(c, code, "", "", "Different")
    # Simulate inherited inactive history without modifying any posted line or guard.
    with db.conn:
        db.conn.execute("UPDATE accounts SET is_active=0 WHERE company_id=? AND code=?", (c, code))
    assert read() == expected
    assert code not in {a["code"] for a in db.get_accounts(c, only_detail=True)}
    assert expected[1]["totals"]["closing_debit"] == expected[1]["totals"]["closing_credit"] == 10
    assert expected[0][-1]["lines"][0]["tiers_id"] == party
    assert rows(Path(db.db_path), "SELECT * FROM audit_log")[:len(audit)] == audit
    item, = [i for i in chart_review.inventory(db, c, year) if i.reason == "inactive_history"]
    assert item.centimes == (-1000 if code == "101" else 1000)
    assert chart_review.inverse_review(db, c, year, entry, "2026-04-02", "Review")[0][-1] == 10
    with pytest.raises(Invalid):
        db.reverse_entry(c, year, entry, "2026-04-02", "Review")
    with pytest.raises(Invalid):
        engine.close_fiscal_year(c, year)
    assert len(db.get_fiscal_years(c)) == 1


def test_draft_dependencies(isolated_env):
    db, _, c, *_ = isolated_env
    db.upsert_account(c, "51202", "", "", "Local")
    entry = post(isolated_env, "51202", status="draft")
    with closing(Database(db.db_path)) as other, other.conn:
        other.conn.execute("UPDATE accounts SET is_active=0 WHERE code='51202'")
    with pytest.raises(Invalid):
        db.validate_entry(entry)
    db.delete_entry(entry)
    with pytest.raises(Invalid):
        db.delete_account(c, "51202")


@pytest.mark.parametrize("root", chart.MANDATORY)
def test_mandatory_subdivision_and_excel(isolated_env, root, tmp_path):
    db, engine, c, year, _ = isolated_env
    code = root+"001"
    with pytest.raises(Invalid):
        db.upsert_account(c, code, "", "", "Local", parent_code=root, is_tiers_required=0)
    path = excel(tmp_path, [code, "Local", root], header=["code", "label_fr", "parent_code"])
    assert import_excel(db, "accounts", c, path) == (1, [])
    assert db.get_account(c, code)["is_tiers_required"] == 1
    with pytest.raises(LinePartyError):
        post(isolated_env, code, "700")
    with pytest.raises(ExcelError, match="Row 2"):
        preview_import(db, "entries", c, excel(tmp_path, *sheet(account=code)), year)
    party = db.create_tiers(c, "A", "A")
    foreign = db.create_tiers(db.create_company("B", "B"), "B", "B")
    with pytest.raises(LinePartyError):
        post(isolated_env, code, "700", foreign)
    post(isolated_env, code, "700", party, amount="40")
    assert engine.get_tcr(year)["net_result"] == 40
    if root == "411":
        assert engine.get_bilan(year)["total_actif_net"] == 40


def test_preview_revision_and_lineage(isolated_env, tmp_path):
    db, _, c, y, _ = isolated_env
    path = excel(tmp_path, *(sheet(key="A")*2))
    plan = preview_import(db, "entries", c, path, y)
    db.upsert_account(c, "51203", "", "", "Local")
    with pytest.raises(ExcelError):
        commit_batch(db, plan)
    assert db.get_entries(y) == []
    assert import_excel(db, "entries", c, path, y) == (1, [])
    entry = db.get_entry(1)
    assert len(entry["lines"]) == 4 and entry["total_debit"] == Decimal("24.68")
    source = policy.trace(db, c, y, entry=1)
    assert source == policy.trace(db, c, y, reference="A")
    assert source_rows(db, c, y, 1, path)["rows"] == (2, 3, 4, 5)
    with pytest.raises(ExcelError):
        source_rows(db, c, y, 1, excel(tmp_path, *sheet("OTHER")))
    assert source[0]["batch"] == source[0]["operation_id"] and source[0]["file_sha256"] == plan.file_sha256
    inverse = db.reverse_entry(c, y, 1, "2026-04-02", "Correction")
    assert policy.trace(db, c, y, entry=inverse)[0]["original_entry_id"] == 1


@pytest.mark.parametrize("value", ["", "   ", "---", "A\nB", "IMP-001", "a"*161, "\u202eX"])
def test_invalid_reference(value):
    with pytest.raises(Invalid):
        policy.locator("2026-04-01", value)


def test_source_and_opening(isolated_env, tmp_path):
    db, engine, c, y, journals = isolated_env
    src = policy.Source("initial", "AN-1", "2026-01-01", "schedule-9")
    fy, journal = db.get_fiscal_year(y), db.get_journal(journals["AN"])
    policy.opening_origin(journal, fy, fy["start_date"], lines(), src)
    for bad in [None, policy.Source("voucher", "R", "2026-01-01", "id"),
                policy.Source("correction", "R", "2026-01-01", "id", original=1)]:
        with pytest.raises(Invalid):
            policy.opening_origin(journal, fy, fy["start_date"], lines(), bad)
    with pytest.raises(Invalid, match="performance"):
        post(isolated_env, "512", "700", journal="AN")
    with pytest.raises(ExcelError):
        preview_import(db, "entries", c, excel(tmp_path, *sheet(account="700", journal="AN")), y)
    post(isolated_env, "44567", "512", journal="AN", day="2026-01-01")
    post(isolated_env, "512", "700", amount="9.99")
    destination = engine.close_fiscal_year(c, y)
    opening = db.opening_entry_id(c, destination)
    assert policy.trace(db, c, destination, entry=opening)[0]["rollover_year"] == y
    amounts = {l["account_code"]: l["debit"]-l["credit"] for l in db.get_entry(opening)["lines"]}
    assert amounts == {"44567": 10, "512": Decimal("-0.01"), "120": Decimal("-9.99")}
    assert engine.get_tcr(destination)["net_result"] == 0


@pytest.mark.parametrize("code,reason", [("181", "liaison"), ("471", "aged_suspense"), ("581", "transfer"),
                                        ("530", "credit_cash")])
def test_clearance(isolated_env, code, reason):
    db, _, c, y, _ = isolated_env
    if not db.get_account(c, code):
        db.upsert_account(c, code, "", "", "Synthetic")
    post(isolated_env, "600" if code == "530" else "512", code)
    before = snapshot(db.db_path)
    def review(day):
        return chart_review.clearance(db, c, y, day, age_days=30)
    assert not review("2026-03-31")
    item, = review("2026-12-31")
    assert item.reason == reason and item.centimes == -1000 and item.lines == (2,)
    assert snapshot(db.db_path) == before
    if code != "530":
        assert review("2026-04-02")[0].disposition == "warning" and item.disposition == "pending_close"
        post(isolated_env, code, "512", day="2026-04-03")
        assert review("2026-04-03")[0].reason == "matched_candidate"
        with pytest.raises(Invalid, match="err_document_reference"):
            post(isolated_env, code, "512", day="2026-04-04", ref="")
        with historical_books() as old:
            findings = chart_review.clearance(old, 1, 1, "2026-04-04", age_days=30)
            assert any(i.reason == "unsupported_clearance" and i.code == code for i in findings)


@pytest.fixture(scope="module")
def protected(tmp_path_factory):
    f = team(tmp_path_factory.mktemp("scfd"))
    yield f
    f.maker.auth.close()
    f.checker.auth.close()


def test_protected_draft_evidence_and_roles(protected):
    f = protected
    a, b = f.client("Clerk"), f.client("Lead")
    with closing(a.auth), closing(b.auth):
        clerk, lead = Rehearsal(a.auth), Rehearsal(b.auth)
        for svc, token, c, y in [(Rehearsal(f.maker.auth), f.maker.token, 1, 1),
                                 (clerk, a.token, 2, 2), (lead, b.token, 1, 2)]:
            with pytest.raises(Denied):
                svc.chart_review(token, c, y)
        for client in (a, b):
            with pytest.raises(Denied):
                client.admin.accounting(client.token, "account.journal_configure_seed", Scope(1))
        for code in ("51", "104", "unknown", "512 "):
            with pytest.raises(Denied):
                clerk.create(a.token, 1, 1, f.od, "2026-04-01", lines(code))
        for args in [voucher(f)[:5], (*voucher(f)[:4], lines("512", "512"), *voucher(f)[5:])]:
            eid = clerk.create(a.token, *args)
            before = snapshot(f.path)
            with pytest.raises(Denied):
                lead.validate_entry(b.token, 1, 1, eid)
            assert snapshot(f.path) == before
            assert [(e["kind"], e["outcome"]) for e in stream(f)[-3:]] == [
                ("entry.validate", "intent"), ("entry.validate", "denied"), ("authorization.denied", "denied")]
        clerk.edit(a.token, 1, 1, eid, *voucher(f)[2:])
        lead.validate_entry(b.token, 1, 1, eid)
        event = stream(f, "operations")[-1]
        assert event["actor"] == f.users["Lead"] and event["build"] == event_format.BUILD
        assert rows(f.path, "SELECT reference,status FROM entries WHERE id=?", (eid,)) == [
            ("2026-04-15 SYN-723", "validated")]
        assert rows(f.path, "SELECT count(*) FROM audit_links WHERE operation=?", (event["operation"],)) == [(1,)]
        assert "SYN-723" not in json.dumps(stream(f)+stream(f, "operations"))
        assert not journal_store.verify(f.path, f.vault)["pending"]


@pytest.mark.parametrize("lang", ["ar", "fr", "en"])
def test_qt_review(protected, isolated_env, lang):
    app = QApplication.instance() or QApplication([])
    db, _, c, y, _ = isolated_env
    db.upsert_account(c, "51209", "", "", "Local", parent_code="512", is_active=0)
    with closing(AccountsView(db)) as view:
        view.set_context(c, y, lang)
        view.acc_search.setText("51209")
        assert view.isRightToLeft() == (lang == "ar")
        assert [view.acc_table.item(0, j).text() for j in (7, 8, 9)] == ["512", tr("no", lang), tr("no", lang)]
        with closing(AccountDialog(lang)) as dialog:
            dialog.code_edit.setText("411001")
            assert dialog.tiers_chk.isChecked() and not dialog.tiers_chk.isEnabled()
    shell = SecurityWindow(Authentication(protected.path))
    with closing(shell):
        shell.language.setCurrentIndex(["ar", "fr", "en"].index(lang))
        shell.show()
        shell.username.setText("Lead")
        shell.password.setText(protected.passwords["Lead"])
        shell.submit()
        finish(shell, app)
        shell.chart_button.click()
        panel = shell.chart_panel
        assert panel.isRightToLeft() == (lang == "ar") and panel.table.rowCount() == 154
        shell.auth.revoke()
        shell._poll()
        assert shell.chart_panel is None and panel.table.rowCount() == 0
        panel.refresh()
        assert not panel.table.rowCount()
    app.processEvents()


def test_anomalous_legacy_import_inventory(isolated_env, tmp_path):
    db, _, c, y, _ = isolated_env
    # This historic v7 alias contract permits a non-prefix parent in the same batch.
    path = excel(tmp_path, ["5301", "Child", "5302"], ["5302", "Parent", "530"],
                 header=["code", "label_fr", "parent_code"])
    assert import_excel(db, "accounts", c, path) == (2, [])
    with pytest.raises(Invalid, match="parent"):
        post(isolated_env, "5301")
    assert ("err_chart_parent", "5301") in {(i.reason, i.code) for i in chart_review.inventory(db, c, y)}
    with pytest.raises(ExcelError):
        preview_import(db, "entries", c, excel(tmp_path, *sheet(account="5301")), y)
    assert db.get_entries(y) == []


def test_two_auxiliaries_and_empty_positions(isolated_env):
    db, _, c, y, journals = isolated_env
    a, b = [db.create_tiers(c, code, code) for code in "AB"]
    j = db.get_journal(journals["OD"])
    policy.positions(j, lines("411", "411", a, b))
    post(isolated_env, "411", "411", a, b)
    assert len(db.get_entries(y)) == 1
    with pytest.raises(Invalid, match="empty_positions"):
        policy.positions(j, lines("411", "411", a, a) + lines("512", "512"))


def test_historical_gaps_are_observations(isolated_env):
    db, _, c, y, _ = isolated_env
    with pytest.raises(Invalid, match="err_document_reference"):
        post(isolated_env, ref="")
    post(isolated_env, ref="", status="draft")
    with db.conn:
        db.conn.execute("INSERT INTO accounts(company_id,code,class_num,account_type) VALUES(?,'7X',7,'detail')", (c,))
    before = snapshot(db.db_path)
    issues = chart_review.inventory(db, c, y)
    assert any(i.reason == "err_chart_code" and i.code == "7X" for i in issues)
    assert [i.lines for i in issues if i.reason == "missing_reference"] == [(1,), (2,)]
    assert not db.get_tiers(c) and snapshot(db.db_path) == before
    with pytest.raises(ContextError):
        chart_review.inventory(db, db.create_company("B", "B"), y)


def test_s23_no_result_reinterpretation(isolated_env):
    db, engine, c, y, journals = isolated_env
    for code in ("103", "109"):
        db.upsert_account(c, code, "", "", "Synthetic")
    db.save_entry(c, y, journals["OD"], "2026-04-01", "S23", "Synthetic",
                  [dict(account_code="512", debit=90), dict(account_code="109", debit=10),
                   dict(account_code="101", credit=100)])
    post(isolated_env, "512", "103", amount=5)
    assert {"103", "104", "106", "109"} <= {i.code for i in chart_review.inventory(db, c, y)
                                            if i.reason == "semantic_review"}
    totals = engine.get_trial_balance(c, y)["totals"]
    assert totals["closing_debit"] == totals["closing_credit"] == 105
    assert engine.get_bilan(y)["balanced"] is False  # still unresolved, expected target 95/95


def test_historical_build_chain_and_downgrade():
    fmt = event_format
    scope = [fmt.uid() for _ in range(3)]
    def old(prior):
        return fmt._header(scope, "events", prior, fmt.uid(), fmt.utc(), "clock.regression",
                           fmt.uid(), fmt.uid(), "observed", None, None, "system", None, [], {},
                           build="2B.3-dev.1")
    first = old([])
    current = fmt.make(scope, "events", [first], "clock.regression", "observed")
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE events(seq,event,operation,body)")
        for e in (first, current):
            conn.execute("INSERT INTO events VALUES(?,?,?,?)",
                         (e["sequence"], e["event"], e["operation"], canonical(e).decode()))
        assert fmt.chain(conn, scope, "events") == [first, current]
        with pytest.raises(Quarantine, match="Journal evidence"):
            old([first, current])


def test_migration_null_party(legacy):
    incomplete_v6(legacy, "validated")
    migration.migrate(legacy)
    before = snapshot(legacy)
    with closing(Database(legacy)) as db:
        issues = chart_review.inventory(db, 5, 9)
        missing, = [i for i in issues if i.reason == "missing_party"]
        assert (missing.code, missing.lines, missing.centimes) == ("530", (24,), 1)
        assert len(db.get_tiers(5)) == 1 and db.get_entry(31)["lines"][1]["tiers_id"] is None
    assert snapshot(legacy) == before


def test_v7_evidence_review(isolated_env):
    db, _, c, y, _ = isolated_env
    with pytest.raises(Invalid, match="err_document_reference"):
        post(isolated_env, "512", "512", ref="")
    with historical_books() as old:
        issues = [i for i in chart_review.inventory(old, 1, 1) if i.lines and max(i.lines) <= 2]
    assert [i.lines for i in issues if i.reason == "empty_positions"] == [(1, 2)]
    assert [i.lines for i in issues if i.reason == "missing_reference"] == [(1,), (2,)]


def test_report_sources(isolated_env):
    from app.ui.reports_view import BalanceView, GrandLivreView
    db, engine, c, y, _ = isolated_env
    app = QApplication.instance() or QApplication([])
    post(isolated_env)
    with db.conn:
        db.conn.execute("UPDATE accounts SET is_active=0 WHERE company_id=? AND code='512'", (c,))
    with closing(BalanceView(db, engine)) as trial, closing(GrandLivreView(db, engine)) as ledger:
        trial.set_context(c, y, "fr")
        ledger.set_context(c, y, "fr")
        assert trial._last_data["totals"]["closing_debit"] == 10
        assert [r["account_code"] for r in trial._last_data["rows"]] == ["101", "512"]
        assert "512" in str(ledger._flat_export_rows())
    app.processEvents()


def test_opening_and_correction_contract(isolated_env):
    db, _, c, y, journals = isolated_env
    fy = db.get_fiscal_year(y)
    origin = policy.Source("rollover", "closing", "2025-12-31", "ledger", original=12)
    policy.opening_origin(db.get_journal(journals["AN"]), fy, fy["start_date"], lines(), origin)
    with pytest.raises(Invalid):
        policy.opening_origin(db.get_journal(journals["OD"]), fy, fy["start_date"], lines(), origin)
    with pytest.raises(Invalid):
        policy.Source("correction", "R", "2026-04-01", "document").validate()
    policy.Source("correction", "R", "2026-04-01", "document", original=31).validate()
    policy.Source("import", "F", "2026-02-01", "sheet", batch="B", rows=(4, 5), sha256="a"*64).validate()


def test_cross_company_version(isolated_env):
    db, _, c, *_ = isolated_env
    a = chart.observe(db, c, date(2026, 1, 1), date(2026, 12, 31))
    other = db.create_company("B", "B")
    db.seed_scf_accounts(other)
    b = chart.observe(db, other, date(2027, 1, 1), date(2027, 12, 31))
    with pytest.raises(Invalid):
        a.compare(b)


def test_release_inventory():
    from app import candidate, release
    record = json.loads((DOCS/"SCFD_RELEASE.json").read_text(encoding="utf8"))
    assert record["digest"] == candidate.digest(record["inventory"])
    assert record["inventory"]["policy"] == "2B.4/1"
    current = json.loads((DOCS.parent/"phase2b4_1"/"SCFD_RELEASE.json").read_text(encoding="utf8"))
    assert current["inventory"] == release.inventory()
    assert current["digest"] == candidate.digest(current["inventory"])
    assert current["inventory"]["policy"] == "2B.4.1/1"
    with (DOCS/"POSTING_ENFORCEMENT_MATRIX.csv").open(encoding="utf8") as f:
        records = list(csv.DictReader(f))
    assert len(records) == len({r["path"] for r in records}) >= 30
    assert all(all(r.values()) and None not in r for r in records)


def test_result_vintages(isolated_env):
    db, engine, c, y, journals = isolated_env
    post(isolated_env, "512", "700", amount="100")
    next_year = engine.close_fiscal_year(c, y)
    db.save_entry(c, next_year, journals["OD"], "2027-02-01", "S15", "Synthetic cost",
                  lines("600", "512", amount="30"))
    assert engine.get_tcr(next_year, company_id=c)["net_result"] == -30
    third = engine.close_fiscal_year(c, next_year)
    assert engine.get_tcr(third, company_id=c)["net_result"] == 0
    for year, expected in [(next_year, {"512": 100, "120": -100}),
                           (third, {"512": 70, "120": -100, "129": 30})]:
        opening = db.get_entry(db.opening_entry_id(c, year), company_id=c, fiscal_year_id=year)
        assert len(opening["lines"]) == len(expected)
        assert {l["account_code"]: l["debit"] - l["credit"] for l in opening["lines"]} == expected


def test_scfc_preservation_manifest(tmp_path):
    from app import journal, snapshots
    from tests.rbac_demo import Fixture

    def fingerprints(path):
        _, schema, tables = snapshot(path)
        assert set(tables) == {name for kind, name, _, _ in schema if kind == "table"}
        return {k: (len(v), sha256(repr(v).encode("utf8")).hexdigest()) for k, v in tables.items()}

    f = Fixture(tmp_path)
    f.maker.auth.close()
    request = journal.upgrade_request(f.path, f.vault)
    evidence = json.loads(request)
    before = fingerprints(f.path)
    assert before["entries"][0] == 4 and before["entry_lines"][0] == 8
    assert before["audit_log"][0] == evidence["cutoff"]
    assert evidence["history"] and evidence["audit"] and evidence["predecessor"]
    saved = journal.upgrade(f.path, f.vault, **f.signed(request))
    assert snapshots.verify(saved.path) == saved and fingerprints(saved.path) == before
    after = fingerprints(f.path)
    assert before == {k: after[k] for k in before}
    assert rows(f.path, "PRAGMA integrity_check") == [("ok",)]
    assert not rows(f.path, "PRAGMA foreign_key_check")
    head = journal_store.verify(f.path, f.vault)
    assert not head["pending"] and head["generation"] == evidence["generation"]
    migration, = stream(f, "operations")
    assert migration["kind"] == "migration.scfd" and migration["previous"] == event_format.ZERO
    assert head["operations"] == [1, migration["digest"]]
    events = stream(f)
    assert head["events"] == [len(events), events[-1]["digest"]]
    assert head == journal_store.verify(f.path, f.vault)
