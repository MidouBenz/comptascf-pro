"""Supervised first enrollment on an isolated candidate. No login or recovery grant."""
from contextlib import contextmanager
from dataclasses import dataclass, field
from hashlib import sha256
import os
import secrets
import time
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app.candidate import (Quarantine, canonical, digest, exclusive, read_record,
                           record, verify_binding, writer)
from app.identity import hash_password, login_key, validate_name
from app.snapshots import check_connection

_OPERATION = "v8-2B.2A/first-Administrator"


@dataclass(frozen=True)
class Challenge:
    request: bytes = field(repr=False)
    secret: bytes = field(repr=False)


@contextmanager
def _reserved(database, custody):
    with exclusive(database, custody) as (path, vault, hold), writer(path) as conn:
        anchor = verify_binding(conn, path, vault, hold)
        yield conn, vault, anchor


def _pending(conn, vault):
    if (conn.execute("SELECT enrollment FROM installation_state").fetchone()[0] != "pending"
            or any(os.path.lexists(vault / name) for name in ("intent.json", "receipt.json"))):
        raise Quarantine("Enrollment closed or awaiting reconciliation.")


def _binding(conn, anchor):
    history, backup = conn.execute("SELECT history_digest,backup_digest FROM installation_state").fetchone()
    return dict(operation=_OPERATION, anchor=digest(anchor), installation=anchor["installation"],
                lineage=anchor["lineage"], history=history, backup=backup)


def issue(database, custody, *, login, display_name):
    """Return exact bytes for independent signing and a separate one-time handoff."""
    key = login_key(login)
    validate_name(display_name)
    with _reserved(database, custody) as (conn, vault, anchor):
        _pending(conn, vault)
        if os.path.lexists(vault / "challenge.json"):
            raise Quarantine("Challenge already issued.")
        secret = secrets.token_bytes(32)
        issued = int(time.time())
        request = dict(_binding(conn, anchor), enrollment_id=uuid4().hex, login=login, login_key=key,
                       display_name=display_name, issued=issued, expires=issued + 900,
                       verifier=sha256(secret).hexdigest())
        record(vault / "challenge.json", request)
        return Challenge(canonical(request), secret)


def _authorize(conn, anchor, request, owner, operator):
    message = canonical(request)
    try:
        for name, proof in (("owner", owner), ("operator", operator)):
            key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(anchor[name]))
            key.verify(proof, message)
    except (InvalidSignature, ValueError, TypeError):
        raise Quarantine("Independent authorization required.") from None
    if (not _binding(conn, anchor).items() <= request.items()
            or request["login_key"] != login_key(request["login"])
            or UUID(hex=request["enrollment_id"], version=4).hex != request["enrollment_id"]):
        raise Quarantine("Mismatched enrollment request.")
    validate_name(request["display_name"])


def _check_time(request):
    if (type(request["issued"]) is not int or request["expires"] != request["issued"] + 900
            or not request["issued"] <= time.time() < request["expires"]):
        raise Quarantine("Invalid challenge time.")


def _seal(conn, request, user, encoded):
    conn.create_function("bootstrap_allowed", 0, lambda: 1)
    conn.execute("INSERT INTO users VALUES(?,?,?,?,'enrolled',1)",
                 (user, request["login"], request["login_key"], request["display_name"]))
    conn.execute("INSERT INTO credentials VALUES(?,?,1)", (user, encoded))
    conn.execute("INSERT INTO global_roles VALUES(?,'Administrator')", (user,))
    changed = conn.execute("""UPDATE installation_state SET enrollment='sealed',
        consumed_id=?,first_user_id=? WHERE enrollment='pending' AND consumed_id IS NULL""",
        (request["enrollment_id"], user))
    if changed.rowcount != 1:
        raise Quarantine("Enrollment conflict.")
    check_connection(conn)


def enroll(database, custody, *, login, display_name, password, secret,
           owner_signature, operator_signature):
    """Reserve the one operation externally before committing the complete grant."""
    with exclusive(database, custody) as (path, vault, hold):
        with writer(path) as conn:
            anchor = verify_binding(conn, path, vault, hold)
            _pending(conn, vault)
            request = read_record(vault / "challenge.json")
            _authorize(conn, anchor, request, owner_signature, operator_signature)
            _check_time(request)
            if (login != request["login"] or display_name != request["display_name"]
                    or type(secret) is not bytes or len(secret) != 32
                    or not secrets.compare_digest(sha256(secret).hexdigest(), request["verifier"])):
                raise Quarantine("Invalid enrollment.")
            encoded = hash_password(password)
            user = uuid4().hex
            record(vault / "intent.json", dict(request=digest(request), user=user,
                                               owner=owner_signature.hex(), operator=operator_signature.hex()))
            _seal(conn, request, user, encoded)
            _check_time(request)
        # Hold both locks across commit and the separate durable receipt.
        with writer(path) as conn:
            return _acknowledge(conn, vault, verify_binding(conn, path, vault, hold))


def reconcile(database, custody):
    """Acknowledge a matching durable commit only. No retry or mutation of identity."""
    with _reserved(database, custody) as (conn, vault, anchor):
        return _acknowledge(conn, vault, anchor)


def _acknowledge(conn, vault, anchor, *, require_receipt=False):
    request = read_record(vault / "challenge.json")
    intent = read_record(vault / "intent.json")
    _authorize(conn, anchor, request, bytes.fromhex(intent["owner"]), bytes.fromhex(intent["operator"]))
    row = conn.execute("""SELECT consumed_id,user_id,login,display_name FROM installation_state
        JOIN users ON user_id=first_user_id WHERE enrollment='sealed'""").fetchone()
    if (intent["request"] != digest(request) or
            row != (request["enrollment_id"], intent["user"], request["login"], request["display_name"])):
        raise Quarantine("Unresolved enrollment. Preserve all evidence.")
    receipt = dict(intent=digest(intent), consumed=row[0], user=row[1])
    destination = vault / "receipt.json"
    if require_receipt or os.path.lexists(destination):
        if read_record(destination) != receipt:
            raise Quarantine("Inconsistent receipt.")
    else:
        record(destination, receipt)
    return row[1]
