"""Main application window with modern grouped sidebar, SVG icons, top bar, and Light/Dark themes."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.accounting_engine import AccountingEngine
from app.context import ContextError, scoped_read, snapshot
from app.database import Database
from app.i18n import LANGUAGES, is_rtl, tr
from app.ui.accounts_view import AccountsView
from app.ui.audit_view import AuditView
from app.ui.backup_view import BackupView
from app.ui.dashboard_view import DashboardView
from app.ui.dossiers_view import DossiersView
from app.ui.icons import svg_icon, svg_pixmap
from app.ui.journals_entry_view import JournalsEntryView
from app.ui.reports_view import BalanceView, GrandLivreView
from app.ui.statements_view import BilanView, G50View, TcrView
from app.ui.styles import get_stylesheet


class MainWindow(QMainWindow):
    """Primary desktop window for ComptaSCF Pro."""

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.engine = AccountingEngine(db)
        saved = (db.get_setting("active_company_id"), db.get_setting("active_fiscal_year_id"))
        self.company_id, self.fiscal_year_id = self.db.ensure_initial_data()
        repaired = any(saved) and saved != (str(self.company_id), str(self.fiscal_year_id))
        self.lang = self.db.get_setting("language", "ar") or "ar"
        if self.lang not in LANGUAGES:
            self.lang = "ar"
        self.theme = self.db.get_setting("theme", "light") or "light"
        if self.theme not in ("light", "dark"):
            self.theme = "light"

        self.resize(1380, 860)
        self.setStyleSheet(get_stylesheet(self.theme))

        self._nav_buttons: dict[str, QPushButton] = {}
        self._nav_icons: dict[str, str] = {}
        self._section_labels: list[tuple[QLabel, str]] = []
        self._views: dict[str, QWidget] = {}
        self._current_route = "dashboard"

        self._build_ui()
        self._setup_shortcuts()
        self._apply_language(self.lang)
        self._apply_theme(self.theme)
        self._refresh_top_selectors()
        self.navigate("dossiers" if repaired else "dashboard")
        if repaired:
            self.status_bar.showMessage(tr("err_context", self.lang))

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_h = QHBoxLayout(central)
        main_h.setContentsMargins(0, 0, 0, 0)
        main_h.setSpacing(0)

        # --- Sidebar ---
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(258)
        sb_lay = QVBoxLayout(self.sidebar)
        sb_lay.setContentsMargins(14, 16, 14, 16)
        sb_lay.setSpacing(4)

        brand_box = QFrame()
        brand_box.setObjectName("BrandBox")
        bb_lay = QHBoxLayout(brand_box)
        bb_lay.setContentsMargins(10, 10, 10, 10)
        bb_lay.setSpacing(10)

        logo_lbl = QLabel()
        logo_lbl.setPixmap(svg_pixmap("logo", "#60A5FA", 28))
        logo_lbl.setFixedSize(32, 32)
        bb_lay.addWidget(logo_lbl)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        self.brand_title = QLabel("ComptaSCF Pro")
        self.brand_title.setObjectName("BrandTitle")
        self.brand_sub = QLabel()
        self.brand_sub.setObjectName("BrandSub")
        brand_text.addWidget(self.brand_title)
        brand_text.addWidget(self.brand_sub)
        bb_lay.addLayout(brand_text)
        sb_lay.addWidget(brand_box)
        sb_lay.addSpacing(8)

        self._nav_groups = [
            (
                "sec_general",
                [
                    ("dashboard", "nav_dashboard", "F1", "dashboard"),
                    ("dossiers", "nav_dossiers", "", "dossiers"),
                    ("backup", "bk_backup", "", "refresh"),
                ],
            ),
            (
                "sec_accounting",
                [
                    ("accounts", "nav_accounts", "F2", "accounts"),
                    ("tiers", "nav_tiers", "", "tiers"),
                    ("entries", "nav_entries", "F3", "entries"),
                    ("journals", "nav_journals", "", "journals"),
                ],
            ),
            (
                "sec_reports",
                [
                    ("ledger", "nav_ledger", "F4", "ledger"),
                    ("balance", "nav_balance", "F5", "balance"),
                    ("bilan", "nav_bilan", "F6", "bilan"),
                    ("tcr", "nav_tcr", "F7", "tcr"),
                    ("g50", "nav_g50", "F8", "g50"),
                    ("audit", "nav_audit", "", "ledger"),
                ],
            ),
        ]
        self._nav_specs: list[tuple[str, str, str]] = []
        for sec_key, items in self._nav_groups:
            sec_lbl = QLabel()
            sec_lbl.setObjectName("NavSection")
            sb_lay.addWidget(sec_lbl)
            self._section_labels.append((sec_lbl, sec_key))
            for route, key, sc, icon_name in items:
                self._nav_specs.append((route, key, sc))
                self._nav_icons[route] = icon_name
                btn = QPushButton()
                btn.setObjectName("NavBtn")
                btn.setIconSize(QSize(17, 17))
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _=False, r=route: self.navigate(r))
                sb_lay.addWidget(btn)
                self._nav_buttons[route] = btn

        sb_lay.addStretch()
        main_h.addWidget(self.sidebar)

        # --- Right area: Top Bar + Stacked Views ---
        right_v = QVBoxLayout()
        right_v.setContentsMargins(0, 0, 0, 0)
        right_v.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(60)
        tb_lay = QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(20, 8, 20, 8)
        tb_lay.setSpacing(12)

        self.comp_lbl = QLabel()
        self.comp_lbl.setStyleSheet("font-weight: 600;")
        self.comp_combo = QComboBox()
        self.comp_combo.setMinimumWidth(230)
        self.comp_combo.currentIndexChanged.connect(self._on_top_company_changed)

        self.fy_lbl = QLabel()
        self.fy_lbl.setStyleSheet("font-weight: 600;")
        self.fy_combo = QComboBox()
        self.fy_combo.setMinimumWidth(115)
        self.fy_combo.currentIndexChanged.connect(self._on_top_fy_changed)

        self.lang_lbl = QLabel()
        self.lang_lbl.setStyleSheet("font-weight: 600;")
        self.lang_combo = QComboBox()
        for code, name in LANGUAGES.items():
            self.lang_combo.addItem(name, code)
        idx = self.lang_combo.findData(self.lang)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)

        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("PillBtn")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setIconSize(QSize(16, 16))
        self.theme_btn.clicked.connect(self._toggle_theme)

        tb_lay.addWidget(self.comp_lbl)
        tb_lay.addWidget(self.comp_combo)
        tb_lay.addWidget(self.fy_lbl)
        tb_lay.addWidget(self.fy_combo)
        tb_lay.addStretch()
        tb_lay.addWidget(self.lang_lbl)
        tb_lay.addWidget(self.lang_combo)
        tb_lay.addWidget(self.theme_btn)
        right_v.addWidget(top_bar)

        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView(self.db, self.engine, self.navigate)
        self.dossiers_view = DossiersView(self.db, self.engine, self._on_context_changed)
        self.accounts_view = AccountsView(self.db)
        self.entries_view = JournalsEntryView(self.db)
        self.dossiers_view.opening_requested.connect(self._show_opening)
        self.ledger_view = GrandLivreView(self.db, self.engine)
        self.balance_view = BalanceView(self.db, self.engine)
        self.bilan_view = BilanView(self.db, self.engine)
        self.tcr_view = TcrView(self.db, self.engine)
        self.g50_view = G50View(self.db, self.engine)
        self.audit_view = AuditView(self.db)
        self.backup_view = BackupView(self.db)

        self._views = {
            "dashboard": self.dashboard_view,
            "dossiers": self.dossiers_view,
            "accounts": self.accounts_view,
            "tiers": self.accounts_view,
            "entries": self.entries_view,
            "journals": self.entries_view,
            "ledger": self.ledger_view,
            "balance": self.balance_view,
            "bilan": self.bilan_view,
            "tcr": self.tcr_view,
            "g50": self.g50_view,
            "audit": self.audit_view,
            "backup": self.backup_view,
        }
        for w in [
            self.dashboard_view,
            self.dossiers_view,
            self.accounts_view,
            self.entries_view,
            self.ledger_view,
            self.balance_view,
            self.bilan_view,
            self.tcr_view,
            self.g50_view,
            self.audit_view,
            self.backup_view,
        ]:
            self.stack.addWidget(w)

        right_v.addWidget(self.stack, 1)
        main_h.addLayout(right_v, 1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

    def _setup_shortcuts(self) -> None:
        for route, _key, sc in self._nav_specs:
            if sc:
                QShortcut(QKeySequence(sc), self).activated.connect(lambda r=route: self.navigate(r))

    def _toggle_theme(self) -> None:
        self._apply_theme("dark" if self.theme == "light" else "light")

    def _apply_theme(self, theme: str) -> None:
        self.theme = theme
        self.db.set_setting("theme", theme)
        self.setStyleSheet(get_stylesheet(theme))
        if theme == "dark":
            self.theme_btn.setText(tr("theme_light", self.lang))
            self.theme_btn.setIcon(svg_icon("sun", "#60A5FA", 16))
        else:
            self.theme_btn.setText(tr("theme_dark", self.lang))
            self.theme_btn.setIcon(svg_icon("moon", "#2563EB", 16))
        if hasattr(self.dashboard_view, "set_theme"):
            self.dashboard_view.set_theme(theme)
        for v in (self.ledger_view, self.balance_view, self.bilan_view, self.tcr_view, self.g50_view):
            if hasattr(v, "set_theme"):
                v.set_theme(theme)

    def _apply_language(self, lang: str) -> None:
        self.lang = lang
        self.db.set_setting("language", lang)
        direction = Qt.LayoutDirection.RightToLeft if is_rtl(lang) else Qt.LayoutDirection.LeftToRight
        app = QApplication.instance()
        if app:
            app.setLayoutDirection(direction)
        self.setLayoutDirection(direction)

        self.setWindowTitle(tr("app_title", lang))
        self.brand_title.setText("ComptaSCF Pro")
        self.brand_sub.setText(tr("subtitle", lang))
        self.comp_lbl.setText(tr("active_dossier", lang) + ":")
        self.fy_lbl.setText(tr("active_year", lang) + ":")
        self.lang_lbl.setText(tr("language", lang) + ":")

        for lbl, sec_key in self._section_labels:
            lbl.setText(tr(sec_key, lang))

        align = "right" if is_rtl(lang) else "left"
        for route, key, sc in self._nav_specs:
            btn = self._nav_buttons[route]
            txt = tr(key, lang)
            if sc:
                txt = f"{txt}  [{sc}]"
            btn.setText(txt)
            btn.setStyleSheet(f"text-align: {align};")

        self._apply_theme(self.theme)
        self._propagate_context()
        self._update_status_bar()
        self._refresh_nav_icons()

    def _refresh_nav_icons(self) -> None:
        for r, btn in self._nav_buttons.items():
            active = r == self._current_route
            color = "#FFFFFF" if active else "#94A3B8"
            btn.setIcon(svg_icon(self._nav_icons[r], color, 17))

    def _on_language_changed(self) -> None:
        lang = self.lang_combo.currentData()
        if lang and lang != self.lang:
            self._apply_language(lang)

    @scoped_read
    def _refresh_top_selectors(self) -> None:
        companies = self.db.get_companies()
        self.comp_combo.blockSignals(True)
        self.comp_combo.clear()
        for c in companies:
            self.comp_combo.addItem(f"{c['code']} — {c['name']}", c["id"])
        idx = self.comp_combo.findData(self.company_id)
        self.comp_combo.setCurrentIndex(idx)
        self.comp_combo.blockSignals(False)

        fys = self.db.get_fiscal_years(self.company_id)
        self.fy_combo.blockSignals(True)
        self.fy_combo.clear()
        for fy in fys:
            label = fy["year_label"] + (" 🔒" if fy["is_closed"] else "")
            self.fy_combo.addItem(label, fy["id"])
        f_idx = self.fy_combo.findData(self.fiscal_year_id)
        self.fy_combo.setCurrentIndex(f_idx)
        self.fy_combo.blockSignals(False)
        self._update_status_bar()

    def _on_top_company_changed(self) -> None:
        cid = self.comp_combo.currentData()
        if not cid or cid == self.company_id:
            return
        try:
            fys = self.db.get_fiscal_years(cid)
        except ContextError:
            self._refresh_top_selectors()
            self.status_bar.showMessage(tr("err_context", self.lang))
            return
        fy_id = fys[0]["id"] if fys else 0
        self._on_context_changed(cid, fy_id)

    def _on_top_fy_changed(self) -> None:
        fy_id = self.fy_combo.currentData()
        if fy_id and fy_id != self.fiscal_year_id:
            self._on_context_changed(self.company_id, fy_id)

    def _on_context_changed(self, company_id: int, fiscal_year_id: int) -> None:
        try:
            self.db.save_selection(company_id, fiscal_year_id)
        except ContextError:
            self._refresh_top_selectors()
            self.status_bar.showMessage(tr("err_context", self.lang))
            return
        self.company_id, self.fiscal_year_id = company_id, fiscal_year_id
        with snapshot(self.db.conn):
            self._refresh_top_selectors()
            self._propagate_context()
        if not fiscal_year_id:
            self.navigate("dossiers")

    def _show_opening(self, year: int) -> None:
        if year != self.fiscal_year_id:
            return
        try:
            entry = self.db.opening_entry_id(self.company_id, year)
        except ContextError:
            self.status_bar.showMessage(tr("err_context", self.lang))
            return
        if entry is not None:
            self.entries_view.filter_journal.setCurrentIndex(0)
            self.entries_view.filter_search.clear()
            self.navigate("entries")
            self.entries_view._load_entry(entry)

    @scoped_read
    def _propagate_context(self) -> None:
        unique_views = [
            self.dashboard_view,
            self.dossiers_view,
            self.accounts_view,
            self.entries_view,
            self.ledger_view,
            self.balance_view,
            self.bilan_view,
            self.tcr_view,
            self.g50_view,
            self.audit_view,
            self.backup_view,
        ]
        for v in unique_views:
            v.set_context(self.company_id, self.fiscal_year_id, self.lang)

    def _update_status_bar(self) -> None:
        comp = self.db.get_company(self.company_id)
        if not self.fiscal_year_id:
            self.status_bar.showMessage(tr("no_year", self.lang))
            return
        fy = self.db.get_fiscal_year(self.fiscal_year_id, company_id=self.company_id)
        if comp and fy:
            st = tr("closed", self.lang) if fy["is_closed"] else tr("open", self.lang)
            self.status_bar.showMessage(
                f"{tr('active_dossier', self.lang)}: {comp['name']} ({comp['code']})   •   "
                f"{tr('active_year', self.lang)}: {fy['year_label']} [{st}]   •   "
                f"NIF: {comp['nif']}"
            )

    def navigate(self, route: str) -> None:
        if not self.fiscal_year_id and route not in ("dossiers", "accounts", "tiers", "journals", "audit", "backup"):
            route = "dossiers"
            self.status_bar.showMessage(tr("no_year", self.lang))
        self._current_route = route
        for r, btn in self._nav_buttons.items():
            btn.setProperty("active", "true" if r == route else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._refresh_nav_icons()

        widget = self._views.get(route)
        if widget is None:
            return
        if route == "tiers":
            self.accounts_view.show_tiers_tab()
        elif route == "accounts":
            self.accounts_view.show_accounts_tab()
        elif route == "journals":
            self.entries_view.show_journals_tab()
        elif route == "entries":
            self.entries_view.show_entries_tab()

        if hasattr(widget, "refresh_data"):
            widget.refresh_data()
        elif route in ("entries", "journals"):
            self.entries_view.refresh_entries_list()
            self.entries_view.refresh_journals_table()
        elif route in ("accounts", "tiers"):
            self.accounts_view.refresh_accounts()
            self.accounts_view.refresh_tiers()

        self.stack.setCurrentWidget(widget)

    def closeEvent(self, event):
        if self.backup_view.busy:
            self.status_bar.showMessage(tr("bk_progress", self.lang))
            event.ignore()
        else:
            self.backup_view.timer.stop()
            super().closeEvent(event)
