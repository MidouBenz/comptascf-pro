"""Real signed SCFD transitions, independently reopened evidence and fault injection."""
from contextlib import closing
import csv
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sqlite3

import pytest
from PySide6.QtWidgets import QApplication

from app import (authentication, auth_store, candidate, event_format as fmt, journal,
                 journal_schema, journal_store as store, rbac_store, release, snapshots)
from app.administration import Change
from app.authentication import Authentication, Denied, Retry
from app.authorization import Scope
from app.backup import BackupService
from app.candidate import Quarantine, canonical, digest
from app.candidate_schema import JOURNAL
from app.consultation import Consultation
from app.maintenance import control_dir, lock
from app.rehearsal import Rehearsal
from app.schema import SchemaError
from app.ui.journal import TEXT
from app.ui.security import SecurityWindow
from tests.event_journal_demo import convert, team, voucher
from tests.rbac_demo import Fixture
from tests.test_phase2b2a_identity import (AccountingEngine, Database, excel, import_entries_from_excel,
    keys, pins, preserved, reconcile_demo, snapshot, vault, voucher as excel_voucher)
from tests.test_phase2b2b_authentication import enroll, finish, signed, upgrade


def rows(path, sql, args=()):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as conn:
        return conn.execute(sql, args).fetchall()


def stream(f, table="events"):
    path = f.path if table == "operations" else f.vault / store.STORE
    return [json.loads(raw) for raw, in rows(path, f"SELECT body FROM {table} ORDER BY seq")]


@pytest.fixture(scope="module")
def group(tmp_path_factory):
    return team(tmp_path_factory.mktemp("journal"))


@pytest.fixture
def single(tmp_path):
    return convert(Fixture(tmp_path))


def test_canonical_and_time(monkeypatch):
    scope = [fmt.uid() for _ in range(3)]
    events = []
    for stamp in ("2026-01-01", "2026-01-01", "2025-12-30", "2027-01-01"):
        monkeypatch.setattr(fmt, "utc", lambda: stamp+"T12:00:00.123456+00:00")
        item = fmt.make(scope, "events", events, "clock.regression", "observed")
        events.append(item)
        unsigned = {k: v for k, v in reversed(item.items()) if k != "digest"}
        raw = json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("ascii")
        assert sha256(b"ComptaSCF/event/v1\0" + raw).hexdigest() == item["digest"]
        assert item["sequence"] == len(events) and item["previous"] == fmt.head(events[:-1])[1]
    assert [item["anomaly"] for item in events] == [None, None, "regression", "gap"]
    assert len({i[k] for i in events for k in ("operation", "correlation", "event")}) == 12


@pytest.mark.parametrize("params", [{"password": "no"}, {"verifier": "no"}, {"session": "no"},
    {"secret": "no"}, {"reason": "arbitrary"}, {"target": "x"*3000}, {"count": True}, {"proof": "data"}])
def test_allowlist(params):
    with pytest.raises(Quarantine):
        fmt.make([fmt.uid() for _ in range(3)], "events", [], "login.failed", "denied", params=params)


@pytest.mark.parametrize("fault", ["gap", "duplicate", "swap", "digest", "previous", "timestamp",
                                   "installation", "lineage", "generation", "stream", "actor"])
def test_chain_corruption(group, fault):
    events = stream(group)
    scope = [events[0][k] for k in ("installation", "lineage", "generation")]
    if fault in ("installation", "lineage", "generation"):
        scope[("installation", "lineage", "generation").index(fault)] = fmt.uid()
    elif fault == "gap":
        del events[2]
    elif fault == "duplicate":
        events.insert(1, events[0])
    elif fault == "swap":
        events[1], events[2] = events[2], events[1]
    else:
        events[1][fault] = fmt.uid()
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE events(seq,event,operation,body)")
        conn.executemany("INSERT INTO events VALUES(?,?,?,?)",
                         [(i, e["event"], e["operation"], canonical(e).decode()) for i, e in enumerate(events, 1)])
        with pytest.raises((Quarantine, ValueError)):
            fmt.chain(conn, scope, "events")


