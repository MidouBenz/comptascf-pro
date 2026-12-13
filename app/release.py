"""Development inventory and separate update-content record model. No updater."""
from hashlib import sha256
from pathlib import Path

from app import event_format as fmt
from app.authorization import Authorization, administrator, require
from app.candidate import digest
from app.candidate_schema import JOURNAL, revision
from app import journal_store


def inventory():
    root = Path(__file__).resolve().parents[1]
    files = [root / "main.py", root / "requirements.txt", root / "app/schema.sql",
             root / "docs/phase2b3/EVENT_OPERATION_COVERAGE_MATRIX.csv",
             root / "docs/phase2b4/POSTING_ENFORCEMENT_MATRIX.csv",
             root / "docs/phase2b4/SCF_REFERENCE_CHART_INVENTORY.csv",
             root / "docs/phase2b4/LEGACY_ACCOUNT_COMPARISON.csv",
             root / "docs/phase2b4_1/REFERENCE_CHART_COMPLETION.csv",
             root / "docs/phase2b4_1/HISTORICAL_SEMANTIC_TRANSITIONS.csv",
             root / "docs/phase2b4_1/VALIDATION_PATH_COVERAGE.csv",
             *sorted((root / "app").rglob("*.py"))]
    # Source tree inventory, reproducible across Git checkout line endings.
    hashes = {p.relative_to(root).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
              for p in files}
    return dict(release="Phase 2B.4.1 rehearsal", build=fmt.BUILD, production=7, schema="8-SCFD",
                policy=fmt.POLICIES[fmt.BUILD], journal=1, engine=hashes["app/accounting_engine.py"],
                migration="SCFC to SCFD only", operations=sorted(fmt.KINDS), artifacts=hashes)


def update_record(previous, expected, authority, outcome):
    """Art 22 draft record, separate from SCFD events. Match reviewed source digest only."""
    current = inventory()
    fmt.check(previous in ("2B.2C", "2B.3", "2B.4") and expected == digest(current) and fmt.valid_id(authority))
    fmt.check(outcome in ("applied", "failed", "rolled_back"))
    return dict(format="update-content/1", previous=previous, destination=current["build"],
                update=fmt.uid(), source_digest=expected, authority=authority, occurred=fmt.utc(),
                summary="Reference preparation and prospective voucher evidence enforcement",
                migration=current["migration"], outcome=outcome)


class SettingsReview(Authorization):
    def deviations(self, token):
        """Only active SCFD runtime policy. Never expose dormant v7 selections."""
        with self._operation(token, read="settings.review") as (conn, actor):
            require(revision(conn) == JOURNAL)
            administrator(conn, actor, "security.history_view")
            values = {"idle_seconds": (900, self._auth._idle), "journal_limit": (10000, journal_store.LIMIT),
                      "synchronous": (2, conn.execute("PRAGMA synchronous").fetchone()[0]),
                      "journal_mode": ("delete", conn.execute("PRAGMA journal_mode").fetchone()[0])}
            return {k: dict(default=d, current=v) for k, (d, v) in values.items() if d != v}
