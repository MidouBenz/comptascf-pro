"""Synthetic local fixture only. No input path, production keys or credential file."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from PySide6.QtWidgets import QApplication

from app import auth_store, candidate, enrollment, rbac_store
from app.administration import Administration, Change, complete_enrollment, nomination
from app.authentication import Authentication
from app.authorization import Scope
from app.database import Database
from app.ui.security import SecurityWindow


class Client:
    def __init__(self, path, login, password):
        self.auth = Authentication(path)
        self.token = self.auth.login(login, password)
        self.admin = Administration(self.auth)
        self.password = password

    def proof(self, intent):
        return self.auth.step_up(self.token, self.password, intent)

    def request(self, change):
        return self.admin.request(self.token, change, self.proof(change.intent()))

    def review(self, message):
        return next(item for item in self.admin.overview(self.token)[2]
                    if item.request_id == json.loads(message)["id"])

    def decide(self, message, accept=True, **kwargs):
        review = self.review(message)
        self.admin.decide(self.token, review, accept, self.proof(review.intent(accept)), **kwargs)


class Fixture:
    def __init__(self, root):
        self.keys = [Ed25519PrivateKey.generate() for _ in range(2)]
        self.path, self.vault = root / "rehearsal.db", root / "vault"
        self.vault.mkdir(mode=0o700)
        with closing(Database(self.path)) as db:
            for code in ("A", "B"):
                company = db.create_company(code, "Atlas " + code)
                db.seed_scf_accounts(company)
                db.seed_default_journals(company)
                db.create_tiers(company, "P01", "Client " + code)
                year = db.create_fiscal_year(company, "2026", "2026-01-01", "2026-12-31")
                journal = next(j["id"] for j in db.get_journals(company) if j["code"] == "OD")
                for status in ("validated", "draft"):
                    db.save_entry(company_id=company, fiscal_year_id=year, journal_id=journal,
                                  entry_date="2026-01-21", reference=code, description="Synthetic", status=status,
                                  lines=[dict(account_code="512", debit="10"), dict(account_code="101", credit="10")])
            db.create_fiscal_year(1, "2025", "2025-01-01", "2025-12-31")
        owner, operator = [k.public_key().public_bytes_raw() for k in self.keys]
        candidate.prepare(self.path, self.vault, origin="migration", owner_key=owner, operator_key=operator)
        names = dict(login="Maker", display_name="Test Maker")
        challenge = enrollment.issue(self.path, self.vault, **names)
        self.passwords = {"Maker": secrets.token_urlsafe(18)}
        first = enrollment.enroll(self.path, self.vault, **names, secret=challenge.secret,
                                  password=self.passwords["Maker"], **self.signed(challenge.request))
        self.users = {"Maker": first}
        for store in (auth_store, rbac_store):
            request = store.upgrade_request(self.path, self.vault)
            self.backup = store.upgrade(self.path, self.vault, **self.signed(request))
        self.maker = self.client("Maker")

    def signed(self, message):
        return dict(owner_signature=self.keys[0].sign(message), operator_signature=self.keys[1].sign(message))

    def client(self, login):
        return Client(self.path, login, self.passwords[login])

    def enroll(self, login, action="enroll"):
        secret = secrets.token_bytes(32)
        handoff = sha256(secret).hexdigest()
        change = (Change("enable", self.users[login], handoff=handoff) if action == "enable" else
                  nomination(action, login, "Test " + login, uuid4().hex, handoff))
        message = self.maker.request(change)
        if action != "second":
            self.checker.decide(message)
        self.passwords[login] = secrets.token_urlsafe(18)
        self.users[login] = complete_enrollment(self.path, json.loads(message)["id"], secret,
                                                self.passwords[login], **self.signed(message))
        if action == "second":
            self.checker = self.client(login)
        return self.users[login]

    def apply(self, action, login, *args):
        message = self.maker.request(Change(action, self.users[login], *args))
        self.checker.decide(message, owner_signature=self.keys[0].sign(message))
        return message

    def populate(self):
        self.enroll("Checker", "second")
        for name, company, role in (("Clerk", 1, "Accountant"), ("Lead", 1, "Accounting_supervisor"),
                                    ("Reader", 2, "Read_only_auditor")):
            self.enroll(name)
            self.apply("grant", name, company, role)
            client = self.client(name)
            client.admin.rehearse(client.token, "entry.view", Scope(company, company))
            client.auth.close()
        self.maker.request(Change("profile", self.users["Reader"], display="Test Reviewer"))
        self.maker.auth.close()
        self.checker.auth.close()


def main():
    if not sys.stdout.isatty() or len(sys.argv) != 1:
        raise SystemExit("Use a private interactive console without redirection.")
    app = QApplication([sys.argv[0]])
    with TemporaryDirectory(prefix="scfc-") as folder:
        fixture = Fixture(Path(folder).resolve())
        fixture.populate()
        print("Disposable local test credentials. Do not capture or reuse.")
        for login, password in fixture.passwords.items():
            print(login, password)
        with closing(Authentication(fixture.path)) as auth:
            window = SecurityWindow(auth)
            window.show()
            return app.exec()


if __name__ == "__main__":
    sys.exit(main())