@pytest.mark.parametrize("fixture", ["demo", "history"])
def test_financial_history(tmp_path, keys, vault, fixture):
    path = tmp_path / "books.db"
    with closing(Database(path)) as db:
        if fixture == "demo":
            company, year = db.ensure_initial_data()
        else:
            db.conn.execute("PRAGMA journal_mode=WAL")
            company = db.create_company("A", "A")
            db.seed_scf_accounts(company)
            db.seed_default_journals(company)
            year = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
            sheet = excel(tmp_path, *excel_voucher(), *excel_voucher("B"))
            assert import_entries_from_excel(db, company, year, sheet) == (2, [])
            db.reverse_entry(company, year, 2, "2026-12-31", "Correction")
            engine = AccountingEngine(db)
            engine.close_fiscal_year(company, year, confirmed=engine.closing_preflight(company, year))
    before = snapshot(path)
    backup = candidate.prepare(path, vault, origin="migration", **pins(keys))
    enroll(path, vault, keys)
    upgrade(path, vault, keys)
    rbac_store.upgrade(path, vault, **signed(keys, rbac_store.upgrade_request(path, vault)))
    scfc = snapshot(path)
    request = journal.upgrade_request(path, vault)
    with pytest.raises(Quarantine):
        journal.upgrade(path, vault, **signed(keys, request+b"!"))
    saved = journal.upgrade(path, vault, **signed(keys, request))
    assert snapshots.verify(saved.path) == saved and snapshot(saved.path) == scfc
    preserved(path, before, backup)
    assert rows(path, "PRAGMA application_id") == [(JOURNAL,)]
    assert rows(path, "SELECT count(*) FROM sqlite_schema WHERE type='trigger'") == [(189,)]
    assert not rows(path, "SELECT * FROM audit_links")
    assert all(snapshot(path)[2][k] == v for k, v in scfc[2].items())
    with pytest.raises(Quarantine):
        journal.upgrade(path, vault, **signed(keys, request))
    if fixture == "history":
        assert all(before[2][k] for k in ("entry_reversals", "fiscal_closings", "import_batches", "import_vouchers"))
        return
    reconcile_demo(path, company, year)
    assert [len(before[2][k]) for k in ("entries", "entry_lines", "audit_log")] == [13, 38, 232]
    records = rows(path, """SELECT j.journal_type,l.account_code,l.debit_centimes,l.credit_centimes
        FROM entries e JOIN journals j ON e.journal_id=j.id JOIN entry_lines l ON e.id=l.entry_id
        WHERE e.status='validated' AND e.company_id=? AND e.fiscal_year_id=?""", (company, year))
    net = {}
    for _, code, debit, credit in records:
        net[code] = net.get(code, 0) + debit - credit
    for opening, expected in ((True, 220000000), (False, 430700000)):
        subset = [r for r in records if (r[0] == "opening") == opening]
        assert sum(r[2] for r in subset) == sum(r[3] for r in subset) == expected
    assert sum(net.values()) == 0 and sum(max(v, 0) for v in net.values()) == 406900000
    income = -sum(v for code, v in net.items() if code[0] in "67")
    assets = sum(net[k] for k in ("2183", "300", "411", "44562", "44566", "512", "530"))
    claims = income - sum(net[k] for k in ("101", "106", "401", "421", "431", "442", "4457"))
    assert income == 20220000 and assets == claims == 332120000


def test_interrupted_conversion(tmp_path, monkeypatch):
    f = Fixture(tmp_path)
    before = snapshot(f.path)
    request = journal.upgrade_request(f.path, f.vault)
    monkeypatch.setattr(journal, "_header", lambda *a: (_ for _ in ()).throw(OSError()))
    with pytest.raises(OSError):
        journal.upgrade(f.path, f.vault, **f.signed(request))
    assert snapshot(f.path) == before == snapshot(next(f.vault.glob("*.scfc.bak")))
    with pytest.raises(Quarantine):
        Authentication(f.path)


