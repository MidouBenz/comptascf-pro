"""Explicit sealed 2A → 2B revision and matched external security state."""
from contextlib import closing
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app import candidate, enrollment, migrate, snapshots
from app.candidate import Quarantine, canonical, digest, exclusive, read_record, record, writer
from app.candidate_schema import AUTH_REVISION, TABLES, digest_rows, revision, statements
from app.maintenance import check_startup, present, regular, startup_pin

APPROVAL = "authentication.json"
STATE = "checkpoint.json"


def _enrolled(conn, path, vault, hold):
    check_startup(hold.parent)
    anchor = candidate.verify_binding(conn, path, vault, hold)
    enrollment._acknowledge(conn, vault, anchor, require_receipt=True)
    return anchor


def _request(conn, path, vault, hold):
    anchor = _enrolled(conn, path, vault, hold)
    pin = startup_pin(path)
    if (revision(conn) or present(vault / APPROVAL) or present(vault / STATE)
            or (present(pin) and read_record(pin) != {"custody": str(vault)})):
        raise Quarantine("Expected an unrevised, sealed 2A candidate.")
    return anchor, dict(operation="v8-2B.2B/authentication", anchor=digest(anchor),
                        receipt=digest(read_record(vault / "receipt.json")),
                        initial=digest_rows(conn, TABLES))


def upgrade_request(database, custody):
    """Have the two original custodians verify provenance and sign these exact bytes."""
    with exclusive(database, custody) as args, writer(args[0]) as conn:
        return canonical(_request(conn, *args)[1])


def _verify(anchor, approval):
    request = approval["request"]
    if request["operation"] != "v8-2B.2B/authentication" or request["anchor"] != digest(anchor):
        raise Quarantine("Wrong authentication revision.")
    for role in ("owner", "operator"):
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(anchor[role]))
        try:
            key.verify(bytes.fromhex(approval[role]), canonical(request))
        except (InvalidSignature, ValueError):
            raise Quarantine("Independent approval required.") from None


def upgrade(database, custody, *, owner_signature, operator_signature):
    """One-time maintenance only. Return the retained, verified 2A snapshot."""
    with exclusive(database, custody) as (path, vault, hold):
        with writer(path) as conn:
            anchor, request = _request(conn, path, vault, hold)
            approval = dict(request=request, owner=owner_signature.hex(), operator=operator_signature.hex())
            _verify(anchor, approval)
            backup = snapshots.create_snapshot(path, hold.parent, "manual")
            with closing(migrate._connect(backup.path, "ro")) as copy:
                if candidate._image(copy) != candidate._image(conn):
                    raise Quarantine("Pre-revision copy differs.")
            # No retry after this point. The approval also prevents a second
            # conversion from an in-place rewind of the pre-revision image.
            record(vault / APPROVAL, approval)
            snapshots.write_json(startup_pin(path), dict(custody=str(vault), approval=digest(approval)))
        with closing(migrate._connect(path, "rw")) as conn:
            if conn.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                raise Quarantine("Close other clients before revision.")
        with writer(path) as conn:
            if (_enrolled(conn, path, vault, hold) != anchor or revision(conn)
                    or digest_rows(conn, TABLES) != request["initial"]):
                raise Quarantine("Candidate changed during revision.")
            conn.execute("DROP TRIGGER candidate_credentials_update")
            conn.execute(next(sql for sql in statements(AUTH_REVISION)
                              if sql.startswith("CREATE TRIGGER candidate_credentials_update ")))
            conn.execute(f"PRAGMA application_id={AUTH_REVISION}")
            snapshots.check_connection(conn)
        with writer(path) as conn:
            account = _account(conn, path, vault, hold)
            if digest_rows(conn, TABLES) != request["initial"]:
                raise Quarantine("Revised identities differ.")
            record(vault / STATE, account.checkpoint())
        return backup


@dataclass(frozen=True)
class _Account:
    binding: str
    user: str
    login: str
    display: str
    authorization: int
    revision: int
    verifier: str = field(repr=False)

    def checkpoint(self, failures=0, attempted=0):
        return dict(binding=self.binding, failures=failures, attempted=attempted)


def _account(conn, path, vault, hold):
    anchor = _enrolled(conn, path, vault, hold)
    approval = read_record(vault / APPROVAL)
    _verify(anchor, approval)
    if (revision(conn) != AUTH_REVISION
            or conn.execute("PRAGMA journal_mode").fetchone() != ("delete",)
            or read_record(startup_pin(path)) != dict(custody=str(vault), approval=digest(approval))
            or approval["request"]["receipt"] != digest(read_record(vault / "receipt.json"))):
        raise Quarantine("Inconsistent authentication state.")
    # Reject even an in-place copy with a different last-write time. This
    # supplementary signal cannot detect coordinated file/timestamp rollback.
    binding = digest([digest(approval), digest_rows(conn, TABLES), regular(path).st_mtime_ns])
    row = conn.execute("""SELECT user_id,login_key,display_name,authorization_revision,
        credential_revision,verifier FROM users JOIN credentials USING(user_id)
        WHERE status='enrolled'""").fetchone()
    return _Account(binding, *row)


def _current(conn, path, vault, hold):
    account = _account(conn, path, vault, hold)
    state = read_record(vault / STATE)
    count, attempted = state["failures"], state["attempted"]
    if (type(count) is not int or not 0 <= count <= 14 or type(attempted) is not int
            or not 0 <= attempted < 2**63 or bool(count) != bool(attempted)
            or state != account.checkpoint(count, attempted)):
        raise Quarantine("Security checkpoint mismatch.")
    return account, state


def _replace_password(conn, vault, account, encoded):
    """Caller holds the exclusive locks and has revalidated in this transaction."""
    conn.create_function("credential_change", 3, lambda user, rev, value:
                         (user, rev, value) == (account.user, account.revision, encoded))
    updated = conn.execute("""UPDATE credentials SET verifier=?, credential_revision=credential_revision+1
        WHERE user_id=? AND credential_revision=? AND verifier=?""",
        (encoded, account.user, account.revision, account.verifier))
    if updated.rowcount != 1:
        raise Quarantine("Credential conflict.")
    snapshots.check_connection(conn)
    expected = digest_rows(conn, TABLES)
    # Fail closed across the SQLite commit and the external publication.
    snapshots.write_json(vault / STATE, dict(pending=expected))
    return expected


def _confirm_password(path, vault, hold, expected):
    with writer(path) as conn:
        account = _account(conn, path, vault, hold)
        if (read_record(vault / STATE) != dict(pending=expected)
                or digest_rows(conn, TABLES) != expected):
            raise Quarantine("Password change needs reconciliation.")
        snapshots.write_json(vault / STATE, account.checkpoint())
