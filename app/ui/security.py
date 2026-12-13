"""Restricted authentication rehearsal. No dossier context or accounting widgets."""
import time

from PySide6.QtCore import QEvent, QThread, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from app.authentication import Denied, PasswordPolicy, Retry
from app.i18n import LANGUAGES, is_rtl
from app.ui.icons import svg_pixmap
from app.ui.styles import get_stylesheet

# Arabic, French, English. Never read preferences from the accounting store.
_TEXT = {
    "mode": ("وضع التطوير المقيّد · المحاسبة معطّلة",
             "Développement restreint · Comptabilité désactivée",
             "Restricted development · Accounting disabled"),
    "incident": ("تعذّر التحقق من سجل الأحداث. أوقف العمل وراجع المسؤول.",
                 "Journal indisponible. Arrêtez et contactez le responsable.",
                 "Event evidence unavailable. Stop and contact the custodian."),
    "pending": ("عملية قيد التسوية. لا تعد المحاولة.",
                "Rapprochement en attente. Ne pas réessayer.",
                "Pending reconciliation. Do not resubmit."),
    "admin": ("إدارة المستخدمين", "Administration", "Administration"),
    "denied": ("الدخول مرفوض", "Accès refusé", "Access denied"),
    "language": ("اللغة", "Langue", "Language"),
    "login": ("تسجيل الدخول", "Connexion", "Sign in"),
    "unlock": ("فتح القفل", "Déverrouiller", "Unlock"),
    "username": ("اسم المستخدم", "Identifiant", "Username"),
    "password": ("كلمة المرور", "Mot de passe", "Password"),
    "visible": ("إظهار كلمات المرور", "Afficher les mots de passe", "Show passwords"),
    "change": ("تغيير كلمة المرور", "Changer le mot de passe", "Change password"),
    "current": ("كلمة المرور الحالية", "Mot de passe actuel", "Current password"),
    "new": ("كلمة مرور جديدة", "Nouveau mot de passe", "New password"),
    "lock": ("قفل", "Verrouiller", "Lock"),
    "logout": ("تسجيل الخروج", "Déconnexion", "Sign out"),
    "exit": ("خروج", "Quitter", "Exit"),
    "busy": ("جارٍ التحقق…", "Vérification en cours…", "Verifying…"),
    "failed": ("تعذّر التحقق. راجع البيانات وحاول مجدداً.",
               "Vérification impossible. Vérifiez vos saisies et réessayez.",
               "Verification failed. Check your details and try again."),
    "retry": ("حاول مجدداً بعد {} ث.", "Réessayez dans {} s.", "Try again in {} s."),
    "policy": ("اختر عبارة مرور مختلفة وغير شائعة من 15 حرفًا على الأقل، بحد أقصى 4096 بايت.",
               "Choisissez une autre phrase peu courante de 15 caractères minimum (4 096 octets maximum).",
               "Choose a different, uncommon passphrase of at least 15 characters (4,096 bytes maximum)."),
    "changed": ("تم التغيير. سجّل الدخول بكلمة المرور الجديدة.",
                "Mot de passe modifié. Reconnectez-vous avec le nouveau.",
                "Password changed. Sign in with your new password."),
    "locked": ("الجلسة مقفلة. سجّل الدخول مجدداً.", "Session verrouillée. Reconnectez-vous.",
               "Session locked. Sign in again."),
}


class _Verification(QThread):
    def __init__(self, parent, operation, arguments):
        super().__init__(parent)
        self.operation = operation
        self.arguments = arguments
        self.result = None
        self.error = ""
        self.seconds = 0

    def run(self):
        try:
            self.result = self.operation(*self.arguments)
        except Retry as error:
            self.error, self.seconds = "retry", error.seconds
        except PasswordPolicy:
            self.error = "policy"
        except Exception:
            self.error = "failed"
        finally:
            self.arguments = ()


