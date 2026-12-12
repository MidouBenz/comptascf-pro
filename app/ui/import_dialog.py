"""Unified modern Excel (.xlsx) import and template preview dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.context import ContextError
from app.database import Database
from app.excel_rows import ExcelError
from app.i18n import fmt_amount, journal_name, tr
from app.importers import (
    generate_accounts_template,
    generate_entries_template,
    generate_tiers_template,
    import_excel,
    preview_import,
)
from app.money import ZERO, exact_calculation
from app.ui.context import selection, unchanged
from app.ui.icons import svg_icon


class ExcelImportDialog(QDialog):
    """Modal dialog for downloading Excel templates, previewing .xlsx data, and importing."""

    def __init__(
        self,
        db: Database,
        company_id: int,
        fiscal_year_id: int,
        mode: str,
        lang: str = "ar",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._source_view = parent if hasattr(parent, "_revision") else None
        self._selection = selection(parent) if self._source_view else None
        self.db = db
        self.company_id = company_id
        self.fiscal_year_id = fiscal_year_id
        self.mode = mode  # "accounts", "tiers", or "entries"
        self.lang = lang
        self.selected_path = ""
        self.imported_count = 0
        self._preview = None
        self._busy = False

        title_key = {
            "accounts": "nav_accounts",
            "tiers": "nav_tiers",
            "entries": "nav_entries",
        }.get(mode, "import_excel")
        self.setWindowTitle(f"{tr('import_excel', lang)} — {tr(title_key, lang)}")
        self.resize(860, 560)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        # Top toolbar
        bar = QFrame()
        bar.setObjectName("Card")
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(12, 10, 12, 10)

        self.tpl_btn = QPushButton(tr("download_template", self.lang))
        self.tpl_btn.setIcon(svg_icon("excel", "#059669", 16))
        self.tpl_btn.clicked.connect(self._download_template)

        self.pick_btn = QPushButton(tr("choose_file", self.lang))
        self.pick_btn.setObjectName("PrimaryBtn")
        self.pick_btn.clicked.connect(self._choose_file)

        self.file_lbl = QLabel("—")
        self.file_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.file_lbl.setStyleSheet("color: #64748B;")

        b_lay.addWidget(self.tpl_btn)
        b_lay.addWidget(self.pick_btn)
        b_lay.addWidget(self.file_lbl, 1)
        root.addWidget(bar)

        # Entry-specific options
        if self.mode == "entries":
            opt_bar = QFrame()
            opt_bar.setObjectName("Card")
            o_lay = QHBoxLayout(opt_bar)
            o_lay.setContentsMargins(12, 8, 12, 8)
            o_lay.addWidget(QLabel(tr("default_journal", self.lang) + ":"))
            self.journal_combo = QComboBox()
            for j in self.db.get_journals(self.company_id):
                self.journal_combo.addItem(f"{j['code']} - {journal_name(j, self.lang)}", j["code"])
            idx_an = self.journal_combo.findData("AN")
            if idx_an >= 0:
                self.journal_combo.setCurrentIndex(idx_an)
            self.journal_combo.currentIndexChanged.connect(self._reload_preview)
            o_lay.addWidget(self.journal_combo)

            o_lay.addSpacing(16)
            o_lay.addWidget(QLabel(tr("status_on_import", self.lang) + ":"))
            self.status_combo = QComboBox()
            self.status_combo.addItem(tr("validated", self.lang), "validated")
            self.status_combo.addItem(tr("draft", self.lang), "draft")
            self.status_combo.currentIndexChanged.connect(self._reload_preview)
            o_lay.addWidget(self.status_combo)
            o_lay.addStretch()
            root.addWidget(opt_bar)

        # Preview table
        prev_lbl = QLabel(tr("preview", self.lang))
        prev_lbl.setObjectName("SectionTitle")
        root.addWidget(prev_lbl)

        self.scope_lbl = QLabel()
        self.scope_lbl.setTextFormat(Qt.TextFormat.PlainText)
        root.addWidget(self.scope_lbl)
        self.table = QTableWidget(0, 0)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        root.addWidget(self.table, 1)

        # Status & Action footer
        foot = QHBoxLayout()
        self.summary_lbl = QLabel("")
        self.summary_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.summary_lbl.setWordWrap(True)
        self.cancel_btn = QPushButton(tr("cancel", self.lang))
        self.cancel_btn.clicked.connect(self.reject)
        self.import_btn = QPushButton(tr("confirm_import", self.lang))
        self.import_btn.setObjectName("SuccessBtn")
        self.import_btn.setEnabled(False)
        self.import_btn.clicked.connect(self._run_import)

        foot.addWidget(self.summary_lbl, 1)
        foot.addWidget(self.cancel_btn)
        foot.addWidget(self.import_btn)
        root.addLayout(foot)

    def _download_template(self) -> None:
        default_name = {
            "accounts": "template_plan_comptable.xlsx",
            "tiers": "template_tiers.xlsx",
            "entries": "template_ecritures.xlsx",
        }[self.mode]
        path, _ = QFileDialog.getSaveFileName(self, tr("download_template", self.lang), default_name, "Excel (*.xlsx)")
        if not path:
            return
        if self.mode == "accounts":
            generate_accounts_template(path)
        elif self.mode == "tiers":
            generate_tiers_template(path)
        else:
            generate_entries_template(path)
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")

    def _choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("choose_file", self.lang), "", "Excel (*.xlsx)")
        if not path:
            return
        self.selected_path = path
        self.file_lbl.setText(path)
        self._reload_preview()

    def _options(self):
        if self.mode == "entries":
            return dict(fiscal_year_id=self.fiscal_year_id, default_journal=self.journal_combo.currentData(),
                        status=self.status_combo.currentData())
        return dict(fiscal_year_id=self.fiscal_year_id or None)

    @exact_calculation()
    def _reload_preview(self) -> None:
        self._preview = None
        self.import_btn.setEnabled(False)
        self.table.setRowCount(0)
        self.summary_lbl.clear()
        self.scope_lbl.clear()
        if not self.selected_path:
            return
        if self._source_view and selection(self._source_view) != self._selection:
            self.summary_lbl.setText(tr("err_context", self.lang))
            return
        try:
            plan = preview_import(self.db, self.mode, self.company_id, self.selected_path, **self._options())
        except (ContextError, ExcelError, OSError) as exc:
            if isinstance(exc, ContextError):
                error = ExcelError("excel_scope")
            else:
                error = exc if isinstance(exc, ExcelError) else ExcelError("excel_failed", str(exc))
            self.summary_lbl.setStyleSheet("color: #DC2626; font-weight: 600;")
            self.summary_lbl.setText(error.message(self.lang))
            return

        company, year = plan.context.company, plan.context.year
        scope = f"{tr('audit_company', self.lang)} · {company['code']} — {company['name']}"
        if year:
            scope += f"   |   {tr('audit_fiscal_year', self.lang)} · {year['year_label']}"
        self.scope_lbl.setText(scope)
        rows = []
        if self.mode == "entries":
            columns = ["excel_row", "excel_voucher", "journal", "entry_date", "reference", "description",
                       "account_code", "tiers_col", "line_label", "debit", "credit"]
            debit = credit = ZERO
            for number, (_, voucher) in enumerate(plan.rows, 1):
                debit += voucher["total_debit"]
                credit += voucher["total_credit"]
                for line in voucher["lines"]:
                    rows.append([line["row"], voucher["voucher_id"] or f"#{number}", voucher["journal_code"],
                                 voucher["entry_date"], voucher["reference"], voucher["description"],
                                 line["account_code"], line["tiers_code"], line["label"],
                                 fmt_amount(line["debit"]), fmt_amount(line["credit"])])
            summary = tr("excel_counts", self.lang).format(count=len(plan.rows), lines=len(rows))
            summary += (f" · {self.status_combo.currentText()}\n{tr('debit', self.lang)} {fmt_amount(debit)}"
                        f"   |   {tr('credit', self.lang)} {fmt_amount(credit)} DZD")
        else:
            if self.mode == "accounts":
                columns = ["excel_row", "account_code", "label_ar", "label_fr", "label_en",
                           "account_type", "normal_side", "parent_code", "tiers_required"]
                fields = ["code", *columns[2:-1], "is_tiers_required"]
            else:
                columns = ["excel_row", "tiers_code", "tiers_name", "tiers_type", "linked_account",
                           "nif", "rc", "phone", "address"]
                fields = ["code", "name", "tiers_type", "account_code", *columns[5:]]
            rows = [[n, *(item[field] for field in fields)] for n, item in plan.rows]
            updates = sum(old is not None for old in plan.context.records)
            summary = f"{tr('rows_loaded', self.lang)} {len(rows)} · {tr('excel_updates', self.lang)} {updates}"
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels([tr(key, self.lang) for key in columns])
        self.table.setRowCount(len(rows))
        for r, values in enumerate(rows):
            for c, value in enumerate(values):
                self.table.setItem(r, c, QTableWidgetItem(str(value)))
        self.summary_lbl.setText(summary)
        self.summary_lbl.setStyleSheet("color: #059669; font-weight: 600;")
        self._preview = plan
        self.import_btn.setEnabled(True)

    def _run_import(self) -> None:
        if self._busy or self._preview is None:
            return
        self._busy = True
        self.import_btn.setEnabled(False)
        try:
            preview = self._preview
            message = f"{self.scope_lbl.text()}\n{self.summary_lbl.text()}\n\n{tr('excel_confirm', self.lang)}"
            buttons = QMessageBox.StandardButton
            if QMessageBox.question(self, self.windowTitle(), message, buttons.Yes | buttons.Cancel,
                                    buttons.Cancel) != buttons.Yes:
                return
            if self._source_view and not unchanged(self._source_view, self._selection):
                self._preview = None
                self.reject()
                return
            count, errors = import_excel(self.db, self.mode, self.company_id, self.selected_path,
                                         **self._options(), confirmed=preview, lang=self.lang)
            self._preview = None
            if errors:
                self._reload_preview()
                QMessageBox.warning(self, tr("error", self.lang), "\n".join(errors))
                return
            self.imported_count = count
            QMessageBox.information(self, tr("success", self.lang), f"{tr('import_success', self.lang)} {count}")
            self.accept()
        finally:
            self._busy = False
            self.import_btn.setEnabled(self._preview is not None)
