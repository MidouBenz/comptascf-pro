"""Companies (Dossiers) and Fiscal Years (Exercices) management view."""

from __future__ import annotations

import sqlite3

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.accounting_engine import AccountingEngine
from app.closing import ClosingError, next_period
from app.database import Database
from app.i18n import fmt_amount, tr
from app.money import from_centimes
from app.ui.context import accepted, selection, unchanged


class CompanyDialog(QDialog):
    """Dialog to create or edit a company dossier."""

    def __init__(self, lang: str, data: dict | None = None, parent=None) -> None:
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(tr("companies", lang))
        self.setMinimumWidth(420)
        form = QFormLayout(self)

        self.code_edit = QLineEdit(data.get("code", "") if data else "")
        self.name_edit = QLineEdit(data.get("name", "") if data else "")
        self.nif_edit = QLineEdit(data.get("nif", "") if data else "")
        self.nis_edit = QLineEdit(data.get("nis", "") if data else "")
        self.rc_edit = QLineEdit(data.get("rc", "") if data else "")
        self.ai_edit = QLineEdit(data.get("ai", "") if data else "")
        self.address_edit = QLineEdit(data.get("address", "") if data else "")
        self.activity_edit = QLineEdit(data.get("activity", "") if data else "")
        self.currency_edit = QLineEdit(data.get("currency", "DZD") if data else "DZD")

        form.addRow(tr("company_code", lang) + " *:", self.code_edit)
        form.addRow(tr("company_name", lang) + " *:", self.name_edit)
        form.addRow(tr("nif", lang) + ":", self.nif_edit)
        form.addRow(tr("nis", lang) + ":", self.nis_edit)
        form.addRow(tr("rc", lang) + ":", self.rc_edit)
        form.addRow(tr("ai", lang) + ":", self.ai_edit)
        form.addRow(tr("address", lang) + ":", self.address_edit)
        form.addRow(tr("activity", lang) + ":", self.activity_edit)
        form.addRow(tr("currency", lang) + ":", self.currency_edit)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def values(self) -> dict:
        return {
            "code": self.code_edit.text().strip(),
            "name": self.name_edit.text().strip(),
            "nif": self.nif_edit.text().strip(),
            "nis": self.nis_edit.text().strip(),
            "rc": self.rc_edit.text().strip(),
            "ai": self.ai_edit.text().strip(),
            "address": self.address_edit.text().strip(),
            "activity": self.activity_edit.text().strip(),
            "currency": self.currency_edit.text().strip() or "DZD",
        }


class FiscalYearDialog(QDialog):
    """Dialog to create a new fiscal year."""

    def __init__(self, lang: str, default_year: str = "2026", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("fiscal_years", lang))
        self.setMinimumWidth(360)
        form = QFormLayout(self)

        self.year_edit = QLineEdit(default_year)
        self.start_edit = QLineEdit(f"{default_year}-01-01")
        self.end_edit = QLineEdit(f"{default_year}-12-31")
        self.year_edit.textChanged.connect(self._sync_dates)

        form.addRow(tr("year_label", lang) + " *:", self.year_edit)
        form.addRow(tr("start_date", lang) + " (YYYY-MM-DD):", self.start_edit)
        form.addRow(tr("end_date", lang) + " (YYYY-MM-DD):", self.end_edit)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _sync_dates(self, text: str) -> None:
        t = text.strip()
        if len(t) == 4 and t.isdigit():
            self.start_edit.setText(f"{t}-01-01")
            self.end_edit.setText(f"{t}-12-31")


