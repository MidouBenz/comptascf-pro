"""SQLite database layer and CRUD operations for ComptaSCF Pro."""

from __future__ import annotations

import sqlite3
from contextlib import ExitStack
from datetime import date
from functools import wraps
from pathlib import Path
from typing import Any
from weakref import WeakKeyDictionary

from app import chart_policy as chart, posting_policy
from app.audit import authorize
from app.context import (
    DERIVE, AccountingValidationError, ContextError, identifier, require_company,
    require_owner, require_year, scoped_read,
)
from app.i18n import tr
from app.maintenance import DEFAULT_DATABASE, database_session
from app.money import MAX_CENTIMES, MoneyError, dzd_row, to_centimes
from app.party_guards import missing_party
from app.reversals import valid_reason
from app.schema import initialize
from app.scf_seed import DEFAULT_JOURNALS, SCF_ACCOUNTS, seed_demo_data


class LinePartyError(AccountingValidationError):
    def __init__(self, key, line, code):
        self.key, self.line, self.code = key, line, code
        prefix = "err_invalid_posting: " if key == "err_party_owner" else ""
        super().__init__(prefix + self.message("en"))

    def message(self, lang):
        return tr("party_line", lang).format(line=self.line, code=self.code, error=tr(self.key, lang))


def prepare_entry_amounts(lines: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Check balance in centimes and prepare values for INTEGER storage."""
    debit_total = credit_total = 0
    prepared = []
    try:
        for line in lines:
            debit = to_centimes(line.get("debit", 0))
            credit = to_centimes(line.get("credit", 0))
            if debit < 0 or credit < 0:
                raise AccountingValidationError("Debit and credit amounts must be non-negative.")
            if debit and credit:
                raise AccountingValidationError("A line cannot have both Debit and Credit > 0.")
            if debit or credit:
                prepared.append({**line, "debit_centimes": debit, "credit_centimes": credit})
                debit_total += debit
                credit_total += credit
        if len(prepared) < 2:
            raise AccountingValidationError("err_min_lines")
        if debit_total != credit_total:
            raise AccountingValidationError("err_unbalanced")
        if debit_total > MAX_CENTIMES:
            raise MoneyError("Entry total exceeds the signed 64-bit centime range.")
        return prepared, debit_total
    except MoneyError as exc:
        raise AccountingValidationError(str(exc)) from exc


def _valid_date(value: str) -> None:
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError
    except (ValueError, TypeError):
        raise AccountingValidationError("Invalid calendar date; expected YYYY-MM-DD.") from None


def _atomic_write(method):
    """Serialize validation and mutation; roll back on any failure."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        if self.conn.in_transaction:
            raise AccountingValidationError("Unexpected pending transaction.")
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            # Only this writer can see the uncommitted correlation token.
            self.conn.execute("UPDATE audit_meta SET operation_id=lower(hex(randomblob(16)))")
            result = method(self, *args, **kwargs)
            self.conn.execute("UPDATE audit_meta SET operation_id=NULL")
            self.conn.commit()
            return result
        except (sqlite3.IntegrityError, MoneyError) as exc:
            self.conn.rollback()
            raise AccountingValidationError(str(exc)) from exc
        except BaseException:
            self.conn.rollback()
            raise
    return wrapped


class Database:
    """SQLite persistence layer for companies, fiscal years, accounts, tiers, journals, and entries."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        if db_path is None:
            db_path = DEFAULT_DATABASE
            db_path.parent.mkdir(parents=True, exist_ok=True)
        elif str(db_path) != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = str(Path(db_path).resolve()) if str(db_path) != ":memory:" else ":memory:"
        self._import_previews = WeakKeyDictionary()
        self._session = ExitStack()
        try:
            if self.db_path != ":memory:":
                self._session.enter_context(database_session(self.db_path))
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON;")
            self.conn.execute("PRAGMA recursive_triggers = ON")
            initialize(self.conn)
            self.conn.set_authorizer(authorize)
            self._pending_closing = None
            self.conn.create_function("closing_allowed", 4, lambda *row: row == self._pending_closing)
            self._pending_reversal = None
            self.conn.create_function("reversal_allowed", 4, lambda *row: row == self._pending_reversal)
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        # If SQLite refuses close (e.g. wrong thread), retain the lifetime lock.
        if hasattr(self, "conn"):
            self.conn.close()
        self._session.close()

    def create_backup(self, directory):
        from app.backup import BackupService
        return BackupService(self.db_path).create_backup(directory)

    def restore_backup(self, selected, *, confirmed=False):
        """On entering maintenance, close this instance. Reopen after restart."""
        from app.backup import BackupService
        return BackupService(self.db_path).restore_backup(selected, confirmed=confirmed, close=self.close_for_restore)

    def close_for_restore(self):
        if self.conn.in_transaction:
            raise AccountingValidationError("Finish pending edits before restoring.")
        self.close()

    def ensure_initial_data(self) -> tuple[int, int]:
        """Ensure at least one demo dossier exists on first launch."""
        companies = self.get_companies()
        if not companies:
            company_id, fy_id = seed_demo_data(self)
            self.set_setting("language", "ar")
            self.save_selection(company_id, fy_id)
            return company_id, fy_id
        def setting_id(key):
            try:
                return int(self.get_setting(key))
            except (ValueError, TypeError):
                return None
        c_id = setting_id("active_company_id")
        company_ids = [c["id"] for c in companies]
        if c_id not in company_ids:
            c_id = company_ids[0]
        fys = self.get_fiscal_years(c_id)
        fy_id = setting_id("active_fiscal_year_id")
        if fy_id not in {f["id"] for f in fys}:
            fy_id = fys[0]["id"] if fys else 0
        self.save_selection(c_id, fy_id)
        return c_id, fy_id

    @_atomic_write
    def save_selection(self, c_id, fy_id):
        """Persist both preferences together. Zero denotes an explicitly yearless dossier."""
        if type(fy_id) is int and fy_id == 0:
            if self.get_fiscal_years(c_id):
                raise ContextError()
        else:
            require_year(self.conn, fy_id, c_id)
        self.conn.executemany(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            [("active_company_id", str(c_id)), ("active_fiscal_year_id", str(fy_id))],
        )

    # --- Settings ---
    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        self.conn.commit()

    # --- Companies ---
    def get_companies(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM companies ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]

    def get_company(self, company_id: int) -> dict[str, Any] | None:
        identifier(company_id)
        row = self.conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
        return dict(row) if row else None

    @_atomic_write
    def create_company(
        self,
        code: str,
        name: str,
        nif: str = "",
        nis: str = "",
        rc: str = "",
        ai: str = "",
        address: str = "",
        activity: str = "",
        currency: str = "DZD",
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO companies(code, name, nif, nis, rc, ai, address, activity, currency)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (code.strip().upper(), name.strip(), nif, nis, rc, ai, address, activity, currency or "DZD"),
        )
        return int(cur.lastrowid)

    @_atomic_write
    def update_company(self, company_id: int, **fields: Any) -> None:
        require_company(self.conn, company_id)
        allowed = {"code", "name", "nif", "nis", "rc", "ai", "address", "activity", "currency"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        if "code" in updates:
            updates["code"] = str(updates["code"]).strip().upper()
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [company_id]
        self.conn.execute(f"UPDATE companies SET {cols} WHERE id = ?", vals)

    @_atomic_write
    def delete_company(self, company_id: int) -> None:
        require_company(self.conn, company_id)
        if self.conn.execute("SELECT 1 FROM fiscal_years WHERE company_id=? AND is_closed=1 UNION ALL SELECT 1 FROM entries WHERE company_id=? LIMIT 1", (company_id, company_id)).fetchone():
            raise AccountingValidationError("Company contains accounting entries or closed years; deletion prohibited.")
        self.conn.execute("DELETE FROM companies WHERE id = ?", (company_id,))

    # --- Fiscal Years ---
    @scoped_read
    def get_fiscal_years(self, company_id: int) -> list[dict[str, Any]]:
        require_company(self.conn, company_id)
        rows = self.conn.execute(
            "SELECT * FROM fiscal_years WHERE company_id = ? ORDER BY start_date DESC",
            (company_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_fiscal_year(self, fy_id: int, *, company_id=DERIVE) -> dict[str, Any] | None:
        if company_id is not DERIVE:
            return require_year(self.conn, fy_id, company_id)
        identifier(fy_id)
        row = self.conn.execute("SELECT * FROM fiscal_years WHERE id = ?", (fy_id,)).fetchone()
        return dict(row) if row else None

    @_atomic_write
    def create_fiscal_year(
        self,
        company_id: int,
        year_label: str,
        start_date: str,
        end_date: str,
    ) -> int:
        return self._create_fiscal_year(company_id, year_label, start_date, end_date)

    def _create_fiscal_year(
        self,
        company_id: int,
        year_label: str,
        start_date: str,
        end_date: str,
    ) -> int:
        require_company(self.conn, company_id)
        _valid_date(start_date)
        _valid_date(end_date)
        if start_date > end_date:
            raise AccountingValidationError("Fiscal year start must not follow its end.")
        cur = self.conn.execute(
            """
            INSERT INTO fiscal_years(company_id, year_label, start_date, end_date, is_closed)
            VALUES(?, ?, ?, ?, 0)
            """,
            (company_id, year_label.strip(), start_date, end_date),
        )
        return int(cur.lastrowid)

    @_atomic_write
    def set_fiscal_year_closed(self, fy_id: int, is_closed: bool, *, company_id=DERIVE) -> None:
        require_year(self.conn, fy_id, company_id)
        self.conn.execute("UPDATE fiscal_years SET is_closed = ? WHERE id = ?", (1 if is_closed else 0, fy_id))

    # --- SCF Accounts ---
    @_atomic_write
    def seed_scf_accounts(self, company_id: int) -> int:
        """Insert Algerian SCF accounts if not already present. Returns number inserted."""
        require_company(self.conn, company_id)
        count = 0
        for row in SCF_ACCOUNTS:
            code = row[0]
            exists = self.conn.execute(
                "SELECT 1 FROM accounts WHERE company_id = ? AND code = ?",
                (company_id, code),
            ).fetchone()
            if not exists:
                self.conn.execute(
                    """
                    INSERT INTO accounts(
                        company_id, code, label_ar, label_fr, label_en,
                        class_num, parent_code, account_type, normal_side, is_tiers_required
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (company_id, *row),
                )
                count += 1
        return count

    @scoped_read
    def get_accounts(
        self,
        company_id: int,
        class_num: int | None = None,
        only_detail: bool = False,
        search: str = "",
    ) -> list[dict[str, Any]]:
        require_company(self.conn, company_id)
        query = "SELECT * FROM accounts WHERE company_id = ?"
        params: list[Any] = [company_id]
        if class_num is not None:
            query += " AND class_num = ?"
            params.append(class_num)
        if only_detail:
            query += " AND account_type = 'detail' AND is_active = 1"
        if search.strip():
            s = f"%{search.strip()}%"
            query += " AND (code LIKE ? OR label_ar LIKE ? OR label_fr LIKE ? OR label_en LIKE ?)"
            params.extend([s, s, s, s])
        query += " ORDER BY code ASC"
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    @scoped_read
    def get_account(self, company_id: int, code: str) -> dict[str, Any] | None:
        require_company(self.conn, company_id)
        row = self.conn.execute(
            "SELECT * FROM accounts WHERE company_id = ? AND code = ?",
            (company_id, code.strip()),
        ).fetchone()
        return dict(row) if row else None

    @_atomic_write
    def upsert_account(
        self,
        company_id: int,
        code: str,
        label_ar: str,
        label_fr: str,
        label_en: str,
        account_type: str = "detail",
        normal_side: str = "D",
        parent_code: str = "",
        is_tiers_required: int | None = None,
        is_active: int = 1,
        *, expected_revision=None, create_only=False,
    ) -> None:
        chart.validate_code(code)
        if expected_revision is not None:
            chart.check(expected_revision == chart.revision(self.conn, company_id), "err_chart_stale")
        if create_only:
            chart.check(not self.get_account(company_id, code), "err_chart_duplicate")
        if parent_code:
            chart.check(type(parent_code) is str and parent_code == parent_code.strip(), "err_chart_parent")
            self._check_account_link(company_id, parent_code)
        self._upsert_account(company_id, code, label_ar, label_fr, label_en, account_type, normal_side,
                             parent_code, is_tiers_required, is_active)

    def _upsert_account(
        self,
        company_id: int,
        code: str,
        label_ar: str,
        label_fr: str,
        label_en: str,
        account_type: str = "detail",
        normal_side: str = "D",
        parent_code: str = "",
        is_tiers_required: int | None = None,
        is_active: int = 1,
        *, batch_accounts=None,
    ) -> None:
        require_company(self.conn, company_id)
        chart.check_master(code, account_type, parent_code, is_tiers_required)
        class_num = int(code[0])
        old = self.get_account(company_id, code)
        accounts = batch_accounts if batch_accounts is not None else {
            a["code"]: a for a in self.get_accounts(company_id)}
        is_tiers_required = chart.party_policy(company_id, code, parent_code, is_tiers_required, accounts,
                                               legacy_links=batch_accounts is not None)
        chart.check(is_active in (0, 1), "err_account_invalid")
        proposed = dict(code=code, label_ar=label_ar.strip(), label_fr=label_fr.strip(),
                        label_en=label_en.strip(), class_num=class_num, parent_code=parent_code,
                        account_type=account_type, normal_side=normal_side,
                        is_tiers_required=is_tiers_required, is_active=is_active)
        if old and old["is_tiers_required"] and not is_tiers_required:
            chart.check(code not in chart.used_codes(self.conn, company_id), "err_party_configuration")
        chart.check_change(self.conn, old, proposed)
        if account_type not in ("detail", "summary") or normal_side not in ("D", "C"):
            raise AccountingValidationError("Invalid account type or normal side.")
        if account_type == "summary" and self.conn.execute(
            "SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id WHERE e.company_id=? AND l.account_code=? LIMIT 1", (company_id, code)
        ).fetchone():
            raise AccountingValidationError("Account used in entries cannot become a summary account.")
        self.conn.execute(
            """
            INSERT INTO accounts(
                company_id, code, label_ar, label_fr, label_en,
                class_num, parent_code, account_type, normal_side, is_tiers_required, is_active
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, code) DO UPDATE SET
                label_ar=excluded.label_ar,
                label_fr=excluded.label_fr,
                label_en=excluded.label_en,
                class_num=excluded.class_num,
                parent_code=excluded.parent_code,
                account_type=excluded.account_type,
                normal_side=excluded.normal_side,
                is_tiers_required=excluded.is_tiers_required,
                is_active=excluded.is_active
            """,
            (
                company_id,
                code,
                label_ar.strip(),
                label_fr.strip(),
                label_en.strip(),
                class_num,
                parent_code.strip(),
                account_type,
                normal_side,
                int(is_tiers_required),
                int(is_active),
            ),
        )

    @_atomic_write
    def delete_account(self, company_id: int, code: str, *, expected_revision=None) -> None:
        if not self.get_account(company_id, code):
            raise ContextError()
        chart.validate_code(code)
        if expected_revision is not None:
            chart.check(expected_revision == chart.revision(self.conn, company_id), "err_chart_stale")
        chart.check(not chart.dependencies(self.conn, company_id, code), "err_chart_used")
        self.conn.execute("DELETE FROM accounts WHERE company_id = ? AND code = ?", (company_id, code.strip()))

    def _check_account_link(self, company_id, code):
        if not isinstance(code, str) or not self.get_account(company_id, code):
            raise ContextError()
        return code.strip()

    # --- Tiers ---
    @scoped_read
    def get_tiers(self, company_id: int, tiers_type: str | None = None, search: str = "") -> list[dict[str, Any]]:
        require_company(self.conn, company_id)
        query = "SELECT * FROM tiers WHERE company_id = ?"
        params: list[Any] = [company_id]
        if tiers_type:
            query += " AND tiers_type = ?"
            params.append(tiers_type)
        if search.strip():
            s = f"%{search.strip()}%"
            query += " AND (code LIKE ? OR name LIKE ? OR nif LIKE ?)"
            params.extend([s, s, s])
        query += " ORDER BY code ASC"
        return [dict(r) for r in self.conn.execute(query, params).fetchall()]

    @_atomic_write
    def create_tiers(
        self,
        company_id: int,
        code: str,
        name: str,
        tiers_type: str = "client",
        nif: str = "",
        rc: str = "",
        phone: str = "",
        address: str = "",
        account_code: str | None = None,
    ) -> int:
        require_company(self.conn, company_id)
        # An omitted default remains a local code hint even before chart seeding.
        account_code = "411" if account_code is None else self._check_account_link(company_id, account_code)
        cur = self.conn.execute(
            """
            INSERT INTO tiers(company_id, code, name, tiers_type, nif, rc, phone, address, account_code)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (company_id, code.strip().upper(), name.strip(), tiers_type, nif, rc, phone, address, account_code.strip()),
        )
        return int(cur.lastrowid)

    @_atomic_write
    def update_tiers(self, tiers_id: int, *, company_id=DERIVE, **fields: Any) -> None:
        party = require_owner(self.conn, "tiers", tiers_id, company_id)
        if "account_code" in fields:
            fields["account_code"] = self._check_account_link(party["company_id"], fields["account_code"])
        allowed = {"code", "name", "tiers_type", "nif", "rc", "phone", "address", "account_code"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [tiers_id]
        self.conn.execute(f"UPDATE tiers SET {cols} WHERE id = ?", vals)

    @_atomic_write
    def upsert_tiers(
        self,
        company_id: int,
        code: str,
        name: str,
        tiers_type: str = "client",
        nif: str = "",
        rc: str = "",
        phone: str = "",
        address: str = "",
        account_code: str | None = None,
    ) -> int:
        return self._upsert_tiers(company_id, code, name, tiers_type, nif, rc, phone, address, account_code)

    def _upsert_tiers(
        self,
        company_id: int,
        code: str,
        name: str,
        tiers_type: str = "client",
        nif: str = "",
        rc: str = "",
        phone: str = "",
        address: str = "",
        account_code: str | None = None,
    ) -> int:
        require_company(self.conn, company_id)
        code = code.strip().upper()
        account_code = "411" if account_code is None else self._check_account_link(company_id, account_code)
        if not code or not name.strip():
            raise AccountingValidationError("Third party code and name are required.")
        self.conn.execute(
            """
            INSERT INTO tiers(company_id, code, name, tiers_type, nif, rc, phone, address, account_code)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, code) DO UPDATE SET
                name=excluded.name,
                tiers_type=excluded.tiers_type,
                nif=excluded.nif,
                rc=excluded.rc,
                phone=excluded.phone,
                address=excluded.address,
                account_code=excluded.account_code
            """,
            (company_id, code, name.strip(), tiers_type, nif.strip(), rc.strip(), phone.strip(), address.strip(), account_code),
        )
        row = self.conn.execute("SELECT id FROM tiers WHERE company_id = ? AND code = ?", (company_id, code)).fetchone()
        return int(row["id"])

    @_atomic_write
    def delete_tiers(self, tiers_id: int, *, company_id=DERIVE) -> None:
        require_owner(self.conn, "tiers", tiers_id, company_id)
        used = self.conn.execute("SELECT 1 FROM entry_lines WHERE tiers_id = ? LIMIT 1", (tiers_id,)).fetchone()
        if used:
            raise AccountingValidationError("Third party is referenced in journal entries and cannot be deleted.")
        self.conn.execute("DELETE FROM tiers WHERE id = ?", (tiers_id,))

    # --- Journals ---
    @_atomic_write
    def seed_default_journals(self, company_id: int) -> None:
        require_company(self.conn, company_id)
        for j in DEFAULT_JOURNALS:
            exists = self.conn.execute(
                "SELECT 1 FROM journals WHERE company_id = ? AND code = ?",
                (company_id, j[0]),
            ).fetchone()
            if not exists:
                self.conn.execute(
                    """
                    INSERT INTO journals(company_id, code, name_ar, name_fr, name_en, journal_type, counterpart_account)
                    VALUES(?, ?, ?, ?, ?, ?, ?)
                    """,
                    (company_id, *j),
                )

    @scoped_read
    def get_journals(self, company_id: int) -> list[dict[str, Any]]:
        require_company(self.conn, company_id)
        rows = self.conn.execute("SELECT * FROM journals WHERE company_id = ? ORDER BY code ASC", (company_id,)).fetchall()
        return [dict(r) for r in rows]

    @scoped_read
    def get_journal(self, journal_id: int, *, company_id=DERIVE) -> dict[str, Any] | None:
        if company_id is not DERIVE:
            return require_owner(self.conn, "journals", journal_id, company_id)
        identifier(journal_id)
        row = self.conn.execute("SELECT * FROM journals WHERE id = ?", (journal_id,)).fetchone()
        return dict(row) if row else None

    @_atomic_write
    def upsert_journal(
        self,
        company_id: int,
        code: str,
        name_ar: str,
        name_fr: str,
        name_en: str,
        journal_type: str = "general",
        counterpart_account: str = "",
    ) -> int:
        require_company(self.conn, company_id)
        if counterpart_account:
            counterpart_account = self._check_account_link(company_id, counterpart_account)
        code = code.strip().upper()
        chart.check(not self.conn.execute("""SELECT 1 FROM journals j JOIN entries e ON e.journal_id=j.id
            WHERE j.company_id=? AND j.code=? AND j.journal_type IS NOT ?""",
            (company_id, code, journal_type)).fetchone(), "err_chart_used")
        self.conn.execute(
            """
            INSERT INTO journals(company_id, code, name_ar, name_fr, name_en, journal_type, counterpart_account)
            VALUES(?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, code) DO UPDATE SET
                name_ar=excluded.name_ar,
                name_fr=excluded.name_fr,
                name_en=excluded.name_en,
                journal_type=excluded.journal_type,
                counterpart_account=excluded.counterpart_account
            """,
            (company_id, code, name_ar, name_fr, name_en, journal_type, counterpart_account),
        )
        row = self.conn.execute("SELECT id FROM journals WHERE company_id = ? AND code = ?", (company_id, code)).fetchone()
        return int(row["id"])

    @_atomic_write
    def delete_journal(self, journal_id: int, *, company_id=DERIVE) -> None:
        require_owner(self.conn, "journals", journal_id, company_id)
        used = self.conn.execute("SELECT 1 FROM entries WHERE journal_id = ? LIMIT 1", (journal_id,)).fetchone()
        if used:
            raise AccountingValidationError("Journal contains entries and cannot be deleted.")
        self.conn.execute("DELETE FROM journals WHERE id = ?", (journal_id,))

    # --- Entries & Lines ---
    def _next_entry_number(self, fiscal_year_id: int, journal_code: str, year_label: str) -> str:
        prefix = f"{journal_code}-{year_label}-"
        rows = self.conn.execute(
            "SELECT entry_number FROM entries WHERE fiscal_year_id = ? AND entry_number LIKE ?",
            (fiscal_year_id, f"{prefix}%"),
        ).fetchall()
        max_seq = 0
        for r in rows:
            tail = r["entry_number"][len(prefix):]
            if tail.isdigit():
                max_seq = max(max_seq, int(tail))
        return f"{prefix}{max_seq + 1:04d}"

    def _entry_context(
        self, company_id: int, fiscal_year_id: int, journal_id: int, entry_date: str
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        _valid_date(entry_date)
        fy = require_year(self.conn, fiscal_year_id, company_id)
        if fy["is_closed"]:
            raise AccountingValidationError("err_closed_year")
        if not (fy["start_date"] <= entry_date <= fy["end_date"]):
            raise AccountingValidationError("err_date_range")

        journal = require_owner(self.conn, "journals", journal_id, company_id)
        return fy, journal

    def _check_line_owners(
        self, company_id: int, lines: list[dict[str, Any]], *, historical_inverse: bool = False
    ) -> None:
        accounts = {a["code"]: a for a in self.get_accounts(company_id)}
        for line in lines:
            code = line["account_code"]
            if (type(code) is not str or code not in accounts or accounts[code]["account_type"] != "detail"
                    or accounts[code]["is_active"] != 1):
                raise AccountingValidationError(f"err_account_invalid:{code}")
            if not historical_inverse:
                chart.eligible(accounts[code], accounts, company_id)
            party = line.get("tiers_id")
            if missing_party(accounts[code], party) and not historical_inverse:
                raise LinePartyError("err_party_required", line["line_no"], code)
            if party is not None and (
                type(party) is not int or not -(1 << 63) <= party < (1 << 63)
                or not self.conn.execute("SELECT 1 FROM tiers WHERE id=? AND company_id=?",
                                         (party, company_id)).fetchone()
            ):
                raise LinePartyError("err_party_owner", line["line_no"], code)

    def _missing_parties(self, entry_id: int) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM missing_required_parties WHERE entry_id=? LIMIT 1", (entry_id,)
        ).fetchone() is not None

    @_atomic_write
    def save_entry(
        self,
        company_id: int,
        fiscal_year_id: int,
        journal_id: int,
        entry_date: str,
        reference: str,
        description: str,
        lines: list[dict[str, Any]],
        status: str = "validated",
        entry_id: int | None = None,
    ) -> int:
        return self._save_entry(company_id, fiscal_year_id, journal_id, entry_date, reference, description,
                                lines, status, entry_id)

    def _save_entry(
        self,
        company_id: int,
        fiscal_year_id: int,
        journal_id: int,
        entry_date: str,
        reference: str,
        description: str,
        lines: list[dict[str, Any]],
        status: str = "validated",
        entry_id: int | None = None,
    ) -> int:
        if status not in ("draft", "validated"):
            raise AccountingValidationError("Invalid entry status.")
        fy, journal = self._entry_context(company_id, fiscal_year_id, journal_id, entry_date)
        chart.check(type(reference) is str, "err_document_reference")
        clean_lines, stored_total = prepare_entry_amounts(lines)
        for number, line in enumerate(clean_lines, start=1):
            line.update(
                line_no=number,
                account_code=line.get("account_code", ""),
                tiers_id=None if line.get("tiers_id") == "" else line.get("tiers_id"),
                label=str(line.get("label") or description or "").strip(),
            )
        self._check_line_owners(company_id, clean_lines)
        if posting_policy.is_opening(journal):
            posting_policy.positions(journal, clean_lines)

        if entry_id is None:
            entry_number = self._next_entry_number(fiscal_year_id, journal["code"], fy["year_label"])
            cur = self.conn.execute(
                """
                INSERT INTO entries(
                    company_id, fiscal_year_id, journal_id, entry_number,
                    entry_date, reference, description, status, total_debit_centimes, total_credit_centimes
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    company_id,
                    fiscal_year_id,
                    journal_id,
                    entry_number,
                    entry_date,
                    reference.strip(),
                    description.strip(),
                    "draft",
                    stored_total,
                    stored_total,
                ),
            )
            entry_id = int(cur.lastrowid)
        else:
            existing = self.get_entry(entry_id, company_id=company_id, fiscal_year_id=fiscal_year_id)
            if existing["status"] == "validated":
                raise AccountingValidationError("err_validated_readonly")
            # The header guard also rejects an incomplete draft. Remove its old
            # lines only after validating the entire replacement, in this transaction.
            repair = self._missing_parties(entry_id)
            if repair:
                self.conn.execute("DELETE FROM entry_lines WHERE entry_id=?", (entry_id,))
            self.conn.execute(
                """
                UPDATE entries SET
                    journal_id = ?, entry_date = ?, reference = ?, description = ?,
                    status = ?, total_debit_centimes = ?, total_credit_centimes = ?
                WHERE id = ?
                """,
                (
                    journal_id,
                    entry_date,
                    reference.strip(),
                    description.strip(),
                    "draft",
                    stored_total,
                    stored_total,
                    entry_id,
                ),
            )
            if not repair:
                self.conn.execute("DELETE FROM entry_lines WHERE entry_id = ?", (entry_id,))

        for ln in clean_lines:
            self.conn.execute(
                """
                INSERT INTO entry_lines(entry_id, line_no, account_code, tiers_id, label, debit_centimes, credit_centimes)
                VALUES(?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    ln["line_no"],
                    ln["account_code"],
                    ln["tiers_id"],
                    ln["label"],
                    ln["debit_centimes"],
                    ln["credit_centimes"],
                ),
            )
        if status == "validated":
            self._post_draft(entry_id)
        return entry_id

    def _check_entry_owners(self, company_id, fiscal_year_id):
        """Never silently drop a damaged header or foreign line from the books."""
        if self.conn.execute("""
            SELECT 1 FROM entries e
            LEFT JOIN journals j ON j.id=e.journal_id AND j.company_id=e.company_id
            LEFT JOIN entry_lines l ON l.entry_id=e.id
            LEFT JOIN tiers t ON t.id=l.tiers_id AND t.company_id=e.company_id
            LEFT JOIN accounts a ON a.company_id=e.company_id AND a.code=l.account_code
            WHERE e.fiscal_year_id=? AND (e.company_id<>? OR j.id IS NULL
                OR (l.tiers_id IS NOT NULL AND t.id IS NULL) OR (l.id IS NOT NULL AND a.id IS NULL))
            LIMIT 1
        """, (fiscal_year_id, company_id)).fetchone():
            raise ContextError()

    @scoped_read
    def get_entries(
        self,
        fiscal_year_id: int,
        journal_id: int | None = None,
        status: str | None = None,
        search: str = "",
        from_date: str = "",
        to_date: str = "",
        *, company_id=DERIVE,
    ) -> list[dict[str, Any]]:
        company_id = require_year(self.conn, fiscal_year_id, company_id)["company_id"]
        if journal_id is not None:
            require_owner(self.conn, "journals", journal_id, company_id)
        self._check_entry_owners(company_id, fiscal_year_id)
        if from_date:
            _valid_date(from_date)
        if to_date:
            _valid_date(to_date)
        if from_date and to_date and from_date > to_date:
            raise AccountingValidationError("Date range start must not follow its end.")
        query = """
            SELECT e.*, j.code AS journal_code, j.name_ar AS journal_name_ar,
                   j.name_fr AS journal_name_fr, j.name_en AS journal_name_en,
                   j.journal_type
            FROM entries e
            JOIN journals j ON j.id = e.journal_id AND j.company_id = e.company_id
            WHERE e.fiscal_year_id = ? AND e.company_id = ?
        """
        params: list[Any] = [fiscal_year_id, company_id]
        if journal_id is not None:
            query += " AND e.journal_id = ?"
            params.append(journal_id)
        if status:
            query += " AND e.status = ?"
            params.append(status)
        if from_date:
            query += " AND e.entry_date >= ?"
            params.append(from_date)
        if to_date:
            query += " AND e.entry_date <= ?"
            params.append(to_date)
        if search.strip():
            s = f"%{search.strip()}%"
            query += " AND (e.entry_number LIKE ? OR e.reference LIKE ? OR e.description LIKE ?)"
            params.extend([s, s, s])
        query += " ORDER BY e.entry_date DESC, e.id DESC"
        return [dzd_row(r, ("total_debit", "total_credit")) for r in self.conn.execute(query, params)]

    @scoped_read
    def get_entry(self, entry_id: int, *, company_id=DERIVE, fiscal_year_id=DERIVE) -> dict[str, Any] | None:
        identifier(entry_id)
        row = self.conn.execute(
            """
            SELECT e.*, j.code AS journal_code, j.name_ar AS journal_name_ar,
                   j.name_fr AS journal_name_fr, j.name_en AS journal_name_en
            FROM entries e
            JOIN journals j ON j.id = e.journal_id AND j.company_id = e.company_id
            WHERE e.id = ?
            """,
            (entry_id,),
        ).fetchone()
        if not row:
            if company_id is DERIVE and fiscal_year_id is DERIVE:
                return None
            raise ContextError()
        if company_id is not DERIVE and identifier(company_id) != row["company_id"]:
            raise ContextError()
        if fiscal_year_id is not DERIVE and identifier(fiscal_year_id) != row["fiscal_year_id"]:
            raise ContextError()
        require_year(self.conn, row["fiscal_year_id"], row["company_id"])
        data = dzd_row(row, ("total_debit", "total_credit"))
        lines = self.conn.execute(
            """
            SELECT el.*, a.label_ar, a.label_fr, a.label_en,
                   t.code AS tiers_code, t.name AS tiers_name
            FROM entry_lines el
            LEFT JOIN accounts a ON a.company_id = ? AND a.code = el.account_code
            LEFT JOIN tiers t ON t.id = el.tiers_id AND t.company_id = ?
            WHERE el.entry_id = ?
            ORDER BY el.line_no ASC
            """,
            (data["company_id"], data["company_id"], entry_id),
        ).fetchall()
        # Legacy inspection can still diagnose a damaged draft without foreign labels.
        if (company_id is not DERIVE or fiscal_year_id is not DERIVE) and any(
            line["label_en"] is None or (line["tiers_id"] is not None and line["tiers_code"] is None)
            for line in lines
        ):
            raise ContextError()
        data["lines"] = [dzd_row(line, ("debit", "credit")) for line in lines]
        return data

    @_atomic_write
    def validate_entry(self, entry_id: int, *, company_id=DERIVE, fiscal_year_id=DERIVE) -> None:
        self._post_draft(entry_id, company_id=company_id, fiscal_year_id=fiscal_year_id)

    def _post_draft(self, entry_id: int, *, company_id=DERIVE, fiscal_year_id=DERIVE) -> None:
        entry = self.get_entry(entry_id, company_id=company_id, fiscal_year_id=fiscal_year_id)
        if not entry:
            raise ContextError()
        if entry["status"] == "validated":
            raise AccountingValidationError("err_validated_readonly")
        _, journal = self._check_posting(entry)
        posting_policy.final_validation(journal, entry["reference"], entry["lines"])
        cursor = self.conn.execute("UPDATE entries SET status='validated' WHERE id=? AND status='draft'", (entry_id,))
        if cursor.rowcount != 1:
            raise AccountingValidationError("err_invalid_posting")

    def _check_posting(self, entry):
        context = self._entry_context(
            entry["company_id"], entry["fiscal_year_id"], entry["journal_id"], entry["entry_date"]
        )
        # A validated entry reaches this check only as a reversal source.
        # The only exempt draft is its transaction-authorized inverse.
        historical = entry["status"] == "validated" or self.conn.execute(
            "SELECT 1 FROM pending_party_reversal WHERE reversal_id=?", (entry["id"],)
        ).fetchone() is not None
        self._check_line_owners(entry["company_id"], entry["lines"], historical_inverse=historical)
        prepared, total = prepare_entry_amounts(entry["lines"])
        if len(prepared) != len(entry["lines"]):
            raise AccountingValidationError("err_invalid_posting")
        if to_centimes(entry["total_debit"]) != total or to_centimes(entry["total_credit"]) != total:
            raise AccountingValidationError("Stored entry totals disagree with its lines.")
        if not historical and posting_policy.is_opening(context[1]):
            posting_policy.positions(context[1], entry["lines"])
        return context

    @scoped_read
    def reversal_link(self, entry_id: int, *, company_id=DERIVE, fiscal_year_id=DERIVE) -> dict | None:
        if not self.get_entry(entry_id, company_id=company_id, fiscal_year_id=fiscal_year_id):
            raise ContextError()
        row = self.conn.execute("""
            SELECT link.*, o.company_id=r.company_id AND o.fiscal_year_id=r.fiscal_year_id AS same_scope,
                   o.entry_number AS original_number, r.entry_number AS reversal_number
            FROM entry_reversals link
            JOIN entries o ON o.id=link.original_entry_id JOIN entries r ON r.id=link.reversal_entry_id
            WHERE link.original_entry_id=? OR link.reversal_entry_id=?
        """, (entry_id, entry_id)).fetchone()
        if not row:
            return None
        result = dict(row)
        if not result.pop("same_scope"):
            raise ContextError()
        return result

    def _reversal_source(self, company_id, fiscal_year_id, original_entry_id):
        require_year(self.conn, fiscal_year_id, company_id)
        entry = self.get_entry(original_entry_id, company_id=company_id, fiscal_year_id=fiscal_year_id)
        if entry["status"] != "validated" or self.reversal_link(original_entry_id):
            raise AccountingValidationError("err_reversal_invalid")
        if self.conn.execute("SELECT 1 FROM fiscal_closings WHERE opening_id=?", (original_entry_id,)).fetchone():
            raise AccountingValidationError("err_duplicate_opening")
        fy, journal = self._check_posting(entry)
        numbers = [line["line_no"] for line in entry["lines"]]
        if any(type(n) is not int or n < 1 for n in numbers) or len(set(numbers)) != len(numbers):
            raise AccountingValidationError("err_invalid_posting")
        return entry, fy, journal

    @scoped_read
    def can_reverse_entry(self, company_id: int, fiscal_year_id: int, original_entry_id: int) -> bool:
        try:
            self._reversal_source(company_id, fiscal_year_id, original_entry_id)
        except (AccountingValidationError, MoneyError):
            return False
        return True

    @_atomic_write
    def reverse_entry(self, company_id: int, fiscal_year_id: int, original_entry_id: int,
                      reversal_date: str, reason: str) -> int:
        """Post one complete inverse in the original journal. Return the new entry ID."""
        entry, fy, journal = self._reversal_source(company_id, fiscal_year_id, original_entry_id)
        _valid_date(reversal_date)
        if not entry["entry_date"] <= reversal_date <= fy["end_date"]:
            raise AccountingValidationError("err_reversal_date")
        if not valid_reason(reason):
            raise AccountingValidationError("err_reversal_reason")

        reason = reason.strip()
        number = self._next_entry_number(fiscal_year_id, journal["code"], fy["year_label"])
        cursor = self.conn.execute("""
            INSERT INTO entries(company_id,fiscal_year_id,journal_id,entry_number,entry_date,
                                reference,description,status,total_debit_centimes,total_credit_centimes)
            SELECT company_id,fiscal_year_id,journal_id,?,?,reference,?,'draft',
                   total_credit_centimes,total_debit_centimes FROM entries WHERE id=?
        """, (number, reversal_date, reason, original_entry_id))
        if cursor.rowcount != 1:
            raise AccountingValidationError("err_invalid_posting")
        reversal_id = cursor.lastrowid
        operation = self.conn.execute("SELECT operation_id FROM audit_meta WHERE id=1").fetchone()[0]
        historical = self._missing_parties(original_entry_id)
        if historical:
            self._pending_reversal = (original_entry_id, reversal_id, reason, operation)
            try:
                self.conn.execute("INSERT INTO pending_party_reversal VALUES(?,?,?)",
                                  (original_entry_id, reversal_id, operation))
            finally:
                self._pending_reversal = None
        cursor = self.conn.execute("""
            INSERT INTO entry_lines(entry_id,line_no,account_code,tiers_id,label,debit_centimes,credit_centimes)
            SELECT ?,line_no,account_code,tiers_id,label,credit_centimes,debit_centimes
            FROM entry_lines WHERE entry_id=? ORDER BY line_no
        """, (reversal_id, original_entry_id))
        if cursor.rowcount != len(entry["lines"]):
            raise AccountingValidationError("err_invalid_posting")
        # A linked inverse copies even incomplete historical evidence. Only this
        # exact SQL-derived inverse can commit with phase1b3_record and its audit.
        inverse = self.get_entry(reversal_id, company_id=company_id, fiscal_year_id=fiscal_year_id)
        self._check_posting(inverse)
        if self.conn.execute("UPDATE entries SET status='validated' WHERE id=? AND status='draft'",
                             (reversal_id,)).rowcount != 1:
            raise AccountingValidationError("err_reversal_invalid")

        self._pending_reversal = (original_entry_id, reversal_id, reason, operation)
        try:
            cursor = self.conn.execute("""
                INSERT INTO entry_reversals(original_entry_id,reversal_entry_id,reason,operation_id)
                VALUES(?,?,?,?)
            """, self._pending_reversal)
        finally:
            self._pending_reversal = None
        if cursor.rowcount != 1 or not self.conn.execute("""
            SELECT 1 FROM audit_log WHERE event_type='entry.reversed' AND entity_id=? AND operation_id=?
        """, (original_entry_id, operation)).fetchone():
            raise AccountingValidationError("err_reversal_invalid")
        if historical and self.conn.execute(
            "DELETE FROM pending_party_reversal WHERE reversal_id=?", (reversal_id,)
        ).rowcount != 1:
            raise AccountingValidationError("err_reversal_invalid")
        return reversal_id

    @_atomic_write
    def delete_entry(self, entry_id: int, *, company_id=DERIVE, fiscal_year_id=DERIVE) -> None:
        entry = self.get_entry(entry_id, company_id=company_id, fiscal_year_id=fiscal_year_id)
        if not entry:
            raise ContextError()
        if entry["status"] == "validated":
            raise AccountingValidationError("err_validated_readonly")
        fy = self.get_fiscal_year(entry["fiscal_year_id"])
        if fy and fy["is_closed"]:
            raise AccountingValidationError("err_closed_year")
        self.conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))

    @scoped_read
    def opening_entry_id(self, company_id, fiscal_year_id):
        require_year(self.conn, fiscal_year_id, company_id)
        link = self.conn.execute(
            "SELECT source_id,opening_id FROM fiscal_closings WHERE destination_id=?", (fiscal_year_id,)
        ).fetchone()
        if link:
            require_year(self.conn, link["source_id"], company_id)
            if link["opening_id"] is not None:
                self.get_entry(link["opening_id"], company_id=company_id, fiscal_year_id=fiscal_year_id)
            return link["opening_id"]
        return None
