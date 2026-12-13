"""Read-only policy projection on the restricted shell."""
from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout

from app import event_format
from app.authentication import Denied
from app.authorization import Authorization
from app.i18n import LANGUAGES, tr
from app.rehearsal import Rehearsal


class ChartDialog(QDialog):
    def __init__(self, shell):
        super().__init__(shell)
        self.lang = list(LANGUAGES)[shell.language.currentIndex()]
        self.setLayoutDirection(shell.layoutDirection())
        self.setWindowTitle(tr("nav_accounts", self.lang) + " · SCFD")
        self.resize(940, 550)
        layout = QVBoxLayout(self)
        self.scope = QComboBox()
        for company, _, _, years in Authorization(shell.auth).choices(shell._token):
            for year, label in years:
                self.scope.addItem(f"#{company} · {label}", (company, year))
        layout.addWidget(self.scope)
        self.status = QLabel()
        layout.addWidget(self.status)
        keys = ("account_code", "chart_parent", "account_type", "chart_active", "tiers_required",
                "chart_used", "chart_post")
        self.table = QTableWidget(0, len(keys))
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setHorizontalHeaderLabels([tr(k, self.lang) for k in keys])
        layout.addWidget(self.table)
        self.scope.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        shell = self.parentWidget()
        self.table.setRowCount(0)
        self.status.setText(tr("err_context", self.lang))
        if not self.scope.currentData() or not shell._token or shell._closed:
            return
        try:
            rows = Rehearsal(shell.auth).chart_review(shell._token, *self.scope.currentData())
        except Denied:
            self.scope.blockSignals(True)
            self.scope.clear()
            return
        self.status.setText("SCFD · " + event_format.POLICIES[event_format.BUILD])
        self.table.setRowCount(len(rows))
        for i, (code, parent, kind, active, required, used, reason) in enumerate(rows):
            values = [code, parent or "—", tr(kind, self.lang),
                      *(tr("yes" if v else "no", self.lang) for v in (active, required, used)),
                      tr(reason, self.lang)]
            for j, value in enumerate(values):
                self.table.setItem(i, j, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()

    def done(self, result):
        self.table.setRowCount(0)
        self.scope.blockSignals(True)
        self.scope.clear()
        self.status.clear()
        self.parentWidget().chart_panel = None
        super().done(result)
