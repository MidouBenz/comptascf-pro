"""SCFD journal v1. No generic text, serialized exceptions or caller-defined fields."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re
from uuid import UUID, uuid4

from app.candidate import Quarantine, canonical
from app.snapshots import utc

BUILD = "2B.4.1-dev.1"
# Ordered stream generations. Keep the exact signed predecessors readable.
POLICIES = {"2B.3-dev.1": "2B.3/1", "2B.4-dev.1": "2B.4/1", BUILD: "2B.4.1/1"}
ZERO = "0" * 64
BOOKS = {"draft.create", "draft.edit", "draft.delete", "entry.validate"}
ADMIN = {"administration." + name for name in (
    "requested", "expired", "rejected", "grant", "revoke", "disable", "profile", "promote",
    "demote", "enroll.approved", "enable.approved", "recipient")}
READS = {"company.choices", "directory.view", "proposal.view", "policy.check", "posting.check",
         "accounting.blocked", "journal.security", "journal.company", "trial.balance", "settings.review"}
AUTH = {"login.failed", "login.succeeded", "attempt.throttled", "session.created", "session.expired",
        "session.locked", "session.automatic", "session.logout", "session.revoked", "session.unlocked",
        "session.stale", "step_up.succeeded", "step_up.denied", "password.changed", "password.failed",
        "password.rejected", "recovery.rejected", "authorization.failed", "authorization.denied",
        "clock.regression", "enrollment.first", "evidence.gap", "recipient.denied", "restore.blocked", "backup.blocked", "maintenance.blocked"}
WRITES = BOOKS | ADMIN | {"password.changed", "migration.scfd"}
KINDS = WRITES | READS | AUTH | {"backup.predecessor", "checkpoint.published", "backup.journal"}
STAGES = {"intent", "committed", "acknowledged", "reconciled", "failed", "denied", "uncertain",
          "released", "observed", "verified", "no_commit", "staged"}
IDS = {"request", "requester", "reviewer", "target", "parent", "initiator"}
HASHES = {"history", "security", "proof", "effects", "before", "receipt", "artifact", "selection"}
NUMBERS = {"credential", "authorization", "entry", "count", "target_revision", "target_credential",
           "cutoff", "idle", "membership_revision", "target_company"}
REASONS = {"refused", "rollback", "interrupted", "replaced_draft", "correction", "duplicate",
           "unverified", "stale", "unavailable", "throttle", "expired", "clock"}
ACTIONS = {"grant", "revoke", "promote", "demote", "second", "enroll", "enable", "disable", "profile"}


def check(value):
    if not value:
        raise Quarantine("Journal evidence unavailable or inconsistent.")


def uid():
    return uuid4().hex


def valid_id(value):
    return type(value) is str and len(value) == 32 and UUID(hex=value, version=4).hex == value


def positive(value):
    return type(value) is int and 0 < value < 2**63


def _params(data):
    check(type(data) is dict and len(canonical(data)) <= 2048)
    for key, value in data.items():
        if key in IDS:
            check(valid_id(value))
        elif key in HASHES:
            check(type(value) is str and re.fullmatch("[0-9a-f]{64}", value))
        elif key in NUMBERS:
            check(positive(value) or (key in ("count", "cutoff") and type(value) is int and value == 0))
        elif key == "attempted":
            check(value in KINDS)
        elif key == "action":
            check(value in ACTIONS)
        elif key == "reason":
            check(value in REASONS)
        else:
            raise Quarantine("Unsupported evidence field.")


def _timestamp(value):
    parsed = datetime.fromisoformat(value)
    check(parsed.tzinfo == timezone.utc and parsed.isoformat(timespec="microseconds") == value)
    return parsed


def head(events):
    return [len(events), events[-1]["digest"] if events else ZERO]


def _header(scope, stream, prior, event, timestamp, kind, operation, correlation, outcome,
            actor, session, source, company, years, params, *, build=BUILD):
    check(build in POLICIES)
    if prior:
        order = tuple(POLICIES)
        check(order.index(build) >= order.index(prior[-1]["build"]))
    check(stream in ("operations", "events") and kind in KINDS and outcome in STAGES)
    check(all(valid_id(i) for i in (*scope, event, operation, correlation)))
    installation, lineage, generation = scope
    check((source == "session" and valid_id(actor) and valid_id(session))
          or (source in ("system", "unverified", "custody") and actor is None and session is None))
    check(company is None or positive(company))
    check(type(years) is list and len(years) <= 2 and all(positive(y) for y in years)
          and (not years or company))
    _params(params)
    if kind in WRITES and outcome in ("intent", "committed"):
        check("before" in params)
        if kind in ("migration.scfd", "administration.recipient"):
            check(source == "custody")
        else:
            check(source == "session" and {"credential", "authorization"} <= params.keys())
        if kind in ADMIN:
            check("request" in params)
        if kind in BOOKS:
            check(company and len(years) == 1)
    if stream == "operations":
        check(outcome == "committed" and kind in WRITES and {"history", "security"} <= params.keys())
        if kind in ADMIN:
            check({"action", "requester", "target", "proof"} <= params.keys())
        if kind in BOOKS:
            check(company and len(years) == 1 and {"entry", "effects", "count"} <= params.keys()
                  and params["count"] > 0 and (kind != "draft.delete" or "reason" in params))
    elif kind == "backup.journal":
        check(source == "custody" and outcome in {"intent", "staged", "verified", "reconciled"})
    elif kind in WRITES:
        check(outcome in STAGES - {"committed", "verified", "released", "observed", "staged"})
    else:
        check(outcome in {"observed", "denied", "released", "verified", "failed"})
    if outcome == "released":
        check(source == "session" and kind in READS)
    now = _timestamp(timestamp)
    delta = now - _timestamp(prior[-1]["timestamp"]) if prior else timedelta()
    anomaly = "regression" if delta < timedelta() else "gap" if delta > timedelta(days=1) else None
    category = ("accounting" if kind in BOOKS else "consultation" if kind in READS else
                "administration" if kind in ADMIN else "security" if kind in AUTH else "maintenance")
    seq, previous = head(prior)
    body = dict(format=1, schema="8-SCFD", build=build, policy=POLICIES[build], stream=stream,
                installation=installation, lineage=lineage, generation=generation, sequence=seq+1,
                previous=previous, event=event, operation=operation, correlation=correlation,
                timestamp=timestamp, anomaly=anomaly, category=category, kind=kind, outcome=outcome,
                actor=actor, session=session, source=source, company=company, years=years,
                scope="installation" if company is None else "company", params=params)
    body["digest"] = sha256(b"ComptaSCF/event/v1\0" + canonical(body)).hexdigest()
    return body


def make(scope, stream, prior, kind, outcome, *, operation=None, correlation=None, actor=None,
         session=None, source="system", company=None, years=(), params=None):
    return _header(scope, stream, prior, uid(), utc(), kind, operation or uid(), correlation or uid(),
                   outcome, actor, session, source, company, list(years), params or {})


def chain(conn, scope, stream):
    check(stream in ("operations", "events"))
    events = []
    for seq, event, operation, raw in conn.execute(
            f"SELECT seq,event,operation,body FROM {stream} ORDER BY seq"):
        check(len(raw) <= 4096)
        data = json.loads(raw)
        item = _header(scope, stream, events, event, data["timestamp"], data["kind"], operation,
                       data["correlation"], data["outcome"], data["actor"], data["session"],
                       data["source"], data["company"], data["years"], data["params"], build=data["build"])
        check(item["sequence"] == seq and canonical(item).decode() == raw)
        events.append(item)
    return events


def definitions(stream):
    check(stream in ("operations", "events"))
    unique = " UNIQUE" if stream == "operations" else ""
    yield f"""CREATE TABLE {stream} (
        seq INTEGER PRIMARY KEY CHECK(seq>0), event TEXT UNIQUE NOT NULL,
        operation TEXT NOT NULL{unique}, body TEXT NOT NULL CHECK(length(body)<=4096 AND json_valid(body))
    ) STRICT"""
    yield f"""CREATE TRIGGER candidate_{stream}_append BEFORE INSERT ON {stream}
        WHEN NEW.seq<>(SELECT coalesce(max(seq),0)+1 FROM {stream})
        OR EXISTS(SELECT 1 FROM {stream} WHERE event=NEW.event{(' OR operation=NEW.operation' if unique else '')})
        OR journal_append(NEW.seq,NEW.event,NEW.operation,NEW.body) IS NOT 1
        BEGIN SELECT RAISE(ABORT,'Unapproved append'); END"""
    yield from immutable(stream)


def immutable(table):
    for action in ("UPDATE", "DELETE"):
        yield f"""CREATE TRIGGER candidate_{table}_{action.lower()} BEFORE {action} ON {table}
            BEGIN SELECT RAISE(ABORT,'Immutable evidence'); END"""


def insert(conn, item):
    values = item["sequence"], item["event"], item["operation"], canonical(item).decode()
    conn.create_function("journal_append", 4, lambda *row: row == values)
    try:
        check(conn.execute(f"INSERT INTO {item['stream']} VALUES(?,?,?,?)", values).rowcount == 1)
    finally:
        conn.create_function("journal_append", 4, None)
