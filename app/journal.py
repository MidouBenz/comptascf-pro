"""Explicit conversion and write protocol. All callers hold candidate.exclusive."""
from contextlib import closing, contextmanager
import json
import os

from app import (auth_store, candidate, candidate_schema as schema, event_format as fmt,
                 journal_schema, journal_store as store, migrate, rbac_store, snapshots)
from app.candidate import canonical, digest, exclusive, read_record, record, writer
from app.maintenance import present, startup_pin
from app.rbac_schema import RBAC


class Pending(candidate.Quarantine):
    """No automatic retry. Check the authoritative transaction and custody state."""


def _request(conn, path, vault, hold):
    fmt.check(schema.revision(conn) == RBAC and not present(vault / store.APPROVAL))
    account, _ = auth_store._current(conn, path, vault, hold)
    cutoff = schema.cutoff(conn)
    challenge = vault / "generation.json"
    if not present(challenge):
        record(challenge, {"id": fmt.uid()})
    generation = read_record(challenge)["id"]
    fmt.check(fmt.valid_id(generation))
    return dict(operation="v8-2B.3/SCFD", generation=generation, predecessor=account.binding,
                authorization=digest(read_record(vault / rbac_store.APPROVAL)),
                installation=digest(read_record(vault / "installation.json")),
                history=schema.history_digest(conn), cutoff=cutoff,
                audit=journal_schema.boundary_digest(conn, cutoff))


def upgrade_request(database, custody):
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        return canonical(_request(conn, *args))


def verify_approval(conn, vault, pin, anchor):
    approval = read_record(vault / store.APPROVAL)
    request = approval["request"]
    rbac_store.signatures(anchor, canonical(request),
                          {k: bytes.fromhex(approval[k]) for k in ("owner", "operator")})
    fmt.check(request["operation"] == "v8-2B.3/SCFD" and request["installation"] == digest(anchor)
              and request["authorization"] == pin["authorization"]
              and conn.execute("""SELECT g.id,g.approval,g.audit_digest,i.audit_cutoff,i.history_digest
                  FROM generation g CROSS JOIN installation_state i""").fetchone() ==
              (request["generation"], digest(approval), request["audit"], request["cutoff"], request["history"]))
    pin["journal"] = digest(approval)


def _backup(conn, path, vault):
    # The ordinary backup/export API remains frozen. Only the two-signature
    # transition can retain this image in the pre-existing private vault.
    target = vault / (fmt.uid() + ".scfc.bak")
    with snapshots.temporary(vault) as part:
        with closing(migrate._connect(path, "ro")) as src, closing(migrate._connect(part, "rw")) as dest:
            src.backup(dest)
        with closing(migrate._connect(part, "ro")) as copy:
            snapshots.check_connection(copy)
            fmt.check(candidate._image(copy) == candidate._image(conn))
        with part.open("r+b") as file:
            os.fsync(file.fileno())
        image = snapshots.Snapshot(target, snapshots.utc(), "manual", part.stat().st_size,
                                   snapshots.checksum(part), 8)
        record(snapshots.manifest(target), image.metadata())
        snapshots.publish(part, target)
        snapshots.sync_directory(vault)
        fmt.check(snapshots.verify(target) == image)
        return image


def _install(conn, approval):
    old = {sql.split()[2]: sql for sql in schema.statements(RBAC)}
    for sql in schema.statements(schema.JOURNAL):
        name = sql.split()[2]
        if name in old:
            if old[name] == sql:
                continue
            fmt.check(name.startswith("candidate_") and sql.startswith("CREATE TRIGGER"))
            conn.execute(f'DROP TRIGGER "{name}"')
        conn.execute(sql)
    request = approval["request"]
    row = request["generation"], request["audit"], digest(approval)
    conn.create_function("journal_install", 3, lambda *values: values == row)
    try:
        conn.execute("INSERT INTO generation VALUES(1,?,?,?)", row)
    finally:
        conn.create_function("journal_install", 3, None)
    conn.execute(f"PRAGMA application_id={schema.JOURNAL}")