def test_attribution_and_cascade(group):
    clerk = group.client("Clerk")
    svc = Rehearsal(clerk.auth)
    with pytest.raises(TypeError):
        svc.create(clerk.token, *voucher(group), actor=group.users["Lead"])
    first = len(stream(group, "operations"))
    entry = svc.create(clerk.token, *voucher(group))
    svc.edit(clerk.token, 1, 1, entry, *voucher(group)[2:])
    svc.delete(clerk.token, 1, 1, entry, "duplicate")
    headers = stream(group, "operations")[first:]
    assert [h["kind"] for h in headers] == ["draft.create", "draft.edit", "draft.delete"]
    for h, count in zip(headers, (3, 5, 3)):
        assert h["actor"] == group.users["Clerk"] and h["session"] == clerk.auth._session.reference
        assert h["params"]["entry"] == entry and h["params"]["count"] == count
        assert h["params"]["credential"] == 1 and h["params"]["authorization"] == 2
        links = rows(group.path, """SELECT a.operation_id,a.company_id,a.fiscal_year_id,l.lineage,l.generation
            FROM audit_links l JOIN audit_log a USING(event_id) WHERE l.operation=?""", (h["operation"],))
        assert links == [(h["operation"], 1, 1, h["lineage"], h["generation"])] * count
    assert not rows(group.path, "SELECT * FROM entry_lines WHERE entry_id=?", (entry,))
    assert rows(group.path, "SELECT operation_id,writing FROM audit_meta") == [(None, 0)]
    assert not rows(group.path, "SELECT 1 FROM audit_log WHERE actor_id IS NOT NULL")
    assert not rows(group.path, """SELECT 1 FROM audit_log a LEFT JOIN audit_links l USING(event_id)
        WHERE event_id>(SELECT audit_cutoff FROM installation_state) AND l.operation IS NULL""")
    clerk.auth.close()


def test_distinct_checker(group):
    clerk, lead = group.client("Clerk"), group.client("Lead")
    a, b = Rehearsal(clerk.auth), Rehearsal(lead.auth)
    own = b.create(lead.token, *voucher(group))
    other = a.create(clerk.token, *voucher(group))
    b.edit(lead.token, 1, 1, other, *voucher(group)[2:])
    with pytest.raises(Denied):
        a.delete(clerk.token, 1, 1, own, "duplicate")
    for entry in (own, other, 2):
        with pytest.raises(Denied):
            b.validate_entry(lead.token, 1, 1, entry)
    a.edit(clerk.token, 1, 1, other, *voucher(group)[2:])
    b.validate_entry(lead.token, 1, 1, other)
    assert stream(group, "operations")[-1]["actor"] == group.users["Lead"]
    assert rows(group.path, "SELECT status FROM entries WHERE id=?", (other,)) == [("validated",)]
    for imported in (False, True):
        with pytest.raises(Denied):
            b.rehearse_posting(lead.token, Scope(1, 1), "validated", imported=imported)
    with pytest.raises(Denied):
        b.delete(lead.token, 1, 1, other, "duplicate")
    assert len(a.trial_totals(clerk.token, 1, 1, 3)) == 2
    with pytest.raises(Denied):
        a.trial_totals(clerk.token, 1, 1, 2)


@pytest.mark.parametrize("sql", ["INSERT INTO settings VALUES('theme','x')", "DELETE FROM entries WHERE id=2",
    "UPDATE audit_meta SET writing=1", "DELETE FROM operations", "UPDATE operations SET seq=seq",
    "INSERT OR REPLACE INTO operations SELECT * FROM operations",
    "INSERT INTO audit_links VALUES(1,'x','x','x')", "DELETE FROM generation",
    "UPDATE credentials SET credential_revision=credential_revision+1, verifier='x'"])
def test_untrusted_connection(group, sql):
    with closing(sqlite3.connect(group.path)) as conn:
        conn.execute("PRAGMA recursive_triggers=OFF")
        with pytest.raises(sqlite3.Error):
            conn.execute(sql)


