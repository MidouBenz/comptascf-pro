"""Phase 2B.4.1. Disposable synthetic books, no external path or credentials."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from app import chart_policy, reference_chart
from app.context import AccountingValidationError
from app.database import Database
from app.importers import import_excel
from app.money import MAX_CENTIMES, to_centimes
from tests.historical_vouchers import historical_books
from tests.test_phase1e1_import import excel, voucher


def main():
    proposal = reference_chart.prepare_template(reference_chart.VERSION, sorted(chart_policy.ABSENT))
    assert len(proposal.selections) == 14
    print(proposal.version, "Groups prepared only", [row.code for row in proposal.selections])
    with historical_books() as old:
        assert old.get_entry(2)["reference"] == "" and old.get_entry(7)["reference"] == "IMP-001"
        assert to_centimes(old.get_entry(7)["total_debit"]) == MAX_CENTIMES
        assert old.get_entry(3)["status"] == "validated"
        print("Historical blank, one-cent self-offset and maximum-value IMP-001 remain readable.")
    with TemporaryDirectory() as tmp, closing(Database(Path(tmp)/"new.db")) as db:
        c, y = db.ensure_initial_data()
        assert len(db.get_accounts(c)) == 154 and not db.get_account(c, "18")
        od = next(j["id"] for j in db.get_journals(c) if j["code"] == "OD")
        def save(ref, right="101", **kwargs):
            return db.save_entry(c, y, od, "2026-04-01", ref, "Synthetic worksheet",
                                 [dict(account_code="512", debit="0.01"),
                                  dict(account_code=right, credit="0.01")], **kwargs)
        for ref, right, reason in [("", "101", "err_document_reference"),
                                   ("IMP-001", "101", "err_document_reference"),
                                   ("Worksheet", "512", "err_empty_positions")]:
            try:
                save(ref, right)
            except AccountingValidationError as exc:
                assert str(exc) == reason and len(db.get_entries(y)) == 13
                print("Refused", reason)
            else:
                raise AssertionError("Unexpected validation")
        path = excel(Path(tmp), *voucher("Exercise"), *voucher("IMP-001"))
        count, errors = import_excel(db, "entries", c, path, y)
        assert count == 0 and errors and len(db.get_entries(y)) == 13
        print("Whole workbook refused", errors[0])
        draft = save("", status="draft")
        try:
            db.validate_entry(draft)
        except AccountingValidationError as exc:
            assert str(exc) == "err_document_reference" and db.get_entry(draft)["status"] == "draft"
        else:
            raise AssertionError("Unexpected draft promotion")
        save("Evidence demo worksheet", status="draft", entry_id=draft)
        db.validate_entry(draft)
        assert db.get_entry(draft)["status"] == "validated"
        print("Repaired draft validated for one centime.")


if __name__ == "__main__":
    main()
