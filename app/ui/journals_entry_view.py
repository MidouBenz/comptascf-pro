"""Journal Entries (Saisie d'écritures) and Journals management view."""

from __future__ import annotations

from decimal import Decimal
import sqlite3

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDateEdit,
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
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.context import ContextError, snapshot
from app import chart_policy as chart
from app.database import AccountingValidationError, Database, LinePartyError
from app.exporters import export_html_to_pdf, export_table_to_excel
from app.i18n import account_label, fmt_amount, is_rtl, journal_name, tr
from app.money import ZERO, MoneyError, exact_calculation, parse_amount_cell
from app.reversals import valid_reason
from app.ui.context import accepted, selection, unchanged, export_file, handle_context_error
from app.ui.icons import svg_icon
from app.ui.import_dialog import ExcelImportDialog


class JournalDialog(QDialog):
    """Dialog to add or edit an accounting journal."""

    def __init__(self, lang: str, data: dict | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("nav_journals", lang))
        self.setMinimumWidth(400)
        form = QFormLayout(self)

        self.code_edit = QLineEdit(data.get("code", "") if data else "")
        if data:
            self.code_edit.setReadOnly(True)
        self.ar_edit = QLineEdit(data.get("name_ar", "") if data else "")
        self.fr_edit = QLineEdit(data.get("name_fr", "") if data else "")
        self.en_edit = QLineEdit(data.get("name_en", "") if data else "")
        self.type_combo = QComboBox()
        for t in ["opening", "purchase", "sales", "bank", "cash", "payroll", "general"]:
            self.type_combo.addItem(t.capitalize(), t)
        if data:
            idx = self.type_combo.findData(data.get("journal_type"))
            if idx >= 0:
                self.type_combo.setCurrentIndex(idx)
        self.cp_edit = QLineEdit(data.get("counterpart_account", "") if data else "")

        form.addRow(tr("journal_code", lang) + " *:", self.code_edit)
        form.addRow(tr("label_ar", lang) + " *:", self.ar_edit)
        form.addRow(tr("label_fr", lang) + " *:", self.fr_edit)
        form.addRow(tr("label_en", lang) + ":", self.en_edit)
        form.addRow(tr("journal_type", lang) + ":", self.type_combo)
        form.addRow("Counterpart Account:", self.cp_edit)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)


class ReversalDialog(QDialog):
    def __init__(self, entry, year_end, lang, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("reverse_entry", lang))
        self.setMinimumWidth(440)
        form = QFormLayout(self)
        for key, value in (("entry_number", entry["entry_number"]), ("entry_date", entry["entry_date"]),
                           ("journal", entry["journal_code"]), ("amount", fmt_amount(entry["total_debit"]) + " DZD")):
            label = QLabel(value)
            label.setTextFormat(Qt.TextFormat.PlainText)
            form.addRow(tr(key, lang), label)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDateRange(QDate.fromString(entry["entry_date"], "yyyy-MM-dd"),
                                    QDate.fromString(year_end, "yyyy-MM-dd"))
        self.date_edit.setDate(QDate.currentDate())
        form.addRow(tr("reversal_date", lang), self.date_edit)
        self.reason = QLineEdit()
        self.reason.setPlaceholderText(tr("err_reversal_reason", lang))
        form.addRow(tr("reversal_reason", lang) + " *", self.reason)
        notice = QLabel(tr("reversal_confirm", lang))
        notice.setWordWrap(True)
        form.addRow(notice)
        buttons = QDialogButtonBox()
        self.confirm = buttons.addButton(tr("reverse_entry", lang), QDialogButtonBox.ButtonRole.AcceptRole)
        self.cancel = buttons.addButton(tr("cancel", lang), QDialogButtonBox.ButtonRole.RejectRole)
        self.confirm.setEnabled(False)
        self.reason.textChanged.connect(lambda text: self.confirm.setEnabled(valid_reason(text)))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)


