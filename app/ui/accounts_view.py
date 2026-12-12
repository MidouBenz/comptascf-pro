"""Plan Comptable SCF (Chart of Accounts) and Tiers (Third Parties) management view."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.database import AccountingValidationError, Database
from app.exporters import export_table_to_excel
from app.i18n import is_rtl, tr
from app.ui.icons import svg_icon
from app.ui.import_dialog import ExcelImportDialog


class AccountDialog(QDialog):
    """Dialog to add or edit an SCF account."""

    def __init__(self, lang: str, data: dict | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("nav_accounts", lang))
        self.setMinimumWidth(460)
        form = QFormLayout(self)

        self.code_edit = QLineEdit(data.get("code", "") if data else "")
        if data:
            self.code_edit.setReadOnly(True)
        self.ar_edit = QLineEdit(data.get("label_ar", "") if data else "")
        self.fr_edit = QLineEdit(data.get("label_fr", "") if data else "")
        self.en_edit = QLineEdit(data.get("label_en", "") if data else "")
        self.parent_edit = QLineEdit(data.get("parent_code", "") if data else "")

        self.type_combo = QComboBox()
        self.type_combo.addItem(tr("detail", lang), "detail")
        self.type_combo.addItem(tr("summary", lang), "summary")
        if data and data.get("account_type") == "summary":
            self.type_combo.setCurrentIndex(1)

        self.side_combo = QComboBox()
        self.side_combo.addItem(tr("debit_side", lang), "D")
        self.side_combo.addItem(tr("credit_side", lang), "C")
        if data and data.get("normal_side") == "C":
            self.side_combo.setCurrentIndex(1)

        self.tiers_chk = QCheckBox(tr("tiers_required", lang))
        if data and data.get("is_tiers_required"):
            self.tiers_chk.setChecked(True)

        form.addRow(tr("account_code", lang) + " *:", self.code_edit)
        form.addRow(tr("label_ar", lang) + " *:", self.ar_edit)
        form.addRow(tr("label_fr", lang) + " *:", self.fr_edit)
        form.addRow(tr("label_en", lang) + ":", self.en_edit)
        form.addRow("Parent Code:", self.parent_edit)
        form.addRow(tr("account_type", lang) + ":", self.type_combo)
        form.addRow(tr("normal_side", lang) + ":", self.side_combo)
        form.addRow("", self.tiers_chk)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)


class TiersDialog(QDialog):
    """Dialog to add or edit a Third Party (Client / Supplier)."""

    def __init__(self, lang: str, data: dict | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("nav_tiers", lang))
        self.setMinimumWidth(420)
        form = QFormLayout(self)

        self.code_edit = QLineEdit(data.get("code", "") if data else "")
        self.name_edit = QLineEdit(data.get("name", "") if data else "")
        self.type_combo = QComboBox()
        for t_val, t_key in [("client", "client"), ("supplier", "supplier"), ("employee", "employee"), ("other", "other")]:
            self.type_combo.addItem(tr(t_key, lang), t_val)
        if data:
            idx = self.type_combo.findData(data.get("tiers_type"))
            if idx >= 0:
                self.type_combo.setCurrentIndex(idx)

        self.acc_edit = QLineEdit(data.get("account_code", "411") if data else "411")
        self.type_combo.currentIndexChanged.connect(self._auto_account)
        self.nif_edit = QLineEdit(data.get("nif", "") if data else "")
        self.rc_edit = QLineEdit(data.get("rc", "") if data else "")
        self.phone_edit = QLineEdit(data.get("phone", "") if data else "")
        self.addr_edit = QLineEdit(data.get("address", "") if data else "")

        form.addRow(tr("tiers_code", lang) + " *:", self.code_edit)
        form.addRow(tr("tiers_name", lang) + " *:", self.name_edit)
        form.addRow(tr("tiers_type", lang) + ":", self.type_combo)
        form.addRow(tr("linked_account", lang) + ":", self.acc_edit)
        form.addRow(tr("nif", lang) + ":", self.nif_edit)
        form.addRow(tr("rc", lang) + ":", self.rc_edit)
        form.addRow(tr("phone", lang) + ":", self.phone_edit)
        form.addRow(tr("address", lang) + ":", self.addr_edit)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _auto_account(self) -> None:
        t = self.type_combo.currentData()
        defaults = {"client": "411", "supplier": "401", "employee": "421", "other": "467"}
        if self.acc_edit.text().strip() in ("411", "401", "421", "467", ""):
            self.acc_edit.setText(defaults.get(t, "411"))


class AccountsView(QWidget):
    """Combined SCF Chart of Accounts and Third Parties view."""

    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.lang = "ar"
        self.company_id = 0
        self.fiscal_year_id = 0
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        self.title_lbl = QLabel()
        self.title_lbl.setObjectName("PageTitle")
        root.addWidget(self.title_lbl)

        self.tabs = QTabWidget()

        # --- Tab 1: Plan Comptable ---
        acc_tab = QWidget()
        acc_lay = QVBoxLayout(acc_tab)
        bar = QHBoxLayout()
        self.class_combo = QComboBox()
        self.class_combo.currentIndexChanged.connect(self.refresh_accounts)
        self.acc_search = QLineEdit()
        self.acc_search.textChanged.connect(self.refresh_accounts)
        self.add_acc_btn = QPushButton()
        self.add_acc_btn.setObjectName("PrimaryBtn")
        self.add_acc_btn.clicked.connect(self._add_account)
        self.edit_acc_btn = QPushButton()
        self.edit_acc_btn.clicked.connect(self._edit_account)
        self.del_acc_btn = QPushButton()
        self.del_acc_btn.setObjectName("DangerBtn")
        self.del_acc_btn.clicked.connect(self._delete_account)
        self.seed_btn = QPushButton()
        self.seed_btn.clicked.connect(self._seed_scf)
        self.imp_acc_btn = QPushButton()
        self.imp_acc_btn.clicked.connect(self._import_accounts_excel)
        self.exp_acc_btn = QPushButton()
        self.exp_acc_btn.clicked.connect(self._export_accounts_excel)

        bar.addWidget(self.class_combo)
        bar.addWidget(self.acc_search, 1)
        bar.addWidget(self.add_acc_btn)
        bar.addWidget(self.edit_acc_btn)
        bar.addWidget(self.del_acc_btn)
        bar.addWidget(self.seed_btn)
        bar.addWidget(self.imp_acc_btn)
        bar.addWidget(self.exp_acc_btn)
        acc_lay.addLayout(bar)

        self.acc_table = QTableWidget(0, 7)
        self.acc_table.setAlternatingRowColors(True)
        self.acc_table.verticalHeader().setVisible(False)
        self.acc_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.acc_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.acc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.acc_table.doubleClicked.connect(self._edit_account)
        acc_lay.addWidget(self.acc_table)
        self.tabs.addTab(acc_tab, "")

        # --- Tab 2: Tiers ---
        tiers_tab = QWidget()
        t_lay = QVBoxLayout(tiers_tab)
        t_bar = QHBoxLayout()
        self.tiers_filter = QComboBox()
        self.tiers_filter.currentIndexChanged.connect(self.refresh_tiers)
        self.tiers_search = QLineEdit()
        self.tiers_search.textChanged.connect(self.refresh_tiers)
        self.add_t_btn = QPushButton()
        self.add_t_btn.setObjectName("PrimaryBtn")
        self.add_t_btn.clicked.connect(self._add_tiers)
        self.edit_t_btn = QPushButton()
        self.edit_t_btn.clicked.connect(self._edit_tiers)
        self.del_t_btn = QPushButton()
        self.del_t_btn.setObjectName("DangerBtn")
        self.del_t_btn.clicked.connect(self._delete_tiers)
        self.imp_t_btn = QPushButton()
        self.imp_t_btn.clicked.connect(self._import_tiers_excel)

        t_bar.addWidget(self.tiers_filter)
        t_bar.addWidget(self.tiers_search, 1)
        t_bar.addWidget(self.add_t_btn)
        t_bar.addWidget(self.edit_t_btn)
        t_bar.addWidget(self.del_t_btn)
        t_bar.addWidget(self.imp_t_btn)
        t_lay.addLayout(t_bar)

        self.tiers_table = QTableWidget(0, 7)
        self.tiers_table.setAlternatingRowColors(True)
        self.tiers_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tiers_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tiers_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tiers_table.doubleClicked.connect(self._edit_tiers)
        t_lay.addWidget(self.tiers_table)
        self.tabs.addTab(tiers_tab, "")

        root.addWidget(self.tabs, 1)

    def show_tiers_tab(self) -> None:
        self.tabs.setCurrentIndex(1)

    def show_accounts_tab(self) -> None:
        self.tabs.setCurrentIndex(0)

    def set_context(self, company_id: int, _fiscal_year_id: int, lang: str) -> None:
        self.company_id = company_id
        self.fiscal_year_id = _fiscal_year_id
        self.lang = lang
        self.retranslate()
        self.refresh_accounts()
        self.refresh_tiers()

    def retranslate(self) -> None:
        self.title_lbl.setText(tr("nav_accounts", self.lang))
        self.tabs.setTabText(0, tr("nav_accounts", self.lang))
        self.tabs.setTabText(1, tr("nav_tiers", self.lang))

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

        self.acc_search.setPlaceholderText(tr("search", self.lang))
        self.add_acc_btn.setText("+ " + tr("add", self.lang))
        self.edit_acc_btn.setText(tr("edit", self.lang))
        self.del_acc_btn.setText(tr("delete", self.lang))
        self.seed_btn.setText(tr("seed_scf", self.lang))
        self.imp_acc_btn.setText(tr("import_excel", self.lang))
        self.imp_acc_btn.setIcon(svg_icon("excel", "#2563EB", 15))
        self.exp_acc_btn.setText(tr("export_excel", self.lang))
        self.exp_acc_btn.setIcon(svg_icon("excel", "#059669", 15))

        self.acc_table.setHorizontalHeaderLabels([
            tr("account_code", self.lang),
            tr("label_ar", self.lang),
            tr("label_fr", self.lang),
            tr("label_en", self.lang),
            tr("account_class", self.lang),
            tr("account_type", self.lang),
            tr("normal_side", self.lang),
        ])

        cur_tf = self.tiers_filter.currentData()
        self.tiers_filter.blockSignals(True)
        self.tiers_filter.clear()
        self.tiers_filter.addItem(tr("all", self.lang), None)
        for val, key in [("client", "client"), ("supplier", "supplier"), ("employee", "employee"), ("other", "other")]:
            self.tiers_filter.addItem(tr(key, self.lang), val)
        if cur_tf is not None:
            idx = self.tiers_filter.findData(cur_tf)
            if idx >= 0:
                self.tiers_filter.setCurrentIndex(idx)
        self.tiers_filter.blockSignals(False)

        self.tiers_search.setPlaceholderText(tr("search", self.lang))
        self.add_t_btn.setText("+ " + tr("add", self.lang))
        self.edit_t_btn.setText(tr("edit", self.lang))
        self.del_t_btn.setText(tr("delete", self.lang))
        self.imp_t_btn.setText(tr("import_excel", self.lang))
        self.imp_t_btn.setIcon(svg_icon("excel", "#2563EB", 15))

        self.tiers_table.setHorizontalHeaderLabels([
            tr("tiers_code", self.lang),
            tr("tiers_name", self.lang),
            tr("tiers_type", self.lang),
            tr("linked_account", self.lang),
            tr("nif", self.lang),
            tr("rc", self.lang),
            tr("phone", self.lang),
        ])

    def refresh_accounts(self) -> None:
        if not self.company_id:
            return
        cls = self.class_combo.currentData()
        search = self.acc_search.text()
        accs = self.db.get_accounts(self.company_id, class_num=cls, search=search)
        self.acc_table.setRowCount(len(accs))
        for r, a in enumerate(accs):
            t_lbl = tr("detail", self.lang) if a["account_type"] == "detail" else tr("summary", self.lang)
            s_lbl = tr("debit_side", self.lang) if a["normal_side"] == "D" else tr("credit_side", self.lang)
            vals = [
                a["code"],
                a["label_ar"],
                a["label_fr"],
                a["label_en"],
                str(a["class_num"]),
                t_lbl,
                s_lbl,
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if a["account_type"] == "summary":
                    font = it.font()
                    font.setBold(True)
                    it.setFont(font)
                self.acc_table.setItem(r, c, it)

    def _add_account(self) -> None:
        dlg = AccountDialog(self.lang, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            try:
                self.db.upsert_account(
                    self.company_id,
                    dlg.code_edit.text(),
                    dlg.ar_edit.text(),
                    dlg.fr_edit.text(),
                    dlg.en_edit.text(),
                    dlg.type_combo.currentData(),
                    dlg.side_combo.currentData(),
                    dlg.parent_edit.text(),
                    1 if dlg.tiers_chk.isChecked() else 0,
                )
                self.refresh_accounts()
            except Exception as exc:
                QMessageBox.warning(self, tr("error", self.lang), tr(str(exc), self.lang))

    def _edit_account(self) -> None:
        row = self.acc_table.currentRow()
        if row < 0:
            return
        code = self.acc_table.item(row, 0).text()
        acc = self.db.get_account(self.company_id, code)
        if not acc:
            return
        dlg = AccountDialog(self.lang, acc, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            try:
                self.db.upsert_account(
                    self.company_id,
                    code,
                    dlg.ar_edit.text(),
                    dlg.fr_edit.text(),
                    dlg.en_edit.text(),
                    dlg.type_combo.currentData(),
                    dlg.side_combo.currentData(),
                    dlg.parent_edit.text(),
                    1 if dlg.tiers_chk.isChecked() else 0,
                )
                self.refresh_accounts()
            except Exception as exc:
                QMessageBox.warning(self, tr("error", self.lang), tr(str(exc), self.lang))

    def _delete_account(self) -> None:
        row = self.acc_table.currentRow()
        if row < 0:
            return
        code = self.acc_table.item(row, 0).text()
        try:
            self.db.delete_account(self.company_id, code)
            self.refresh_accounts()
        except AccountingValidationError as exc:
            QMessageBox.warning(self, tr("error", self.lang), str(exc))

    def _import_tiers_excel(self) -> None:
        dlg = ExcelImportDialog(self.db, self.company_id, self.fiscal_year_id, mode="tiers", lang=self.lang, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.refresh_tiers()

    def _seed_scf(self) -> None:
        added = self.db.seed_scf_accounts(self.company_id)
        self.refresh_accounts()
        QMessageBox.information(self, tr("info", self.lang), f"{added} SCF accounts added.")

    def _export_accounts_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("export_excel", self.lang), "plan_comptable_scf.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        accs = self.db.get_accounts(self.company_id)
        comp = self.db.get_company(self.company_id)
        cols = [
            tr("account_code", self.lang),
            tr("label_ar", self.lang),
            tr("label_fr", self.lang),
            tr("label_en", self.lang),
            tr("account_class", self.lang),
            tr("account_type", self.lang),
            tr("normal_side", self.lang),
        ]
        rows = [
            [a["code"], a["label_ar"], a["label_fr"], a["label_en"], a["class_num"], a["account_type"], a["normal_side"]]
            for a in accs
        ]
        export_table_to_excel(
            path,
            "Plan Comptable",
            [tr("nav_accounts", self.lang), comp["name"] if comp else ""],
            cols,
            rows,
            rtl=is_rtl(self.lang),
        )
        QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")

    def _import_accounts_excel(self) -> None:
        dlg = ExcelImportDialog(self.db, self.company_id, self.fiscal_year_id, mode="accounts", lang=self.lang, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.refresh_accounts()

    # --- Tiers ---
    def refresh_tiers(self) -> None:
        if not self.company_id:
            return
        t_type = self.tiers_filter.currentData()
        search = self.tiers_search.text()
        rows = self.db.get_tiers(self.company_id, tiers_type=t_type, search=search)
        self.tiers_table.setRowCount(len(rows))
        for r, t in enumerate(rows):
            vals = [
                t["code"],
                t["name"],
                tr(t["tiers_type"], self.lang),
                t["account_code"],
                t["nif"],
                t["rc"],
                t["phone"],
            ]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, t["id"])
                self.tiers_table.setItem(r, c, it)

    def _add_tiers(self) -> None:
        dlg = TiersDialog(self.lang, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            try:
                self.db.create_tiers(
                    self.company_id,
                    dlg.code_edit.text(),
                    dlg.name_edit.text(),
                    dlg.type_combo.currentData(),
                    dlg.nif_edit.text(),
                    dlg.rc_edit.text(),
                    dlg.phone_edit.text(),
                    dlg.addr_edit.text(),
                    dlg.acc_edit.text(),
                )
                self.refresh_tiers()
            except Exception as exc:
                QMessageBox.warning(self, tr("error", self.lang), str(exc))

    def _edit_tiers(self) -> None:
        row = self.tiers_table.currentRow()
        if row < 0:
            return
        tid = int(self.tiers_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        all_t = {t["id"]: t for t in self.db.get_tiers(self.company_id)}
        t = all_t.get(tid)
        if not t:
            return
        dlg = TiersDialog(self.lang, t, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            try:
                self.db.update_tiers(
                    tid,
                    code=dlg.code_edit.text().strip().upper(),
                    name=dlg.name_edit.text().strip(),
                    tiers_type=dlg.type_combo.currentData(),
                    account_code=dlg.acc_edit.text().strip(),
                    nif=dlg.nif_edit.text().strip(),
                    rc=dlg.rc_edit.text().strip(),
                    phone=dlg.phone_edit.text().strip(),
                    address=dlg.addr_edit.text().strip(),
                )
                self.refresh_tiers()
            except Exception as exc:
                QMessageBox.warning(self, tr("error", self.lang), str(exc))

    def _delete_tiers(self) -> None:
        row = self.tiers_table.currentRow()
        if row < 0:
            return
        tid = int(self.tiers_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        try:
            self.db.delete_tiers(tid)
            self.refresh_tiers()
        except AccountingValidationError as exc:
            QMessageBox.warning(self, tr("error", self.lang), str(exc))

    def _import_tiers_excel(self) -> None:
        dlg = ExcelImportDialog(self.db, self.company_id, self.fiscal_year_id, mode="tiers", lang=self.lang, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.refresh_tiers()
