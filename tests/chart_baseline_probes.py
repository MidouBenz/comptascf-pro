"""Run against a clean checkout with PYTHONPATH set to the checkout root."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from app.database import Database, AccountingValidationError
from app.accounting_engine import AccountingEngine

CASES = [
    ("S01", "512", "181", 50000), ("S02a", "241", "101", 50), ("S02b", "241", "181", 50),
    ("S03", "411001", "700", 40), ("S17a", "512", "7X", 10), ("S17b", "512", "710", 10),
    ("S22a", "512", "471", 10), ("S22b", "512", "581", 10), ("S22c", "600", "530", 10),
    ("S23", "512", "103", 5), ("S24", "512", "101", 10), ("S25a", "512", "101", 10),
    ("S25b", "512", "512", 10), ("S25c", "512", "700", 10),
]


def run(db, case, left, right, amount):
    c = db.create_company("A", "Synthetic")
    db.seed_scf_accounts(c)
    db.seed_default_journals(c)
    year = db.create_fiscal_year(c, "2026", "2026-01-01", "2026-12-31")
    engine = AccountingEngine(db)
    journal = {j["code"]: j["id"] for j in db.get_journals(c)}["AN" if case == "S25c" else "OD"]

    def post(*lines):
        for line in lines:
            code = line["account_code"]
            if not db.get_account(c, code):
                db.upsert_account(c, code, "", "", "Synthetic")
        db.save_entry(c, year, journal, "2026-04-01", "" if case == "S25a" else case, "Probe", lines)

    def show():
        b = engine.get_bilan(year, company_id=c)
        t = engine.get_trial_balance(c, year)["totals"]
        print(case, "A/P", b["total_actif_net"], b["total_passif"], "closing", t["closing_debit"],
              t["closing_credit"], "opening", t["opening_debit"], "result", engine.get_tcr(year, company_id=c)["net_result"])

    if case == "S23":
        post(dict(account_code="512", debit=90), dict(account_code="109", debit=10),
             dict(account_code="101", credit=100))
    post(dict(account_code=left, debit=amount), dict(account_code=right, credit=amount))
    if case == "S24":
        try:
            engine.get_trial_balance(db.create_company("B", "Other"), year)
        except AccountingValidationError:
            print("S24 mismatch refused")
        a = db.get_account(c, left)
        db.upsert_account(c, left, a["label_ar"], a["label_fr"], a["label_en"],
                          parent_code=a["parent_code"], is_active=0)
    show()
    if case == "S01":
        post(dict(account_code=right, debit=amount), dict(account_code=left, credit=amount))
        show()


if __name__ == "__main__":
    for args in CASES:
        with TemporaryDirectory() as directory, closing(Database(Path(directory)/"test.db")) as db:
            try:
                run(db, *args)
            except AccountingValidationError as error:
                print(args[0], "rejected", error)
