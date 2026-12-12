"""Read-only accounting history, independent of live entity lifetimes."""

import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.audit import EVENT_TYPES, history
from app.context import scoped_read
from app.i18n import tr


class AuditView(QWidget):
    PAGE_SIZE = 50

    def __init__(self, db):
        super().__init__()
        self.db = db
        self.activation = db.conn.execute("SELECT activated_at FROM audit_meta").fetchone()[0]
        self.rows = []
        self.labels = {}
        layout = QVBoxLayout(self)
        filters = QGridLayout()
        layout.addLayout(filters)
        self.company, self.year, self.event = QComboBox(), QComboBox(), QComboBox()
        self.start, self.end, self.entity = QLineEdit(), QLineEdit(), QLineEdit()
        for field in (self.start, self.end):
            field.setPlaceholderText("YYYY-MM-DD")
        for i, (key, widget) in enumerate((
            ("audit_company", self.company), ("audit_fiscal_year", self.year), ("audit_event", self.event),
            ("from_date", self.start), ("to_date", self.end), ("audit_id", self.entity),
        )):
            label = self.labels[key] = QLabel()
            label.setBuddy(widget)
            filters.addWidget(label, i // 3, i % 3 * 2)
            filters.addWidget(widget, i // 3, i % 3 * 2 + 1)
        self.company.currentIndexChanged.connect(self._years)
        self.year.currentIndexChanged.connect(self._first)
        self.apply = QPushButton()
        self.apply.clicked.connect(self._first)
        filters.addWidget(self.apply, 0, 6, 2, 1)
        self.table = QTableWidget(0, 6)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(55)
        self.table.itemSelectionChanged.connect(self._show_snapshots)
        layout.addWidget(self.table, 3)
        controls = QHBoxLayout()
        self.message = QLabel()
        controls.addWidget(self.message, 1)
        self.newer, self.older = QPushButton(), QPushButton()
        self.newer.clicked.connect(self._newer)
        self.older.clicked.connect(self._older)
        controls.addWidget(self.newer)
        controls.addWidget(self.older)
        layout.addLayout(controls)
        snapshots = QGridLayout()
        self.before, self.after = QPlainTextEdit(), QPlainTextEdit()
        for i, (key, panel) in enumerate((("audit_before", self.before), ("audit_after", self.after))):
            self.labels[key] = QLabel()
            snapshots.addWidget(self.labels[key], 0, i)
            panel.setReadOnly(True)
            panel.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            snapshots.addWidget(panel, 1, i)
        layout.addLayout(snapshots, 2)

    def _event_name(self, code):
        return " · ".join(tr("audit_" + part, self.lang) for part in code.split("."))

    def set_context(self, company_id, fiscal_year_id, lang):
        self.lang, self.company_id = lang, company_id
        for key, label in self.labels.items():
            label.setText(tr(key, lang))
        self.apply.setText(tr("filter", lang))
        self.newer.setText(tr("audit_newer", lang))
        self.older.setText(tr("audit_older", lang))
        self.table.setHorizontalHeaderLabels(["#", tr("audit_time", lang), tr("audit_event", lang),
                                              tr("audit_id", lang), tr("audit_fiscal_year", lang),
                                              tr("audit_operation", lang)])
        self.event.clear()
        self.event.addItem(tr("all", lang), None)
        for code in EVENT_TYPES:
            self.event.addItem(self._event_name(code), code)
        self.refresh_data()

    @scoped_read
    def refresh_data(self):
        self.company.blockSignals(True)
        self.company.clear()
        for cid, name in self.db.conn.execute("""
            SELECT id,name FROM companies UNION ALL
            SELECT DISTINCT company_id,NULL FROM audit_log a
            WHERE NOT EXISTS (SELECT 1 FROM companies WHERE id=a.company_id) ORDER BY 1
        """):
            self.company.addItem(f"#{cid} {name or ''}", cid)
        self.company.setCurrentIndex(self.company.findData(self.company_id))
        self.company.blockSignals(False)
        self._years()

    @scoped_read
    def _years(self):
        self.year.blockSignals(True)
        self.year.clear()
        self.year.addItem(tr("all", self.lang), None)
        cid = self.company.currentData()
        for year, label in self.db.conn.execute("""
            SELECT id,year_label FROM fiscal_years WHERE company_id=? UNION ALL
            SELECT DISTINCT fiscal_year_id,NULL FROM audit_log a WHERE company_id=? AND fiscal_year_id IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM fiscal_years WHERE id=a.fiscal_year_id AND company_id=a.company_id)
            ORDER BY 1 DESC
        """, (cid, cid)):
            self.year.addItem(f"#{year} {label or ''}", year)
        self.year.blockSignals(False)
        self._first()

    def _first(self):
        self.cursors = [None]
        self.filters = dict(company_id=self.company.currentData(), fiscal_year_id=self.year.currentData(),
                            event_type=self.event.currentData(), from_date=self.start.text().strip(),
                            to_date=self.end.text().strip())
        self._page(self.entity.text().strip())

    def _older(self):
        last = self.rows[-1]
        self.cursors.append((last["occurred_at"], last["event_id"]))
        self._page()

    def _newer(self):
        self.cursors.pop()
        self._page()

    def _page(self, entity=""):
        self.message.setText(f"{tr('audit_start', self.lang)}  \u2066{self.activation}\u2069")
        self.table.setRowCount(0)
        self.before.clear()
        self.after.clear()
        try:
            if entity:
                self.filters["entity_id"] = int(entity)
            rows = history(self.db.conn, **self.filters, before=self.cursors[-1], limit=self.PAGE_SIZE + 1)
        except (ValueError, OverflowError):
            rows = []
            self.message.setText(tr("audit_invalid", self.lang))
        self.older.setEnabled(len(rows) > self.PAGE_SIZE)
        self.newer.setEnabled(len(self.cursors) > 1)
        self.rows = rows[:self.PAGE_SIZE]
        self.table.setRowCount(len(self.rows))
        for i, row in enumerate(self.rows):
            values = (row["event_id"], row["occurred_at"], self._event_name(row["event_type"]),
                      row["entity_id"], row["fiscal_year_id"], row["operation_id"])
            for j, value in enumerate(values):
                self.table.setItem(i, j, QTableWidgetItem(str(value) if value is not None else "—"))
        if self.rows:
            self.table.setCurrentCell(0, 0)

    def _show_snapshots(self):
        index = self.table.currentRow()
        if 0 <= index < len(self.rows):
            row = self.rows[index]
            for panel, key in ((self.before, "before_json"), (self.after, "after_json")):
                raw = row[key]
                panel.setPlainText(json.dumps(json.loads(raw), ensure_ascii=False, indent=2) if raw else "—")
