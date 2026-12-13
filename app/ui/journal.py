"""Restricted, synchronous metadata view. No export, snapshot or session fields."""
from PySide6.QtCore import QDateTime, QLocale, Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QGridLayout, QLabel, QLineEdit,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from app.authentication import Denied
from app.authorization import Authorization
from app.consultation import Consultation

TEXT = {
    "title": ("سجل الأحداث", "Journal des événements", "Event journal"),
    "scope": ("النطاق", "Périmètre", "Scope"),
    "security": ("الأمن", "Sécurité", "Security"),
    "company": ("الشركة", "Société", "Company"),
    "years": ("السنة المالية", "Exercice", "Fiscal year"),
    "timestamp": ("الوقت المحلي", "Heure locale", "Local time"),
    "category": ("الفئة", "Catégorie", "Category"),
    "kind": ("العملية", "Opération", "Operation"),
    "actor": ("الفاعل", "Auteur", "Actor"),
    "outcome": ("النتيجة", "Résultat", "Outcome"),
    "correlation": ("مرجع الربط", "Corrélation", "Correlation"),
    "operation": ("معرّف العملية", "ID opération", "Operation ID"),
    "start": ("من UTC", "Du UTC", "From UTC"),
    "end": ("إلى UTC", "Au UTC", "To UTC"),
    "search": ("بحث وتحقق", "Filtrer et vérifier", "Filter and verify"),
    "historical": ("غير معروف — قبل إسناد الهوية", "Inconnu — avant attribution", "Unknown — pre-attribution"),
    "ok": ("تم التحقق محليًا · لا تسوية معلّقة", "Vérifié localement · Aucun rapprochement en attente",
           "Locally verified · No pending reconciliation"),
    "blocked": ("محجوب · تحقق من الصلاحيات والتسوية", "Bloqué · Vérifier accès et rapprochement",
                "Withheld · Check access and reconciliation"),
}
COLUMNS = ("timestamp", "category", "kind", "actor", "company", "years", "outcome", "operation", "correlation")


class JournalDialog(QDialog):
    def __init__(self, shell):
        super().__init__(shell)
        self.index = shell.language.currentIndex()
        self.setLayoutDirection(shell.layoutDirection())
        self._active = True
        self.setWindowTitle(self.label("title"))
        self.resize(1060, 580)
        layout = QVBoxLayout(self)
        self.scope = QComboBox()
        self.scope.addItem(self.label("security"), None)
        for company, _, role, _ in Authorization(shell.auth).choices(shell._token):
            if role in ("Accounting_supervisor", "Read_only_auditor"):
                self.scope.addItem(f"{self.label('company')} {company}", company)
        form = QFormLayout()
        form.addRow(self.label("scope"), self.scope)
        layout.addLayout(form)
        grid = QGridLayout()
        self.fields = {}
        for n, key in enumerate(("start", "end", "actor", "category", "outcome", "operation")):
            edit = self.fields[key] = QLineEdit()
            edit.setAccessibleName(self.label(key))
            edit.setMaxLength(32)
            if n < 2:
                edit.setPlaceholderText("YYYY-MM-DD")
            edit.returnPressed.connect(self.refresh)
            grid.addWidget(QLabel(self.label(key)), n // 3, 2*(n % 3))
            grid.addWidget(edit, n // 3, 2*(n % 3)+1)
        layout.addLayout(grid)
        button = QPushButton(self.label("search"))
        button.clicked.connect(self.refresh)
        layout.addWidget(button)
        self.status = QLabel()
        layout.addWidget(self.status)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([self.label(k) for k in COLUMNS])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)
        self.scope.setCurrentIndex(self.scope.count()-1)
        self.scope.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def label(self, name):
        return TEXT[name][self.index]

    def refresh(self):
        shell = self.parentWidget()
        self.table.setRowCount(0)
        self.status.setText(self.label("blocked"))
        if not self._active or not shell._token or shell._closed:
            return
        try:
            result = Consultation(shell.auth).view(shell._token, company=self.scope.currentData(),
                                                   **{k: v.text() for k, v in self.fields.items()})
        except Denied:
            return
        locale = QLocale(("ar_DZ", "fr_FR", "en_GB")[self.index])
        self.table.setRowCount(len(result["rows"]))
        for index, row in enumerate(result["rows"]):
            stamp = QDateTime.fromString(row["timestamp"][:23] + "Z", Qt.ISODateWithMs)
            row["timestamp"] = locale.toString(stamp.toLocalTime(), "dd MMM yyyy HH:mm:ss.zzz")
            row["years"] = ", ".join(map(str, row["years"]))
            row["actor"] = row["actor"] or (self.label("historical") if row["source"] == "historical"
                                             else row["source"])
            for col, key in enumerate(COLUMNS):
                self.table.setItem(index, col, QTableWidgetItem(str(row[key] or "—")))
        self.table.resizeColumnsToContents()
        self.status.setText(self.label("ok") + " · " + result["fingerprint"][:16])

    def done(self, result):
        self._active = False
        self.table.setRowCount(0)
        self.scope.blockSignals(True)
        self.scope.clear()
        for field in self.fields.values():
            field.clear()
        self.status.clear()
        self.parentWidget().journal_panel = None
        super().done(result)