class DossiersView(QWidget):
    """Manage companies (Dossiers) and fiscal years (Exercices)."""

    opening_requested = Signal(object)

    def __init__(
        self,
        db: Database,
        engine: AccountingEngine,
        on_context_changed: Callable[[int, int], None],
    ) -> None:
        super().__init__()
        self.db = db
        self.engine = engine
        self.on_context_changed = on_context_changed
        self.lang = "ar"
        self.company_id = 0
        self.fiscal_year_id = 0
        self.selected_company_id = 0
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        root.addWidget(self.title_lbl)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Companies
        comp_card = QFrame()
        comp_card.setObjectName("Card")
        c_lay = QVBoxLayout(comp_card)
        c_hdr = QHBoxLayout()
        self.comp_lbl = QLabel()
        self.comp_lbl.setStyleSheet("font-weight: 700; color: #1E3A5F;")
        c_hdr.addWidget(self.comp_lbl)
        c_hdr.addStretch()
        self.add_comp_btn = QPushButton()
        self.add_comp_btn.setObjectName("PrimaryBtn")
        self.add_comp_btn.clicked.connect(self._add_company)
        self.edit_comp_btn = QPushButton()
        self.edit_comp_btn.clicked.connect(self._edit_company)
        self.del_comp_btn = QPushButton()
        self.del_comp_btn.setObjectName("DangerBtn")
        self.del_comp_btn.clicked.connect(self._delete_company)
        c_hdr.addWidget(self.add_comp_btn)
        c_hdr.addWidget(self.edit_comp_btn)
        c_hdr.addWidget(self.del_comp_btn)
        c_lay.addLayout(c_hdr)

        self.comp_table = QTableWidget(0, 5)
        self.comp_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.comp_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.comp_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.comp_table.itemSelectionChanged.connect(self._on_company_selected)
        c_lay.addWidget(self.comp_table)
        splitter.addWidget(comp_card)

        # Right: Fiscal Years
        fy_card = QFrame()
        fy_card.setObjectName("Card")
        f_lay = QVBoxLayout(fy_card)
        f_hdr = QHBoxLayout()
        self.fy_lbl = QLabel()
        self.fy_lbl.setStyleSheet("font-weight: 700; color: #1E3A5F;")
        f_hdr.addWidget(self.fy_lbl)
        f_hdr.addStretch()
        self.add_fy_btn = QPushButton()
        self.add_fy_btn.setObjectName("PrimaryBtn")
        self.add_fy_btn.clicked.connect(self._add_fy)
        self.activate_btn = QPushButton()
        self.activate_btn.setObjectName("SuccessBtn")
        self.activate_btn.clicked.connect(self._activate_selected)
        self.close_fy_btn = QPushButton()
        self.close_fy_btn.clicked.connect(self._close_fy)
        f_hdr.addWidget(self.add_fy_btn)
        f_hdr.addWidget(self.activate_btn)
        f_hdr.addWidget(self.close_fy_btn)
        f_lay.addLayout(f_hdr)

        self.fy_table = QTableWidget(0, 4)
        self.fy_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.fy_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.fy_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        f_lay.addWidget(self.fy_table)
        splitter.addWidget(fy_card)

        splitter.setSizes([600, 450])
        root.addWidget(splitter, 1)

    def set_context(self, company_id: int, fiscal_year_id: int, lang: str) -> None:
        self._revision = object()
        self.company_id = company_id
        self.fiscal_year_id = fiscal_year_id
        self.selected_company_id = company_id
        self.lang = lang
        self.retranslate()
        self.refresh_data()

    def retranslate(self) -> None:
        self.title_lbl.setText(tr("nav_dossiers", self.lang))
        self.comp_lbl.setText(tr("companies", self.lang))
        self.fy_lbl.setText(tr("fiscal_years", self.lang))
        self.add_comp_btn.setText("+ " + tr("new", self.lang))
        self.edit_comp_btn.setText(tr("edit", self.lang))
        self.del_comp_btn.setText(tr("delete", self.lang))
        self.add_fy_btn.setText("+ " + tr("new", self.lang))
        self.activate_btn.setText(tr("activate_dossier", self.lang))
        self.close_fy_btn.setText(tr("close_year", self.lang))

        self.comp_table.setHorizontalHeaderLabels([
            tr("company_code", self.lang),
            tr("company_name", self.lang),
            tr("nif", self.lang),
            tr("rc", self.lang),
            tr("currency", self.lang),
        ])
        self.fy_table.setHorizontalHeaderLabels([
            tr("year_label", self.lang),
            tr("start_date", self.lang),
            tr("end_date", self.lang),
            tr("status", self.lang),
        ])

    def refresh_data(self) -> None:
        companies = self.db.get_companies()
        self.comp_table.setRowCount(len(companies))
        selected_row = 0
        for r, c in enumerate(companies):
            if c["id"] == self.selected_company_id:
                selected_row = r
            items = [
                QTableWidgetItem(c["code"]),
                QTableWidgetItem(c["name"]),
                QTableWidgetItem(c["nif"]),
                QTableWidgetItem(c["rc"]),
                QTableWidgetItem(c["currency"]),
            ]
            items[0].setData(Qt.ItemDataRole.UserRole, c["id"])
            for idx, it in enumerate(items):
                self.comp_table.setItem(r, idx, it)
        if companies:
            self.selected_company_id = companies[selected_row]["id"]
            self.comp_table.selectRow(selected_row)
            self._load_fiscal_years(companies[selected_row]["id"])

    def _on_company_selected(self) -> None:
        row = self.comp_table.currentRow()
        if row < 0:
            return
        item = self.comp_table.item(row, 0)
        if item:
            self.selected_company_id = int(item.data(Qt.ItemDataRole.UserRole))
            self._load_fiscal_years(self.selected_company_id)

    def _load_fiscal_years(self, company_id: int) -> None:
        fys = self.db.get_fiscal_years(company_id)
        self.fy_table.setRowCount(len(fys))
        sel = 0
        for r, fy in enumerate(fys):
            if fy["id"] == self.fiscal_year_id:
                sel = r
            st = tr("closed", self.lang) if fy["is_closed"] else tr("open", self.lang)
            if fy["id"] == self.fiscal_year_id:
                st = f"★ {st}"
            items = [
                QTableWidgetItem(fy["year_label"]),
                QTableWidgetItem(fy["start_date"]),
                QTableWidgetItem(fy["end_date"]),
                QTableWidgetItem(st),
            ]
            items[0].setData(Qt.ItemDataRole.UserRole, fy["id"])
            for idx, it in enumerate(items):
                self.fy_table.setItem(r, idx, it)
        if fys:
            self.fy_table.selectRow(sel)

    def _add_company(self) -> None:
        dlg = CompanyDialog(self.lang, parent=self)
        if accepted(self, dlg):
            vals = dlg.values()
            if not vals["code"] or not vals["name"]:
                QMessageBox.warning(self, tr("warning", self.lang), "Code and Name are required.")
                return
            try:
                cid = self.db.create_company(**vals)
                self.db.seed_scf_accounts(cid)
                self.db.seed_default_journals(cid)
                fy_id = self.db.create_fiscal_year(cid, "2026", "2026-01-01", "2026-12-31")
                self.selected_company_id = cid
                self.on_context_changed(cid, fy_id)
            except (ValueError, sqlite3.Error) as exc:
                QMessageBox.critical(self, tr("error", self.lang), tr(str(exc), self.lang))

    def _edit_company(self) -> None:
        if not self.selected_company_id:
            return
        comp = self.db.get_company(self.selected_company_id)
        if not comp:
            return
        dlg = CompanyDialog(self.lang, comp, parent=self)
        if accepted(self, dlg):
            vals = dlg.values()
            if not vals["code"] or not vals["name"]:
                return
            try:
                self.db.update_company(self.selected_company_id, **vals)
                self.refresh_data()
                self.on_context_changed(self.company_id, self.fiscal_year_id)
            except (ValueError, sqlite3.Error) as exc:
                QMessageBox.critical(self, tr("error", self.lang), tr(str(exc), self.lang))

    def _delete_company(self) -> None:
        companies = self.db.get_companies()
        if len(companies) <= 1:
            QMessageBox.warning(self, tr("warning", self.lang), "At least one company dossier must exist.")
            return
        if not self.selected_company_id:
            return
        initial = selection(self)
        ans = QMessageBox.question(self, tr("confirm", self.lang), tr("delete", self.lang) + "?")
        if ans == QMessageBox.StandardButton.Yes and unchanged(self, initial):
            try:
                self.db.delete_company(self.selected_company_id)
            except (ValueError, sqlite3.IntegrityError) as exc:
                QMessageBox.warning(self, tr("warning", self.lang), tr(str(exc), self.lang))
                return
            rem = self.db.get_companies()[0]
            fys = self.db.get_fiscal_years(rem["id"])
            fy_id = fys[0]["id"] if fys else 0
            self.selected_company_id = rem["id"]
            self.on_context_changed(rem["id"], fy_id)

    def _add_fy(self) -> None:
        if not self.selected_company_id:
            return
        dlg = FiscalYearDialog(self.lang, parent=self)
        if accepted(self, dlg):
            try:
                fy_id = self.db.create_fiscal_year(
                    self.selected_company_id,
                    dlg.year_edit.text().strip(),
                    dlg.start_edit.text().strip(),
                    dlg.end_edit.text().strip(),
                )
                self.on_context_changed(self.selected_company_id, fy_id)
            except (ValueError, sqlite3.Error) as exc:
                QMessageBox.critical(self, tr("error", self.lang), tr(str(exc), self.lang))

    def _activate_selected(self) -> None:
        row = self.fy_table.currentRow()
        if not self.selected_company_id:
            return
        if row < 0:
            if not self.fy_table.rowCount():
                self.on_context_changed(self.selected_company_id, 0)
            return
        fy_id = int(self.fy_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        self.on_context_changed(self.selected_company_id, fy_id)

    def _close_fy(self) -> None:
        row = self.fy_table.currentRow()
        company = self.selected_company_id
        if row < 0 or not company or not self.close_fy_btn.isEnabled():
            return
        source = int(self.fy_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        self.close_fy_btn.setEnabled(False)
        try:
            self._confirm_closing(company, source)
        finally:
            self.close_fy_btn.setEnabled(True)

    def _confirm_closing(self, company, source):
        lang = self.lang
        heading = ""
        try:
            initial = selection(self)
            year = self.db.get_fiscal_year(source, company_id=company)
            owner = self.db.get_company(company)
            if year and owner and year["company_id"] == company:
                heading = f"{owner['name']} · {year['year_label']}"
                start, end = next_period(year["end_date"])
                heading += f" → {end[:4]} ({start} – {end})"
            plan = self.engine.closing_preflight(company, source)
            heading = f"{plan.company_name} · {plan.source_label} → {plan.label} ({plan.start} – {plan.end})"
            summary = tr("close_summary", lang).format(
                count=int(bool(plan.balances)), lines=len(plan.balances), amount=fmt_amount(from_centimes(plan.total)))
            prompt = QMessageBox(self)
            prompt.setWindowTitle(tr("close_year", lang))
            prompt.setTextFormat(Qt.TextFormat.PlainText)
            prompt.setText(heading)
            prompt.setInformativeText(summary + "\n\n" + tr("close_year_confirm", lang))
            prompt.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            prompt.setDefaultButton(QMessageBox.StandardButton.Cancel)
            if prompt.exec() != QMessageBox.StandardButton.Yes or not unchanged(self, initial):
                return
            destination = self.engine.close_fiscal_year(company, source, confirmed=plan)
        except Exception as exc:
            message = exc.message(lang) if isinstance(exc, ClosingError) else tr(str(exc), lang)
            QMessageBox.warning(self, tr("close_failed", lang), f"{heading}\n{message}")
            return

        # Closing is already committed. A selector refresh failure must never
        # invite a second attempt at the accounting operation.
        result = tr("close_done", lang).format(source=plan.source_label, next=plan.label) + "\n" + summary
        if plan.number:
            result += f"\n{tr('nav_entries', lang)} · {plan.number}"
        try:
            self.fiscal_year_id = destination
            self._load_fiscal_years(company)
            self.on_context_changed(company, destination)
        except Exception as exc:
            QMessageBox.warning(self, tr("close_year", lang), f"{result}\n{tr('close_refresh', lang)}\n{exc}")
            return
        if not plan.number:
            QMessageBox.information(self, tr("success", lang), result)
            return
        notice = QMessageBox(self)
        notice.setWindowTitle(tr("success", lang))
        notice.setTextFormat(Qt.TextFormat.PlainText)
        notice.setText(result)
        notice.setStandardButtons(QMessageBox.StandardButton.Ok)
        view = notice.addButton(tr("nav_entries", lang), QMessageBox.ButtonRole.ActionRole)
        notice.exec()
        if notice.clickedButton() == view:
            self.opening_requested.emit(destination)
