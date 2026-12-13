"""Frozen, synthetic a722976 data only. No external path, credentials or live database."""
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from app.database import Database
from app.import_history import consistent_history
from app.schema import create_current, inspect_schema


@contextmanager
def historical_books(*, null_reference=False):
    """Build the fixed test image in a new temporary directory and verify before use."""
    data = json.loads(Path(__file__).with_name("fixtures").joinpath(
        "phase2b4_null_reference.json" if null_reference else "phase2b4_voucher_rows.json"
    ).read_text(encoding="utf8"))
    with TemporaryDirectory(prefix="scf-history-") as folder:
        path = Path(folder)/"history.db"
        with closing(sqlite3.connect(":memory:")) as template, closing(sqlite3.connect(path)) as db:
            create_current(template)
            schema = template.execute("""SELECT type,name,sql FROM sqlite_schema
                WHERE sql IS NOT NULL AND name!='sqlite_sequence' ORDER BY rowid""").fetchall()
            with db:
                for kind, name, sql in schema:
                    if kind == "table":
                        db.execute(sql)
                        for row in data.get(name, []):
                            db.execute(f'INSERT INTO "{name}" VALUES({",".join("?"*len(row))})', row)
                for kind, _, sql in schema:
                    if kind != "table":
                        db.execute(sql)
                db.execute("PRAGMA user_version=7")
            inspect_schema(db, exact=True)
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
            assert consistent_history(db)
            assert sorted(db.execute("SELECT * FROM sqlite_sequence")) == sorted(map(tuple, data["sqlite_sequence"]))
        with closing(Database(path)) as books:
            yield books
