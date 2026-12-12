"""Candidate-only identity and credential primitives. No session authority."""

import base64
import re
import unicodedata as ud

from argon2 import PasswordHasher, Type
from argon2.exceptions import HashingError, VerificationError, VerifyMismatchError


class IdentityError(ValueError):
    pass


def _visible(value):
    if (ud.unidata_version != "15.0.0" or type(value) is not str or not 1 <= len(value) <= 128
            or value != value.strip() or any(ud.category(c)[0] == "C" or c in "\u2028\u2029"
                                              for c in value)):
        raise IdentityError("Invalid identity or unsupported Unicode version.")


def login_key(login):
    _visible(login)
    key = ud.normalize("NFKC", ud.normalize("NFKC", login).casefold())
    key = "".join(str(ud.decimal(c)) if c.isdecimal() else c for c in key)
    # Keep this candidate to Latin and Arabic letters, decimal digits and separators.
    # Exclude invisible marks, tatweel, bidi controls and mixed-script lookalikes.
    scripts = set()
    for c in key:
        if c in ".-_" or c.isdecimal():
            continue
        script = ud.name(c, "").split(" ")[0]
        if not c.isalpha() or script not in ("LATIN", "ARABIC") or c == "ـ":
            raise IdentityError("Invalid login.")
        scripts.add(script)
    if len(scripts) != 1 or len(key) > 128 or not key[0].isalnum() or not key[-1].isalnum():
        raise IdentityError("Invalid login.")
    return key


def validate_name(name):
    _visible(name)
    if not any(c.isalpha() for c in name):
        raise IdentityError("Invalid display name.")


_HASHER = PasswordHasher(memory_cost=65536, time_cost=3, parallelism=1,
                         salt_len=16, hash_len=32, type=Type.ID)
# Explicitly bounded PHC profiles. Two passes are read-only for upgrade detection.
_PHC = re.compile(r"\$argon2id\$v=19\$m=65536,t=[23],p=1\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})")
_COMMON = frozenset((
    "123456789012345", "1234567890123456", "passwordpassword", "password12345678",
    "qwertyuiopasdfgh", "motdepasse123456", "correct horse battery staple",
    "comptascfpro12345",
))


def _password_bytes(password):
    if type(password) is not str or len(password) > 4096:
        raise IdentityError("Expected a password of at most 4096 UTF-8 bytes.")
    try:
        data = password.encode("utf-8")
    except UnicodeError:
        raise IdentityError("Invalid password encoding.") from None
    if len(data) > 4096:
        raise IdentityError("Password exceeds 4096 UTF-8 bytes.")
    return data


def hash_password(password):
    data = _password_bytes(password)
    if len(password) < 15:
        raise IdentityError("Use at least 15 characters.")
    if password in _COMMON or len(set(password)) == 1:
        raise IdentityError("Choose a less common passphrase.")
    try:
        return _HASHER.hash(data)
    except HashingError:
        raise IdentityError("Credential creation failed.") from None


def needs_rehash(encoded):
    match = _PHC.fullmatch(encoded) if type(encoded) is str and len(encoded) <= 128 else None
    if not match or any(base64.b64encode(base64.b64decode(part + "==")).decode().rstrip("=") != part
                        for part in match.groups()):
        raise IdentityError("Invalid or unsupported credential format.")
    return _HASHER.check_needs_rehash(encoded)


def verify_password(password, encoded, *, revision, expected_revision):
    """Verify a specific credential snapshot. Callers must recheck before use."""
    if (type(revision) is not int or type(expected_revision) is not int
            or not 0 < revision < 2**63 or revision != expected_revision):
        return False
    needs_rehash(encoded)
    data = _password_bytes(password)
    try:
        return _HASHER.verify(encoded, data)
    except VerifyMismatchError:
        return False
    except VerificationError:
        raise IdentityError("Credential verification failed.") from None