@pytest.mark.parametrize("fault", ["missing", "duplicate", "foreign", "unexpected", "header", "intent", "scope"])
def test_atomicity(group, fault, monkeypatch):
    client = group.client("Clerk")
    before = snapshot(group.path)
    original = journal_schema.effects
    if fault in ("missing", "duplicate", "foreign", "unexpected"):
        def damaged(conn, after):
            result = original(conn, after)
            if after != before[2]["audit_log"][-1][0] or not result:
                return result
            if fault == "missing":
                return result[:-1]
            if fault == "duplicate":
                return result + result[-1:]
            if fault == "foreign":
                return [(*result[0][:-1], fmt.uid()), *result[1:]]
            return [(result[0][0], "entry.validated", *result[0][2:]), *result[1:]]
        monkeypatch.setattr(journal_schema, "effects", damaged)
    if fault == "header":
        monkeypatch.setattr(journal, "_header", lambda *args: (_ for _ in ()).throw(OSError()))
    if fault == "intent":
        monkeypatch.setattr(store, "_append", lambda *a, **kw: (_ for _ in ()).throw(OSError()))
    with pytest.raises(Denied):
        args = list(voucher(group))
        if fault == "scope":
            args[1] = 2
        Rehearsal(client.auth).create(client.token, *args)
    assert before == snapshot(group.path)
    if fault not in ("intent", "scope"):
        assert [e["outcome"] for e in stream(group) if e["kind"] == "draft.create"][-2:] == ["intent", "failed"]


def test_acknowledgment_restart(group, monkeypatch):
    client = group.client("Clerk")
    before = len(stream(group, "operations"))
    with monkeypatch.context() as m:
        m.setattr(store, "_ack", lambda *a: (_ for _ in ()).throw(OSError()))
        with pytest.raises(Denied):
            Rehearsal(client.auth).create(client.token, *voucher(group))
    assert store.verify(group.path, group.vault)["pending"]
    with pytest.raises(Quarantine):
        Authentication(group.path)
    after = snapshot(group.path)
    assert len(after[2]["operations"]) == before + 1
    assert store.reconcile(group.path, group.vault) == "reconciled"
    assert store.reconcile(group.path, group.vault) == "current"
    assert snapshot(group.path) == after
    with pytest.raises(Quarantine):
        store._ack(group.vault, client.auth._journal, stream(group, "operations")[-1])


def test_interrupted_intent(single):
    f = single
    state = candidate.read_record(f.vault / auth_store.STATE)
    intent = store._append(f.vault, f.maker.auth._journal, "administration.requested", "intent",
                           actor=f.users["Maker"], session=f.maker.auth._session.reference, source="session",
                           params=dict(before=state["binding"], request=fmt.uid(), credential=1, authorization=1))
    store._append(f.vault, f.maker.auth._journal, intent["kind"], "uncertain", **store._reference(intent))
    before = snapshot(f.path)
    assert store.reconcile(f.path, f.vault) == "no_commit"
    assert stream(f)[-1]["outcome"] == "no_commit" and snapshot(f.path) == before


def test_external_publication_hold(single, monkeypatch):
    f = single
    monkeypatch.setattr(rbac_store, "_confirm", lambda *a: (_ for _ in ()).throw(OSError()))
    with pytest.raises(Denied):
        f.maker.auth.change_password(f.maker.token, f.maker.password, secrets.token_urlsafe(18))
    assert "pending" in candidate.read_record(f.vault / auth_store.STATE)
    assert stream(f, "operations")[-1]["kind"] == "password.changed"
    with pytest.raises(Quarantine):
        store.reconcile(f.path, f.vault)
    with pytest.raises(Quarantine):
        Authentication(f.path)


