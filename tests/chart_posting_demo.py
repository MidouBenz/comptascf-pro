"""Disposable Phase 2B.4 demonstration. No user-supplied database or credentials."""
import argparse
from contextlib import closing
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from app import chart_review, journal_store
from app.accounting_engine import AccountingEngine
from app.authentication import Authentication, Denied
from app.context import AccountingValidationError
from app.database import Database
from app.rehearsal import Rehearsal
from tests.event_journal_demo import team, voucher


def rejected(label, action, error=AccountingValidationError):
    try:
        action()
    except error:
        print("Refused", label)
    else:
        raise AssertionError(label)


def legacy(folder):
    with closing(Database(folder/"demo.db")) as db:
        c, y = db.ensure_initial_data()
        engine = AccountingEngine(db)
        totals = engine.get_trial_balance(c, y)["totals"]
        for phase, value in (("opening", 2200000), ("period", 4307000), ("closing", 4069000)):
            assert totals[phase+"_debit"] == totals[phase+"_credit"] == value
        sheet = engine.get_bilan(y)
        assert sheet["total_actif_net"] == sheet["total_passif"] == 3321200
        assert engine.get_tcr(y)["net_result"] == 202200
        print("Baseline DZD", totals, "assets and claims 3321200.00, net 202200.00")
        print("Hierarchy", db.get_account(c, "411")["parent_code"], "→ 411")
        db.upsert_account(c, "411001", "", "", "Test customer", parent_code="411")
        assert db.get_account(c, "411001")["is_tiers_required"]
        print("Local 411001 inherits mandatory party")
        rejected("malformed suffix", lambda: db.upsert_account(c, "7X", "", "", "Test"))
        rejected("parent mismatch", lambda: db.upsert_account(c, "51211", "", "", "Test", parent_code="53"))
        rejected("delete used account", lambda: db.delete_account(c, "512"))
        journals = {j["code"]: j["id"] for j in db.get_journals(c)}

        def post(account, journal="OD"):
            return db.save_entry(c, y, journals[journal], "2026-05-01", "DEMO-T", "Synthetic transfer",
                                 [dict(account_code="512", debit=10), dict(account_code=account, credit=10)])

        rejected("grouping account", lambda: post("41"))
        rejected("missing party", lambda: post("411001"))
        rejected("performance in AN", lambda: post("700", "AN"))
        post("581")
        print("Transfer diagnostics", chart_review.clearance(db, c, y, "2026-06-30", age_days=30))
        expected = engine.get_trial_balance(c, y)
        # Isolated adverse input equivalent to the pre-correction v7 master state.
        with db.conn:
            db.conn.execute("UPDATE accounts SET is_active=0 WHERE company_id=? AND code='512'", (c,))
        assert engine.get_trial_balance(c, y) == expected
        print("Inactive 512 retained", next(r for r in expected["rows"] if r["account_code"] == "512"))
        rejected("new inactive posting", lambda: post("101"))


def protected(f):
    clerk, lead = f.client("Clerk"), f.client("Lead")
    with closing(clerk.auth), closing(lead.auth):
        maker, checker = Rehearsal(clerk.auth), Rehearsal(lead.auth)
        review = checker.chart_review(lead.token, 1, 1)
        print("Supervisor chart review", len(review), "rows. Master writes frozen.")
        before = checker.trial_totals(lead.token, 1, 1)[0]
        entry = maker.create(clerk.token, *voucher(f)[:5])
        rejected("missing dated reference", lambda: checker.validate_entry(lead.token, 1, 1, entry), Denied)
        maker.edit(clerk.token, 1, 1, entry, *voucher(f)[2:])
        checker.validate_entry(lead.token, 1, 1, entry)
        after = checker.trial_totals(lead.token, 1, 1)[0]
        for side in ("period_debit", "period_credit"):
            assert after[side]-before[side] == Decimal("7.23")
        with closing(sqlite3.connect(f.path.as_uri()+"?mode=ro", uri=True)) as conn:
            event = json.loads(conn.execute("SELECT body FROM operations ORDER BY seq DESC LIMIT 1").fetchone()[0])
            assert event["actor"] == f.users["Lead"] and event["params"]["entry"] == entry
            assert conn.execute("SELECT count(*) FROM audit_links WHERE operation=?",
                                (event["operation"],)).fetchone() == (1,)
            print("Validated", entry, "actor", event["actor"], "operation", event["operation"])
        assert not journal_store.verify(f.path, f.vault)["pending"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args()
    if args.gui and not sys.stdout.isatty():
        parser.error("Use a private interactive console without output redirection.")
    with TemporaryDirectory(prefix="phase2b4-") as name:
        folder = Path(name).resolve()
        legacy(folder)
        f = team(folder)
        with closing(f.maker.auth), closing(f.checker.auth):
            protected(f)
            if args.gui:
                from PySide6.QtWidgets import QApplication
                from app.ui.security import SecurityWindow
                app = QApplication([sys.argv[0]])
                print("Disposable Lead password for this run only", f.passwords["Lead"], flush=True)
                with closing(Authentication(f.path)) as auth:
                    window = SecurityWindow(auth)
                    window.show()
                    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
