"""Modern Dashboard view with hero banner, elevated KPI cards, vector financial charts, and recent entries."""

from __future__ import annotations

from decimal import Decimal
from typing import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.accounting_engine import AccountingEngine
from app.database import Database
from app.i18n import fmt_amount, tr
from app.ui.context import report_context, report_refresh
from app.ui.icons import apply_card_shadow, svg_icon, svg_pixmap


class PerformanceBarChart(QWidget):
    """Custom antialiased vector bar chart for Revenue, Expenses, Net Income, and Treasury."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(210)
        self._items: list[tuple[str, Decimal, str]] = []
        self._dark = False

    def set_data(self, items: list[tuple[str, Decimal, str]], dark: bool = False) -> None:
        self._items = items
        self._dark = dark
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 24, 24, 24, 38
        chart_w = max(w - pad_l - pad_r, 40)
        chart_h = max(h - pad_t - pad_b, 40)

        grid_color = QColor("#334155") if self._dark else QColor("#E2E8F0")
        text_color = QColor("#CBD5E1") if self._dark else QColor("#475569")
        val_color = QColor("#F8FAFC") if self._dark else QColor("#0F172A")

        # Horizontal grid lines
        p.setPen(QPen(grid_color, 1, Qt.PenStyle.DashLine))
        for i in range(4):
            y = pad_t + int(chart_h * i / 3)
            p.drawLine(pad_l, y, w - pad_r, y)

        if not self._items:
            return

        max_val = max([abs(v) for _, v, _ in self._items] + [1])
        n = len(self._items)
        slot_w = chart_w / n
        bar_w = min(56.0, slot_w * 0.48)

        label_font = QFont("Segoe UI", 8)
        val_font = QFont("Segoe UI", 8, QFont.Weight.Bold)

        for i, (label, val, color_hex) in enumerate(self._items):
            cx = pad_l + slot_w * (i + 0.5)
            ratio = float(abs(val) / max_val)
            bh = max(4.0, ratio * (chart_h - 14))
            bx = cx - bar_w / 2
            by = pad_t + chart_h - bh

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color_hex))
            p.drawRoundedRect(QRectF(bx, by, bar_w, bh), 6, 6)

            # Value above bar
            p.setFont(val_font)
            p.setPen(val_color)
            p.drawText(
                QRectF(cx - slot_w / 2, by - 20, slot_w, 18),
                Qt.AlignmentFlag.AlignCenter,
                fmt_amount(val),
            )

            # Label below axis
            p.setFont(label_font)
            p.setPen(text_color)
            p.drawText(
                QRectF(cx - slot_w / 2, pad_t + chart_h + 6, slot_w, 26),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                label,
            )


class ClassDonutChart(QWidget):
    """Custom antialiased donut chart showing SCF classes distribution."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(210)
        self._slices: list[tuple[str, Decimal, str]] = []
        self._dark = False
        self._center_label = ""

    def set_data(self, slices: list[tuple[str, Decimal, str]], center_label: str, dark: bool = False) -> None:
        self._slices = [s for s in slices if s[1] > 0]
        self._center_label = center_label
        self._dark = dark
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        ring_size = min(156, h - 24, max(80, int(w * 0.42)))
        rx = 18
        ry = (h - ring_size) / 2
        rect = QRectF(rx, ry, ring_size, ring_size)

        total = sum(v for _, v, _ in self._slices)
        hole_bg = QColor("#111827") if self._dark else QColor("#FFFFFF")
        text_color = QColor("#E2E8F0") if self._dark else QColor("#1E293B")
        muted_color = QColor("#94A3B8") if self._dark else QColor("#64748B")

        if total <= 0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#334155") if self._dark else QColor("#E2E8F0"))
            p.drawEllipse(rect)
        else:
            start_angle = 90 * 16
            for _lbl, val, col in self._slices:
                span = int(round((val / total) * 360 * 16))
                p.setPen(QPen(hole_bg, 2))
                p.setBrush(QColor(col))
                p.drawPie(rect, start_angle, -span)
                start_angle -= span

        # Inner cutout
        inner_margin = ring_size * 0.28
        inner_rect = rect.adjusted(inner_margin, inner_margin, -inner_margin, -inner_margin)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(hole_bg)
        p.drawEllipse(inner_rect)

        p.setPen(text_color)
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        p.drawText(inner_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._center_label)

        # Legend on the right
        leg_x = rx + ring_size + 22
        leg_w = max(w - leg_x - 10, 60)
        ly = 16
        p.setFont(QFont("Segoe UI", 8.5))
        for lbl, val, col in self._slices[:7]:
            pct = (val / total * 100) if total else 0.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(leg_x, ly + 4, 10, 10), 3, 3)

            p.setPen(text_color)
            p.drawText(
                QRectF(leg_x + 18, ly, max(leg_w - 72, 40), 18),
                Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                lbl,
            )
            p.setPen(muted_color)
            p.drawText(
                QRectF(leg_x + leg_w - 52, ly, 48, 18),
                Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                f"{pct:.0f}%",
            )
            ly += 24