def test_authentication_security(single):
    f = single
    instance = Authentication(f.path)
    for name in ("Unknown", "Maker"):
        with pytest.raises(Denied):
            instance.login(name, "private bad credential")
    with pytest.raises(Denied):
        instance.reject_recovery()
    client = f.maker
    token = client.token
    with pytest.raises(Denied):
        client.auth.step_up(token, "incorrect", b"private purpose")
    client.proof(b"private purpose")
    client.auth.lock()
    with pytest.raises(Denied):
        client.auth.validate(token)
    token = client.auth.login("Maker", client.password)
    client.auth.logout()
    token = client.auth.login("Maker", client.password)
    peer = f.client("Maker")
    new = secrets.token_urlsafe(18)
    client.auth.change_password(token, client.password, new)
    with pytest.raises(Denied):
        peer.auth.validate(peer.token)
    events = stream(f)
    kinds = {e["kind"] for e in events}
    assert {"login.succeeded", "session.created", "session.locked", "session.unlocked", "session.stale",
            "recovery.rejected", "step_up.succeeded", "step_up.denied", "password.changed", "session.revoked",
            "session.logout", "enrollment.first"} <= kinds
    failures = [e for e in events if e["kind"] == "login.failed"]
    assert len(failures) == 2 and all(e["actor"] is None and e["source"] == "unverified" for e in failures)
    payload = canonical(events + stream(f, "operations")).decode()
    for forbidden in ("Unknown", "private", client.password, new, token.hex(), "$argon2", "verifier", "handoff"):
        assert forbidden not in payload


def test_expiration_and_throttle(single, monkeypatch):
    f = single
    start = authentication._now()
    monkeypatch.setattr(authentication, "_now", lambda: tuple(t+901*10**9 for t in start))
    with pytest.raises(Denied):
        f.maker.auth.validate(f.maker.token)
    assert "session.expired" in [e["kind"] for e in stream(f)]
    for _ in range(5):
        with pytest.raises(Denied):
            f.maker.auth.login("Nobody", "wrong")
    with pytest.raises(Retry):
        f.maker.auth.login("Nobody", "wrong")
    assert stream(f)[-1]["kind"] == "attempt.throttled"


def test_administration(group):
    ops = stream(group, "operations")
    decisions = [e for e in ops if e["kind"] == "administration.grant"]
    assert len(decisions) >= 3
    for event in decisions:
        params = event["params"]
        assert event["actor"] == params["reviewer"] == group.users["Checker"]
        assert params["requester"] == group.users["Maker"] and params["membership_revision"] >= 1
        assert rows(group.path, "SELECT outcome FROM decisions WHERE request_id=?", (params["request"],)) == [
            ("consumed",)]
    assert any(h["params"].get("action") == "second" and h["source"] == "custody" for h in ops)
    assert all(h["params"].get("proof") for h in ops if h["kind"] in fmt.ADMIN)


def test_revocation_and_review(single):
    f = single
    f.enroll("Checker", "second")
    target = f.enroll("Worker")
    f.apply("grant", "Worker", 1, "Accountant")
    worker = f.client("Worker")
    request = f.maker.request(Change("profile", target, display="Test Profile"))
    review = f.checker.review(request)
    f.checker.decide(request, False)
    with pytest.raises(Denied):
        f.checker.admin.decide(f.checker.token, review, False, f.checker.proof(review.intent(False)))
    f.apply("revoke", "Worker", 1, "Accountant")
    with pytest.raises(Denied):
        worker.admin.choices(worker.token)
    f.apply("promote", "Worker")
    f.apply("demote", "Worker")
    peer = f.client("Worker")
    f.apply("disable", "Worker")
    with pytest.raises(Denied):
        peer.auth.validate(peer.token)
    with pytest.raises(Denied):
        f.client("Worker")
    f.enroll("Worker", "enable")
    enabled = f.client("Worker")
    assert enabled.admin.choices(enabled.token) == ()
    assert {"administration."+k for k in ["rejected", "revoke", "promote", "demote", "disable",
                                          "enable.approved"]} <= {h["kind"] for h in stream(f, "operations")}
    assert any(e["outcome"] == "denied" and e["kind"] == "administration.rejected" for e in stream(f))


