"""Only real signed, disposable installations. Never fabricate grants or sessions."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import csv
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import secrets
import shutil
import sqlite3
from threading import Barrier
from uuid import uuid4

import pytest
from PySide6.QtWidgets import QApplication, QLineEdit

from app import administration, authentication, auth_store, candidate, rbac_store, snapshots
from app.administration import Administration, Change, complete_enrollment, nomination
from app.authentication import Authentication, Denied
from app.authorization import Scope, maker_check, template
from app.backup import BackupService
from app.candidate import Quarantine
from app.permissions import CATALOG, ROLES
from app.rbac_schema import RBAC
from app.schema import SchemaError
from app.ui.security import SecurityWindow
from tests.rbac_demo import Fixture
from tests.test_phase2b2a_identity import (AccountingEngine, Database, excel, import_entries_from_excel,
    keys, pins, preserved, reconcile_demo, scalar, snapshot, vault, voucher)
from tests.test_phase2b2b_authentication import enroll, finish, signed, upgrade


@pytest.fixture(scope="module")
def team(tmp_path_factory):
    group = Fixture(tmp_path_factory.mktemp("team"))
    group.populate()
    return group


@pytest.fixture
def pair(tmp_path):
    group = Fixture(tmp_path)
    group.enroll("Checker", "second")
    return group


def pending(group, action="enroll"):
    secret = secrets.token_bytes(32)
    change = nomination(action, "Nominee", "Test User", uuid4().hex, sha256(secret).hexdigest())
    body = group.maker.request(change)
    return body, dict(database=group.path, request_id=json.loads(body)["id"], secret=secret,
                      password=secrets.token_urlsafe(18), **group.signed(body))


def test_exact_catalog():
    root = Path(__file__).parents[1] / "docs"
    source = root / "phase2b0/05_RBAC_PERMISSION_MATRIX.csv"
    assert source.read_bytes() == (root / "phase2b2c/RBAC_PERMISSION_MATRIX.csv").read_bytes()
    rows = list(csv.DictReader(source.read_text(encoding="utf8").splitlines()))
    assert len(CATALOG) == len(rows) == 44
    for row in rows:
        for role in ROLES:
            for value, flag in (("Allow", "A"), ("Request", "R")):
                if row[role] == value:
                    template(role, row["permission"], row["scope"], flag)
                else:
                    with pytest.raises(Denied):
                        template(role, row["permission"], row["scope"], flag)
    with pytest.raises(Denied):
        template("Unknown", "entry.view", "year")
    with pytest.raises(TypeError):
        CATALOG["entry.validate"] = ("year", "AAAA")


@pytest.mark.parametrize("login,company,allowed,denied", [
    ("Maker", 1, (), ("entry.view", "company.configure", "draft.create", "audit.view")),
    ("Clerk", 1, ("entry.view", "draft.create", "excel.preview_commit", "party.create_edit"),
     ("accounting.export", "masters.export", "audit.view", "account.journal_configure_seed", "entry.validate")),
    ("Lead", 1, ("entry.view", "entry.validate", "draft.edit", "entry.reverse", "accounting.export",
                 "year.close", "report.issue_print_reissue", "masters.export"), ("company.delete",)),
    ("Reader", 2, ("entry.view", "audit.view", "books.statements_g50_view"),
     ("accounting.export", "draft.create", "party.create_edit", "excel.preview_commit", "year.close")),
])
def test_roles_and_freeze(team, login, company, allowed, denied):
    client = team.client(login)
    service, token = client.admin, client.token
    for permission in (*allowed, *denied, "entry.modify_validated", "privacy.carnet_release",
                       "inspection.disclose", "audit.delete_edit", "unknown"):
        entry = {"entry.validate": 2, "draft.edit": 2, "entry.reverse": 1}.get(permission)
        scope = Scope(company, company if CATALOG.get(permission, (None,))[0] == "year" else None, entry)
        if permission in allowed:
            assert service.rehearse(token, permission, scope) == "conditional-only"
        else:
            with pytest.raises(Denied):
                service.rehearse(token, permission, scope)
        with pytest.raises(Denied):
            service.accounting(token, permission, scope)
    assert [c[0] for c in service.choices(token)] == ([] if login == "Maker" else [company])
    for invalid in (None, team.users[login], b"0" * 32, team.client(login).token):
        with pytest.raises(Denied):
            service.choices(invalid)
    if login != "Maker":
        with pytest.raises(Denied):
            service.overview(token)
        with pytest.raises(Denied):
            service.request(token, Change("disable", team.users["Clerk"]), None)


@pytest.mark.parametrize("scope", [
    None, Scope(1), Scope(1, True), Scope("1", 1), Scope(1, 0), Scope(1, 2), Scope(2, 2),
    Scope(1, 1, 3), Scope(1, 1, party=2), Scope(1, 1, journal=9999), Scope(1, 1, account=9999),
])
def test_scope(team, scope):
    clerk = team.client("Clerk")
    with pytest.raises(Denied):
        clerk.admin.rehearse(clerk.token, "entry.view", scope)


def test_comparison_and_cross_company_resources(team):
    clerk = team.client("Clerk")
    for table in ("journals", "accounts"):
        other = scalar(team.path, f"SELECT min(id) FROM {table} WHERE company_id=2")
        with pytest.raises(Denied):
            clerk.admin.rehearse(clerk.token, "entry.view", Scope(1, 1, **{table[:-1]: other}))
    report = "books.statements_g50_view"
    assert clerk.admin.rehearse(clerk.token, report, Scope(1, 1), Scope(1, 3))
    for other in (Scope(1, 2), Scope(2, 2), Scope(1), Scope(2, 3)):
        with pytest.raises(Denied):
            clerk.admin.rehearse(clerk.token, report, Scope(1, 1), other)


def test_owner_and_checker(team):
    actor, other = team.users["Clerk"], team.users["Lead"]
    maker_check("draft.edit", actor, actor, actor, supervisor=False)
    maker_check("entry.validate", other, actor, actor, supervisor=True)
    for owner, editor in ((None, None), (actor, other), (other, actor)):
        with pytest.raises(Denied):
            maker_check("entry.validate", actor, owner, editor, supervisor=True)
    for owner in (other, None):
        with pytest.raises(Denied):
            maker_check("draft.delete", actor, owner, other, supervisor=False)
    clerk = team.client("Clerk")
    with pytest.raises(Denied):
        clerk.admin.rehearse(clerk.token, "draft.edit", Scope(1, 1, 2))
    lead = team.client("Lead")
    for permission in ("draft.edit", "draft.delete", "entry.validate"):
        with pytest.raises(Denied):
            lead.admin.rehearse(lead.token, permission, Scope(1, 1, 1))
    with pytest.raises(Denied):
        lead.admin.accounting(lead.token, "entry.validate", Scope(1, 1))


def test_bootstrap_requires_both_custodians(tmp_path):
    f = Fixture(tmp_path)
    with pytest.raises(Denied):
        pending(f)
    message, args = pending(f, "second")
    with pytest.raises(Denied):
        f.maker.decide(message)
    for override in ({"secret": secrets.token_bytes(32)}, {"operator_signature": args["owner_signature"]},
                     {"password": "short"}, {"request_id": uuid4().hex}):
        with pytest.raises(Denied):
            complete_enrollment(**(args | override))
    assert scalar(f.path, "SELECT count(*) FROM users") == 1
    user = complete_enrollment(**args)
    assert user == json.loads(message)["change"]["target"]
    assert scalar(f.path, "SELECT count(*) FROM global_roles") == 2
    assert scalar(f.path, "SELECT count(*) FROM memberships") == 0
    with pytest.raises(Denied):
        complete_enrollment(**args)
    with pytest.raises(Denied):
        pending(f, "second")


def test_independent_enrollment_and_replay(pair):
    body, args = pending(pair)
    with pytest.raises(Denied):
        complete_enrollment(**args)
    with pytest.raises(Denied):
        pair.maker.decide(body)
    review = pair.checker.review(body)
    proof = pair.checker.proof(review.intent(True))
    with pytest.raises(Denied):
        pair.checker.admin.decide(pair.checker.token, replace(review, target=uuid4().hex), True, proof)
    pair.checker.decide(body)
    assert scalar(pair.path, "SELECT count(*) FROM users") == 2
    target = complete_enrollment(**args)
    assert target == review.target
    client = Authentication(pair.path)
    token = client.login("NOMINEE", args["password"])
    assert not Administration(client).choices(token)
    assert not any(v in repr(pair.maker.admin.overview(pair.maker.token))
                   for v in ("$argon2", args["password"], args["secret"].hex(), token.hex()))
    with pytest.raises(Denied):
        complete_enrollment(**args)
    with pytest.raises(Denied):
        pair.checker.admin.decide(pair.checker.token, review, True, proof)
    assert scalar(pair.path, "SELECT count(*) FROM decisions WHERE outcome='consumed'") == 2
    with pytest.raises(Denied):
        pending(pair)


def test_expiration_and_rejection(pair, monkeypatch):
    body, args = pending(pair)
    pair.checker.decide(body, False)
    with pytest.raises(Denied):
        complete_enrollment(**args)
    body, args = pending(pair)
    review = pair.checker.review(body)
    proof = pair.checker.proof(review.intent(True))
    monkeypatch.setattr(administration.time, "time", lambda: review.expires)
    with pytest.raises(Denied):
        pair.checker.admin.decide(pair.checker.token, review, True, proof)
    pair.checker.admin.expire(pair.checker.token, review.request_id)
    assert scalar(pair.path, "SELECT count(*) FROM decisions WHERE outcome IN ('rejected','expired')") == 2


def test_membership_lifecycle_and_session_revision(pair):
    user = pair.enroll("Worker")
    before = pair.client("Worker")
    assert not before.admin.choices(before.token)
    message = pair.maker.request(Change("grant", user, 1, "Accountant"))
    assert not before.admin.choices(before.token)
    assert pair.checker.admin.signing_request(pair.checker.token, json.loads(message)["id"]) == message
    with pytest.raises(Denied):
        pair.checker.decide(message, owner_signature=pair.keys[1].sign(message))
    pair.checker = pair.client("Checker")
    pair.checker.decide(message, owner_signature=pair.keys[0].sign(message))
    with pytest.raises(Denied):
        before.auth.validate(before.token)
    worker = pair.client("Worker")
    assert worker.admin.choices(worker.token)[0][0] == 1
    with pytest.raises(Denied):
        pair.maker.request(Change("grant", user, 1, "Read_only_auditor"))
    with pytest.raises(Denied):
        pair.maker.request(Change("promote", user))
    queued = lambda: worker.admin.rehearse(worker.token, "entry.view", Scope(1, 1))
    pair.apply("revoke", "Worker", 1, "Accountant")
    with pytest.raises(Denied):
        queued()
    current = pair.client("Worker")
    assert not current.admin.choices(current.token)
    pair.apply("grant", "Worker", 1, "Read_only_auditor")
    assert scalar(pair.path, "SELECT revision FROM memberships") == 3
    assert scalar(pair.path, "SELECT authorization_revision FROM users WHERE login='Worker'") == 4
    assert scalar(pair.path, "SELECT count(*) FROM decisions WHERE outcome='consumed'") == 5


def test_disable_and_new_enrollment(pair):
    user = pair.enroll("Worker")
    pair.apply("grant", "Worker", 2, "Accountant")
    worker, other = pair.client("Worker"), pair.client("Worker")
    pair.apply("disable", "Worker")
    for client in (worker, other):
        with pytest.raises(Denied):
            client.auth.validate(client.token)
        with pytest.raises(Denied):
            client.auth.login("Worker", client.password)
    assert scalar(pair.path, "SELECT active FROM memberships") == 0
    assert pair.enroll("Worker", "enable") == user
    with pytest.raises(Denied):
        worker.auth.validate(worker.token)
    with pytest.raises(Denied):
        worker.auth.login("Worker", worker.password)
    now = pair.client("Worker")
    assert now.admin.choices(now.token) == ()
    assert scalar(pair.path, "SELECT credential_revision FROM credentials JOIN users USING(user_id) "
                             "WHERE login='Worker'") == 2


@pytest.mark.parametrize("mode", ["wrong", "replay", "lock", "logout", "expired", "password"])
def test_step_up(team, mode, monkeypatch):
    checker = team.client("Checker")
    change = Change("profile", team.users["Clerk"], display="Alternate")
    proof = checker.proof(change.intent())
    if mode == "wrong":
        change = replace(change, action="disable", display="")
    elif mode == "replay":
        checker.admin.request(checker.token, change, proof)
    elif mode in ("lock", "logout"):
        getattr(checker.auth, mode)()
        checker.token = checker.auth.login("Checker", checker.password)
    elif mode == "expired":
        mono, wall = authentication._now()
        monkeypatch.setattr(authentication, "_now", lambda: (mono + 61*10**9, wall + 61*10**9))
    else:
        with pytest.raises(Denied):
            checker.auth.step_up(checker.token, "incorrect", change.intent())
    count = scalar(team.path, "SELECT count(*) FROM proposals")
    with pytest.raises(Denied):
        checker.admin.request(checker.token, change, proof)
    assert scalar(team.path, "SELECT count(*) FROM proposals") == count


def test_invalid_roles_and_final_admin(team):
    maker = team.client("Maker")
    for change in (Change("grant", team.users["Maker"], 1, "Accountant"),
                   Change("grant", team.users["Checker"], 1, "Accountant"),
                   Change("grant", team.users["Reader"], 1, "Administrator"),
                   Change("reset", team.users["Clerk"]), Change("define", team.users["Reader"]),
                   Change("demote", team.users["Checker"]), Change("disable", team.users["Checker"]),
                   Change("enable", team.users["Clerk"]), Change("profile", team.users["Maker"], display="X")):
        with pytest.raises(Denied):
            maker.admin.request(maker.token, change, maker.proof(change.intent()))
    assert scalar(team.path, "SELECT count(*) FROM global_roles") == 2


def test_stale_target_and_concurrent_approval(pair):
    user = pair.enroll("Worker")
    change = Change("profile", user, display="New Name")
    message = pair.maker.request(change)
    stale = pair.maker.request(replace(change, display="Obsolete"))
    clients = [pair.client("Checker"), pair.client("Checker")]
    review = clients[0].review(message)
    proofs = [client.proof(review.intent(True)) for client in clients]
    barrier = Barrier(2)

    def attempt(i):
        barrier.wait()
        try:
            clients[i].admin.decide(clients[i].token, review, True, proofs[i])
            return True
        except Denied:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(attempt, [0, 1])) == 1
    with pytest.raises(Denied):
        pair.checker.decide(stale)
    assert scalar(pair.path, "SELECT display_name FROM users WHERE login='Worker'") == "New Name"
    assert scalar(pair.path, "SELECT authorization_revision FROM users WHERE login='Worker'") == 2


@pytest.mark.parametrize("participant", ["maker", "checker"])
def test_revoked_authority_before_completion(pair, participant):
    pair.enroll("Third")
    pair.apply("promote", "Third")
    third = pair.client("Third")
    message, args = pending(pair)
    if participant == "maker":
        # Use an independent recipient handoff for the third administrator's request.
        args["secret"] = secrets.token_bytes(32)
        change = nomination("enroll", "Another", "Another", uuid4().hex, sha256(args["secret"]).hexdigest())
        message = third.request(change)
        args.update(request_id=json.loads(message)["id"], **pair.signed(message))
        pair.checker.decide(message)
    else:
        third.decide(message)
    pair.apply("demote", "Third")
    with pytest.raises(Denied):
        complete_enrollment(**args)
    with pytest.raises(Denied):
        third.admin.overview(third.token)
    assert scalar(pair.path, "SELECT count(*) FROM users") == 3


def test_direct_sql_and_backup_boundary(team):
    path = team.path
    before = snapshot(path)
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA application_id").fetchone()[0] == RBAC
        assert conn.execute("SELECT count(*) FROM sqlite_schema WHERE type='trigger'").fetchone()[0] == 179
        for sql in ("UPDATE users SET authorization_revision=authorization_revision+1",
                    "DELETE FROM users", "UPDATE credentials SET verifier='invalid'",
                    "INSERT OR REPLACE INTO global_roles SELECT * FROM global_roles",
                    "DELETE FROM global_roles", "UPDATE memberships SET role='Accountant'",
                    "DELETE FROM principals", "UPDATE proposals SET expires=expires+1",
                    "DELETE FROM decisions", "UPDATE entries SET status='validated' WHERE status='draft'",
                    "DELETE FROM entries", "UPDATE companies SET name='unexpected'",
                    "INSERT INTO entries SELECT * FROM entries LIMIT 1",
                    "INSERT INTO settings VALUES('k','v')"):
            with pytest.raises(sqlite3.DatabaseError):
                conn.execute(sql)
            conn.rollback()
    with pytest.raises(SchemaError):
        Database(path)
    with pytest.raises(SchemaError):
        BackupService(path).create_backup(path.parent)
    with pytest.raises(SchemaError):
        list(BackupService(path).history())
    with pytest.raises(SchemaError):
        BackupService(path).settings()
    with pytest.raises(SchemaError):
        BackupService(path).configure(True, path.parent, 1)
    with pytest.raises(SchemaError):
        BackupService(path).restore_backup(team.backup, confirmed=True)
    assert before == snapshot(path)


@pytest.mark.parametrize("change", ["membership", "decision", "disabled", "database_only"])
def test_restore_quarantine(pair, change):
    target = pair.enroll("Worker")
    pair.apply("grant", "Worker", 1, "Accountant")
    old = pair.path.parent / "earlier"
    if change == "decision":
        msg = pair.maker.request(Change("profile", target, display="Reviewed"))
    shutil.copy2(pair.path, old)
    client = pair.client("Worker")
    if change == "membership":
        pair.apply("revoke", "Worker", 1, "Accountant")
        pair.apply("grant", "Worker", 1, "Read_only_auditor")
    elif change == "decision":
        pair.checker.decide(msg)
    elif change == "disabled":
        pair.apply("disable", "Worker")
    else:
        old = pair.backup.path
    shutil.copy2(old, pair.path)
    with pytest.raises(Quarantine):
        Authentication(pair.path)
    with pytest.raises(Denied):
        client.auth.validate(client.token)
    with pytest.raises(SchemaError):
        Database(pair.path)


@pytest.mark.parametrize("failure", ["precommit", "publication"])
def test_interruption_and_evidence(pair, monkeypatch, failure):
    target = pair.enroll("Worker")
    message = pair.maker.request(Change("disable", target))
    review = pair.checker.review(message)
    proof = pair.checker.proof(review.intent(True))
    original = rbac_store._pending

    def fail(*args):
        if failure == "precommit":
            original(*args)
        raise OSError("synthetic interruption")

    monkeypatch.setattr(rbac_store, "_pending" if failure == "precommit" else "_confirm", fail)
    with pytest.raises(Denied):
        pair.checker.admin.decide(pair.checker.token, review, True, proof)
    assert scalar(pair.path, "SELECT status FROM users WHERE login='Worker'") == (
        "enrolled" if failure == "precommit" else "disabled")
    assert scalar(pair.path, "SELECT count(*) FROM decisions WHERE outcome='consumed'") == (
        2 if failure == "precommit" else 3)
    with pytest.raises(Quarantine):
        Authentication(pair.path)


def test_request_tamper(pair):
    pending(pair)
    with closing(sqlite3.connect(pair.path)) as conn, conn:
        sql = conn.execute("SELECT sql FROM sqlite_schema WHERE name='candidate_proposals_update'").fetchone()[0]
        conn.execute("DROP TRIGGER candidate_proposals_update")
        conn.execute("UPDATE proposals SET body=json_set(body,'$.change.display','Substituted')")
        conn.execute(sql)
    with pytest.raises(Quarantine):
        Authentication(pair.path)
    assert scalar(pair.path, "SELECT count(*) FROM users") == 2


@pytest.mark.parametrize("fixture", ["demo", "history"])
def test_financial_history_and_revision(tmp_path, vault, keys, fixture):
    path = tmp_path / "original.db"
    with closing(Database(path)) as db:
        if fixture == "demo":
            company, year = db.ensure_initial_data()
        else:
            db.conn.execute("PRAGMA journal_mode=WAL")
            company = db.create_company("A", "A")
            db.seed_scf_accounts(company)
            db.seed_default_journals(company)
            year = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
            assert import_entries_from_excel(db, company, year, excel(tmp_path, *voucher(), *voucher("B"))) == (2, [])
            db.reverse_entry(company, year, 2, "2026-12-31", "Correction")
            engine = AccountingEngine(db)
            engine.close_fiscal_year(company, year, confirmed=engine.closing_preflight(company, year))
    if fixture == "demo":
        reconcile_demo(path, company, year)
    before = snapshot(path)
    backup = candidate.prepare(path, vault, origin="migration", **pins(keys))
    enroll(path, vault, keys)
    with pytest.raises(Quarantine):
        rbac_store.upgrade_request(path, vault)
    upgrade(path, vault, keys)
    previous = snapshot(path)
    request = rbac_store.upgrade_request(path, vault)
    with pytest.raises(Quarantine):
        rbac_store.upgrade(path, vault, **signed(keys, request + b"bad"))
    result = rbac_store.upgrade(path, vault, **signed(keys, request))
    assert snapshots.verify(result.path) == result
    assert snapshot(result.path) == previous
    with pytest.raises(Quarantine):
        rbac_store.upgrade(path, vault, **signed(keys, request))
    preserved(path, before, backup)
    if fixture == "demo":
        reconcile_demo(path, company, year)
        assert [len(before[2][name]) for name in ("entries", "entry_lines", "audit_log")] == [13, 38, 232]
    else:
        assert all(before[2][key] for key in ("import_vouchers", "import_batches", "entry_reversals",
                                              "fiscal_closings", "audit_log", "sqlite_sequence"))


def sign_in(f, login):
    app = QApplication.instance() or QApplication([])
    window = SecurityWindow(Authentication(f.path))
    window.show()
    window.username.setText(login)
    window.password.setText(f.passwords[login])
    window.submit()
    finish(window, app)
    assert window._token
    return app, window


def test_qt_admin(pair):
    f = pair
    f.enroll("Worker")
    app, window = sign_in(f, "Maker")
    try:
        for index, title in enumerate(("المستخدمون", "Utilisateurs", "Users")):
            window.language.setCurrentIndex(index)
            window.admin_button.click()
            panel = window.panel
            assert panel.tabs.tabText(0) == title and panel.isRightToLeft() == (index == 0)
            assert panel.users.rowCount() == 3 and panel.password.echoMode() == QLineEdit.Password
        panel.tabs.setCurrentIndex(2)
        panel.display.setText("Reviewed Name")
        panel.password.setText(f.passwords["Maker"])
        panel.submit.click()
        assert not panel.password.text() and panel.pending.rowCount() == 1
        panel.tabs.setCurrentIndex(3)
        panel.pending.selectRow(0)
        assert not panel.approve.isEnabled()
        window.logout()
        assert window.panel is None and panel.users.rowCount() == 0 and panel.requests == ()
        window.username.setText("Checker")
        window.password.setText(f.passwords["Checker"])
        window.submit()
        finish(window, app)
        window.admin_button.click()
        panel = window.panel
        panel.tabs.setCurrentIndex(3)
        panel.pending.selectRow(0)
        assert panel.approve.isEnabled()
        assert "Reviewed Name" in panel.detail.text() and "Worker" in panel.detail.text()
        panel.password.setText(f.passwords["Checker"])
        panel.approve.click()
        assert scalar(f.path, "SELECT display_name FROM users WHERE login='Worker'") == "Reviewed Name"
        panel.password.setText("test")
        window.lock()
        assert window.panel is None and panel.users.rowCount() == 0 and panel.password.text() == ""
        assert not panel.detail.text()
    finally:
        window.close()


def test_qt_revocation_and_unauthorized(pair):
    pair.enroll("Third")
    app, window = sign_in(pair, "Third")
    try:
        assert not window.admin_button.isVisible()
        window.open_admin()
        assert window.panel is None
        pair.apply("promote", "Third")
        window._poll()
        assert not window._token
        window.username.setText("Third")
        window.password.setText(pair.passwords["Third"])
        window.submit()
        finish(window, app)
        window.admin_button.click()
        panel = window.panel
        assert panel.users.rowCount() == 3
        pair.apply("demote", "Third")
        window._poll()
        assert window.panel is None and not window._token and panel.users.rowCount() == 0
    finally:
        window.close()


def test_startup_never_opens_mainwindow(team, monkeypatch):
    import main
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(main, "QApplication", lambda _: app)
    monkeypatch.setattr(main, "MainWindow", lambda *_: pytest.fail("accounting route"))
    monkeypatch.setattr(main, "Database", lambda *_: pytest.fail("legacy database"))

    def inspect():
        shell = next(w for w in app.topLevelWidgets() if isinstance(w, SecurityWindow) and w.isVisible())
        assert not shell._token
        shell.close()
        return 0

    monkeypatch.setattr(app, "exec", inspect)
    assert main.main(("--security", str(team.path))) == 0


@pytest.mark.parametrize("name", ["Clerk", "Lead", "Reader", "Maker"])
def test_direct_and_batch(team, name):
    client = team.client(name)
    scope = Scope(2, 2) if name == "Reader" else Scope(1, 1)
    before = snapshot(team.path)
    for imported in (True, False):
        if name in ("Clerk", "Lead"):
            assert client.admin.rehearse_posting(client.token, scope, "draft", imported=imported)
        else:
            with pytest.raises(Denied):
                client.admin.rehearse_posting(client.token, scope, "draft", imported=imported)
        with pytest.raises(Denied):
            client.admin.rehearse_posting(client.token, scope, "validated", imported=imported)
    assert snapshot(team.path) == before


def test_per_principal_attempts_and_credential_change(pair):
    service = Authentication(pair.path)
    with pytest.raises(Denied):
        service.login("Checker", "wrong")
    maker = pair.client("Maker")
    proof = maker.proof(b"one-operation")
    other = pair.client("Maker")
    new = secrets.token_urlsafe(18)
    other.auth.change_password(other.token, other.password, new)
    with pytest.raises(Denied):
        maker.auth.validate(maker.token)
    assert proof and not maker.auth._proof
    state = candidate.read_record(pair.vault / auth_store.STATE)
    assert state["buckets"][pair.users["Checker"]][0] == 1
    assert not state["failures"]
    with pytest.raises(Denied):
        service.login("Maker", maker.password)
    assert service.validate(service.login("Maker", new)) == "Test Maker"


def test_queued_worker_after_lock(team):
    client = team.client("Maker")
    token = client.token
    queued = lambda: client.admin.overview(token)
    client.auth.lock()
    client.auth.login("Maker", client.password)
    with pytest.raises(Denied):
        queued()