class DashboardView(QWidget):
    """Executive overview mimicking modern cloud accounting dashboards."""

    def __init__(
        self,
        db: Database,
        engine: AccountingEngine,
        on_navigate: Callable[[str], None],
    ) -> None:
        super().__init__()
        self.db = db
        self.engine = engine
        self.on_navigate = on_navigate
        self.lang = "ar"
        self.theme = "light"
        self.company_id = 0
        self.fiscal_year_id = 0
        self._card_frames: list[QFrame] = []
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)
        root = QVBoxLayout(container)
        root.setContentsMargins(20, 18, 20, 20)
        root.setSpacing(16)

        # Hero Banner
        hero = QFrame()
        hero.setObjectName("HeroBanner")
        hero_lay = QHBoxLayout(hero)
        hero_lay.setContentsMargins(20, 16, 20, 16)

        hero_text = QVBoxLayout()
        hero_text.setSpacing(3)
        self.title_lbl = QLabel()
        self.title_lbl.setStyleSheet("color: #FFFFFF; font-size: 16pt; font-weight: 700;")
        self.hero_sub_lbl = QLabel()
        self.hero_sub_lbl.setStyleSheet("color: #DBEAFE; font-size: 9.5pt;")
        hero_text.addWidget(self.title_lbl)
        hero_text.addWidget(self.hero_sub_lbl)
        hero_lay.addLayout(hero_text)
        hero_lay.addStretch()

        self.hero_entry_btn = QPushButton()
        self.hero_entry_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hero_entry_btn.setStyleSheet(
            "background-color: #FFFFFF; color: #1E3A8A; border: none; border-radius: 8px; padding: 8px 16px; font-weight: 700;"
        )
        self.hero_entry_btn.clicked.connect(lambda: self.on_navigate("entries"))
        self.refresh_btn = QPushButton()
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.setStyleSheet(
            "background-color: rgba(255,255,255,0.16); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.28); border-radius: 8px; padding: 8px 14px; font-weight: 600;"
        )
        self.refresh_btn.clicked.connect(self.refresh_data)
        hero_lay.addWidget(self.hero_entry_btn)
        hero_lay.addWidget(self.refresh_btn)
        root.addWidget(hero)

        # KPI Cards Grid (2x3)
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(14)
        self.kpi_cards: list[tuple[QLabel, QLabel, QLabel, str, str, str]] = []
        kpi_specs = [
            ("kpi_total_actif", "#2563EB", "#EFF6FF", "bilan"),
            ("kpi_revenue", "#059669", "#ECFDF5", "tcr"),
            ("kpi_expenses", "#D97706", "#FFFBEB", "g50"),
            ("kpi_net_result", "#0D9488", "#F0FDFA", "coins"),
            ("kpi_treasury", "#4F46E5", "#EEF2FF", "bank"),
            ("kpi_entries_count", "#475569", "#F1F5F9", "journals"),
        ]
        for idx, (key, color, soft_bg, icon_name) in enumerate(kpi_specs):
            card = QFrame()
            card.setObjectName("Card")
            apply_card_shadow(card, dark=False)
            self._card_frames.append(card)

            hbox = QHBoxLayout(card)
            hbox.setContentsMargins(16, 14, 16, 14)
            hbox.setSpacing(12)

            icon_box = QLabel()
            icon_box.setFixedSize(44, 44)
            icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_box.setStyleSheet(f"background-color: {soft_bg}; border-radius: 10px;")
            icon_box.setPixmap(svg_pixmap(icon_name, color, 22))
            hbox.addWidget(icon_box)

            vbox = QVBoxLayout()
            vbox.setSpacing(2)
            t_lbl = QLabel()
            t_lbl.setObjectName("KpiTitle")
            v_lbl = QLabel("0.00")
            v_lbl.setObjectName("KpiValue")
            vbox.addWidget(t_lbl)
            vbox.addWidget(v_lbl)
            hbox.addLayout(vbox, 1)

            kpi_grid.addWidget(card, idx // 3, idx % 3)
            self.kpi_cards.append((t_lbl, v_lbl, icon_box, key, color, icon_name))
        root.addLayout(kpi_grid)

        # Charts Row
        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)

        perf_card = QFrame()
        perf_card.setObjectName("Card")
        apply_card_shadow(perf_card, dark=False)
        self._card_frames.append(perf_card)
        p_lay = QVBoxLayout(perf_card)
        p_lay.setContentsMargins(16, 14, 16, 14)
        self.perf_title = QLabel()
        self.perf_title.setObjectName("SectionTitle")
        p_lay.addWidget(self.perf_title)
        self.bar_chart = PerformanceBarChart()
        p_lay.addWidget(self.bar_chart)
        charts_row.addWidget(perf_card, 3)

        donut_card = QFrame()
        donut_card.setObjectName("Card")
        apply_card_shadow(donut_card, dark=False)
        self._card_frames.append(donut_card)
        d_lay = QVBoxLayout(donut_card)
        d_lay.setContentsMargins(16, 14, 16, 14)
        self.donut_title = QLabel()
        self.donut_title.setObjectName("SectionTitle")
        d_lay.addWidget(self.donut_title)
        self.donut_chart = ClassDonutChart()
        d_lay.addWidget(self.donut_chart)
        charts_row.addWidget(donut_card, 2)
        root.addLayout(charts_row)

        # Quick Actions Bar
        qa_card = QFrame()
        qa_card.setObjectName("Card")
        self._card_frames.append(qa_card)
        qa_lay = QHBoxLayout(qa_card)
        qa_lay.setContentsMargins(14, 10, 14, 10)
        qa_lay.setSpacing(8)
        self.qa_lbl = QLabel()
        self.qa_lbl.setObjectName("SectionTitle")
        qa_lay.addWidget(self.qa_lbl)

        self.quick_btns: list[tuple[QPushButton, str, str, str]] = []
        for route, key, icon_name in [
            ("accounts", "nav_accounts", "accounts"),
            ("ledger", "nav_ledger", "ledger"),
            ("balance", "nav_balance", "balance"),
            ("bilan", "nav_bilan", "bilan"),
            ("tcr", "nav_tcr", "tcr"),
            ("g50", "nav_g50", "g50"),
        ]:
            btn = QPushButton()
            btn.setObjectName("PillBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, r=route: self.on_navigate(r))
            qa_lay.addWidget(btn)
            self.quick_btns.append((btn, key, route, icon_name))
        qa_lay.addStretch()
        root.addWidget(qa_card)

        # Lower split: Recent Entries + Class Summary
        lower = QHBoxLayout()
        lower.setSpacing(14)

        left_card = QFrame()
        left_card.setObjectName("Card")
        self._card_frames.append(left_card)
        left_v = QVBoxLayout(left_card)
        left_v.setContentsMargins(16, 14, 16, 14)
        self.recent_lbl = QLabel()
        self.recent_lbl.setObjectName("SectionTitle")
        left_v.addWidget(self.recent_lbl)
        self.recent_table = QTableWidget(0, 6)
        self.recent_table.setMinimumHeight(230)
        self.recent_table.setAlternatingRowColors(True)
        self.recent_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.recent_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.recent_table.verticalHeader().setVisible(False)
        hdr_rec = self.recent_table.horizontalHeader()
        hdr_rec.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hdr_rec.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        left_v.addWidget(self.recent_table)
        lower.addWidget(left_card, 3)

        right_card = QFrame()
        right_card.setObjectName("Card")
        self._card_frames.append(right_card)
        right_v = QVBoxLayout(right_card)
        right_v.setContentsMargins(16, 14, 16, 14)
        self.cls_lbl = QLabel()
        self.cls_lbl.setObjectName("SectionTitle")
        right_v.addWidget(self.cls_lbl)
        self.class_table = QTableWidget(0, 3)
        self.class_table.setMinimumHeight(230)
        self.class_table.setAlternatingRowColors(True)
        self.class_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.class_table.verticalHeader().setVisible(False)
        self.class_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        right_v.addWidget(self.class_table)
        lower.addWidget(right_card, 2)

        root.addLayout(lower)

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        dark = theme == "dark"
        for card in self._card_frames:
            apply_card_shadow(card, dark=dark)
        self.refresh_data()

    def _clear_report(self):
        self.hero_sub_lbl.clear()
        self.recent_table.setRowCount(0)
        self.class_table.setRowCount(0)
        self.bar_chart.set_data([])
        self.donut_chart.set_data([], "")
        for _, value, *_ in self.kpi_cards:
            value.clear()

    @report_context
    def set_context(self, company_id: int, fiscal_year_id: int, lang: str) -> None:
        self.retranslate()
        self.refresh_data()

    def retranslate(self) -> None:
        self.title_lbl.setText(tr("nav_dashboard", self.lang))
        self.hero_entry_btn.setText("+ " + tr("new_entry", self.lang))
        self.refresh_btn.setText(tr("refresh", self.lang))
        self.refresh_btn.setIcon(svg_icon("refresh", "#FFFFFF", 15))
        self.perf_title.setText(tr("chart_perf", self.lang))
        self.donut_title.setText(tr("chart_classes", self.lang))
        self.qa_lbl.setText(tr("quick_actions", self.lang) + ":")
        self.recent_lbl.setText(tr("recent_entries", self.lang))
        self.cls_lbl.setText(tr("class_summary", self.lang))

        for t_lbl, _v, _icon_box, key, _col, _iname in self.kpi_cards:
            t_lbl.setText(tr(key, self.lang))
        for btn, key, _r, iname in self.quick_btns:
            btn.setText(tr(key, self.lang))
            btn.setIcon(svg_icon(iname, "#2563EB", 14))

        self.recent_table.setHorizontalHeaderLabels([
            tr("entry_number", self.lang),
            tr("entry_date", self.lang),
            tr("journal", self.lang),
            tr("description", self.lang),
            tr("debit", self.lang),
            tr("status", self.lang),
        ])
        self.class_table.setHorizontalHeaderLabels([
            tr("account_class", self.lang),
            tr("debit", self.lang),
            tr("credit", self.lang),
        ])

    @report_refresh
    def refresh_data(self) -> None:
        if not self.company_id or not self.fiscal_year_id:
            return
        comp = self.db.get_company(self.company_id)
        fy = self.db.get_fiscal_year(self.fiscal_year_id, company_id=self.company_id)
        if comp and fy:
            self.hero_sub_lbl.setText(
                f"{comp['name']}  •  {tr('active_year', self.lang)}: {fy['year_label']}  •  NIF: {comp['nif']}"
            )

        kpis = self.engine.get_dashboard_kpis(self.company_id, self.fiscal_year_id)
        unit = tr("currency_unit", self.lang)
        values = {
            "kpi_total_actif": f"{fmt_amount(kpis['total_actif'])} {unit}",
            "kpi_revenue": f"{fmt_amount(kpis['revenue'])} {unit}",
            "kpi_expenses": f"{fmt_amount(kpis['expenses'])} {unit}",
            "kpi_net_result": f"{fmt_amount(kpis['net_result'])} {unit}",
            "kpi_treasury": f"{fmt_amount(kpis['treasury'])} {unit}",
            "kpi_entries_count": str(kpis["entries_count"]),
        }
        for _t, v_lbl, _ib, key, _c, _in in self.kpi_cards:
            v_lbl.setText(values[key])

        dark = self.theme == "dark"
        self.bar_chart.set_data(
            [
                (tr("kpi_revenue", self.lang), kpis["revenue"], "#10B981"),
                (tr("kpi_expenses", self.lang), kpis["expenses"], "#F59E0B"),
                (tr("kpi_net_result", self.lang), kpis["net_result"], "#0EA5E9"),
                (tr("kpi_treasury", self.lang), kpis["treasury"], "#6366F1"),
            ],
            dark=dark,
        )

        # Donut chart for SCF classes
        cls_names = {
            1: "1 - Capitaux",
            2: "2 - Immo.",
            3: "3 - Stocks",
            4: "4 - Tiers",
            5: "5 - Trésor.",
            6: "6 - Charges",
            7: "7 - Produits",
        }
        if self.lang == "ar":
            cls_names = {
                1: "1 - رؤوس الأموال",
                2: "2 - التثبيتات",
                3: "3 - المخزونات",
                4: "4 - المتعاملون",
                5: "5 - المالية",
                6: "6 - الأعباء",
                7: "7 - المنتوجات",
            }
        palette = ["#2563EB", "#7C3AED", "#DB2777", "#EA580C", "#0D9488", "#D97706", "#059669"]
        slices = []
        for row in kpis["class_totals"]:
            mag = max(row["debit"], row["credit"])
            if mag > 0:
                slices.append((cls_names[row["class_num"]], mag, palette[row["class_num"] - 1]))
        self.donut_chart.set_data(slices, "SCF\n1 - 7", dark=dark)

        # Recent entries
        entries = self.db.get_entries(self.fiscal_year_id, company_id=self.company_id)[:10]
        self.recent_table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            self.recent_table.setRowHeight(r, 34)
            is_val = e["status"] == "validated"
            st = tr("validated", self.lang) if is_val else tr("draft", self.lang)
            vals = [
                e["entry_number"],
                e["entry_date"],
                e["journal_code"],
                e["description"],
                fmt_amount(e["total_debit"]),
                st,
            ]
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c == 4:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c == 5:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setForeground(QColor("#059669" if is_val else "#D97706"))
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                self.recent_table.setItem(r, c, item)

        # Class summary
        self.class_table.setRowCount(len(kpis["class_totals"]))
        for r, row in enumerate(kpis["class_totals"]):
            self.class_table.setRowHeight(r, 32)
            c_item = QTableWidgetItem(cls_names[row["class_num"]])
            d_item = QTableWidgetItem(fmt_amount(row["debit"]))
            c2_item = QTableWidgetItem(fmt_amount(row["credit"]))
            d_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            c2_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.class_table.setItem(r, 0, c_item)
            self.class_table.setItem(r, 1, d_item)
            self.class_table.setItem(r, 2, c2_item)
