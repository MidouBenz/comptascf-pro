"""Financial Statements (Bilan Actif/Passif, TCR) and Algerian G50 / TVA declaration views."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.accounting_engine import AccountingEngine
from app.database import Database
from app.exporters import export_html_to_pdf, export_table_to_excel
from app.i18n import fmt_amount, is_rtl, tr
from app.ui.icons import svg_icon


class BilanView(QWidget):
    """Algerian SCF Balance Sheet (Bilan Actif & Passif)."""

    def __init__(self, db: Database, engine: AccountingEngine) -> None:
        super().__init__()
        self.db = db
        self.engine = engine
        self.lang = "ar"
        self.theme = "light"
        self.company_id = 0
        self.fiscal_year_id = 0
        self._last_bilan: dict = {}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        self.eq_badge = QLabel()
        self.eq_badge.setStyleSheet("font-weight: 700; padding: 4px 10px; border-radius: 4px;")
        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("PrimaryBtn")
        self.refresh_btn.clicked.connect(self.refresh_data)
        self.pdf_btn = QPushButton()
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.xls_btn = QPushButton()
        self.xls_btn.clicked.connect(self._export_excel)

        hdr.addWidget(self.title_lbl)
        hdr.addWidget(self.eq_badge)
        hdr.addStretch()
        hdr.addWidget(self.refresh_btn)
        hdr.addWidget(self.pdf_btn)
        hdr.addWidget(self.xls_btn)
        root.addLayout(hdr)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Actif
        a_card = QFrame()
        a_card.setObjectName("Card")
        a_lay = QVBoxLayout(a_card)
        self.actif_lbl = QLabel()
        self.actif_lbl.setStyleSheet("font-weight: 700; color: #1E3A5F;")
        a_lay.addWidget(self.actif_lbl)
        self.actif_table = QTableWidget(0, 4)
        self.actif_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.actif_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        a_lay.addWidget(self.actif_table)
        splitter.addWidget(a_card)

        # Passif
        p_card = QFrame()
        p_card.setObjectName("Card")
        p_lay = QVBoxLayout(p_card)
        self.passif_lbl = QLabel()
        self.passif_lbl.setStyleSheet("font-weight: 700; color: #1E3A5F;")
        p_lay.addWidget(self.passif_lbl)
        self.passif_table = QTableWidget(0, 2)
        self.passif_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.passif_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        p_lay.addWidget(self.passif_table)
        splitter.addWidget(p_card)

        splitter.setSizes([580, 440])
        root.addWidget(splitter, 1)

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
        self.title_lbl.setText(tr("nav_bilan", self.lang))
        self.actif_lbl.setText(tr("bilan_actif", self.lang))
        self.passif_lbl.setText(tr("bilan_passif", self.lang))
        self.refresh_btn.setText(tr("refresh", self.lang))
        self.pdf_btn.setText(tr("export_pdf", self.lang))
        self.pdf_btn.setIcon(svg_icon("pdf", "#DC2626", 15))
        self.xls_btn.setText(tr("export_excel", self.lang))
        self.xls_btn.setIcon(svg_icon("excel", "#059669", 15))

        self.actif_table.setHorizontalHeaderLabels([
            tr("rubrique", self.lang),
            tr("gross_amount", self.lang),
            tr("amort_prov", self.lang),
            tr("net_amount", self.lang),
        ])
        self.passif_table.setHorizontalHeaderLabels([
            tr("rubrique", self.lang),
            tr("net_amount", self.lang),
        ])

    def refresh_data(self) -> None:
        if not self.fiscal_year_id:
            return
        bilan = self.engine.get_bilan(self.fiscal_year_id)
        self._last_bilan = bilan

        if bilan["balanced"]:
            self.eq_badge.setText(tr("balanced", self.lang))
            self.eq_badge.setStyleSheet("font-weight: 700; padding: 4px 10px; border-radius: 4px; background: #DCFCE7; color: #166534;")
        else:
            self.eq_badge.setText(tr("unbalanced", self.lang))
            self.eq_badge.setStyleSheet("font-weight: 700; padding: 4px 10px; border-radius: 4px; background: #FEE2E2; color: #991B1B;")

        bold = QFont()
        bold.setBold(True)

        dark = self.theme == "dark"
        hdr_bg = QColor("#1E293B") if dark else QColor("#E2E8F0")
        sub_bg = QColor("#162033") if dark else QColor("#EFF6FF")
        tot_bg = QColor("#172554") if dark else QColor("#DBEAFE")

        self.actif_table.verticalHeader().setVisible(False)
        self.actif_table.setRowCount(len(bilan["actif"]))
        for r, row in enumerate(bilan["actif"]):
            self.actif_table.setRowHeight(r, 32)
            vals = [
                row.get(self.lang) or row["fr"],
                "" if row["brut"] is None else fmt_amount(row["brut"]),
                "" if row["amort"] is None else fmt_amount(row["amort"]),
                "" if row["net"] is None else fmt_amount(row["net"]),
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c >= 1:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if row.get("is_header"):
                    it.setFont(bold)
                    it.setBackground(hdr_bg)
                elif row.get("is_subtotal"):
                    it.setFont(bold)
                    it.setBackground(sub_bg)
                elif row.get("is_total"):
                    it.setFont(bold)
                    it.setBackground(tot_bg)
                self.actif_table.setItem(r, c, it)

        self.passif_table.verticalHeader().setVisible(False)
        self.passif_table.setRowCount(len(bilan["passif"]))
        for r, row in enumerate(bilan["passif"]):
            self.passif_table.setRowHeight(r, 32)
            vals = [
                row.get(self.lang) or row["fr"],
                "" if row["net"] is None else fmt_amount(row["net"]),
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 1:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if row.get("is_header"):
                    it.setFont(bold)
                    it.setBackground(hdr_bg)
                elif row.get("is_subtotal"):
                    it.setFont(bold)
                    it.setBackground(sub_bg)
                elif row.get("is_total"):
                    it.setFont(bold)
                    it.setBackground(tot_bg)
                self.passif_table.setItem(r, c, it)

    def _export_rows(self) -> tuple[list[str], list[list[object]]]:
        cols = [
            tr("bilan_actif", self.lang),
            tr("gross_amount", self.lang),
            tr("amort_prov", self.lang),
            tr("net_amount", self.lang),
            tr("bilan_passif", self.lang),
            tr("net_amount", self.lang),
        ]
        actif = self._last_bilan.get("actif", [])
        passif = self._last_bilan.get("passif", [])
        n = max(len(actif), len(passif))
        rows: list[list[object]] = []
        for i in range(n):
            a = actif[i] if i < len(actif) else None
            p = passif[i] if i < len(passif) else None
            rows.append([
                (a.get(self.lang) or a["fr"]) if a else "",
                a["brut"] if (a and a["brut"] is not None) else "",
                a["amort"] if (a and a["amort"] is not None) else "",
                a["net"] if (a and a["net"] is not None) else "",
                (p.get(self.lang) or p["fr"]) if p else "",
                p["net"] if (p and p["net"] is not None) else "",
            ])
        return cols, rows

    def _export_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_excel", self.lang), "bilan_scf.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols, rows = self._export_rows()
        export_table_to_excel(
            path,
            "Bilan SCF",
            [tr("nav_bilan", self.lang), comp["name"] if comp else ""],
            cols,
            rows,
            numeric_cols={1, 2, 3, 5},
            rtl=is_rtl(self.lang),
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")

    def _export_pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_pdf", self.lang), "bilan_scf.pdf", "PDF (*.pdf)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols, rows = self._export_rows()
        str_rows = [
            [
                str(r[0]),
                fmt_amount(r[1]) if isinstance(r[1], (int, float, Decimal)) else "",
                fmt_amount(r[2]) if isinstance(r[2], (int, float, Decimal)) else "",
                fmt_amount(r[3]) if isinstance(r[3], (int, float, Decimal)) else "",
                str(r[4]),
                fmt_amount(r[5]) if isinstance(r[5], (int, float, Decimal)) else "",
            ]
            for r in rows
        ]
        export_html_to_pdf(
            path,
            tr("nav_bilan", self.lang),
            comp["name"] if comp else "",
            cols,
            str_rows,
            lang=self.lang,
            numeric_cols={1, 2, 3, 5},
            landscape=True,
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")


class TcrView(QWidget):
    """Algerian SCF Income Statement (TCR - Tableau des Comptes de Résultats)."""

    def __init__(self, db: Database, engine: AccountingEngine) -> None:
        super().__init__()
        self.db = db
        self.engine = engine
        self.lang = "ar"
        self.theme = "light"
        self.company_id = 0
        self.fiscal_year_id = 0
        self._last_tcr: dict = {}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("PrimaryBtn")
        self.refresh_btn.clicked.connect(self.refresh_data)
        self.pdf_btn = QPushButton()
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.xls_btn = QPushButton()
        self.xls_btn.clicked.connect(self._export_excel)

        hdr.addWidget(self.title_lbl)
        hdr.addStretch()
        hdr.addWidget(self.refresh_btn)
        hdr.addWidget(self.pdf_btn)
        hdr.addWidget(self.xls_btn)
        root.addLayout(hdr)

        self.table = QTableWidget(0, 2)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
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
        self.title_lbl.setText(tr("tcr_title", self.lang))
        self.refresh_btn.setText(tr("refresh", self.lang))
        self.pdf_btn.setText(tr("export_pdf", self.lang))
        self.pdf_btn.setIcon(svg_icon("pdf", "#DC2626", 15))
        self.xls_btn.setText(tr("export_excel", self.lang))
        self.xls_btn.setIcon(svg_icon("excel", "#059669", 15))
        self.table.setHorizontalHeaderLabels([
            tr("rubrique", self.lang),
            tr("amount", self.lang) + f" ({tr('currency_unit', self.lang)})",
        ])

    def refresh_data(self) -> None:
        if not self.fiscal_year_id:
            return
        tcr = self.engine.get_tcr(self.fiscal_year_id)
        self._last_tcr = tcr
        items = tcr["items"]
        self.table.verticalHeader().setVisible(False)
        self.table.setRowCount(len(items))
        bold = QFont()
        bold.setBold(True)
        dark = self.theme == "dark"
        sub_bg = QColor("#162033") if dark else QColor("#EFF6FF")
        tot_bg = QColor("#172554") if dark else QColor("#DBEAFE")
        for r, item in enumerate(items):
            self.table.setRowHeight(r, 32)
            lbl_it = QTableWidgetItem(item.get(self.lang) or item["fr"])
            amt_it = QTableWidgetItem(fmt_amount(item["amount"]))
            amt_it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if item["is_subtotal"]:
                lbl_it.setFont(bold)
                amt_it.setFont(bold)
                bg = tot_bg if item["key"] == "VIII" else sub_bg
                lbl_it.setBackground(bg)
                amt_it.setBackground(bg)
            self.table.setItem(r, 0, lbl_it)
            self.table.setItem(r, 1, amt_it)

    def _export_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_excel", self.lang), "tcr_scf.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols = [tr("rubrique", self.lang), tr("amount", self.lang)]
        rows = [[it.get(self.lang) or it["fr"], it["amount"]] for it in self._last_tcr.get("items", [])]
        export_table_to_excel(
            path,
            "TCR",
            [tr("tcr_title", self.lang), comp["name"] if comp else ""],
            cols,
            rows,
            numeric_cols={1},
            rtl=is_rtl(self.lang),
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")

    def _export_pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_pdf", self.lang), "tcr_scf.pdf", "PDF (*.pdf)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols = [tr("rubrique", self.lang), tr("amount", self.lang)]
        rows = [[it.get(self.lang) or it["fr"], fmt_amount(it["amount"])] for it in self._last_tcr.get("items", [])]
        export_html_to_pdf(
            path,
            tr("tcr_title", self.lang),
            comp["name"] if comp else "",
            cols,
            rows,
            lang=self.lang,
            numeric_cols={1},
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")


class G50View(QWidget):
    """Algerian G50 Monthly Tax & VAT Declaration Summary."""

    def __init__(self, db: Database, engine: AccountingEngine) -> None:
        super().__init__()
        self.db = db
        self.engine = engine
        self.lang = "ar"
        self.theme = "light"
        self.company_id = 0
        self.fiscal_year_id = 0
        self._last_g50: dict = {}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        self.month_combo = QComboBox()
        self.month_combo.currentIndexChanged.connect(self.refresh_data)
        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("PrimaryBtn")
        self.refresh_btn.clicked.connect(self.refresh_data)
        self.pdf_btn = QPushButton()
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.xls_btn = QPushButton()
        self.xls_btn.clicked.connect(self._export_excel)

        hdr.addWidget(self.title_lbl)
        hdr.addStretch()
        hdr.addWidget(self.month_combo)
        hdr.addWidget(self.refresh_btn)
        hdr.addWidget(self.pdf_btn)
        hdr.addWidget(self.xls_btn)
        root.addLayout(hdr)

        self.table = QTableWidget(0, 10)
        self.table.setAlternatingRowColors(True)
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
        self.title_lbl.setText(tr("nav_g50", self.lang))
        cur_m = self.month_combo.currentData()
        self.month_combo.blockSignals(True)
        self.month_combo.clear()
        self.month_combo.addItem(tr("full_year", self.lang), None)
        for m in range(1, 13):
            self.month_combo.addItem(f"{tr('g50_month', self.lang)} {m:02d}", m)
        if cur_m is not None:
            idx = self.month_combo.findData(cur_m)
            if idx >= 0:
                self.month_combo.setCurrentIndex(idx)
        self.month_combo.blockSignals(False)

        self.refresh_btn.setText(tr("refresh", self.lang))
        self.pdf_btn.setText(tr("export_pdf", self.lang))
        self.pdf_btn.setIcon(svg_icon("pdf", "#DC2626", 15))
        self.xls_btn.setText(tr("export_excel", self.lang))
        self.xls_btn.setIcon(svg_icon("excel", "#059669", 15))

        self.table.setHorizontalHeaderLabels([
            tr("g50_month", self.lang),
            tr("g50_tva_collected", self.lang),
            tr("g50_tva_ded_immo", self.lang),
            tr("g50_tva_ded_goods", self.lang),
            tr("g50_tva_precompte", self.lang),
            tr("g50_tva_net", self.lang),
            tr("g50_irg_salaires", self.lang),
            tr("g50_ibs", self.lang),
            tr("g50_tap_other", self.lang),
            tr("g50_total_due", self.lang),
        ])

    def refresh_data(self) -> None:
        if not self.fiscal_year_id:
            return
        data = self.engine.get_g50_summary(self.fiscal_year_id, month=self.month_combo.currentData())
        self._last_g50 = data
        rows = data["rows"]
        totals = data["totals"]

        self.table.setRowCount(len(rows) + 1)
        for r, row in enumerate(rows):
            net_str = (
                fmt_amount(row["tva_net_payable"])
                if row["tva_net_payable"] > 0
                else (f"-{fmt_amount(row['tva_credit_out'])}" if row["tva_credit_out"] > 0 else "0.00")
            )
            vals = [
                f"{row['month']:02d}",
                fmt_amount(row["tva_collected"]),
                fmt_amount(row["tva_ded_immo"]),
                fmt_amount(row["tva_ded_goods"]),
                fmt_amount(row["tva_precompte_in"]),
                net_str,
                fmt_amount(row["irg_salaires"]),
                fmt_amount(row["ibs"]),
                fmt_amount(row["other_taxes"]),
                fmt_amount(row["total_due"]),
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c >= 1:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r, c, it)

        tot_r = len(rows)
        bold = QFont()
        bold.setBold(True)
        tot_bg = QColor("#172554") if self.theme == "dark" else QColor("#DBEAFE")
        tot_vals = [
            tr("totals", self.lang),
            fmt_amount(totals.get("tva_collected", 0)),
            fmt_amount(totals.get("tva_ded_immo", 0)),
            fmt_amount(totals.get("tva_ded_goods", 0)),
            "",
            fmt_amount(totals.get("tva_net_payable", 0)),
            fmt_amount(totals.get("irg_salaires", 0)),
            fmt_amount(totals.get("ibs", 0)),
            fmt_amount(totals.get("other_taxes", 0)),
            fmt_amount(totals.get("total_due", 0)),
        ]
        self.table.verticalHeader().setVisible(False)
        for c, v in enumerate(tot_vals):
            it = QTableWidgetItem(v)
            it.setFont(bold)
            it.setBackground(tot_bg)
            if c >= 1:
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(tot_r, c, it)

    def _export_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_excel", self.lang), "g50_tva.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols = [self.table.horizontalHeaderItem(i).text() for i in range(10)]
        rows = []
        for r in self._last_g50.get("rows", []):
            net_val = r["tva_net_payable"] if r["tva_net_payable"] > 0 else -r["tva_credit_out"]
            rows.append([
                f"{r['month']:02d}",
                r["tva_collected"],
                r["tva_ded_immo"],
                r["tva_ded_goods"],
                r["tva_precompte_in"],
                net_val,
                r["irg_salaires"],
                r["ibs"],
                r["other_taxes"],
                r["total_due"],
            ])
        export_table_to_excel(
            path,
            "G50 TVA",
            [tr("nav_g50", self.lang), comp["name"] if comp else ""],
            cols,
            rows,
            numeric_cols={1, 2, 3, 4, 5, 6, 7, 8, 9},
            rtl=is_rtl(self.lang),
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")

    def _export_pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_pdf", self.lang), "g50_tva.pdf", "PDF (*.pdf)")
        if not path:
            return
        comp = self.db.get_company(self.company_id)
        cols = [self.table.horizontalHeaderItem(i).text() for i in range(10)]
        rows = []
        for r in self._last_g50.get("rows", []):
            net_str = fmt_amount(r["tva_net_payable"]) if r["tva_net_payable"] > 0 else f"-{fmt_amount(r['tva_credit_out'])}"
            rows.append([
                f"{r['month']:02d}",
                fmt_amount(r["tva_collected"]),
                fmt_amount(r["tva_ded_immo"]),
                fmt_amount(r["tva_ded_goods"]),
                fmt_amount(r["tva_precompte_in"]),
                net_str,
                fmt_amount(r["irg_salaires"]),
                fmt_amount(r["ibs"]),
                fmt_amount(r["other_taxes"]),
                fmt_amount(r["total_due"]),
            ])
        export_html_to_pdf(
            path,
            tr("nav_g50", self.lang),
            comp["name"] if comp else "",
            cols,
            rows,
            lang=self.lang,
            numeric_cols={1, 2, 3, 4, 5, 6, 7, 8, 9},
            landscape=True,
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")