@pytest.mark.parametrize("fault", ["missing", "old", "head", "restore", "database", "locked", "limit"])
def test_outage(single, fault, monkeypatch):
    f = single
    storage = f.vault / store.STORE
    service = f.maker
    if fault == "missing":
        storage.rename(storage.with_suffix(".lost"))
    if fault == "old":
        old = storage.read_bytes()
        service.admin.overview(service.token)
        storage.write_bytes(old)
    if fault == "head":
        (f.vault / store.HEAD).write_text("{}")
    if fault == "restore":
        (control_dir(f.path) / "restore.json").write_text("{}")
    if fault == "database":
        f.path.rename(f.path.with_suffix(".offline"))
    if fault == "locked":
        with lock(f.vault / "events.lock"), pytest.raises(Denied):
            service.admin.overview(service.token)
    if fault == "limit":
        monkeypatch.setattr(store, "LIMIT", len(stream(f)))
    with pytest.raises(Denied):
        service.admin.overview(service.token)
    service.auth.lock()
    service.auth.logout()
    assert service.auth._session is None
    if fault not in ("limit", "locked"):
        with pytest.raises(Quarantine):
            Authentication(f.path)
    with pytest.raises(SchemaError):
        Database(f.path)
    assert storage.exists() == (fault != "missing")


def test_emergency_logout(single, monkeypatch):
    f = single
    second = f.client("Maker")
    with monkeypatch.context() as m:
        m.setattr(store, "_append", lambda *a, **k: (_ for _ in ()).throw(OSError()))
        f.maker.auth.logout()
        second.auth.lock()
        for auth in (f.maker.auth, second.auth):
            assert auth.evidence_incident and auth._session is None
        with pytest.raises(Denied):
            f.maker.auth.login("Maker", f.maker.password)
        assert f.maker.auth._session is None
    f.maker.auth.login("Maker", f.maker.password)
    assert any(e["kind"] == "evidence.gap" for e in stream(f))


def test_signed_checkpoint_and_backup(single):
    f = single
    args = f.path, f.vault
    signed_cut = f.signed(store.checkpoint_request(*args))
    proof = store.checkpoint(*args, **signed_cut)
    assert store.verify(*args, expected_witness=proof)["witness"] == proof
    with pytest.raises(Quarantine):
        store.checkpoint(*args, **signed_cut)
    with pytest.raises(Quarantine):
        store.verify(*args, expected_witness="a"*64)
    image = store.backup_journal(*args, **f.signed(store.backup_request(*args)))
    manifest = candidate.read_record(snapshots.manifest(image))
    assert manifest["sha256"] == snapshots.checksum(image) and manifest["witness"] == proof
    assert rows(image, "SELECT count(*) FROM events")[0][0] == manifest["tip"][0]
    with pytest.raises(SchemaError):
        snapshots.create_snapshot(f.path, f.vault, "manual")
    with pytest.raises(SchemaError):
        BackupService(f.path).restore_backup(f.backup, confirmed=True)
    seal = f.vault / (proof+".seal")
    seal.write_text("{}")
    with pytest.raises(Quarantine):
        Authentication(f.path)


def test_witness_truncation(single):
    f = single
    args = f.path, f.vault
    old = (f.vault / store.STORE).read_bytes()
    f.maker.admin.overview(f.maker.token)
    store.checkpoint(*args, **f.signed(store.checkpoint_request(*args)))
    (f.vault / store.STORE).write_bytes(old)
    state = candidate.read_record(f.vault / store.HEAD)
    state["tip"] = fmt.head(stream(f))
    snapshots.write_json(f.vault / store.HEAD, state)
    with pytest.raises(Quarantine):
        Authentication(f.path)


def test_accounting_only_rewind(single):
    f = single
    old = f.path.read_bytes()
    f.maker.auth.change_password(f.maker.token, f.maker.password, secrets.token_urlsafe(18))
    f.path.write_bytes(old)
    with pytest.raises(Quarantine):
        Authentication(f.path)


