"""Grand Livre (General Ledger) and Balance Générale (6-column Trial Balance) views."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.accounting_engine import AccountingEngine
from app.database import Database
from app.exporters import export_html_to_pdf, export_table_to_excel
from app.i18n import account_label, fmt_amount, is_rtl, tr
from app.ui.icons import svg_icon


class GrandLivreView(QWidget):
    """General Ledger view grouped by account with progressive running balance."""

    def __init__(self, db: Database, engine: AccountingEngine) -> None:
        super().__init__()
        self.db = db
        self.engine = engine
        self.lang = "ar"
        self.theme = "light"
        self.company_id = 0
        self.fiscal_year_id = 0
        self._last_groups: list[dict] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        root.addWidget(self.title_lbl)

        bar = QFrame()
        bar.setObjectName("Card")
        b_lay = QHBoxLayout(bar)
        self.from_acc_lbl = QLabel()
        self.from_acc_edit = QLineEdit()
        self.from_acc_edit.setMaximumWidth(95)
        self.to_acc_lbl = QLabel()
        self.to_acc_edit = QLineEdit()
        self.to_acc_edit.setMaximumWidth(95)
        self.from_date_lbl = QLabel()
        self.from_date_edit = QLineEdit()
        self.from_date_edit.setMaximumWidth(105)
        self.to_date_lbl = QLabel()
        self.to_date_edit = QLineEdit()
        self.to_date_edit.setMaximumWidth(105)
        self.filter_btn = QPushButton()
        self.filter_btn.setObjectName("PrimaryBtn")
        self.filter_btn.clicked.connect(self.refresh_data)
        self.pdf_btn = QPushButton()
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.xls_btn = QPushButton()
        self.xls_btn.clicked.connect(self._export_excel)

        b_lay.addWidget(self.from_acc_lbl)
        b_lay.addWidget(self.from_acc_edit)
        b_lay.addWidget(self.to_acc_lbl)
        b_lay.addWidget(self.to_acc_edit)
        b_lay.addWidget(self.from_date_lbl)
        b_lay.addWidget(self.from_date_edit)
        b_lay.addWidget(self.to_date_lbl)
        b_lay.addWidget(self.to_date_edit)
        b_lay.addWidget(self.filter_btn)
        b_lay.addStretch()
        b_lay.addWidget(self.pdf_btn)
        b_lay.addWidget(self.xls_btn)
        root.addWidget(bar)

        self.table = QTableWidget(0, 8)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.refresh_data()

    def set_context(self, company_id: int, fiscal_year_id: int, lang: str) -> None:
        self.company_id = company_id
        self.fiscal_year_id = fiscal_year_id
        self.lang = lang
        fy = self.db.get_fiscal_year(fiscal_year_id) if fiscal_year_id else None
        if fy:
            self.from_date_edit.setText(fy["start_date"])
            self.to_date_edit.setText(fy["end_date"])
        self.retranslate()
        self.refresh_data()

    def retranslate(self) -> None:
        self.title_lbl.setText(tr("nav_ledger", self.lang))
        self.from_acc_lbl.setText(tr("from_account", self.lang) + ":")
        self.to_acc_lbl.setText(tr("to_account", self.lang) + ":")
        self.from_date_lbl.setText(tr("from_date", self.lang) + ":")
        self.to_date_lbl.setText(tr("to_date", self.lang) + ":")
        self.filter_btn.setText(tr("filter", self.lang))
        self.pdf_btn.setText(tr("export_pdf", self.lang))
        self.pdf_btn.setIcon(svg_icon("pdf", "#DC2626", 15))
        self.xls_btn.setText(tr("export_excel", self.lang))
        self.xls_btn.setIcon(svg_icon("excel", "#059669", 15))

        self.table.setHorizontalHeaderLabels([
            tr("entry_date", self.lang),
            tr("journal", self.lang),
            tr("entry_number", self.lang),
            tr("reference", self.lang),
            tr("line_label", self.lang),
            tr("debit", self.lang),
            tr("credit", self.lang),
            tr("running_balance", self.lang),
        ])

    def refresh_data(self) -> None:
        if not self.company_id or not self.fiscal_year_id:
            return
        groups = self.engine.get_grand_livre(
            self.company_id,
            self.fiscal_year_id,
            from_account=self.from_acc_edit.text(),
            to_account=self.to_acc_edit.text(),
            from_date=self.from_date_edit.text(),
            to_date=self.to_date_edit.text(),
        )
        self._last_groups = groups
        rows_to_render: list[tuple[str, list[str], bool, bool]] = []
        for g in groups:
            acc_title = f"{g['account_code']} — {account_label(g, self.lang)}"
            rows_to_render.append(("hdr", [acc_title, "", "", "", "", "", "", ""], True, False))
            for ln in g["lines"]:
                rb = ln["running_balance"]
                rb_str = f"{fmt_amount(abs(rb))} {'D' if rb >= 0 else 'C'}"
                rows_to_render.append(
                    (
                        "line",
                        [
                            ln["entry_date"],
                            ln["journal_code"],
                            ln["entry_number"],
                            ln["reference"],
                            ln["label"],
                            fmt_amount(ln["debit"]) if ln["debit"] else "",
                            fmt_amount(ln["credit"]) if ln["credit"] else "",
                            rb_str,
                        ],
                        False,
                        False,
                    )
                )
            cb = g["closing_balance"]
            cb_str = f"{fmt_amount(abs(cb))} {'D' if cb >= 0 else 'C'}"
            rows_to_render.append(
                (
                    "tot",
                    [
                        "",
                        "",
                        "",
                        "",
                        tr("totals", self.lang) + f" ({g['account_code']})",
                        fmt_amount(g["total_debit"]),
                        fmt_amount(g["total_credit"]),
                        cb_str,
                    ],
                    False,
                    True,
                )
            )

        self.table.setRowCount(len(rows_to_render))
        bold_font = QFont()
        bold_font.setBold(True)
        hdr_bg = QColor("#1E293B") if self.theme == "dark" else QColor("#E2E8F0")
        tot_bg = QColor("#172554") if self.theme == "dark" else QColor("#EFF6FF")
        for r, (_kind, vals, is_hdr, is_tot) in enumerate(rows_to_render):
            self.table.setRowHeight(r, 32)
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if c in (5, 6, 7):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if is_hdr:
                    it.setFont(bold_font)
                    it.setBackground(hdr_bg)
                elif is_tot:
                    it.setFont(bold_font)
                    it.setBackground(tot_bg)
                self.table.setItem(r, c, it)

    def _flat_export_rows(self) -> tuple[list[str], list[list[object]]]:
        cols = [
            tr("account_code", self.lang),
            tr("entry_date", self.lang),
            tr("journal", self.lang),
            tr("entry_number", self.lang),
            tr("line_label", self.lang),
            tr("debit", self.lang),
            tr("credit", self.lang),
            tr("running_balance", self.lang),
        ]
        rows: list[list[object]] = []
        for g in self._last_groups:
            rows.append([f"{g['account_code']} - {account_label(g, self.lang)}", "", "", "", "", "", "", ""])
            for ln in g["lines"]:
                rows.append([
                    g["account_code"],
                    ln["entry_date"],
                    ln["journal_code"],
                    ln["entry_number"],
                    ln["label"],
                    ln["debit"],
                    ln["credit"],
                    ln["running_balance"],
                ])
            rows.append([
                g["account_code"],
                "",
                "",
                "",
                tr("totals", self.lang),
                g["total_debit"],
                g["total_credit"],
                g["closing_balance"],
            ])
        return cols, rows

    def _export_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_excel", self.lang), "grand_livre.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols, rows = self._flat_export_rows()
        export_table_to_excel(
            path,
            "Grand Livre",
            [tr("nav_ledger", self.lang), comp["name"] if comp else ""],
            cols,
            rows,
            numeric_cols={5, 6, 7},
            rtl=is_rtl(self.lang),
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")

    def _export_pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_pdf", self.lang), "grand_livre.pdf", "PDF (*.pdf)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols, rows = self._flat_export_rows()
        str_rows = [
            [
                str(r[0]),
                str(r[1]),
                str(r[2]),
                str(r[3]),
                str(r[4]),
                fmt_amount(r[5]) if isinstance(r[5], (int, float, Decimal)) else str(r[5]),
                fmt_amount(r[6]) if isinstance(r[6], (int, float, Decimal)) else str(r[6]),
                fmt_amount(r[7]) if isinstance(r[7], (int, float, Decimal)) else str(r[7]),
            ]
            for r in rows
        ]
        export_html_to_pdf(
            path,
            tr("nav_ledger", self.lang),
            comp["name"] if comp else "",
            cols,
            str_rows,
            lang=self.lang,
            numeric_cols={5, 6, 7},
            landscape=True,
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")


class BalanceView(QWidget):
    """6-column Trial Balance (Balance Générale) view."""

    def __init__(self, db: Database, engine: AccountingEngine) -> None:
        super().__init__()
        self.db = db
        self.engine = engine
        self.lang = "ar"
        self.theme = "light"
        self.company_id = 0
        self.fiscal_year_id = 0
        self._last_data: dict = {"rows": [], "totals": {}}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        root.addWidget(self.title_lbl)

        bar = QFrame()
        bar.setObjectName("Card")
        b_lay = QHBoxLayout(bar)
        self.class_combo = QComboBox()
        self.class_combo.currentIndexChanged.connect(self.refresh_data)
        self.hide_zero_chk = QCheckBox()
        self.hide_zero_chk.setChecked(True)
        self.hide_zero_chk.stateChanged.connect(self.refresh_data)
        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("PrimaryBtn")
        self.refresh_btn.clicked.connect(self.refresh_data)
        self.pdf_btn = QPushButton()
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.xls_btn = QPushButton()
        self.xls_btn.clicked.connect(self._export_excel)

        b_lay.addWidget(self.class_combo)
        b_lay.addWidget(self.hide_zero_chk)
        b_lay.addWidget(self.refresh_btn)
        b_lay.addStretch()
        b_lay.addWidget(self.pdf_btn)
        b_lay.addWidget(self.xls_btn)
        root.addWidget(bar)

        self.table = QTableWidget(0, 8)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.refresh_data()

    def set_context(self, company_id: int, fiscal_year_id: int, lang: str) -> None:
        self.company_id = company_id
        self.fiscal_year_id = fiscal_year_id
        self.lang = lang
        self.retranslate()
        self.refresh_data()

    def retranslate(self) -> None:
        self.title_lbl.setText(tr("nav_balance", self.lang))
        cur_cls = self.class_combo.currentData()
        self.class_combo.blockSignals(True)
        self.class_combo.clear()
        self.class_combo.addItem(tr("all_classes", self.lang), None)
        for i in range(1, 8):
            self.class_combo.addItem(f"{tr('account_class', self.lang)} {i}", i)
        if cur_cls is not None:
            idx = self.class_combo.findData(cur_cls)
            if idx >= 0:
                self.class_combo.setCurrentIndex(idx)
        self.class_combo.blockSignals(False)

        self.hide_zero_chk.setText(tr("hide_zero", self.lang))
        self.refresh_btn.setText(tr("refresh", self.lang))
        self.pdf_btn.setText(tr("export_pdf", self.lang))
        self.pdf_btn.setIcon(svg_icon("pdf", "#DC2626", 15))
        self.xls_btn.setText(tr("export_excel", self.lang))
        self.xls_btn.setIcon(svg_icon("excel", "#059669", 15))

        self.table.setHorizontalHeaderLabels([
            tr("account_code", self.lang),
            tr("rubrique", self.lang),
            tr("opening_debit", self.lang),
            tr("opening_credit", self.lang),
            tr("period_debit", self.lang),
            tr("period_credit", self.lang),
            tr("closing_debit", self.lang),
            tr("closing_credit", self.lang),
        ])

    def refresh_data(self) -> None:
        if not self.company_id or not self.fiscal_year_id:
            return
        data = self.engine.get_trial_balance(
            self.company_id,
            self.fiscal_year_id,
            class_num=self.class_combo.currentData(),
            hide_zero=self.hide_zero_chk.isChecked(),
        )
        self._last_data = data
        rows = data["rows"]
        totals = data["totals"]
        self.table.setRowCount(len(rows) + 1)
        for r, row in enumerate(rows):
            vals = [
                row["account_code"],
                account_label(row, self.lang),
                fmt_amount(row["opening_debit"]),
                fmt_amount(row["opening_credit"]),
                fmt_amount(row["period_debit"]),
                fmt_amount(row["period_credit"]),
                fmt_amount(row["closing_debit"]),
                fmt_amount(row["closing_credit"]),
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c >= 2:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r, c, it)

        # Totals row
        tot_r = len(rows)
        bold = QFont()
        bold.setBold(True)
        tot_bg = QColor("#172554") if self.theme == "dark" else QColor("#DBEAFE")
        tot_vals = [
            "",
            tr("totals", self.lang),
            fmt_amount(totals.get("opening_debit", 0)),
            fmt_amount(totals.get("opening_credit", 0)),
            fmt_amount(totals.get("period_debit", 0)),
            fmt_amount(totals.get("period_credit", 0)),
            fmt_amount(totals.get("closing_debit", 0)),
            fmt_amount(totals.get("closing_credit", 0)),
        ]
        for c, v in enumerate(tot_vals):
            it = QTableWidgetItem(v)
            it.setFont(bold)
            it.setBackground(tot_bg)
            if c >= 2:
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(tot_r, c, it)

    def _export_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_excel", self.lang), "balance_generale.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols = [
            tr("account_code", self.lang),
            tr("rubrique", self.lang),
            tr("opening_debit", self.lang),
            tr("opening_credit", self.lang),
            tr("period_debit", self.lang),
            tr("period_credit", self.lang),
            tr("closing_debit", self.lang),
            tr("closing_credit", self.lang),
        ]
        rows = [
            [
                r["account_code"],
                account_label(r, self.lang),
                r["opening_debit"],
                r["opening_credit"],
                r["period_debit"],
                r["period_credit"],
                r["closing_debit"],
                r["closing_credit"],
            ]
            for r in self._last_data["rows"]
        ]
        t = self._last_data["totals"]
        rows.append([
            "",
            tr("totals", self.lang),
            t.get("opening_debit", 0),
            t.get("opening_credit", 0),
            t.get("period_debit", 0),
            t.get("period_credit", 0),
            t.get("closing_debit", 0),
            t.get("closing_credit", 0),
        ])
        export_table_to_excel(
            path,
            "Balance",
            [tr("nav_balance", self.lang), comp["name"] if comp else ""],
            cols,
            rows,
            numeric_cols={2, 3, 4, 5, 6, 7},
            rtl=is_rtl(self.lang),
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")

    def _export_pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_pdf", self.lang), "balance_generale.pdf", "PDF (*.pdf)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols = [
            tr("account_code", self.lang),
            tr("rubrique", self.lang),
            tr("opening_debit", self.lang),
            tr("opening_credit", self.lang),
            tr("period_debit", self.lang),
            tr("period_credit", self.lang),
            tr("closing_debit", self.lang),
            tr("closing_credit", self.lang),
        ]
        rows = [
            [
                r["account_code"],
                account_label(r, self.lang),
                fmt_amount(r["opening_debit"]),
                fmt_amount(r["opening_credit"]),
                fmt_amount(r["period_debit"]),
                fmt_amount(r["period_credit"]),
                fmt_amount(r["closing_debit"]),
                fmt_amount(r["closing_credit"]),
            ]
            for r in self._last_data["rows"]
        ]
        t = self._last_data["totals"]
        rows.append([
            "",
            tr("totals", self.lang),
            fmt_amount(t.get("opening_debit", 0)),
            fmt_amount(t.get("opening_credit", 0)),
            fmt_amount(t.get("period_debit", 0)),
            fmt_amount(t.get("period_credit", 0)),
            fmt_amount(t.get("closing_debit", 0)),
            fmt_amount(t.get("closing_credit", 0)),
        ])
        export_html_to_pdf(
            path,
            tr("nav_balance", self.lang),
            comp["name"] if comp else "",
            cols,
            rows,
            lang=self.lang,
            numeric_cols={2, 3, 4, 5, 6, 7},
            landscape=True,
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")
