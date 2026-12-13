"""Local, single-principal development sessions. No accounting authority."""
from collections import deque
from dataclasses import dataclass, field
from math import ceil
import os
from pathlib import Path
import secrets
from threading import Lock, RLock
import time
from uuid import uuid4

from app import auth_store, identity, snapshots
from app.candidate import Quarantine, exclusive, read_record, writer
from app.maintenance import lock, startup_pin

_HASH_SLOT = Lock()
_SECOND = 1_000_000_000
_ABSOLUTE = 8 * 3600


def _now():
    return time.monotonic_ns(), time.time_ns()


class Denied(Exception):
    """Uniform login and session refusal."""


class Retry(Denied):
    def __init__(self, seconds):
        self.seconds = seconds


class PasswordPolicy(Denied):
    """New passphrase rejected after successful reauthentication."""


@dataclass(frozen=True)
class Event:
    kind: str
    utc_ns: int
    correlation: str
    session_ref: str | None


@dataclass
class _Session:
    token: bytes = field(repr=False)
    reference: str
    user: str
    binding: str
    created: tuple[int, int]
    active: tuple[int, int]


class Authentication:
    """One client, one live session. All handles die on lock, close or replacement."""

    def __init__(self, database, *, idle_seconds=900):
        if type(idle_seconds) is not int or not 1 <= idle_seconds <= _ABSOLUTE:
            raise ValueError("Invalid idle duration.")
        self._idle = idle_seconds
        self._path = Path(database).absolute()
        self._pid = os.getpid()
        self._guard = RLock()
        self._events = deque(maxlen=128)
        self._session = None
        self._epoch = 0
        self._closed = False
        self._locked = False
        self._last_attempt = None
        try:
            self._pin = read_record(startup_pin(self._path))
            self._vault = Path(self._pin["custody"])
            with exclusive(self._path, self._vault) as args, writer(self._path) as conn:
                self._read(conn, args)
        except Exception:
            raise Quarantine("Restricted development installation unavailable.") from None

    def _read(self, conn, args):
        account, state = auth_store._current(conn, *args)
        if self._pid != os.getpid() or self._pin != read_record(startup_pin(self._path)):
            raise Quarantine("Installation changed.")
        return account, state

    def _emit(self, kind, correlation=None):
        ref = self._session.reference if self._session else None
        self._events.append(Event(kind, _now()[1], correlation or uuid4().hex, ref))

    def events(self):
        with self._guard:
            return tuple(self._events)

    def reject_recovery(self):
        with self._guard:
            self._emit("recovery.rejected")
            raise Denied()

    def _invalidate(self, reason):
        self._epoch += 1
        if self._session:
            self._emit(reason)
            if reason != "session.revoked":
                self._emit("session.revoked")
        self._session = None
        self._locked = reason in ("session.locked", "session.expired")

    def lock(self):
        with self._guard:
            self._invalidate("session.locked")

    def logout(self):
        with self._guard:
            self._invalidate("session.logout")

    def revoke(self):
        with self._guard:
            self._invalidate("session.revoked")

    def close(self):
        with self._guard:
            self._closed = True
            self._invalidate("session.logout")

    def _check(self, token, account):
        session = self._session
        if (not session or type(token) is not bytes or len(token) != 32
                or not secrets.compare_digest(token, session.token)):
            raise Denied()
        now = _now()
        age = [t - start for t, start in zip(now, session.created)]
        idle = [t - start for t, start in zip(now, session.active)]
        if (min(idle) < 0 or abs(age[0] - age[1]) > 2 * _SECOND
                or max(age) >= _ABSOLUTE * _SECOND or max(idle) >= self._idle * _SECOND):
            self._invalidate("session.expired")
            raise Denied()
        if session.binding != account.binding or session.user != account.user:
            self._invalidate("session.revoked")
            raise Denied()
        return now

    def validate(self, token, *, activity=False):
        """Resolve only the display name. Polls and background work never touch idle."""
        with self._guard:
            try:
                with exclusive(self._path, self._vault) as args, writer(self._path) as conn:
                    account, _ = self._read(conn, args)
                    now = self._check(token, account)
                    if activity is True:
                        self._session.active = now
                    return account.display
            except Denied:
                raise
            except Exception:
                self._invalidate("session.revoked")
                raise Denied() from None

    def _reserve(self, account, state):
        """Persist a failure *before* hashing. A crash cannot refund an attempt."""
        mono, wall = _now()
        count, stamp = state["failures"], state["attempted"]
        delay = 0 if count < 5 else min(300, 2 ** (count - 5))
        remaining = delay * _SECOND - (wall - stamp)
        target = self._vault / auth_store.STATE
        if wall < stamp:
            self._emit("clock.regression")
            snapshots.write_json(target, account.checkpoint(count, wall))
            stamp = wall
            remaining = delay * _SECOND
        if self._last_attempt and self._last_attempt[0] == stamp:
            remaining = max(remaining, delay * _SECOND - (mono - self._last_attempt[1]))
        if remaining > 0:
            if not self._last_attempt or self._last_attempt[0] != stamp:
                self._last_attempt = (stamp, mono - (wall - stamp))
            raise Retry(ceil(remaining / _SECOND))
        self._last_attempt = (wall, mono)
        reserved = account.checkpoint(min(14, count + 1), wall)
        snapshots.write_json(target, reserved)
        return reserved

    def login(self, username, password):
        return self._attempt(username, password, None, None)

    def queued_login(self):
        """Capture the submission epoch before dispatching work to another thread."""
        with self._guard:
            epoch = self._epoch
        return lambda username, password: self._attempt(username, password, None, None, epoch)

    def change_password(self, token, current, new):
        if type(token) is not bytes or type(new) is not str:
            raise Denied()
        self._attempt(None, current, token, new)

    def _attempt(self, username, password, token, new, submitted=None):
        changing = token is not None
        with self._guard:
            if (self._closed or (not changing and self._session)
                    or (submitted is not None and submitted != self._epoch)):
                raise Denied()
            epoch = self._epoch
        if not _HASH_SLOT.acquire(blocking=False):
            with self._guard:
                self._emit("attempt.throttled")
            raise Retry(1)
        try:
            with lock(self._vault / "verification.lock"):
                return self._prove(username, password, token, new, epoch)
        except Retry:
            with self._guard:
                self._emit("attempt.throttled")
            raise
        except PasswordPolicy:
            with self._guard:
                self._emit("password.rejected")
            raise
        except Exception as error:
            with self._guard:
                if not isinstance(error, Denied) and self._epoch == epoch:
                    self._invalidate("session.revoked")
                self._emit("password.failed" if changing else "login.failed")
            raise Denied() from None
        finally:
            _HASH_SLOT.release()

    def _prove(self, username, password, token, new, epoch):
        changing = token is not None
        with self._guard, exclusive(self._path, self._vault) as args, writer(self._path) as conn:
            if self._epoch != epoch:
                raise Denied()
            account, state = self._read(conn, args)
            if changing:
                self._check(token, account)
            reserved = self._reserve(account, state)

        # Single enrolled identity. Perform the same bounded Argon2 work even
        # for unknown names. Neither file maintenance nor SQLite is held here.
        try:
            known = changing or identity.login_key(username) == account.login
        except identity.IdentityError:
            known = False
        valid = identity.verify_password(password, account.verifier, revision=account.revision,
                                         expected_revision=account.revision)
        if not valid or not known:
            raise Denied()
        if changing:
            if new == password:
                raise PasswordPolicy()
            try:
                encoded = identity.hash_password(new)
            except identity.IdentityError:
                raise PasswordPolicy() from None

        with self._guard, exclusive(self._path, self._vault) as args:
            if self._epoch != epoch:
                raise Denied()
            with writer(self._path) as conn:
                latest, state = self._read(conn, args)
                if latest != account or state != reserved:
                    self._invalidate("session.revoked")
                    raise Denied()
                if changing:
                    self._check(token, account)
                    expected = auth_store._replace_password(conn, self._vault, account, encoded)
                else:
                    snapshots.write_json(self._vault / auth_store.STATE, account.checkpoint())
            if changing:
                auth_store._confirm_password(*args, expected)
                self._emit("password.changed")
                self._invalidate("session.revoked")
                return
            now = _now()
            self._epoch += 1
            self._session = _Session(secrets.token_bytes(32), uuid4().hex, account.user,
                                     account.binding, now, now)
            correlation = uuid4().hex
            self._emit("login.succeeded", correlation)
            self._emit("session.created", correlation)
            if self._locked:
                self._emit("session.unlocked", correlation)
            self._locked = False
            return self._session.token
