"""Entry point for ComptaSCF Pro desktop accounting application."""
import sys
from pathlib import Path
import sqlite3

from PySide6.QtWidgets import QApplication, QMessageBox

from app.database import Database
from app.maintenance import DEFAULT_DATABASE, present, startup_pin
from app.schema import SchemaError
from app.ui.main_window import MainWindow


def main(argv=()) -> int:
    app = QApplication([sys.argv[0]])
    app.setApplicationName("ComptaSCF Pro")
    try:
        if argv and (len(argv) != 2 or argv[0] != "--security"):
            raise SchemaError("Expected --security PATH_TO_ISOLATED_CANDIDATE.")
        if argv or present(startup_pin(DEFAULT_DATABASE)):
            from app.authentication import Authentication
            from app.ui.security import SecurityWindow
            auth = Authentication(Path(argv[1]) if argv else DEFAULT_DATABASE)
            try:
                window = SecurityWindow(auth)
                window.show()
                return app.exec()
            finally:
                auth.close()
        if DEFAULT_DATABASE.resolve() != DEFAULT_DATABASE:
            raise SchemaError("Review the database location before startup.")
        db = Database()
    except (SchemaError, OSError, sqlite3.Error) as exc:
        QMessageBox.critical(None, "ComptaSCF Pro", str(exc))
        return 1
    try:
        window = MainWindow(db)
        window.show()
        return app.exec()
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