class JournalsEntryView(QWidget):
    """PC Compta-style double-entry journal voucher editor and register."""

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.lang = "ar"
        self.company_id = 0
        self.fiscal_year_id = 0
        self.editing_entry_id: int | None = None
        self._accounts_cache: list[dict] = []
        self._tiers_cache: list[dict] = []
        self._required_accounts: set[str] = set()
        self._journals_cache: list[dict] = []
        self._suppress_totals = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        root.addWidget(self.title_lbl)

        self.tabs = QTabWidget()

        # --- Tab 1: Entries Register + Voucher Editor ---
        entries_tab = QWidget()
        e_lay = QVBoxLayout(entries_tab)
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Top: Entries Register
        reg_card = QFrame()
        reg_card.setObjectName("Card")
        r_lay = QVBoxLayout(reg_card)

        f_bar = QHBoxLayout()
        self.reg_lbl = QLabel()
        self.reg_lbl.setStyleSheet("font-weight: 700; color: #1E3A5F;")
        self.filter_journal = QComboBox()
        self.filter_journal.currentIndexChanged.connect(self.refresh_entries_list)
        self.filter_search = QLineEdit()
        self.filter_search.textChanged.connect(self.refresh_entries_list)
        self.new_btn = QPushButton()
        self.new_btn.setObjectName("PrimaryBtn")
        self.new_btn.clicked.connect(self._new_entry)
        self.dup_btn = QPushButton()
        self.dup_btn.clicked.connect(self._duplicate_selected)
        self.val_btn = QPushButton()
        self.val_btn.setObjectName("SuccessBtn")
        self.val_btn.clicked.connect(self._validate_selected)
        self.del_entry_btn = QPushButton()
        self.del_entry_btn.setObjectName("DangerBtn")
        self.del_entry_btn.clicked.connect(self._delete_selected)
        self.exp_pdf_btn = QPushButton()
        self.exp_pdf_btn.clicked.connect(self._export_register_pdf)
        self.exp_xls_btn = QPushButton()
        self.exp_xls_btn.clicked.connect(self._export_register_excel)
        self.imp_xls_btn = QPushButton()
        self.imp_xls_btn.clicked.connect(self._import_entries_excel)

        f_bar.addWidget(self.reg_lbl)
        f_bar.addWidget(self.filter_journal)
        f_bar.addWidget(self.filter_search, 1)
        f_bar.addWidget(self.new_btn)
        f_bar.addWidget(self.dup_btn)
        f_bar.addWidget(self.val_btn)
        f_bar.addWidget(self.del_entry_btn)
        f_bar.addWidget(self.imp_xls_btn)
        f_bar.addWidget(self.exp_pdf_btn)
        f_bar.addWidget(self.exp_xls_btn)
        r_lay.addLayout(f_bar)

        self.entries_table = QTableWidget(0, 7)
        self.entries_table.setAlternatingRowColors(True)
        self.entries_table.verticalHeader().setVisible(False)
        self.entries_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.entries_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.entries_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.entries_table.itemSelectionChanged.connect(self._on_entry_selected)
        r_lay.addWidget(self.entries_table)
        splitter.addWidget(reg_card)

        # Bottom: Voucher Editor
        ed_card = QFrame()
        ed_card.setObjectName("Card")
        ed_lay = QVBoxLayout(ed_card)

        hdr_form = QHBoxLayout()
        self.journal_lbl = QLabel()
        self.journal_combo = QComboBox()
        self.date_lbl = QLabel()
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.ref_lbl = QLabel()
        self.ref_edit = QLineEdit()
        self.desc_lbl = QLabel()
        self.desc_edit = QLineEdit()
        self.readonly_notice = QLabel()
        review = QHBoxLayout()
        review.addWidget(self.readonly_notice, 1)
        self.reverse_btn = QPushButton()
        self.reverse_btn.setEnabled(False)
        self.reverse_btn.clicked.connect(self._reverse_selected)
        self.linked_btn = QPushButton()
        self.linked_btn.clicked.connect(self._view_linked_entry)
        for button in (self.reverse_btn, self.linked_btn):
            button.hide()
            review.addWidget(button)
        ed_lay.addLayout(review)
        self.readonly_notice.hide()
        self.entry_no_lbl = QLabel("—")
        self.entry_no_lbl.setStyleSheet("font-weight: 700; color: #1D4ED8;")

        hdr_form.addWidget(self.entry_no_lbl)
        hdr_form.addWidget(self.journal_lbl)
        hdr_form.addWidget(self.journal_combo)
        hdr_form.addWidget(self.date_lbl)
        hdr_form.addWidget(self.date_edit)
        hdr_form.addWidget(self.ref_lbl)
        hdr_form.addWidget(self.ref_edit)
        hdr_form.addWidget(self.desc_lbl)
        hdr_form.addWidget(self.desc_edit, 1)
        ed_lay.addLayout(hdr_form)

        # Lines grid
        self.lines_table = QTableWidget(0, 5)
        self.lines_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.lines_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.lines_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.lines_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.lines_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self._line_edit_triggers = self.lines_table.editTriggers()
        self.lines_table.itemChanged.connect(self._on_line_cell_changed)
        ed_lay.addWidget(self.lines_table, 1)

        # Footer totals & save buttons
        foot = QHBoxLayout()
        self.add_line_btn = QPushButton()
        self.add_line_btn.clicked.connect(lambda: self._append_line())
        self.rem_line_btn = QPushButton()
        self.rem_line_btn.clicked.connect(self._remove_selected_line)
        self.auto_bal_btn = QPushButton()
        self.auto_bal_btn.clicked.connect(self._auto_balance_line)

        self.tot_debit_lbl = QLabel("0.00")
        self.tot_credit_lbl = QLabel("0.00")
        self.diff_lbl = QLabel("0.00")
        self.bal_badge = QLabel()
        self.bal_badge.setStyleSheet("font-weight: 700; padding: 4px 10px; border-radius: 4px;")

        self.save_draft_btn = QPushButton()
        self.save_draft_btn.clicked.connect(lambda: self._save_entry("draft"))
        self.save_post_btn = QPushButton()
        self.save_post_btn.setObjectName("SuccessBtn")
        self.save_post_btn.clicked.connect(lambda: self._save_entry("validated"))

        foot.addWidget(self.add_line_btn)
        foot.addWidget(self.rem_line_btn)
        foot.addWidget(self.auto_bal_btn)
        foot.addStretch()
        foot.addWidget(self.tot_debit_lbl)
        foot.addWidget(self.tot_credit_lbl)
        foot.addWidget(self.diff_lbl)
        foot.addWidget(self.bal_badge)
        foot.addStretch()
        foot.addWidget(self.save_draft_btn)
        foot.addWidget(self.save_post_btn)
        ed_lay.addLayout(foot)

        splitter.addWidget(ed_card)
        splitter.setSizes([260, 420])
        e_lay.addWidget(splitter, 1)
        self.tabs.addTab(entries_tab, "")

        # --- Tab 2: Journals ---
        j_tab = QWidget()
        j_lay = QVBoxLayout(j_tab)
        j_bar = QHBoxLayout()
        self.add_j_btn = QPushButton()
        self.add_j_btn.setObjectName("PrimaryBtn")
        self.add_j_btn.clicked.connect(self._add_journal)
        self.edit_j_btn = QPushButton()
        self.edit_j_btn.clicked.connect(self._edit_journal)
        self.del_j_btn = QPushButton()
        self.del_j_btn.setObjectName("DangerBtn")
        self.del_j_btn.clicked.connect(self._delete_journal)
        j_bar.addStretch()
        j_bar.addWidget(self.add_j_btn)
        j_bar.addWidget(self.edit_j_btn)
        j_bar.addWidget(self.del_j_btn)
        j_lay.addLayout(j_bar)

        self.j_table = QTableWidget(0, 6)
        self.j_table.setAlternatingRowColors(True)
        self.j_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.j_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.j_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        j_lay.addWidget(self.j_table)
        self.tabs.addTab(j_tab, "")

        root.addWidget(self.tabs, 1)

    def show_journals_tab(self) -> None:
        self.tabs.setCurrentIndex(1)

    def show_entries_tab(self) -> None:
        self.tabs.setCurrentIndex(0)

    def set_context(self, company_id: int, fiscal_year_id: int, lang: str) -> None:
        self._revision = object()
        self.company_id = company_id
        self.fiscal_year_id = fiscal_year_id
        self.lang = lang
        self.entries_table.setRowCount(0)
        with snapshot(self.db.conn):
            try:
                if type(fiscal_year_id) is not int or fiscal_year_id != 0:
                    self.db.get_fiscal_year(fiscal_year_id, company_id=company_id)
            except ContextError:
                self.fiscal_year_id = 0
            self.tabs.setTabEnabled(0, bool(self.fiscal_year_id))
            self._reload_caches()
            self.retranslate()
            self._new_entry()
            self.refresh_journals_table()
            if self.fiscal_year_id:
                self.refresh_entries_list()
            elif fiscal_year_id != 0:
                self.title_lbl.setText(tr("err_context", lang))

    def _reload_caches(self) -> None:
        if not self.company_id:
            return
        accounts = {a["code"]: a for a in self.db.get_accounts(self.company_id)}
        self._accounts_cache = []
        for account in accounts.values():
            try:
                chart.eligible(account, accounts, self.company_id)
            except AccountingValidationError:
                continue
            self._accounts_cache.append(account)
        self._required_accounts = {a["code"] for a in self._accounts_cache if a["is_tiers_required"]}
        self._tiers_cache = self.db.get_tiers(self.company_id)
        self._journals_cache = self.db.get_journals(self.company_id)

    def retranslate(self) -> None:
        self.title_lbl.setText(tr("nav_entries", self.lang))
        self.readonly_notice.setText(tr("err_validated_readonly", self.lang))
        self.tabs.setTabText(0, tr("nav_entries", self.lang))
        self.tabs.setTabText(1, tr("nav_journals", self.lang))
        self.reg_lbl.setText(tr("entries_list", self.lang))
        self.filter_search.setPlaceholderText(tr("search", self.lang))

        self.new_btn.setText("+ " + tr("new_entry", self.lang))
        self.dup_btn.setText(tr("duplicate_entry", self.lang))
        self.reverse_btn.setText(tr("reverse_entry", self.lang))
        self.val_btn.setText(tr("validate_selected", self.lang))
        self.del_entry_btn.setText(tr("delete", self.lang))
        self.exp_pdf_btn.setText(tr("export_pdf", self.lang))
        self.exp_pdf_btn.setIcon(svg_icon("pdf", "#DC2626", 15))
        self.exp_xls_btn.setText(tr("export_excel", self.lang))
        self.exp_xls_btn.setIcon(svg_icon("excel", "#059669", 15))
        self.imp_xls_btn.setText(tr("import_excel", self.lang))
        self.imp_xls_btn.setIcon(svg_icon("excel", "#2563EB", 15))

        self.journal_lbl.setText(tr("journal", self.lang) + ":")
        self.date_lbl.setText(tr("entry_date", self.lang) + ":")
        self.ref_lbl.setText(tr("reference", self.lang) + ":")
        self.desc_lbl.setText(tr("description", self.lang) + ":")

        self.add_line_btn.setText("+ " + tr("add_line", self.lang))
        self.rem_line_btn.setText(tr("remove_line", self.lang))
        self.auto_bal_btn.setText(tr("auto_balance", self.lang))
        self.save_draft_btn.setText(tr("save_draft", self.lang))
        self.save_post_btn.setText(tr("save_validate", self.lang))

        self.entries_table.setHorizontalHeaderLabels([
            tr("entry_number", self.lang),
            tr("entry_date", self.lang),
            tr("journal", self.lang),
            tr("reference", self.lang),
            tr("description", self.lang),
            tr("debit", self.lang),
            tr("status", self.lang),
        ])
        self.lines_table.setHorizontalHeaderLabels([
            tr("account_code", self.lang),
            tr("tiers_col", self.lang),
            tr("line_label", self.lang),
            tr("debit", self.lang),
            tr("credit", self.lang),
        ])

        # Populate journal dropdowns
        cur_fj = self.filter_journal.currentData()
        self.filter_journal.blockSignals(True)
        self.filter_journal.clear()
        self.filter_journal.addItem(tr("all", self.lang), None)
        for j in self._journals_cache:
            self.filter_journal.addItem(f"{j['code']} - {journal_name(j, self.lang)}", j["id"])
        if cur_fj is not None:
            idx = self.filter_journal.findData(cur_fj)
            if idx >= 0:
                self.filter_journal.setCurrentIndex(idx)
        self.filter_journal.blockSignals(False)

        cur_j = self.journal_combo.currentData()
        self.journal_combo.clear()
        for j in self._journals_cache:
            self.journal_combo.addItem(f"{j['code']} - {journal_name(j, self.lang)}", j["id"])
        if cur_j is not None:
            idx = self.journal_combo.findData(cur_j)
            if idx >= 0:
                self.journal_combo.setCurrentIndex(idx)

        self.add_j_btn.setText("+ " + tr("add", self.lang))
        self.edit_j_btn.setText(tr("edit", self.lang))
        self.del_j_btn.setText(tr("delete", self.lang))
        self.j_table.setHorizontalHeaderLabels([
            tr("journal_code", self.lang),
            tr("label_ar", self.lang),
            tr("label_fr", self.lang),
            tr("label_en", self.lang),
            tr("journal_type", self.lang),
            "Counterpart",
        ])
        self._update_totals_display()

    @handle_context_error
    def refresh_entries_list(self) -> None:
        if not self.fiscal_year_id:
            self.entries_table.setRowCount(0)
            return
        self.entries_table.setRowCount(0)
        self._reload_caches()
        j_id = self.filter_journal.currentData()
        search = self.filter_search.text()
        entries = self.db.get_entries(self.fiscal_year_id, company_id=self.company_id,
                                      journal_id=j_id, search=search)
        self.entries_table.blockSignals(True)
        self.entries_table.clearSelection()
        self.entries_table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            st = tr("validated", self.lang) if e["status"] == "validated" else tr("draft", self.lang)
            vals = [
                e["entry_number"],
                e["entry_date"],
                e["journal_code"],
                e["reference"],
                e["description"],
                fmt_amount(e["total_debit"]),
                st,
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, e["id"])
                if c == 5:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.entries_table.setItem(r, c, it)
            if e["id"] == self.editing_entry_id:
                self.entries_table.selectRow(r)
        self.entries_table.blockSignals(False)
        if not self.readonly_notice.isHidden():
            self._refresh_reversal(True)

    def _make_account_combo(self, selected_code: str = "") -> QComboBox:
        combo = QComboBox()
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.addItem("", "")
        for a in self._accounts_cache:
            hint = f" * {tr('tiers_required', self.lang)}" if a["is_tiers_required"] else ""
            combo.addItem(f"{a['code']} — {account_label(a, self.lang)}{hint}", a["code"])
        completer = QCompleter(combo.model(), combo)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        combo.setCompleter(completer)
        if selected_code:
            idx = combo.findData(selected_code)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                combo.setEditText(selected_code)
        return combo

    def _make_tiers_combo(self, selected_id: int | None = None) -> QComboBox:
        combo = QComboBox()
        combo.addItem("—", None)
        for t in self._tiers_cache:
            combo.addItem(f"{t['code']} - {t['name']}", t["id"])
        if selected_id is not None:
            idx = combo.findData(selected_id)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        return combo

    @staticmethod
    def _account_code(combo):
        # Editable combos retain the previous index while a new code is typed.
        if combo.currentText() == combo.itemText(combo.currentIndex()):
            return combo.currentData() or ""
        return combo.currentText()

    def _append_line(
        self,
        account_code: str = "",
        tiers_id: int | None = None,
        label: str = "",
        debit: Decimal = ZERO,
        credit: Decimal = ZERO,
    ) -> None:
        self._suppress_totals = True
        r = self.lines_table.rowCount()
        self.lines_table.insertRow(r)
        account = self._make_account_combo(account_code)
        party = self._make_tiers_combo(tiers_id)
        self.lines_table.setCellWidget(r, 0, account)
        self.lines_table.setCellWidget(r, 1, party)

        def indicate_requirement():
            code = self._account_code(account)
            required = code in self._required_accounts
            party.setItemText(0, "* " + tr("tiers_required", self.lang) if required else "—")
            party.setToolTip(tr("err_party_required", self.lang) if required else "")

        account.currentTextChanged.connect(indicate_requirement)
        indicate_requirement()
        self.lines_table.setItem(r, 2, QTableWidgetItem(label))
        # Keep invalid input visible so editing cannot silently round it.
        def amount_text(value: Decimal) -> str:
            try:
                amount = parse_amount_cell(value)
            except MoneyError:
                return str(value)
            return str(amount) if amount else ""

        d_item = QTableWidgetItem(amount_text(debit))
        d_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        c_item = QTableWidgetItem(amount_text(credit))
        c_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lines_table.setItem(r, 3, d_item)
        self.lines_table.setItem(r, 4, c_item)
        self.lines_table.setRowHeight(r, 30)
        self._suppress_totals = False
        self._update_totals_display()

    def _remove_selected_line(self) -> None:
        row = self.lines_table.currentRow()
        if row >= 0 and self.lines_table.rowCount() > 2:
            self.lines_table.removeRow(row)
            self._update_totals_display()

    def _on_line_cell_changed(self, item: QTableWidgetItem) -> None:
        if self._suppress_totals:
            return
        if item.column() in (3, 4):
            try:
                val = parse_amount_cell(item.text())
            except MoneyError:
                self._update_totals_display()
                return
            self._suppress_totals = True
            item.setText(f"{val:.2f}" if val > 0 else "")
            if val > 0:
                other_col = 4 if item.column() == 3 else 3
                other = self.lines_table.item(item.row(), other_col)
                if other:
                    other.setText("")
            self._suppress_totals = False
            self._update_totals_display()

    @exact_calculation()
    def _compute_totals(self) -> tuple[Decimal, Decimal]:
        tot_d = ZERO
        tot_c = ZERO
        for r in range(self.lines_table.rowCount()):
            d_it = self.lines_table.item(r, 3)
            c_it = self.lines_table.item(r, 4)
            tot_d += parse_amount_cell(d_it.text() if d_it else "")
            tot_c += parse_amount_cell(c_it.text() if c_it else "")
        return tot_d, tot_c

    @exact_calculation()
    def _update_totals_display(self) -> None:
        try:
            tot_d, tot_c = self._compute_totals()
        except MoneyError as exc:
            self.tot_debit_lbl.clear()
            self.tot_credit_lbl.clear()
            self.diff_lbl.setText(str(exc))
            self.bal_badge.clear()
            return
        diff = abs(tot_d - tot_c)
        self.tot_debit_lbl.setText(f"{tr('debit', self.lang)}: {fmt_amount(tot_d)}")
        self.tot_credit_lbl.setText(f"{tr('credit', self.lang)}: {fmt_amount(tot_c)}")
        self.diff_lbl.setText(f"{tr('difference', self.lang)}: {fmt_amount(diff)}")
        if not diff and tot_d > 0:
            self.bal_badge.setText(tr("balanced", self.lang))
            self.bal_badge.setStyleSheet("font-weight: 700; padding: 4px 10px; border-radius: 4px; background: #DCFCE7; color: #166534;")
        else:
            self.bal_badge.setText(tr("unbalanced", self.lang))
            self.bal_badge.setStyleSheet("font-weight: 700; padding: 4px 10px; border-radius: 4px; background: #FEE2E2; color: #991B1B;")

    @exact_calculation()
    def _auto_balance_line(self) -> None:
        try:
            tot_d, tot_c = self._compute_totals()
        except MoneyError:
            return
        diff = tot_d - tot_c
        if not diff:
            return
        row = self.lines_table.currentRow()
        if row < 0:
            row = self.lines_table.rowCount() - 1
        if row < 0:
            return
        self._suppress_totals = True
        d_it = self.lines_table.item(row, 3)
        c_it = self.lines_table.item(row, 4)
        cur_d = parse_amount_cell(d_it.text() if d_it else "")
        cur_c = parse_amount_cell(c_it.text() if c_it else "")
        # Adjust chosen row
        net_needed = (cur_d - cur_c) - diff
        if net_needed >= 0:
            d_it.setText(f"{net_needed:.2f}" if net_needed > 0 else "")
            c_it.setText("")
        else:
            d_it.setText("")
            c_it.setText(f"{-net_needed:.2f}")
        self._suppress_totals = False
        self._update_totals_display()

    def _set_read_only(self, locked: bool) -> None:
        # Keep the grid scrollable and allow selection and copying of posted text.
        self.ref_edit.setReadOnly(locked)
        self.desc_edit.setReadOnly(locked)
        self.date_edit.setReadOnly(locked)
        self.lines_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers if locked else self._line_edit_triggers
        )
        for row in range(self.lines_table.rowCount()):
            for col in (0, 1):
                self.lines_table.cellWidget(row, col).setEnabled(not locked)
        for widget in (self.journal_combo, self.add_line_btn, self.rem_line_btn,
                       self.auto_bal_btn, self.save_draft_btn, self.save_post_btn):
            widget.setEnabled(not locked)
        existing = self.editing_entry_id is not None
        self.dup_btn.setEnabled(existing)
        self.del_entry_btn.setEnabled(existing and not locked)
        self.val_btn.setEnabled(existing and not locked)
        self.readonly_notice.setVisible(locked)
        self._refresh_reversal(locked)

    def _entry_scope(self):
        return dict(company_id=self.company_id, fiscal_year_id=self.fiscal_year_id)

    def _refresh_reversal(self, locked):
        eid = self.editing_entry_id
        link = self.db.reversal_link(eid, **self._entry_scope()) if locked else None
        self.linked_btn.setVisible(bool(link))
        self.reverse_btn.setVisible(locked and not link)
        self.reverse_btn.setEnabled(locked and not link and self.db.can_reverse_entry(
            self.company_id, self.fiscal_year_id, eid))
        if link:
            original = link["original_entry_id"] == eid
            key = "reversed_by" if original else "reversal_of"
            number = link["reversal_number" if original else "original_number"]
            self.linked_btn.setText(tr(key, self.lang).format(number=number.replace("&", "&&")))

    @handle_context_error
    def _view_linked_entry(self):
        link = self.db.reversal_link(self.editing_entry_id, **self._entry_scope())
        if link:
            original, reversal = link["original_entry_id"], link["reversal_entry_id"]
            self._load_entry(reversal if self.editing_entry_id == original else original)
            self.filter_search.clear()
            self.refresh_entries_list()

    @handle_context_error
    def _reverse_selected(self):
        eid = self.editing_entry_id
        if not self.db.can_reverse_entry(self.company_id, self.fiscal_year_id, eid):
            self._show_entry_error(AccountingValidationError("err_reversal_invalid"))
            self._load_entry(eid)
            return
        year = self.db.get_fiscal_year(self.fiscal_year_id, company_id=self.company_id)
        dialog = ReversalDialog(self.db.get_entry(eid, **self._entry_scope()), year["end_date"], self.lang, self)
        if not accepted(self, dialog):
            return
        try:
            rid = self.db.reverse_entry(self.company_id, self.fiscal_year_id, eid,
                                        dialog.date_edit.date().toString("yyyy-MM-dd"), dialog.reason.text())
        except (AccountingValidationError, sqlite3.Error) as exc:
            self._show_entry_error(exc)
            self._load_entry(eid)
            return
        self._load_entry(rid)
        self.filter_search.clear()
        self.refresh_entries_list()
        QMessageBox.information(self, tr("success", self.lang),
                                tr("reversal_created", self.lang).format(number=self.entry_no_lbl.text()))

    def _begin_new_entry(self) -> None:
        self.editing_entry_id = None
        self.entries_table.clearSelection()
        self.entry_no_lbl.setText(tr("new_entry", self.lang))
        self._set_read_only(False)

    def _new_entry(self) -> None:
        self._begin_new_entry()
        fy = self.db.get_fiscal_year(self.fiscal_year_id, company_id=self.company_id) if self.fiscal_year_id else None
        today = QDate.currentDate()
        if fy:
            s_d = QDate.fromString(fy["start_date"], "yyyy-MM-dd")
            e_d = QDate.fromString(fy["end_date"], "yyyy-MM-dd")
            if today < s_d or today > e_d:
                today = s_d
        self.date_edit.setDate(today)
        self.ref_edit.clear()
        self.desc_edit.clear()
        self.lines_table.setRowCount(0)
        self._append_line()
        self._append_line()

    def _on_entry_selected(self) -> None:
        row = self.entries_table.currentRow()
        if row >= 0 and self.entries_table.item(row, 0).isSelected():
            eid = int(self.entries_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
            self._load_entry(eid)

    @handle_context_error
    def _load_entry(self, entry_id: int) -> None:
        entry = self.db.get_entry(entry_id, **self._entry_scope())
        self.editing_entry_id = entry_id
        self.entry_no_lbl.setText(entry["entry_number"])
        j_idx = self.journal_combo.findData(entry["journal_id"])
        if j_idx >= 0:
            self.journal_combo.setCurrentIndex(j_idx)
        self.date_edit.setDate(QDate.fromString(entry["entry_date"], "yyyy-MM-dd"))
        self.ref_edit.setText(entry["reference"])
        self.desc_edit.setText(entry["description"])
        self.lines_table.setRowCount(0)
        for ln in entry["lines"]:
            self._append_line(
                account_code=ln["account_code"],
                tiers_id=ln["tiers_id"],
                label=ln["label"],
                debit=ln["debit"],
                credit=ln["credit"],
            )

        self._set_read_only(entry["status"] == "validated")

    def _collect_lines(self) -> list[dict]:
        lines = []
        for r in range(self.lines_table.rowCount()):
            acc_combo: QComboBox = self.lines_table.cellWidget(r, 0)
            tiers_combo: QComboBox = self.lines_table.cellWidget(r, 1)
            code = self._account_code(acc_combo)
            t_id = tiers_combo.currentData() if tiers_combo else None
            lbl = self.lines_table.item(r, 2).text() if self.lines_table.item(r, 2) else ""
            d_val = parse_amount_cell(self.lines_table.item(r, 3).text() if self.lines_table.item(r, 3) else "")
            c_val = parse_amount_cell(self.lines_table.item(r, 4).text() if self.lines_table.item(r, 4) else "")
            lines.append({
                "account_code": code,
                "tiers_id": t_id,
                "label": lbl,
                "debit": d_val,
                "credit": c_val,
            })
        return lines

    def _save_entry(self, status: str) -> None:
        j_id = self.journal_combo.currentData()
        if not j_id:
            return
        try:
            eid = self.db.save_entry(
                company_id=self.company_id,
                fiscal_year_id=self.fiscal_year_id,
                journal_id=j_id,
                entry_date=self.date_edit.date().toString("yyyy-MM-dd"),
                reference=self.ref_edit.text(),
                description=self.desc_edit.text(),
                lines=self._collect_lines(),
                status=status,
                entry_id=self.editing_entry_id,
            )
            self.editing_entry_id = eid
            self.refresh_entries_list()
            self._load_entry(eid)
            QMessageBox.information(self, tr("success", self.lang), tr("msg_saved", self.lang))
        except (AccountingValidationError, MoneyError, sqlite3.Error) as exc:
            self._show_entry_error(exc)

    def _show_entry_error(self, exc: Exception) -> None:
        key = str(exc)
        if isinstance(exc, LinePartyError):
            msg = exc.message(self.lang)
        elif key.startswith("err_account_invalid:"):
            msg = f"{tr('err_account_invalid', self.lang)} ({key.split(':', 1)[1]})"
        else:
            msg = tr(key, self.lang)
        QMessageBox.warning(self, tr("error", self.lang), msg)
        if key == "err_validated_readonly" and self.editing_entry_id is not None:
            self.refresh_entries_list()
            self._load_entry(self.editing_entry_id)

    def _duplicate_selected(self) -> None:
        if not self.editing_entry_id:
            return
        self._begin_new_entry()
        self.ref_edit.setText(self.ref_edit.text() + "-COPY")

    def _validate_selected(self) -> None:
        eid = self.editing_entry_id
        if eid is None:
            return
        try:
            self.db.validate_entry(eid, **self._entry_scope())
            self.refresh_entries_list()
            self._load_entry(eid)
        except (AccountingValidationError, sqlite3.Error) as exc:
            self._show_entry_error(exc)

    def _delete_selected(self) -> None:
        eid = self.editing_entry_id
        if eid is None:
            return
        initial = selection(self)
        ans = QMessageBox.question(self, tr("confirm", self.lang), tr("delete", self.lang) + "?")
        if ans != QMessageBox.StandardButton.Yes or not unchanged(self, initial):
            return
        try:
            self.db.delete_entry(eid, **self._entry_scope())
            self.refresh_entries_list()
            self._new_entry()
        except (AccountingValidationError, sqlite3.Error) as exc:
            self._show_entry_error(exc)

    @export_file("journal_entries.xlsx", cached=False)
    def _export_register_excel(self, path, comp) -> None:
        entries = self.db.get_entries(self.fiscal_year_id, company_id=self.company_id,
                                      journal_id=self.filter_journal.currentData(), search=self.filter_search.text())
        cols = [
            tr("entry_number", self.lang),
            tr("entry_date", self.lang),
            tr("journal", self.lang),
            tr("reference", self.lang),
            tr("description", self.lang),
            tr("debit", self.lang),
            tr("credit", self.lang),
            tr("status", self.lang),
        ]
        rows = [
            [e["entry_number"], e["entry_date"], e["journal_code"], e["reference"], e["description"], e["total_debit"], e["total_credit"], e["status"]]
            for e in entries
        ]
        export_table_to_excel(
            path,
            "Journal Entries",
            [tr("entries_list", self.lang), comp["name"] if comp else ""],
            cols,
            rows,
            numeric_cols={5, 6},
            rtl=is_rtl(self.lang),
        )

    @export_file("journal_entries.pdf", cached=False)
    def _export_register_pdf(self, path, comp) -> None:
        entries = self.db.get_entries(self.fiscal_year_id, company_id=self.company_id,
                                      journal_id=self.filter_journal.currentData(), search=self.filter_search.text())
        cols = [
            tr("entry_number", self.lang),
            tr("entry_date", self.lang),
            tr("journal", self.lang),
            tr("reference", self.lang),
            tr("description", self.lang),
            tr("debit", self.lang),
            tr("credit", self.lang),
        ]
        rows = [
            [e["entry_number"], e["entry_date"], e["journal_code"], e["reference"], e["description"], fmt_amount(e["total_debit"]), fmt_amount(e["total_credit"])]
            for e in entries
        ]
        export_html_to_pdf(
            path,
            tr("entries_list", self.lang),
            comp["name"] if comp else "",
            cols,
            rows,
            lang=self.lang,
            numeric_cols={5, 6},
            landscape=True,
        )

    def _import_entries_excel(self) -> None:
        dlg = ExcelImportDialog(self.db, self.company_id, self.fiscal_year_id, mode="entries", lang=self.lang, parent=self)
        if accepted(self, dlg):
            self.refresh_entries_list()

    # --- Journals Tab ---
    def refresh_journals_table(self) -> None:
        if not self.company_id:
            return
        self._journals_cache = self.db.get_journals(self.company_id)
        self.j_table.setRowCount(len(self._journals_cache))
        for r, j in enumerate(self._journals_cache):
            vals = [j["code"], j["name_ar"], j["name_fr"], j["name_en"], j["journal_type"], j["counterpart_account"]]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, j["id"])
                self.j_table.setItem(r, c, it)

    def _add_journal(self) -> None:
        dlg = JournalDialog(self.lang, parent=self)
        if accepted(self, dlg):
            try:
                self.db.upsert_journal(
                    self.company_id,
                    dlg.code_edit.text(),
                    dlg.ar_edit.text(),
                    dlg.fr_edit.text(),
                    dlg.en_edit.text(),
                    dlg.type_combo.currentData(),
                    dlg.cp_edit.text(),
                )
                self._reload_caches()
                self.retranslate()
                self.refresh_journals_table()
            except (AccountingValidationError, sqlite3.Error) as exc:
                QMessageBox.warning(self, tr("error", self.lang), tr(str(exc), self.lang))

    @handle_context_error
    def _edit_journal(self) -> None:
        row = self.j_table.currentRow()
        if row < 0:
            return
        jid = int(self.j_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        j = self.db.get_journal(jid, company_id=self.company_id)
        if not j:
            return
        dlg = JournalDialog(self.lang, j, parent=self)
        if accepted(self, dlg):
            self.db.upsert_journal(
                self.company_id,
                j["code"],
                dlg.ar_edit.text(),
                dlg.fr_edit.text(),
                dlg.en_edit.text(),
                dlg.type_combo.currentData(),
                dlg.cp_edit.text(),
            )
            self._reload_caches()
            self.retranslate()
            self.refresh_journals_table()

    def _delete_journal(self) -> None:
        row = self.j_table.currentRow()
        if row < 0:
            return
        jid = int(self.j_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        try:
            self.db.delete_journal(jid, company_id=self.company_id)
            self._reload_caches()
            self.retranslate()
            self.refresh_journals_table()
        except AccountingValidationError as exc:
            QMessageBox.warning(self, tr("error", self.lang), tr(str(exc), self.lang))
