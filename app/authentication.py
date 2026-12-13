"""Local, restricted development sessions. No accounting authority."""
from collections import deque
from dataclasses import dataclass, field
from math import ceil
import os
from pathlib import Path
import secrets
from threading import Lock, RLock
import time
from uuid import uuid4

from app import auth_store, identity, snapshots, journal, journal_schema, journal_store
from app.candidate import Quarantine, digest, exclusive, read_record, writer
from app.maintenance import lock, startup_pin

_HASH_SLOT = Lock()
_SECOND = 1_000_000_000
_ABSOLUTE = 8 * 3600


def _now():
    return time.monotonic_ns(), time.time_ns()


class Denied(Exception):
    """Uniform login and session refusal."""


class PendingEvidence(Denied):
    """The result is withheld. A write may have committed. Never resubmit."""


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
        self._proof = None
        self._session = None
        self._epoch = 0
        self._closed = False
        self._locked = False
        self._last_attempt = None
        self._journal = None
        self.evidence_incident = False
        self.pending_evidence = False
        try:
            self._pin = read_record(startup_pin(self._path))
            self._vault = Path(self._pin["custody"])
            with exclusive(self._path, self._vault) as args, writer(self._path) as conn:
                self._read(conn, args)
                if "journal" in self._pin:
                    self._journal = journal_schema.scope(conn)
        except Exception:
            raise Quarantine("Restricted development installation unavailable.") from None

    def _read(self, conn, args, login=None):
        user = self._session.user if self._session else None
        try:
            account, state = auth_store._current(conn, *args, user=user, login=login)
        except journal_store.Unresolved:
            self.pending_evidence = True
            raise
        if self._pid != os.getpid() or self._pin != read_record(startup_pin(self._path)):
            raise Quarantine("Installation changed.")
        return account, state

    def _emit(self, kind, correlation=None, *, mandatory=False, unverified=False, attempted=None):
        ref = self._session.reference if self._session else None
        correlation = correlation or uuid4().hex
        self._events.append(Event(kind, _now()[1], correlation, ref))
        if not self._journal or kind == "password.changed" or kind.startswith("administration."):
            return  # covered by the transactional protocol on SCFD
        rejected = kind.endswith((".denied", ".failed", ".rejected", ".stale", ".throttled"))
        # Invalid capabilities and login claims never borrow an active user's identity.
        verified = ref and not unverified and kind not in ("session.stale", "attempt.throttled", "login.failed",
                                         "recovery.rejected", "clock.regression")
        params = {}
        if rejected:
            params["reason"] = ("throttle" if kind == "attempt.throttled" else
                                "unverified" if kind == "login.failed" else "refused")
        if attempted:
            params["attempted"] = attempted
        if kind == "session.created":
            params["idle"] = self._idle
        try:
            if self.evidence_incident:
                journal_store._append(self._vault, self._journal, "evidence.gap", "observed",
                                      params=dict(reason="unavailable"))
                self.evidence_incident = False
            journal_store._append(self._vault, self._journal, kind, "denied" if rejected else "observed",
                                  correlation=correlation, session=ref if verified else None,
                                  actor=self._session.user if verified else None, params=params,
                                  source="session" if verified else "unverified" if rejected else "system")
        except Exception:
            self.evidence_incident = True
            if mandatory:
                raise Quarantine("Operational evidence unavailable.") from None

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
        self._proof = None
        self._session = None
        self._locked = reason in ("session.locked", "session.automatic", "session.expired")

    def lock(self, *, automatic=False):
        with self._guard:
            self._invalidate("session.automatic" if automatic else "session.locked")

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

    def _binding(self, account):
        if account.buckets is None:
            return account.binding
        return digest([self._pin, account.user, account.authorization, account.revision, account.enabled])

    def _check(self, token, account):
        session = self._session
        if (not session or type(token) is not bytes or len(token) != 32
                or not secrets.compare_digest(token, session.token)):
            self._emit("session.stale")
            raise Denied()
        now = _now()
        age = [t - start for t, start in zip(now, session.created)]
        idle = [t - start for t, start in zip(now, session.active)]
        if (min(idle) < 0 or abs(age[0] - age[1]) > 2 * _SECOND
                or max(age) >= _ABSOLUTE * _SECOND or max(idle) >= self._idle * _SECOND):
            self._invalidate("session.expired")
            raise Denied()
        if not account.enabled or session.binding != self._binding(account) or session.user != account.user:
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
        personal, when = (account.buckets or {}).get(account.subject, (0, 0))
        target = self._vault / auth_store.STATE
        if wall < max(stamp, when):
            self._emit("clock.regression")
            stamp = wall if count else 0
            rebased = account.checkpoint(count, stamp)
            if personal:
                when = wall
                rebased["buckets"][account.subject] = [personal, when]
            snapshots.write_json(target, rebased)

        def delay(failures):
            return 0 if failures < 5 else min(300, 2 ** (failures - 5))

        # A successful login may clear installation backoff, never another
        # principal's counter. Enforce the later deadline independently.
        wait, stamp = max(((delay(count), stamp), (delay(personal), when)),
                          key=lambda pair: pair[1] + pair[0] * _SECOND)
        remaining = wait * _SECOND - (wall - stamp)
        if self._last_attempt and self._last_attempt[0] == stamp:
            remaining = max(remaining, wait * _SECOND - (mono - self._last_attempt[1]))
        if remaining > 0:
            if not self._last_attempt or self._last_attempt[0] != stamp:
                self._last_attempt = (stamp, mono - (wall - stamp))
            raise Retry(ceil(remaining / _SECOND))
        self._last_attempt = (wall, mono)
        reserved = account.checkpoint(min(14, count + 1), wall)
        if account.buckets is not None:
            reserved["buckets"][account.subject] = [min(14, personal + 1), wall]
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

    def step_up(self, token, password, intent):
        if type(token) is not bytes or type(intent) is not bytes or not 1 <= len(intent) <= 8192:
            raise Denied()
        return self._attempt(None, password, token, None, intent=intent)

    def _consume(self, proof, intent):
        # Called only after fresh session validation under this client's lock.
        stored, self._proof = self._proof, None
        if not stored or type(proof) is not bytes or len(proof) != 32:
            raise Denied()
        secret, reference, purpose, issued = stored
        age = [t - start for t, start in zip(_now(), issued)]
        if (reference != self._session.reference or not secrets.compare_digest(proof, secret)
                or purpose != intent or min(age) < 0 or max(age) >= 60 * _SECOND):
            raise Denied()

    def _attempt(self, username, password, token, new, submitted=None, intent=None):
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
                return self._prove(username, password, token, new, epoch, intent)
        except Retry:
            with self._guard:
                self._emit("attempt.throttled")
            raise
        except journal.Pending:
            with self._guard:
                self.pending_evidence = True
                self._invalidate("session.revoked")
            raise PendingEvidence() from None
        except PasswordPolicy:
            with self._guard:
                self._emit("password.rejected")
            raise
        except Exception as error:
            with self._guard:
                if not isinstance(error, Denied) and (self._epoch == epoch or self._journal):
                    self._invalidate("session.revoked")
                stale = bool(self._events and self._events[-1].kind == "session.stale")
                if intent is not None:
                    self._emit("step_up.denied", unverified=stale)
                elif not self.evidence_incident:
                    self._emit("password.failed" if changing else "login.failed", unverified=stale)
            raise Denied() from None
        finally:
            _HASH_SLOT.release()

    def _prove(self, username, password, token, new, epoch, intent):
        changing = token is not None and intent is None
        try:
            key = identity.login_key(username) if token is None else None
        except identity.IdentityError:
            key = None
        with self._guard, exclusive(self._path, self._vault) as args, writer(self._path) as conn:
            if self._epoch != epoch:
                raise Denied()
            account, state = self._read(conn, args, key)
            if token is not None:
                self._check(token, account)
                self._proof = None
            reserved = self._reserve(account, state)

        # Unknown and disabled names still incur the bounded current KDF.
        known = account.enabled and (token is not None or key == account.login)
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
                latest, state = self._read(conn, args, key)
                if latest.binding != account.binding or latest.user != account.user or state != reserved:
                    self._invalidate("session.revoked")
                    raise Denied()
                if token is not None:
                    self._check(token, latest)
                if changing and self._journal:
                    with journal.mutation(args, conn, account.checkpoint(), "password.changed",
                                          actor=latest, session=self._session.reference):
                        auth_store._replace_password(conn, self._vault, latest, encoded)
                        self._check(token, latest)
                elif changing:
                    expected = auth_store._replace_password(conn, self._vault, account, encoded)
                else:
                    snapshots.write_json(self._vault / auth_store.STATE, account.checkpoint())
            if intent is not None:
                secret = secrets.token_bytes(32)
                self._proof = (secret, self._session.reference, intent, _now())
                self._emit("step_up.succeeded", mandatory=True)
                return secret
            if changing:
                if not self._journal:
                    auth_store._confirm_password(*args, expected, account.checkpoint().get("buckets"))
                self._emit("password.changed")
                self._invalidate("session.revoked")
                return
            now = _now()
            self._epoch += 1
            self._session = _Session(secrets.token_bytes(32), uuid4().hex, account.user,
                                     self._binding(account), now, now)
            correlation = uuid4().hex
            self._emit("login.succeeded", correlation, mandatory=True)
            self._emit("session.created", correlation, mandatory=True)
            if self._locked:
                self._emit("session.unlocked", correlation, mandatory=True)
            self._locked = False
            return self._session.token
