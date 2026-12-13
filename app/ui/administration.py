"""Nonmodal restricted administration. Never hold a connection or session handle."""
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFormLayout, QHeaderView,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QTabWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from app.administration import Administration, Change
from app.authentication import Denied
from app.rbac_schema import COMPANY_ROLES

_LABELS = {
    "title": ("إدارة المستخدمين · تطوير مقيّد", "Administration · Développement restreint",
              "Administration · Restricted development"),
    "directory": ("المستخدمون", "Utilisateurs", "Users"),
    "login": ("المعرّف", "Identifiant", "Login"),
    "name": ("الاسم", "Nom", "Name"),
    "status": ("الحالة", "État", "Status"),
    "global": ("الدور العام", "Rôle global", "Global role"),
    "company": ("رقم الشركة", "N° de société", "Company ID"),
    "role": ("الدور", "Rôle", "Role"),
    "grant": ("منح عضوية", "Accorder une adhésion", "Grant membership"),
    "revoke": ("إلغاء عضوية", "Révoquer une adhésion", "Revoke membership"),
    "profile": ("تعديل الاسم", "Modifier le nom", "Change display name"),
    "disable": ("تعطيل الحساب", "Désactiver le compte", "Disable account"),
    "enable": ("إعادة التسجيل", "Réinscription", "Re-enroll"),
    "Administrator": ("مسؤول", "Administrateur", "Administrator"),
    "Accountant": ("محاسب", "Comptable", "Accountant"),
    "Accounting_supervisor": ("مشرف محاسبي", "Superviseur comptable", "Accounting supervisor"),
    "Read_only_auditor": ("مدقق للقراءة فقط", "Auditeur en lecture seule", "Read-only auditor"),
    "enrolled": ("نشط", "Actif", "Active"),
    "disabled": ("معطّل", "Désactivé", "Disabled"),
    "revoked": ("ملغاة", "Révoquée", "Revoked"),
    "new": ("طلب جديد", "Nouvelle demande", "New request"),
    "pending": ("المراجعة المستقلة", "Contrôle indépendant", "Independent review"),
    "action": ("العملية", "Opération", "Operation"),
    "actor": ("مقدّم الطلب", "Demandeur", "Requested by"),
    "target": ("المستخدم المعني", "Utilisateur visé", "Target user"),
    "submit": ("إرسال الطلب", "Soumettre la demande", "Submit request"),
    "approve": ("موافقة", "Approuver", "Approve"),
    "reject": ("رفض", "Refuser", "Reject"),
    "refresh": ("تحديث", "Actualiser", "Refresh"),
    "secret": ("كلمة مرورك الحالية", "Votre mot de passe actuel", "Your current password"),
    "denied": ("رُفض الإجراء. تحقّق من الصلاحيات والبيانات.", "Action refusée. Vérifiez les droits et les données.",
               "Action denied. Check permissions and inputs."),
    "saved": ("تم حفظ القرار أو الطلب.", "Décision ou demande enregistrée.", "Decision or request recorded."),
    "notice": ("تتطلب العضويات توقيع المالك خارج هذه النافذة. التسجيل تحت الإشراف فقط.",
               "Les adhésions exigent une signature externe du propriétaire. Inscription supervisée uniquement.",
               "Memberships need an external owner signature. Enrollment requires supervision."),
    "memberships": ("العضويات", "Adhésions", "Memberships"),
    "enroll": ("تسجيل", "Inscription", "Enroll"),
    "second": ("مسؤول ثانٍ", "Second administrateur", "Second administrator"),
    "promote": ("تعيين مسؤول", "Nommer administrateur", "Assign administrator"),
    "demote": ("إزالة دور المسؤول", "Retirer le rôle global", "Remove administrator"),
}


