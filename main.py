"""Entry point for ComptaSCF Pro desktop accounting application."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from app.database import Database
from app.schema import SchemaError
from app.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("ComptaSCF Pro")
    try:
        db = Database()
    except (SchemaError, OSError) as exc:
        QMessageBox.critical(None, "ComptaSCF Pro", str(exc))
        return 1
    try:
        window = MainWindow(db)
        window.show()
        return app.exec()
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
