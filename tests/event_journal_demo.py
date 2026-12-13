"""Run with python -m tests.event_journal_demo [--gui]. Disposable synthetic data only."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from app import journal, journal_store
from app.authentication import Authentication, Denied
from app.consultation import Consultation
from app.rehearsal import Rehearsal
from app.ui.security import SecurityWindow
from tests.rbac_demo import Fixture


def convert(f):
    f.maker.auth.close()
    request = journal.upgrade_request(f.path, f.vault)
    f.backup = journal.upgrade(f.path, f.vault, **f.signed(request))
    f.maker = f.client("Maker")
    with closing(sqlite3.connect(f.path)) as conn:
        f.od = conn.execute("SELECT id FROM journals WHERE company_id=1 AND code='OD'").fetchone()[0]
    return f


def team(folder):
    f = convert(Fixture(folder))
    f.populate()
    return f


def voucher(f):
    return (1, 1, f.od, "2026-04-15", [dict(account_code="512", debit="7.23"),
                                      dict(account_code="101", credit="7.23")],
            "SYN-723", "Synthetic capital contribution", "2026-04-15")


def exercise(f):
    clerk, lead, reader = (f.client(login) for login in ("Clerk", "Lead", "Reader"))
    with closing(clerk.auth), closing(lead.auth), closing(reader.auth):
        try:
            Rehearsal(reader.auth).create(reader.token, *voucher(f))
        except Denied:
            print("Unauthorized write withheld")
        else:
            raise AssertionError("Unexpected grant")
        entry = Rehearsal(clerk.auth).create(clerk.token, *voucher(f))
        Rehearsal(lead.auth).validate_entry(lead.token, 1, 1, entry)
        result = Consultation(lead.auth).view(lead.token, company=1)
        assert any(row["source"] == "historical" and not row["actor"] for row in result["rows"])
        print("Company 1 verified projection", result["fingerprint"])
        request = journal_store.checkpoint_request(f.path, f.vault)
        witness = journal_store.checkpoint(f.path, f.vault, **f.signed(request))
        with patch.object(journal_store, "_ack", side_effect=OSError):
            try:
                Rehearsal(clerk.auth).create(clerk.token, *voucher(f))
            except Denied:
                pass
        pending = journal_store.verify(f.path, f.vault, expected_witness=witness)
        assert pending["pending"]
        print("After interrupted acknowledgment", pending)
        for expected in ("reconciled", "current"):
            outcome = journal_store.reconcile(f.path, f.vault)
            assert outcome == expected
            print("Reconciliation", outcome)
        current = journal_store.verify(f.path, f.vault, expected_witness=witness)
        assert not current["pending"] and current["operations"] == pending["operations"]
        print("After restart verification", current)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args()
    if args.gui and not sys.stdout.isatty():
        parser.error("Use an interactive private console without redirection.")
    with TemporaryDirectory(prefix="scfd-") as folder:
        f = team(Path(folder).resolve())
        exercise(f)
        if args.gui:
            app = QApplication([sys.argv[0]])
            print("Test-only credentials for this run. Do not copy, redirect or reuse.")
            for login, password in f.passwords.items():
                print(login, password, flush=True)
            with closing(Authentication(f.path)) as auth:
                window = SecurityWindow(auth)
                window.show()
                return app.exec()


if __name__ == "__main__":
    sys.exit(main())