class SecurityWindow(QWidget):
    def __init__(self, auth):
        super().__init__()
        self.auth = auth
        self._token = self._job = None
        self._closed = self._locked = self._activity = self._cancelled = False
        self._message, self._seconds = "", 0
        self.setWindowTitle("ComptaSCF Pro")
        self.setMinimumWidth(470)
        self.setStyleSheet(get_stylesheet() + """
            QFrame#Card { background: white; border: 1px solid #CBD5E1; border-radius: 14px; }
            QFrame#Card QLabel, QCheckBox { background: transparent; }
            QLabel#Title { font-size: 17pt; font-weight: 700; }
            QLabel#Mode { color: #92400E; background: #FEF3C7; border-radius: 7px; padding: 9px; }
            QLabel#Message { color: #334155; }
            QCheckBox::indicator { width: 14px; height: 14px; background: white;
                border: 1px solid #64748B; border-radius: 4px; }
            QCheckBox::indicator:checked { background: #2563EB; border: 2px solid #1D4ED8; }
            QPushButton:focus, QCheckBox:focus { border: 2px solid #60A5FA; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(14)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(svg_pixmap("logo", "#2563EB", 30))
        header.addWidget(logo)
        brand = QLabel("ComptaSCF Pro")
        brand.setStyleSheet("font-size: 13pt; font-weight: 700")
        header.addWidget(brand, 1)
        self.language = QComboBox()
        self.language.addItems(LANGUAGES.values())
        header.addWidget(self.language)
        layout.addLayout(header)
        self.mode = QLabel(objectName="Mode")
        self.mode.setWordWrap(True)
        self.mode.setMaximumHeight(64)
        layout.addWidget(self.mode)
        card = QFrame(objectName="Card")
        layout.addWidget(card, 1)
        form = QVBoxLayout(card)
        form.setContentsMargins(22, 20, 22, 22)
        form.setSpacing(9)
        self.title = QLabel(objectName="Title")
        self.title.setTextFormat(Qt.PlainText)
        self.title.setWordWrap(True)
        form.addWidget(self.title)
        self.actions = QWidget()
        self.actions.setObjectName("Actions")
        self.actions.setStyleSheet("QWidget#Actions { background: transparent; }")
        row = QHBoxLayout(self.actions)
        row.setContentsMargins(0, 4, 0, 8)
        self.lock_button, self.logout_button = QPushButton(), QPushButton()
        row.addWidget(self.lock_button)
        row.addWidget(self.logout_button)
        self.chart_panel = None
        self.chart_button = QPushButton()
        self.chart_button.clicked.connect(self.open_chart)
        row.addWidget(self.chart_button)
        self.journal_panel = None
        self.journal_button = QPushButton()
        self.journal_button.clicked.connect(self.open_journal)
        row.addWidget(self.journal_button)
        self.panel = None
        self.admin_button = QPushButton()
        self.admin_button.hide()
        self.admin_button.clicked.connect(self.open_admin)
        row.addWidget(self.admin_button)
        form.addWidget(self.actions)
        self.username, self.password, self.new = QLineEdit(), QLineEdit(), QLineEdit()
        self.labels = []
        for edit in (self.username, self.password, self.new):
            label = QLabel()
            label.setBuddy(edit)
            self.labels.append(label)
            form.addWidget(label)
            form.addWidget(edit)
            edit.returnPressed.connect(self.submit)
        self.visible_control = QCheckBox()
        self.visible_control.toggled.connect(self._reveal)
        form.addWidget(self.visible_control)
        self.submit_button = QPushButton(objectName="PrimaryBtn")
        form.addWidget(self.submit_button)
        self.message = QLabel(objectName="Message")
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(42)
        self.message.setMaximumHeight(72)
        layout.addWidget(self.message)
        self.exit_button = QPushButton()
        layout.addWidget(self.exit_button)
        self.exit_button.clicked.connect(self.close)
        self.lock_button.clicked.connect(self.lock)
        self.logout_button.clicked.connect(self.logout)
        self.submit_button.clicked.connect(self.submit)
        self.language.currentIndexChanged.connect(self._translate)
        self._clear()
        self._translate()
        self.username.setFocus()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(1000)
        self._last_tick = time.time()
        app = QApplication.instance()
        app.installEventFilter(self)
        app.applicationStateChanged.connect(self._state)
        app.aboutToQuit.connect(self.shutdown)

    def _translate(self):
        index = self.language.currentIndex()
        language = list(LANGUAGES)[index]
        self.setLayoutDirection(Qt.RightToLeft if is_rtl(language) else Qt.LeftToRight)

        def tr(key):
            return _TEXT[key][index]

        if self.panel and index != self.panel.index:
            self.panel.close()
        from app.ui.journal import TEXT
        if self.journal_panel and index != self.journal_panel.index:
            self.journal_panel.close()
        from app.i18n import tr as translate
        if self.chart_panel and self.chart_panel.lang != language:
            self.chart_panel.close()
        self.chart_button.setText(translate("nav_accounts", language))
        self.chart_button.setVisible(bool(self._token and self.auth._journal))
        self.journal_button.setText(TEXT["title"][index])
        self.journal_button.setVisible(bool(self._token and self.auth._journal))
        self.admin_button.setText(tr("admin"))
        self.language.setAccessibleName(tr("language"))
        self.mode.setText(tr("mode"))
        signed_in = self._token is not None
        self.actions.setVisible(signed_in)
        action = "change" if signed_in else "unlock" if self._locked else "login"
        if not signed_in:
            self.title.setText(tr(action))
        for label, key in zip(self.labels, ("username", "current" if signed_in else "password", "new")):
            label.setText(tr(key))
            label.buddy().setAccessibleName(tr(key))
            show = signed_in if key == "new" else not signed_in if key == "username" else True
            label.setVisible(show)
            label.buddy().setVisible(show)
        for button, key in ((self.lock_button, "lock"), (self.logout_button, "logout"),
                            (self.submit_button, action), (self.visible_control, "visible"),
                            (self.exit_button, "exit")):
            button.setText(tr(key))
        message = ("pending" if self.auth.pending_evidence else
                   "incident" if self.auth.evidence_incident else self._message)
        self.message.setText(tr(message).format(self._seconds) if message else "")

    def open_chart(self):
        from app.ui.chart_review import ChartDialog
        try:
            if not self.chart_panel:
                self.chart_panel = ChartDialog(self)
            else:
                self.chart_panel.refresh()
            self.chart_panel.show()
            self.chart_panel.raise_()
        except Denied:
            self._message = "denied"
            self._translate()

    def open_journal(self):
        from app.ui.journal import JournalDialog
        try:
            if not self.journal_panel:
                self.journal_panel = JournalDialog(self)
            else:
                self.journal_panel.refresh()
            self.journal_panel.show()
            self.journal_panel.raise_()
        except Denied:
            self._message = "denied"
            self._translate()

    def open_admin(self):
        from app.ui.administration import AdminDialog
        from app.administration import Administration
        try:
            Administration(self.auth).overview(self._token)
        except Denied:
            self._message = "denied"
            self._translate()
            return
        if not self.panel:
            panel = AdminDialog(self)
            if not self._token:
                panel.close()
                return
            self.panel = panel
        self.panel.show()
        self.panel.raise_()

    def _reveal(self, visible):
        for edit in (self.password, self.new):
            edit.setEchoMode(QLineEdit.Normal if visible else QLineEdit.Password)

    def _clear(self):
        self.visible_control.setChecked(False)
        self._reveal(False)
        for edit in (self.username, self.password, self.new):
            edit.setText("")  # discard the widget's undo history too

    def _busy(self, busy):
        for widget in (self.username, self.password, self.new, self.visible_control, self.submit_button):
            widget.setEnabled(not busy)

    def submit(self):
        if self._closed or self._job:
            return
        if self._token is None:
            job = _Verification(self, self.auth.queued_login(), (self.username.text(), self.password.text()))
        else:
            job = _Verification(self, self.auth.change_password,
                                (self._token, self.password.text(), self.new.text()))
        self._job = job
        self._clear()
        self._busy(True)
        self._message = "busy"
        self._translate()
        job.finished.connect(self._finished, Qt.QueuedConnection)
        job.start()

    def _finished(self):
        job = self._job
        self._job = None
        job.deleteLater()
        if self._closed or self._cancelled:
            job.result = None
            self._cancelled = False
            if not self._closed:
                self._busy(False)
                self.username.setFocus()
            return
        self._busy(False)
        self._message, self._seconds = job.error, job.seconds
        if not job.error:
            if self._token is not None:
                self._reset("changed")
                return
            self._token, job.result = job.result, None
            from app.administration import Administration
            try:
                Administration(self.auth).overview(self._token)
                self.admin_button.show()
            except Denied:
                self.admin_button.hide()
        if self._token is not None:
            try:
                self.title.setText(self.auth.validate(self._token))
            except Denied:
                self.lock()
                return
        self._translate()
        (self.password if self._token else self.username).setFocus()

    def eventFilter(self, watched, event):
        if (self._token and event.type() in (QEvent.KeyPress, QEvent.MouseButtonPress)
                and event.spontaneous() and isinstance(watched, QWidget) and self.isAncestorOf(watched)):
            self._activity = True
        return False

    def _state(self, state):
        if state in (Qt.ApplicationSuspended, Qt.ApplicationHidden):
            self.lock(automatic=True)
        elif state == Qt.ApplicationActive:
            self._poll()

    def _poll(self):
        now = time.time()
        gap, self._last_tick = now - self._last_tick, now
        if self._closed:
            return
        if gap < 0 or gap > 10:
            self.lock(automatic=True)
        elif self._token:
            try:
                self.auth.validate(self._token, activity=self._activity)
            except Denied:
                self.lock()
            self._activity = False

    def _reset(self, message):
        if self.chart_panel:
            self.chart_panel.close()
        if self.journal_panel:
            self.journal_panel.close()
        if self.panel:
            self.panel.close()
        self.admin_button.hide()
        if self._job:
            self._cancelled = True
        self._token = None
        self._activity = False
        self._locked = message == "locked"
        self._message = message
        self._clear()
        self._translate()
        self.username.setFocus()

    def lock(self, *, automatic=False):
        self.auth.lock(automatic=automatic)
        self._reset("locked")

    def logout(self):
        self.auth.logout()
        self._reset("")

    def shutdown(self):
        if self._closed:
            return
        self._closed = True
        self.timer.stop()
        app = QApplication.instance()
        app.removeEventFilter(self)
        app.applicationStateChanged.disconnect(self._state)
        self.auth.close()
        self._reset("")
        if self._job:
            self._job.wait()
            self._job.result = None

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
