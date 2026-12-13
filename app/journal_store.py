"""Operational SQLite and independent local high water. Never create on open."""
from contextlib import closing, contextmanager
import os

from app import event_format as fmt, journal_schema, migrate, rbac_store, snapshots
from app.candidate import (Quarantine, _private, canonical, digest, exclusive, read_record,
                           record, writer)
from app.maintenance import lock, regular

APPROVAL = "event-approval.json"
STORE = "operational.sqlite"
HEAD = "event-head.json"
LIMIT = 10000


class Unresolved(Quarantine):
    """Dependent work is blocked until the two sources agree."""


def _initialize(vault, approval):
    path = vault / STORE
    path.touch(mode=0o600, exist_ok=False)
    with closing(migrate._connect(path, "rw")) as conn, conn:
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        for sql in fmt.definitions("events"):
            conn.execute(sql)
    record(vault / HEAD, dict(tip=fmt.head([]), witness=digest(approval)))


def _read(conn, scope):
    actual = {sql for sql, in conn.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL")}
    fmt.check(actual == set(fmt.definitions("events"))
              and conn.execute("PRAGMA journal_mode").fetchone() == ("delete",))
    migrate._check_database(conn)
    return fmt.chain(conn, scope, "events")


def _witnesses(vault, scope, events, witness, operations=None):
    anchor = read_record(vault / "installation.json")
    root = digest(read_record(vault / APPROVAL))
    seals = {p.stem for p in vault.glob("*.seal")}
    ceiling = len(events)
    while witness != root:
        fmt.check(type(witness) is str and len(witness) == 64 and bytes.fromhex(witness).hex() == witness)
        fmt.check(witness in seals)
        seals.remove(witness)
        proof = read_record(vault / (witness + ".seal"))
        request = proof["request"]
        fmt.check(digest(proof) == witness and request["scope"] == list(scope)
                  and request["policy"] == "SCFD/cut/1")
        rbac_store.signatures(anchor, canonical(request),
                              {k: bytes.fromhex(proof[k]) for k in ("owner", "operator")})
        n = request["events"][0]
        fmt.check(fmt.positive(n) and n <= ceiling and fmt.head(events[:n]) == request["events"])
        if operations is not None:
            m = request["operations"][0]
            fmt.check(fmt.positive(m) and fmt.head(operations[:m]) == request["operations"]
                      and operations[m-1]["params"]["security"] == request["security"])
        ceiling, witness = n-1, request["previous"]
    fmt.check(not seals)


@contextmanager
def _store(vault, scope, operations=None):
    path = vault / STORE
    with lock(vault / "events.lock"):
        _private(vault)
        regular(path)
        _private(path)
        snapshots.standalone(path)
        state = read_record(vault / HEAD)
        with closing(migrate._connect(path, "rw", 1)) as conn, conn:
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("PRAGMA recursive_triggers=ON")
            conn.execute("BEGIN IMMEDIATE")
            events = _read(conn, scope)
            fmt.check(state.keys() == {"tip", "witness"} and state["tip"] == fmt.head(events))
            _witnesses(vault, scope, events, state["witness"], operations)
            yield conn, events, state
        if state["tip"] != fmt.head(events):
            snapshots.write_json(vault / HEAD, dict(tip=fmt.head(events), witness=state["witness"]))


def _pending(events, operations=None):
    """Exactly one intent, at most one terminal and no interleaved writes."""
    pending = None
    committed = []
    seen = set()
    uncertain = set()
    for item in events:
        op, stage = item["operation"], item["outcome"]
        if item["kind"] == "backup.journal" and stage != "intent":
            continue
        if stage == "intent" or item["kind"] not in fmt.WRITES:
            fmt.check(op not in seen)
            seen.add(op)
        if item["kind"] not in fmt.WRITES:
            continue
        if stage == "intent":
            fmt.check(pending is None)
            pending = item
            continue
        fmt.check(pending and all(pending[k] == item[k] for k in
                  ("operation", "correlation", "kind", "actor", "session", "source", "company", "years")))
        if stage == "uncertain":
            fmt.check(op not in uncertain)
            uncertain.add(op)
            continue
        if stage in ("acknowledged", "reconciled"):
            committed.append((pending, item))
        else:
            fmt.check(stage in ("failed", "denied", "no_commit"))
        pending = None
    if operations is not None:
        fmt.check(len(committed) <= len(operations) <= len(committed) + int(bool(pending)))
        for (intent, ack), header in zip(committed, operations):
            _match(intent, header)
            fmt.check(ack["params"]["receipt"] == header["digest"])
        if len(operations) > len(committed):
            _match(pending, operations[-1])
    return pending


def _match(intent, header):
    fmt.check(all(intent[k] == header[k] for k in
              ("operation", "correlation", "kind", "actor", "session", "source", "company", "years")))
    fmt.check(intent["params"].items() <= header["params"].items())


def _append(vault, scope, kind, outcome, **data):
    with _store(vault, scope) as (conn, events, state):
        # Reserve a terminal slot. Unauthenticated traffic cannot take it.
        pending = _pending(events)
        publication, staged = _file_pending(events)
        reserve = int(outcome == "intent" or bool(pending and kind not in fmt.WRITES))
        if kind == "backup.journal":
            reserve = {"intent": 2, "staged": 1}.get(outcome, 0)
        elif publication:
            reserve = 1 if staged else 2
        fmt.check(len(events) + reserve < LIMIT)
        item = fmt.make(scope, "events", events, kind, outcome, **data)
        events.append(item)
        _pending(events)
        _file_pending(events)
        fmt.insert(conn, item)
        return item


def _reference(intent):
    return {k: intent[k] for k in ("actor", "session", "source", "company", "years",
                                  "operation", "correlation")}


def _ack(vault, scope, header, *, restart=False):
    return _append(vault, scope, header["kind"], "reconciled" if restart else "acknowledged",
                   **_reference(header), params={"receipt": header["digest"]})


def verified(conn, vault, *, allow_pending=False):
    scope = journal_schema.scope(conn)
    operations = fmt.chain(conn, scope, "operations")
    with _store(vault, scope, operations) as (_, events, state):
        pending = _pending(events, operations)
        publication, _ = _file_pending(events)
        fmt.check(not (pending and publication))
        pending = pending or publication
        if pending and not allow_pending:
            raise Unresolved("Pending operation. Reconcile under custody.")
        return operations, events, pending, state["witness"]


def reconcile(database, custody):
    """Offline under exclusion. Never repair an ambiguous security checkpoint."""
    from app import auth_store
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        account, _ = auth_store._current(conn, *args, reconciling=True)
        vault = args[1]
        operations, events, intent, _ = verified(conn, vault, allow_pending=True)
        if not intent:
            return "current"
        scope = journal_schema.scope(conn)
        if intent["kind"] == "backup.journal":
            _file_receipt(vault, scope, *_file_pending(events), restart=True)
            return "reconciled"
        if operations[-1]["operation"] == intent["operation"]:
            _ack(vault, scope, operations[-1], restart=True)
            return "reconciled"
        fmt.check(intent["params"].get("before") == account.binding)
        _append(vault, scope, intent["kind"], "no_commit", **_reference(intent),
                params={"reason": "interrupted"})
        return "no_commit"


def _cut(conn, vault):
    operations, events, pending, previous = verified(conn, vault)
    return dict(policy="SCFD/cut/1", previous=previous, scope=list(journal_schema.scope(conn)),
                operations=fmt.head(operations), events=fmt.head(events),
                security=journal_schema.security(conn), through=events[-1]["timestamp"])


def checkpoint_request(database, custody):
    from app import auth_store
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        auth_store._current(conn, *args)
        return canonical(_cut(conn, args[1]))


def checkpoint(database, custody, *, owner_signature, operator_signature):
    from app import auth_store
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        vault = args[1]
        auth_store._current(conn, *args)
        request = _cut(conn, vault)
        rbac_store.signatures(read_record(vault / "installation.json"), canonical(request),
                              dict(owner=owner_signature, operator=operator_signature))
        proof = dict(request=request, owner=owner_signature.hex(), operator=operator_signature.hex())
        witness = digest(proof)
        scope = journal_schema.scope(conn)
        with _store(vault, scope) as (_, events, state):
            fmt.check(request["events"] == fmt.head(events) and state["witness"] == request["previous"])
            record(vault / (witness + ".seal"), proof)
            snapshots.write_json(vault / HEAD, dict(tip=fmt.head(events), witness=witness))
        _append(vault, scope, "checkpoint.published", "verified", source="custody", params={"proof": witness})
        return witness


def verify(database, custody, *, expected_witness=None):
    """Trusted offline custodian. Return no individual event or user data."""
    from app import auth_store
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        auth_store._current(conn, *args, reconciling=True)
        operations, events, pending, witness = verified(conn, args[1], allow_pending=True)
        fmt.check(expected_witness is None or witness == expected_witness)
        return dict(operations=fmt.head(operations), events=fmt.head(events), witness=witness,
                    generation=journal_schema.scope(conn)[2], pending=bool(pending))


def backup_request(database, custody):
    """Only a fixed retained copy under custody, signed over the complete selected cut."""
    from app import auth_store
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        auth_store._current(conn, *args)
        return canonical(dict(operation="SCFD/retain/1", cut=_cut(conn, args[1])))


def _file_pending(events):
    intent = staged = None
    seen = set()
    for item in events:
        if item["kind"] != "backup.journal":
            continue
        stage = item["outcome"]
        if stage == "intent":
            fmt.check(intent is None and item["operation"] not in seen)
            seen.add(item["operation"])
            intent = item
        else:
            fmt.check(intent and _reference(item) == _reference(intent))
            if stage == "staged":
                fmt.check(not staged and "artifact" in item["params"])
                staged = item
            else:
                fmt.check(stage in ("verified", "reconciled") and staged and item["params"] == staged["params"])
                intent = staged = None
    return intent, staged


def _file_receipt(vault, scope, intent, staged, *, restart=False):
    # Missing file after a crash could mean publication followed by loss.
    # Do not replay or assume failure.
    fmt.check(staged)
    target = vault / (intent["operation"] + ".journal.bak")
    snapshots.standalone(target)
    manifest = read_record(snapshots.manifest(target))
    proof = manifest["authorization"]
    fmt.check(digest(proof) == intent["params"]["proof"] and manifest["scope"] == list(scope)
              and snapshots.checksum(target) == manifest["sha256"] == staged["params"]["artifact"])
    rbac_store.signatures(read_record(vault / "installation.json"), canonical(proof["request"]),
                          {k: bytes.fromhex(proof[k]) for k in ("owner", "operator")})
    with closing(migrate._connect(target, "ro")) as copy:
        events = _read(copy, scope)
        fmt.check(events[-1] == intent and fmt.head(events) == manifest["tip"]
                  and proof["request"]["cut"]["events"] == fmt.head(events[:-1]))
    _append(vault, scope, "backup.journal", "reconciled" if restart else "verified",
            **_reference(intent), params=staged["params"])
    return target


def backup_journal(database, custody, *, owner_signature, operator_signature):
    """Dual-custody isolated retention copy. No restore or destination input."""
    from app import auth_store
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        auth_store._current(conn, *args)
        vault, scope = args[1], journal_schema.scope(conn)
        request = dict(operation="SCFD/retain/1", cut=_cut(conn, vault))
        rbac_store.signatures(read_record(vault / "installation.json"), canonical(request),
                              dict(owner=owner_signature, operator=operator_signature))
        proof = dict(request=request, owner=owner_signature.hex(), operator=operator_signature.hex())
        intent = _append(vault, scope, "backup.journal", "intent", source="custody",
                         params=dict(proof=digest(proof)))
        target = vault / (intent["operation"] + ".journal.bak")
        with snapshots.temporary(vault) as part:
            with _store(vault, scope) as (_, events, state):
                fmt.check(events[-1] == intent and fmt.head(events[:-1]) == request["cut"]["events"])
                with closing(migrate._connect(vault / STORE, "ro")) as src, closing(migrate._connect(part, "rw")) as dst:
                    src.backup(dst)
                with closing(migrate._connect(part, "ro")) as copy:
                    fmt.check(_read(copy, scope) == events)
            with part.open("r+b") as file:
                os.fsync(file.fileno())
            checksum = snapshots.checksum(part)
            staged = _append(vault, scope, "backup.journal", "staged", **_reference(intent),
                             params={"artifact": checksum})
            record(snapshots.manifest(target), dict(**state, scope=scope, sha256=checksum, authorization=proof))
            snapshots.publish(part, target)
            snapshots.sync_directory(vault)
        return _file_receipt(vault, scope, intent, staged)