def upgrade(database, custody, *, owner_signature, operator_signature):
    with exclusive(database, custody) as args:
        path, vault, hold = args
        with writer(path) as conn:
            request = _request(conn, *args)
            anchor = read_record(vault / "installation.json")
            rbac_store.signatures(anchor, canonical(request), dict(owner=owner_signature, operator=operator_signature))
            approval = dict(request=request, owner=owner_signature.hex(), operator=operator_signature.hex())
            state = read_record(vault / auth_store.STATE)
            scope = anchor["installation"], anchor["lineage"], request["generation"]
            original = journal_schema.security(conn)
            record(vault / store.APPROVAL, approval)
            store._initialize(vault, approval)
            intent = store._append(vault, scope, "migration.scfd", "intent", source="custody",
                                   params=dict(before=request["predecessor"], proof=digest(approval)))
            backup = _backup(conn, path, vault)
            store._append(vault, scope, "backup.predecessor", "verified", source="custody",
                          correlation=intent["correlation"], params=dict(parent=intent["operation"],
                                                                        artifact=backup.sha256))
            first, consumed = conn.execute("SELECT first_user_id,consumed_id FROM installation_state").fetchone()
            store._append(vault, scope, "enrollment.first", "verified", source="custody",
                          params=dict(target=first, request=consumed, proof=digest(read_record(vault / "receipt.json"))))
            snapshots.write_json(startup_pin(path), dict(read_record(startup_pin(path)), journal=digest(approval)))
            _install(conn, approval)
            fmt.check(original == journal_schema.security(conn) and schema.history_digest(conn) == request["history"])
            header = _header(conn, intent, dict(artifact=backup.sha256, cutoff=request["cutoff"]))
            expected = rbac_store._pending(conn, vault)
        _publish(args, state, expected, header)
        return backup


def _header(conn, intent, details):
    scope = journal_schema.scope(conn)
    params = dict(intent["params"], **details, history=schema.history_digest(conn),
                  security=journal_schema.security(conn))
    prior = fmt.chain(conn, scope, "operations")
    header = fmt.make(scope, "operations", prior, intent["kind"], "committed",
                      **store._reference(intent), params=params)
    store._match(intent, header)
    fmt.insert(conn, header)
    return header


def _publish(args, state, expected, header):
    rbac_store._confirm(args, expected, state["buckets"], state["failures"], state["attempted"])
    scope = tuple(header[k] for k in ("installation", "lineage", "generation"))
    store._ack(args[1], scope, header)


def _administrative(conn, request):
    body = json.loads(conn.execute("SELECT body FROM proposals WHERE request_id=?", (request,)).fetchone()[0])
    target = body["change"]["target"]
    decisions = conn.execute("""SELECT outcome,reviewer,evidence FROM decisions
        WHERE request_id=? ORDER BY rowid""", (request,)).fetchall()
    data = dict(proof=digest([digest(body), decisions]), requester=body["requester"], target=target,
                action=body["change"]["action"])
    for _, reviewer, _ in decisions:
        if reviewer:
            data["reviewer"] = reviewer
    row = conn.execute("""SELECT authorization_revision,credential_revision FROM users
        JOIN credentials USING(user_id) WHERE user_id=?""", (target,)).fetchone()
    if row:
        data.update(target_revision=row[0], target_credential=row[1])
    membership = conn.execute("SELECT revision FROM memberships WHERE user_id=? AND company_id=?",
                              (target, body["change"]["company"])).fetchone()
    if body["change"]["company"] is not None:
        data["target_company"] = body["change"]["company"]
    if membership:
        data["membership_revision"] = membership[0]
    return data


@contextmanager
def mutation(args, conn, state, kind, *, actor=None, session=None, request=None, company=None, years=()):
    """An inner scope of candidate.writer. Explicit commit separates rollback from uncertainty."""
    fmt.check(kind in fmt.WRITES and schema.revision(conn) == schema.JOURNAL and conn.in_transaction)
    scope, vault = journal_schema.scope(conn), args[1]
    params = dict(before=state["binding"])
    if request:
        params["request"] = request
    if actor:
        params.update(credential=actor.revision, authorization=actor.authorization)
    intent = store._append(vault, scope, kind, "intent", actor=actor.user if actor else None,
                           source="session" if actor else "custody", session=session, company=company,
                           years=years, params=params)
    details = {}
    try:
        yield intent, details
        if kind in fmt.ADMIN:
            details.update(_administrative(conn, request))
        if kind == "password.changed":
            details.update(target_credential=actor.revision+1)
        header = _header(conn, intent, details)
        # Re-read both chains while rollback is still possible.
        operations, _, pending, _ = store.verified(conn, vault, allow_pending=True)
        fmt.check(operations[-1] == header and pending == intent)
        expected = rbac_store._pending(conn, vault)
    except BaseException as error:
        from app.authentication import Denied
        conn.rollback()
        denied = isinstance(error, (Denied, ValueError, TypeError)) and not isinstance(error, candidate.Quarantine)
        store._append(vault, scope, kind, "denied" if denied else "failed", **store._reference(intent),
                      params=dict(reason="refused" if denied else "rollback"))
        raise
    try:
        conn.commit()
    except Exception:
        try:
            store._append(vault, scope, kind, "uncertain", **store._reference(intent),
                          params=dict(reason="interrupted"))
        finally:
            raise Pending("Uncertain commit. Do not retry.") from None
    try:
        _publish(args, state, expected, header)
    except Exception:
        raise Pending("Commit requires reconciliation. Do not retry.") from None
