"""Disposable UI rehearsal only. Never enroll an existing database or import keys."""
from getpass import getpass
from pathlib import Path
import sys
import tempfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app import auth_store, candidate, enrollment


def create():
    if not sys.stdin.isatty():
        raise SystemExit("Use an interactive terminal.")
    password = getpass("Choose a disposable test passphrase (15+ characters): ")
    if password != getpass("Repeat the test passphrase: "):
        raise SystemExit("Passphrases differ.")
    root = Path(tempfile.mkdtemp(prefix="comptascf-rehearsal-")).resolve()
    vault = root / "custody"
    vault.mkdir(mode=0o700)
    path = root / "candidate.db"
    owner, operator = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    candidate.prepare(path, vault, origin="new", owner_key=owner.public_key().public_bytes_raw(),
                      operator_key=operator.public_key().public_bytes_raw())
    names = dict(login="Demo.1", display_name="Test SCF")
    challenge = enrollment.issue(path, vault, **names)
    enrollment.enroll(path, vault, **names, secret=challenge.secret, password=password,
                      owner_signature=owner.sign(challenge.request),
                      operator_signature=operator.sign(challenge.request))
    request = auth_store.upgrade_request(path, vault)
    auth_store.upgrade(path, vault, owner_signature=owner.sign(request),
                       operator_signature=operator.sign(request))
    return path


if __name__ == "__main__":
    print(create())
