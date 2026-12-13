"""Read-only SCF dictionary. Preparation has no database or activation capability."""
import csv
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
from pathlib import Path

from app.chart_policy import check

VERSION = "SCF-03/2009-phase2a.2"
DIGEST = "855125d83777c344db49f3118d9ec26885e3c2657b098fd1418be40dcada3a3c"
_TABLE = Path(__file__).resolve().parents[1]/"docs"/"phase2b4_1"/"REFERENCE_CHART_COMPLETION.csv"


@dataclass(frozen=True)
class Definition:
    version: str
    code: str
    level: str
    structure: str
    parent: str
    reference_scope: str
    source: str
    source_status: str
    sector_review: str
    seed: str
    v7_posting: str
    policy_review: str
    preparation: str
    activation: str


def dictionary():
    """Include pending and unassigned rows for inspection. Fail closed on changed input."""
    raw = _TABLE.read_bytes().replace(b"\r\n", b"\n")
    check(sha256(raw).hexdigest() == DIGEST, "err_chart_review")
    return tuple(Definition(**row) for row in csv.DictReader(StringIO(raw.decode("utf8"))))


@dataclass(frozen=True)
class Proposal:
    version: str
    source_digest: str
    selections: tuple[Definition, ...]


def prepare_template(version, codes):
    """Explicit ordered selections only. Require every parent in the same proposal."""
    check(version == VERSION, "err_chart_stale")
    check(type(codes) in (list, tuple) and codes, "err_chart_review")
    catalog = {item.code: item for item in dictionary()}
    selected = {}
    for code in codes:
        check(type(code) is str and code in catalog, "err_chart_code")
        check(code not in selected, "err_chart_duplicate")
        item = catalog[code]
        check(item.preparation == "available for preparation" and item.activation == "blocked",
              "err_chart_review")
        selected[code] = item
    for item in selected.values():
        if item.parent:
            check(item.parent in selected and selected[item.parent].structure == "summary"
                  and item.code.startswith(item.parent), "err_chart_parent")
    return Proposal(VERSION, DIGEST, tuple(selected.values()))
