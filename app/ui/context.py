"""Bind Qt work to its selection across modal event loops."""

from functools import wraps

from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from app.context import ContextError, require_company, require_year, snapshot
from app.i18n import tr


def selection(view):
    return (view.company_id, view.fiscal_year_id, getattr(view, "_revision", None),
            getattr(view, "selected_company_id", None))


def unchanged(view, initial):
    if selection(view) == initial:
        return True
    QMessageBox.warning(view, tr("error", view.lang), tr("err_context", view.lang))
    return False


def accepted(view, dialog):
    initial = selection(view)
    return dialog.exec() == QDialog.DialogCode.Accepted and unchanged(view, initial)


def handle_context_error(method):
    @wraps(method)
    def guarded(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except ContextError:
            QMessageBox.warning(self, tr("error", self.lang), tr("err_context", self.lang))
    return guarded


def _invalidate(view):
    view._edition = None
    view._clear_report()
    view.title_lbl.setText(tr("err_context", view.lang))
    if hasattr(view, "xls_btn"):
        view.xls_btn.setEnabled(False)
        view.pdf_btn.setEnabled(False)


def report_context(method):
    @wraps(method)
    def bind(self, company_id, fiscal_year_id, lang):
        self._revision = object()
        self.company_id, self.fiscal_year_id, self.lang = company_id, fiscal_year_id, lang
        self._edition = None
        if type(fiscal_year_id) is int and fiscal_year_id == 0:
            _invalidate(self)
            self.title_lbl.setText(tr("no_year", lang))
            return
        try:
            with snapshot(self.db.conn):
                require_year(self.db.conn, fiscal_year_id, company_id)
                method(self, company_id, fiscal_year_id, lang)
        except ContextError:
            _invalidate(self)
    return bind


def report_refresh(method):
    """Capture the headings and visible financial data from the same snapshot."""
    @wraps(method)
    def refresh(self):
        self._edition = None
        if type(self.fiscal_year_id) is int and self.fiscal_year_id == 0:
            _invalidate(self)
            self.title_lbl.setText(tr("no_year", self.lang))
            return
        try:
            with snapshot(self.db.conn):
                fy = require_year(self.db.conn, self.fiscal_year_id, self.company_id)
                company = require_company(self.db.conn, self.company_id)
                method(self)
                self._edition = (selection(self), company, fy)
                if hasattr(self, "xls_btn"):
                    self.xls_btn.setEnabled(True)
                    self.pdf_btn.setEnabled(True)
        except ContextError:
            _invalidate(self)
    return refresh


def export_file(filename, *, cached=True, company_only=False):
    """Validate before and after file selection. A nested event loop can replace the view."""
    def decorate(write):
        @wraps(write)
        @handle_context_error
        def export(self):
            initial = selection(self)
            edition = getattr(self, "_edition", None)
            if cached and (edition is None or edition[0] != initial):
                return
            if not company_only and not self.fiscal_year_id:
                return
            pdf = filename.endswith(".pdf")
            title = tr("export_pdf" if pdf else "export_excel", self.lang)
            file_filter = "PDF (*.pdf)" if pdf else "Excel (*.xlsx)"
            path, _ = QFileDialog.getSaveFileName(self, title, filename, file_filter)
            if not path or not unchanged(self, initial):
                return
            with snapshot(self.db.conn):
                company = require_company(self.db.conn, self.company_id)
                if not company_only:
                    fy = require_year(self.db.conn, self.fiscal_year_id, self.company_id)
                    if cached and (self._edition is not edition or edition != (initial, company, fy)):
                        raise ContextError()
                write(self, path, company)
            QMessageBox.information(self, tr("success", self.lang), f"{tr('msg_exported', self.lang)} {path}")
        return export
    return decorate