def test_consultation(group):
    lead, maker, reader = (group.client(login) for login in ("Lead", "Maker", "Reader"))
    before = snapshot(group.path)
    count = len(stream(group))
    service = Consultation(lead.auth)
    projection = service.view(lead.token, company=1)
    assert len(stream(group)) == count+1 and stream(group)[-1]["kind"] == "journal.company"
    assert projection == service.view(lead.token, company=1)
    assert projection["verified"] and not projection["pending"]
    assert all(r["company"] == 1 and r["category"] in ("historical", "accounting") for r in projection["rows"])
    assert not any(r["actor"] for r in projection["rows"] if r["source"] == "historical")
    assert not any(v in str(projection) for v in ("Client A", "Synthetic", "phone", "snapshot", "before_json"))
    for user, company in ((maker, 1), (lead, None), (reader, 1), (lead, 2)):
        with pytest.raises(Denied):
            Consultation(user.auth).view(user.token, company=company)
    admin = Consultation(maker.auth).view(maker.token)
    assert admin["rows"] and all(row["category"] in ("administration", "security") for row in admin["rows"])
    assert Consultation(reader.auth).view(reader.token, company=2)["rows"]
    assert not service.view(lead.token, company=1, start="2099-01-01")["rows"]
    assert before == snapshot(group.path)


@pytest.mark.parametrize("choice", ["overview", "choices", "consult", "totals"])
def test_withhold_on_failure(group, monkeypatch, choice):
    client = group.client("Maker" if choice == "overview" else "Lead")
    old = store._append

    def refuse(*args, **kwargs):
        if args[3] == "released":
            raise OSError("simulated")
        return old(*args, **kwargs)
    monkeypatch.setattr(store, "_append", refuse)
    with pytest.raises(Denied):
        if choice == "overview":
            client.admin.overview(client.token)
        elif choice == "choices":
            client.admin.choices(client.token)
        elif choice == "consult":
            Consultation(client.auth).view(client.token, company=1)
        else:
            Rehearsal(client.auth).trial_totals(client.token, 1, 1)
    assert client.auth._session is None


@pytest.mark.parametrize("index", [0, 1, 2])
def test_qt_journal(group, index):
    app = QApplication.instance() or QApplication([])
    shell = SecurityWindow(Authentication(group.path))
    shell.language.setCurrentIndex(index)
    shell.show()
    try:
        shell.username.setText("Lead")
        shell.password.setText(group.passwords["Lead"])
        shell.submit()
        finish(shell, app)
        shell.journal_button.click()
        view = shell.journal_panel
        assert view.isRightToLeft() == (index == 0)
        assert view.table.rowCount() and TEXT["ok"][index] in view.status.text()
        assert view.table.item(view.table.rowCount()-1, 3).text() == TEXT["historical"][index]
        view.fields["category"].setText("security")
        view.refresh()
        assert not view.table.rowCount()
        view.fields["category"].clear()
        view.refresh()
        assert view.table.rowCount()
        if index == 0:
            shell.auth.revoke()
            shell._poll()
        elif index == 1:
            shell.lock()
        else:
            shell.logout()
        assert shell.journal_panel is None and not view.table.rowCount() and not shell._token
        view.refresh()
        assert not view.table.rowCount()
    finally:
        shell.close()
        app.processEvents()


def test_interrupted_retention_receipt(single, monkeypatch):
    f = single
    args = f.path, f.vault
    with monkeypatch.context() as m:
        m.setattr(store, "_file_receipt", lambda *a: (_ for _ in ()).throw(OSError()))
        with pytest.raises(OSError):
            store.backup_journal(*args, **f.signed(store.backup_request(*args)))
    assert store.verify(*args)["pending"]
    assert stream(f)[-1]["outcome"] == "staged"
    assert store.reconcile(*args) == "reconciled"
    assert store.reconcile(*args) == "current"
    assert len(list(f.vault.glob("*.journal.bak"))) == 1


