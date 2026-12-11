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

from app.database import Database
from app.i18n import fmt_amount, tr
from app.importers import (
    generate_accounts_template,
    generate_entries_template,
    generate_tiers_template,
    import_accounts_from_excel,
    import_entries_from_excel,
    import_tiers_from_excel,
    parse_accounts_excel,
    parse_entries_excel,
    parse_tiers_excel,
)
from app.money import ZERO, exact_calculation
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
        self.db = db
        self.company_id = company_id
        self.fiscal_year_id = fiscal_year_id
        self.mode = mode  # "accounts", "tiers", or "entries"
        self.lang = lang
        self.selected_path = ""
        self.imported_count = 0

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
                self.journal_combo.addItem(f"{j['code']} - {j['name_fr']}", j["code"])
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
            o_lay.addWidget(self.status_combo)
            o_lay.addStretch()
            root.addWidget(opt_bar)

        # Preview table
        prev_lbl = QLabel(tr("preview", self.lang))
        prev_lbl.setObjectName("SectionTitle")
        root.addWidget(prev_lbl)

        self.table = QTableWidget(0, 0)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

        # Status & Action footer
        foot = QHBoxLayout()
        self.summary_lbl = QLabel("")
        self.summary_lbl.setStyleSheet("font-weight: 600;")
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

    @exact_calculation()
    def _reload_preview(self) -> None:
        if not self.selected_path:
            return
        self.import_btn.setEnabled(False)
        self.table.setRowCount(0)

        if self.mode == "accounts":
            rows, errs = parse_accounts_excel(self.selected_path)
            cols = [tr("account_code", self.lang), tr("label_ar", self.lang), tr("label_fr", self.lang), tr("account_type", self.lang), tr("normal_side", self.lang)]
            self.table.setColumnCount(len(cols))
            self.table.setHorizontalHeaderLabels(cols)
            self.table.setRowCount(min(len(rows), 150))
            for r, it in enumerate(rows[:150]):
                for c, val in enumerate([it["code"], it["label_ar"], it["label_fr"], it["account_type"], it["normal_side"]]):
                    self.table.setItem(r, c, QTableWidgetItem(str(val)))
            if errs:
                self.summary_lbl.setText(" | ".join(errs[:3]))
                self.summary_lbl.setStyleSheet("color: #DC2626; font-weight: 600;")
            elif rows:
                self.summary_lbl.setText(f"{tr('rows_loaded', self.lang)}: {len(rows)}")
                self.summary_lbl.setStyleSheet("color: #059669; font-weight: 600;")
                self.import_btn.setEnabled(True)

        elif self.mode == "tiers":
            rows, errs = parse_tiers_excel(self.selected_path)
            cols = [tr("tiers_code", self.lang), tr("tiers_name", self.lang), tr("tiers_type", self.lang), tr("linked_account", self.lang), tr("nif", self.lang)]
            self.table.setColumnCount(len(cols))
            self.table.setHorizontalHeaderLabels(cols)
            self.table.setRowCount(min(len(rows), 150))
            for r, it in enumerate(rows[:150]):
                for c, val in enumerate([it["code"], it["name"], it["tiers_type"], it["account_code"], it["nif"]]):
                    self.table.setItem(r, c, QTableWidgetItem(str(val)))
            if errs:
                self.summary_lbl.setText(" | ".join(errs[:3]))
                self.summary_lbl.setStyleSheet("color: #DC2626; font-weight: 600;")
            elif rows:
                self.summary_lbl.setText(f"{tr('rows_loaded', self.lang)}: {len(rows)}")
                self.summary_lbl.setStyleSheet("color: #059669; font-weight: 600;")
                self.import_btn.setEnabled(True)

        else:
            fy = self.db.get_fiscal_year(self.fiscal_year_id)
            def_date = fy["start_date"] if fy else "2026-01-01"
            def_j = self.journal_combo.currentData() or "OD"
            vouchers, errs = parse_entries_excel(self.selected_path, default_journal=def_j, default_date=def_date)
            flat = []
            tot_d, tot_c = ZERO, ZERO
            for v in vouchers:
                for ln in v["lines"]:
                    flat.append([v["journal_code"], v["entry_date"], v["reference"], ln["account_code"], ln["tiers_code"], ln["label"], fmt_amount(ln["debit"]), fmt_amount(ln["credit"])])
                    tot_d += ln["debit"]
                    tot_c += ln["credit"]
            cols = [tr("journal", self.lang), tr("entry_date", self.lang), tr("reference", self.lang), tr("account_code", self.lang), tr("tiers_col", self.lang), tr("line_label", self.lang), tr("debit", self.lang), tr("credit", self.lang)]
            self.table.setColumnCount(len(cols))
            self.table.setHorizontalHeaderLabels(cols)
            self.table.setRowCount(min(len(flat), 200))
            for r, row_vals in enumerate(flat[:200]):
                for c, val in enumerate(row_vals):
                    item = QTableWidgetItem(str(val))
                    if c >= 6:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.table.setItem(r, c, item)

            balanced = tot_d == tot_c and tot_d > 0
            if errs:
                self.summary_lbl.setText(" | ".join(errs[:3]))
                self.summary_lbl.setStyleSheet("color: #DC2626; font-weight: 600;")
            elif flat:
                status_txt = tr("balanced", self.lang) if balanced else tr("unbalanced", self.lang)
                self.summary_lbl.setText(
                    f"{len(vouchers)} | {tr('debit', self.lang)}: {fmt_amount(tot_d)} | "
                    f"{tr('credit', self.lang)}: {fmt_amount(tot_c)} | {status_txt}"
                )
                self.summary_lbl.setStyleSheet(f"color: {'#059669' if balanced else '#DC2626'}; font-weight: 700;")
                self.import_btn.setEnabled(True)

    def _run_import(self) -> None:
        if not self.selected_path:
            return
        if self.mode == "accounts":
            count, errs = import_accounts_from_excel(self.db, self.company_id, self.selected_path)
        elif self.mode == "tiers":
            count, errs = import_tiers_from_excel(self.db, self.company_id, self.selected_path)
        else:
            count, errs = import_entries_from_excel(
                self.db,
                self.company_id,
                self.fiscal_year_id,
                self.selected_path,
                default_journal=self.journal_combo.currentData() or "OD",
                status=self.status_combo.currentData() or "validated",
            )
        if errs:
            QMessageBox.warning(self, tr("error", self.lang), "\n".join(errs[:8]))
            return
        self.imported_count = count
        QMessageBox.information(self, tr("success", self.lang), f"{tr('import_success', self.lang)} {count}")
        self.accept()
