"""Supervised SCFB → SCFC conversion and fail-closed security publication."""
from contextlib import closing
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app import candidate, migrate, snapshots
from app.candidate import Quarantine, canonical, digest, exclusive, read_record, record, writer
from app.candidate_schema import AUTH_REVISION, JOURNAL, TABLES, digest_rows, revision, statements
from app.maintenance import present, startup_pin
from app.rbac_schema import EXTRA, RBAC

APPROVAL = "authorization.json"


def security_digest(conn):
    if revision(conn) == JOURNAL:
        return digest_rows(conn, TABLES + EXTRA + ("generation", "operations", "audit_links"))
    return digest_rows(conn, TABLES + EXTRA if revision(conn) == RBAC else TABLES)


def signatures(anchor, message, proofs):
    for name, proof in proofs.items():
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(anchor[name])).verify(proof, message)
        except Exception:
            raise Quarantine("Invalid custody authorization.") from None


def _request(conn, path, vault, hold):
    from app import auth_store
    if revision(conn) != AUTH_REVISION or present(vault / APPROVAL):
        raise Quarantine("Sealed authentication revision required.")
    account, _ = auth_store._current(conn, path, vault, hold)
    return dict(operation="v8-2B.2C/rehearsal", predecessor=account.binding,
                anchor=digest(read_record(vault / "installation.json")), first=account.user,
                authentication=digest(read_record(vault / auth_store.APPROVAL)))


def upgrade_request(database, custody):
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        return canonical(_request(conn, *args))


def verify(anchor, approval, authentication, first):
    request = approval["request"]
    if (request["operation"] != "v8-2B.2C/rehearsal" or request["anchor"] != digest(anchor)
            or request["first"] != first or request["authentication"] != authentication):
        raise Quarantine("Invalid authorization predecessor.")
    signatures(anchor, canonical(request), {k: bytes.fromhex(approval[k]) for k in ("owner", "operator")})


def _install(conn, first):
    previous = {sql.split()[2]: sql for sql in statements(AUTH_REVISION)}
    for sql in statements(RBAC):
        name = sql.split()[2]
        if name in previous:
            if previous[name] == sql:
                continue
            conn.execute(f'DROP TRIGGER "{name}"')
        conn.execute(sql)
    _insert(conn, "principals", first, first)
    conn.execute(f"PRAGMA application_id={RBAC}")


def upgrade(database, custody, *, owner_signature, operator_signature):
    from app import auth_store
    with exclusive(database, custody) as args:
        path, vault, hold = args
        with writer(path) as conn:
            request = _request(conn, *args)
            state = read_record(vault / auth_store.STATE)
            approval = dict(request=request, owner=owner_signature.hex(), operator=operator_signature.hex())
            verify(read_record(vault / "installation.json"), approval, request["authentication"], request["first"])
            backup = snapshots.create_snapshot(path, hold.parent, "manual")
            with closing(migrate._connect(backup.path, "ro")) as copy:
                if candidate._image(copy) != candidate._image(conn):
                    raise Quarantine("Invalid predecessor backup.")
            before = security_digest(conn)
            record(vault / APPROVAL, approval)
            snapshots.write_json(startup_pin(path), dict(custody=str(vault), approval=request["authentication"],
                                                         authorization=digest(approval)))
            _install(conn, request["first"])
            if digest_rows(conn, TABLES) != before:
                raise Quarantine("Changed predecessor.")
            expected = _pending(conn, vault)
        _confirm(args, expected, {}, state["failures"], state["attempted"])
        return backup


def _pending(conn, vault):
    from app import auth_store
    snapshots.check_connection(conn)
    expected = security_digest(conn)
    snapshots.write_json(vault / auth_store.STATE, dict(pending=expected))
    return expected


def _confirm(args, expected, buckets, failures=0, attempted=0):
    from app import auth_store
    path, vault, hold = args
    with writer(path) as conn:
        account = auth_store._account(conn, path, vault, hold)
        if (read_record(vault / auth_store.STATE) != dict(pending=expected)
                or security_digest(conn) != expected):
            raise Quarantine("Security change needs reconciliation.")
        snapshots.write_json(vault / auth_store.STATE, dict(binding=account.binding, buckets=buckets,
                                                            failures=failures, attempted=attempted))


def _write(conn, table, action, key, sql, values):
    conn.create_function("administration", 3, lambda *args: args == (table, action, key))
    try:
        if conn.execute(sql, values).rowcount != 1:
            raise Quarantine("Security write conflict.")
    finally:
        conn.create_function("administration", 3, None)


def _insert(conn, table, *values):
    placeholders = ",".join("?" for _ in values)
    _write(conn, table, "INSERT", values[0], f"INSERT INTO {table} VALUES({placeholders})", values)