def test_deviations(group):
    with closing(Authentication(group.path, idle_seconds=60)) as auth:
        token = auth.login("Maker", group.passwords["Maker"])
        assert release.SettingsReview(auth).deviations(token) == {"idle_seconds": dict(default=900, current=60)}
    assert stream(group)[-3]["kind"] == "settings.review"


def test_closed_scope_filter(group):
    lead = group.client("Lead")
    entry = Rehearsal(lead.auth).create(lead.token, *voucher(group))
    header = stream(group, "operations")[-1]
    assert header["params"]["entry"] == entry
    day = header["timestamp"][:10]
    result = Consultation(lead.auth).view(lead.token, company=1, actor=group.users["Lead"], start=day,
                                         end=day, outcome="committed", operation=header["operation"])
    assert [r["digest"] for r in result["rows"]] == [header["digest"]]


def test_stale_qt_login(group):
    app = QApplication.instance() or QApplication([])
    shell = SecurityWindow(Authentication(group.path))
    shell.show()
    try:
        shell.username.setText("Maker")
        shell.password.setText(group.passwords["Maker"])
        shell.submit()
        shell.lock()
        finish(shell, app)
        assert not shell._token and not shell.journal_panel and not shell.journal_button.isVisible()
    finally:
        shell.close()
        app.processEvents()


def test_proposal(group, monkeypatch):
    from app import administration
    maker, checker = group.client("Maker"), group.client("Checker")
    message = maker.request(Change("revoke", group.users["Reader"], 2, "Read_only_auditor"))
    request = json.loads(message)
    assert checker.admin.signing_request(checker.token, request["id"]) == message
    with monkeypatch.context() as m:
        m.setattr(administration.time, "time", lambda: request["expires"] + 1)
        checker.admin.expire(checker.token, request["id"])
    assert stream(group, "operations")[-1]["kind"] == "administration.expired"
    with pytest.raises(Denied):
        administration.complete_enrollment(group.path, request["id"], secrets.token_bytes(32),
                                             secrets.token_urlsafe(), **group.signed(message))
    assert stream(group)[-1]["kind"] == "recipient.denied"


def test_release_and_coverage():
    inventory = release.inventory()
    authority = fmt.uid()
    for outcome in ("applied", "failed", "rolled_back"):
        record = release.update_record("2B.2C", digest(inventory), authority, outcome)
        assert record["outcome"] == outcome and record["authority"] == authority
    with pytest.raises(Quarantine):
        release.update_record("2B.2C", fmt.ZERO, authority, "applied")
    docs = Path(__file__).parents[1] / "docs"
    with (docs/"phase2b3/EVENT_OPERATION_COVERAGE_MATRIX.csv").open(encoding="utf8") as file:
        items = list(csv.DictReader(file))
    with (docs/"phase2b2c/AUTHORIZATION_ENFORCEMENT_MATRIX.csv").open(encoding="utf8") as file:
        prior = list(csv.DictReader(file))
    assert len(prior) == 145
    assert all((row["permission"], row["path_or_shared_call_group"]) ==
               (items[i]["permission"], items[i]["path_or_shared_call_group"]) for i, row in enumerate(prior))
    assert fmt.KINDS <= {r["id"] for r in items}
    assert all(r["production"] == "blocked" and all(r.values()) for r in items)


def test_missing_required_actor():
    with pytest.raises(Quarantine):
        fmt.make([fmt.uid() for _ in range(3)], "events", [], "draft.create", "intent",
                 company=1, years=[1], params=dict(before=fmt.ZERO, authorization=1, credential=1))


def test_direct_operational_append(single):
    f = single
    with closing(sqlite3.connect(f.vault/store.STORE)) as conn:
        for sql in ("DELETE FROM events", "UPDATE events SET body='{}'",
                    "INSERT OR REPLACE INTO events SELECT * FROM events"):
            with pytest.raises(sqlite3.Error):
                conn.execute(sql)
    assert store.verify(f.path, f.vault)["pending"] is False


def test_automatic_lock(single):
    single.maker.auth.lock(automatic=True)
    assert [i["kind"] for i in stream(single)[-2:]] == ["session.automatic", "session.revoked"]