class AdminDialog(QDialog):
    def __init__(self, shell):
        super().__init__(shell)
        self.setLayoutDirection(shell.layoutDirection())
        self.service = Administration(shell.auth)
        self.index = shell.language.currentIndex()
        self.setWindowTitle(self.label("title"))
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(860, 530)
        self.setStyleSheet("""
            QPushButton:disabled { color: #64748B; background: #F1F5F9; border-color: #E2E8F0; }
            QLabel#Review { color: #1E3A8A; background: #EFF6FF; padding: 10px; border-radius: 6px; }
        """)
        layout = QVBoxLayout(self)
        notice = QLabel(self.label("notice"))
        notice.setWordWrap(True)
        layout.addWidget(notice)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.users = self.table("directory", ["login", "name", "status", "global"])
        self.members = self.table("memberships", ["login", "company", "role", "status"])
        page = QWidget()
        self.tabs.addTab(page, self.label("new"))
        self.form = form = QFormLayout(page)
        self.target, self.action, self.role = QComboBox(), QComboBox(), QComboBox()
        self.company, self.display = QLineEdit(), QLineEdit()
        for action in ("profile", "disable", "grant", "revoke"):
            self.action.addItem(self.label(action), action)
        for role in COMPANY_ROLES:
            self.role.addItem(self.label(role), role)
        for name, widget in (("target", self.target), ("action", self.action), ("name", self.display),
                             ("company", self.company), ("role", self.role)):
            form.addRow(self.label(name), widget)
        self.submit = QPushButton(self.label("submit"), objectName="PrimaryBtn")
        form.addRow(self.submit)
        self.pending = self.table("pending", ["actor", "target", "action", "name", "company", "role"])
        self.detail = QLabel(objectName="Review")
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        buttons = QHBoxLayout()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText(self.label("secret"))
        buttons.addWidget(self.password)
        self.approve, self.reject_button, self.refresh = [QPushButton(self.label(key))
                                                  for key in ("approve", "reject", "refresh")]
        for button in (self.approve, self.reject_button, self.refresh):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.note = QLabel()
        layout.addWidget(self.note)
        self.requests = ()
        self.action.currentIndexChanged.connect(self.controls)
        self.tabs.currentChanged.connect(self.controls)
        self.pending.itemSelectionChanged.connect(self.controls)
        self.refresh.clicked.connect(self.reload)
        self.submit.clicked.connect(self.submit_request)
        self.approve.clicked.connect(self.approve_request)
        self.reject_button.clicked.connect(self.reject_request)
        self.reload()

    def label(self, name):
        return _LABELS[name][self.index] if name else "—"

    def table(self, title, columns):
        table = QTableWidget(0, len(columns))
        table.setHorizontalHeaderLabels([self.label(key) for key in columns])
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().hide()
        table.setAlternatingRowColors(True)
        self.tabs.addTab(table, self.label(title))
        return table

    def controls(self):
        self.password.setText("")
        mode = self.action.currentData()
        self.form.setRowVisible(self.display, mode == "profile")
        for widget in (self.company, self.role):
            self.form.setRowVisible(widget, mode in ("grant", "revoke"))
        reviewing = self.tabs.currentWidget() == self.pending
        self.password.setVisible(reviewing or self.tabs.currentIndex() == 2)
        self.approve.setVisible(reviewing)
        self.reject_button.setVisible(reviewing)
        row = self.pending.currentRow()
        review = (self.requests[row] if self.tabs.currentWidget() == self.pending
                  and 0 <= row < len(self.requests) else None)
        self.detail.setVisible(bool(review))
        if review:
            # Show full, labeled values even if the table elides a long name.
            fields = [(self.pending.horizontalHeaderItem(i).text(), self.pending.item(row, i).text())
                      for i in range(self.pending.columnCount())]
            self.detail.setText("   ·   ".join(f"{key}  \u2068{value}\u2069" for key, value in fields
                                             if value and value != "—"))
        else:
            self.detail.clear()
        self.reject_button.setEnabled(bool(review and review.can_review))
        self.approve.setEnabled(bool(review and review.can_review and review.action in ("profile", "disable")))

    def clear(self):
        self.requests = ()
        self.target.clear()
        for table in (self.users, self.members, self.pending):
            table.setRowCount(0)
        for edit in (self.password, self.display, self.company):
            edit.setText("")
        self.note.clear()
        self.detail.clear()

    def reload(self):
        self.clear()
        try:
            users, members, self.requests = self.service.overview(self.parentWidget()._token)
        except Denied:
            self.parentWidget().lock()
            return
        names = {row[0]: row[1] for row in users}
        for user, login, display, status, role in users:
            self.add(self.users, login, display, self.label(status), self.label(role))
            if not role and status == "enrolled":
                self.target.addItem(login, user)
        for user, company, role, active in members:
            self.add(self.members, names[user], company, self.label(role),
                     self.label("enrolled" if active else "revoked"))
        for item in self.requests:
            self.add(self.pending, names[item.requester], names.get(item.target, item.login),
                     self.label(item.action), item.display, item.company or "", self.label(item.role))
        self.controls()

    @staticmethod
    def add(table, *values):
        row = table.rowCount()
        table.insertRow(row)
        for index, value in enumerate(values):
            cell = QTableWidgetItem(str(value))
            cell.setToolTip("<p>" + escape(str(value)) + "</p>")
            table.setItem(row, index, cell)

    def submit_request(self):
        self.execute(None)

    def approve_request(self):
        self.execute(True)

    def reject_request(self):
        self.execute(False)

    def execute(self, accept):
        if self.parentWidget().panel is not self:
            return
        password = self.password.text()
        self.password.setText("")
        token = self.parentWidget()._token
        try:
            if accept is None:
                mode = self.action.currentData()
                membership = mode in ("grant", "revoke")
                change = Change(mode, self.target.currentData(),
                                int(self.company.text()) if membership else None,
                                self.role.currentData() if membership else "",
                                display=self.display.text() if mode == "profile" else "")
                proof = self.parentWidget().auth.step_up(token, password, change.intent())
                self.service.request(token, change, proof)
            else:
                row = self.pending.currentRow()
                if row < 0:
                    raise Denied()
                item = self.requests[row]
                proof = self.parentWidget().auth.step_up(token, password, item.intent(accept))
                self.service.decide(token, item, accept, proof)
            result = "saved"
        except (ValueError, Denied, IndexError):
            result = "denied"
        self.reload()
        self.note.setText(self.label(result))

    def done(self, result):
        self.clear()
        self.parentWidget().panel = None
        super().done(result)
