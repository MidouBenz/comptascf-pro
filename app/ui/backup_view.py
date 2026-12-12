"""Local backup controls. Only the GUI thread touches the desktop Database."""
from itertools import chain, islice

from PySide6.QtCore import QMetaObject, Qt, QThread, QTimer, Slot
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar,
    QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.backup import BackupService
from app.schema import VERSION
from app.i18n import tr


class _Job(QThread):
    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation
        self.result = self.error = None

    def run(self):
        try:
            self.result = self.operation()
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


class BackupView(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.service = BackupService(db.db_path)
        self.busy = False
        self.lang = "ar"
        self.labels = {}
        layout = QVBoxLayout(self)
        self.labels["scope"] = QLabel()
        self.labels["scope"].setWordWrap(True)
        layout.addWidget(self.labels["scope"])
        actions = QHBoxLayout()
        layout.addLayout(actions)
        for key, callback in (("create", self._create), ("verify", lambda: self._select(False)),
                              ("integrity", lambda: self._start("integrity", self.service.verify_current)),
                              ("restore", lambda: self._select(True))):
            button = self.labels[key] = QPushButton()
            button.clicked.connect(callback)
            actions.addWidget(button)
        options = QHBoxLayout()
        layout.addLayout(options)
        self.daily = self.labels["daily"] = QCheckBox()
        self.daily.setStyleSheet("""
            QCheckBox::indicator { width: 14px; height: 14px; border: 2px solid #64748b; border-radius: 3px; }
            QCheckBox::indicator:checked { background-color: #2563eb; border-color: #60a5fa; }
        """)
        self.directory = QLineEdit()
        self.directory.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.directory.setReadOnly(True)
        self.labels["folder"] = QPushButton()
        self.labels["folder"].clicked.connect(self._folder)
        self.labels["keep"] = QLabel()
        self.keep = QSpinBox()
        self.keep.setRange(1, 365)
        self.save = QPushButton()
        self.save.clicked.connect(self._save)
        for widget in (self.daily, self.directory, self.labels["folder"], self.labels["keep"], self.keep, self.save):
            options.addWidget(widget)
        self.last = QLabel()
        layout.addWidget(self.last)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.message)
        self.labels["history"] = QLabel()
        layout.addWidget(self.labels["history"])
        self.table = QTableWidget(0, 6)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._daily)
        try:
            prefs = self.service.settings()
            self.daily.setChecked(prefs["enabled"])
            self.directory.setText(prefs["directory"])
            self.keep.setValue(prefs["keep"])
            self._schedule(prefs["enabled"])
        except (ValueError, OSError) as exc:
            self.message.setText(str(exc))

    def label(self, key):
        return tr("bk_" + key, self.lang)

    def set_context(self, company_id, fiscal_year_id, lang):
        self.lang = lang
        for key, widget in self.labels.items():
            widget.setText(self.label(key))
        self.save.setText(tr("save", lang))
        self.table.setHorizontalHeaderLabels([tr("audit_time", lang), self.label("action"),
                                              tr("status", lang), self.label("schema"),
                                              self.label("size"), self.label("path")])
        if self.isVisible():
            self.refresh_data()

    def refresh_data(self):
        try:
            history = self.service.history()
            rows = list(islice(history, 100))
            latest = next((row["time"] for row in chain(rows, history)
                           if row["action"] == "automatic" and row["status"] == "verified"), "—")
            self.last.setText(f"{self.label('last')} · \u2066{latest}\u2069")
        except (ValueError, OSError) as exc:
            self.message.setText(str(exc))
            return
        self.table.setRowCount(len(rows))
        for i, event in enumerate(rows):
            values = (event["time"], self.label(event["action"]),
                      self.label(event["status"]), event.get("schema", ""), event.get("size", ""),
                      event["destination"] or event["source"])
            for j, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip("\n".join(filter(None, (event.get("created"), event["source"], event["destination"],
                                                        event.get("recovery"), event.get("error")))))
                self.table.setItem(i, j, item)
        for j in range(5):
            self.table.resizeColumnToContents(j)

    def _folder(self):
        path = QFileDialog.getExistingDirectory(self, self.label("folder"), self.directory.text())
        if path:
            self.directory.setText(path)

    def _save(self):
        try:
            self.service.configure(self.daily.isChecked(), self.directory.text(), self.keep.value())
            self.message.setText(self.label("saved"))
            self._schedule(self.daily.isChecked())
        except (ValueError, OSError) as exc:
            self.message.setText(str(exc))

    def _schedule(self, enabled):
        self.timer.stop()
        if enabled:
            self.timer.start(15 * 60 * 1000)
            QTimer.singleShot(0, self, self._daily)

    def _daily(self):
        if self.timer.isActive() and not self.busy:
            self._start("automatic", self.service.run_daily)

    def _create(self):
        folder = QFileDialog.getExistingDirectory(self, self.label("folder"))
        if folder:
            self._start("create", lambda: self.service.create_backup(folder))

    def _select(self, restore):
        path, _ = QFileDialog.getOpenFileName(self, self.label("restore" if restore else "verify"),
                                              "", "SQLite (*.bak *.db *.sqlite *.sqlite3);;*")
        if path:
            self._start("confirm" if restore else "verify", lambda: self.service.verify_backup(path))

    def _start(self, action, operation):
        if self.busy:
            return
        self.busy = True
        self.action = action
        self.setEnabled(False)
        self.progress.show()
        self.message.setText(self.label("progress"))
        self.worker = _Job(operation, self)
        self.worker.finished.connect(self._finished)
        self.worker.start()

    @Slot()
    def _close_database(self):
        try:
            self.db.close_for_restore()
        except Exception as exc:
            self.close_error = str(exc)

    def _close_on_owner(self):
        self.close_error = None
        if not QMetaObject.invokeMethod(self, "_close_database", Qt.ConnectionType.BlockingQueuedConnection):
            raise RuntimeError("Could not close the active database.")
        if self.close_error is not None:
            raise ValueError(self.close_error)

    def _summary(self, result):
        return (f"{self.label('verified')} · {self.label(result.kind)} · \u2066{result.created}\u2069\n"
                f"\u2066{result.path}\u2069\nv{result.schema} · {result.size:,} {self.label('size')}\nSHA-256 {result.sha256}")

    def _confirm(self, selected):
        if selected.schema != VERSION:
            self.message.setText(self.label("legacy"))
            return False
        if self.db.conn.in_transaction:
            self.message.setText(self.label("pending"))
            return False
        answer = QMessageBox.warning(self, tr("confirm", self.lang),
                                     self.label("warning") + "\n\n" + self._summary(selected),
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    @Slot()
    def _finished(self):
        action = self.action
        result, error = self.worker.result, self.worker.error
        self.worker.wait()
        self.worker.deleteLater()
        self.progress.hide()
        self.refresh_data()
        message = self._summary(result) if result else self.label("verified")
        if error:
            help_key = "legacy" if "Legacy v" in error else "help"
            message = f"{self.label('failed')} · {self.label(help_key)}\n{error}"
        elif action == "automatic" and result is None:
            message = ""
        self.message.setText(message)
        if action == "restore":
            if not error:
                message = self.label("restored") + "\n" + message
            message += "\n" + self.label("restart")
            show = QMessageBox.critical if error else QMessageBox.information
            show(self, self.label("restore"), message)
            self.busy = False
            self.window().close()
            return
        if error and action == "automatic":
            QMessageBox.warning(self, self.label("automatic"), message)
        if action == "confirm" and not error and self._confirm(result):
            self.timer.stop()
            self.window().setEnabled(False)
            self.busy = False
            self._start("restore", lambda: self.service.restore_backup(
                result, confirmed=True, close=self._close_on_owner))
            return
        self.busy = False
        self.setEnabled(True)
