"""Narrow, two-person security changes on disposable SCFC installations."""
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
from pathlib import Path
import secrets
import time
from uuid import UUID, uuid4

from app import auth_store, identity, rbac_store, journal, journal_schema, journal_store
from app.authentication import Denied, PendingEvidence, _HASH_SLOT
from app.authorization import Authorization, administrator, require
from app.candidate import Quarantine, canonical, digest, exclusive, read_record, writer
from app.candidate_schema import JOURNAL, revision
from app.context import identifier
from app.maintenance import lock, startup_pin
from app.rbac_schema import COMPANY_ROLES, RBAC
from app.rbac_store import _insert, _write

_ENROLL = "user.enroll_disable_enable"
_ROLE = "role.define_assign_revoke"
_MEMBER = "membership.grant_revoke"
_PERMISSIONS = {"second": _ENROLL, "enroll": _ENROLL, "disable": _ENROLL, "enable": _ENROLL,
                "profile": _ENROLL, "grant": _MEMBER, "revoke": _MEMBER,
                "promote": _ROLE, "demote": _ROLE}
_HANDOFF = ("second", "enroll", "enable")


@dataclass(frozen=True)
class Change:
    action: str
    target: str
    company: int | None = None
    role: str = ""
    login: str = ""
    display: str = ""
    person: str = ""
    handoff: str = field(default="", repr=False)

    def intent(self):
        return canonical(["request", asdict(self)])


def nomination(action, login, display, person, handoff):
    """The intended recipient retains the random secret and supplies only its digest."""
    return Change(action, uuid4().hex, login=login, display=display, person=person, handoff=handoff)


@dataclass(frozen=True)
class Review:
    request_id: str
    fingerprint: str
    requester: str
    target: str
    action: str
    company: int | None
    role: str
    login: str
    display: str
    expires: int
    can_review: bool

    def intent(self, accept):
        return canonical(["approve" if accept else "reject", self.request_id, self.fingerprint])


def _uuid(key):
    require(type(key) is str and UUID(hex=key, version=4).hex == key)


def _version(conn, user):
    row = conn.execute("""SELECT authorization_revision,credential_revision,person
        FROM users JOIN credentials USING(user_id) JOIN principals USING(user_id)
        WHERE user_id=?""", (user,)).fetchone()
    return list(row) if row else None


def _installation(conn):
    return list(conn.execute("SELECT installation_id,lineage,custody_digest FROM installation_state").fetchone())


def _validate(conn, actor, change):
    require(type(change) is Change and change.action in _PERMISSIONS)
    action, target = change.action, change.target
    administrator(conn, actor, _PERMISSIONS[action], "R")
    _uuid(target)
    require(target != actor)
    count = conn.execute("SELECT count(*) FROM global_roles").fetchone()[0]
    require((count == 1) == (action == "second"))
    if action in _HANDOFF:
        require(type(change.handoff) is str and len(change.handoff) == 64
                and bytes.fromhex(change.handoff).hex() == change.handoff)
    else:
        require(change.handoff == "")
    if action in ("grant", "revoke"):
        require(change.role in COMPANY_ROLES)
        require(conn.execute("SELECT 1 FROM companies WHERE id=?", (identifier(change.company),)).fetchone())
    else:
        require(change.company is None and change.role == "")
    if action in ("second", "enroll", "profile"):
        identity.validate_name(change.display)
    else:
        require(change.display == "")
    if action in ("second", "enroll"):
        _uuid(change.person)
        key = identity.login_key(change.login)
        require(conn.execute("SELECT count(*) FROM users").fetchone()[0] < 128)
        require(not conn.execute("""SELECT 1 FROM users JOIN principals USING(user_id)
            WHERE user_id=? OR login_key=? OR person=?""", (target, key, change.person)).fetchone())
        return
    require(change.login == change.person == "")
    row = conn.execute("""SELECT status,role_key,user_id=first_user_id FROM users
        LEFT JOIN global_roles USING(user_id) CROSS JOIN installation_state WHERE user_id=?""",
        (target,)).fetchone()
    require(row and not row[2] and row[0] == ("disabled" if action == "enable" else "enrolled"))
    if action == "demote":
        require(row[1] and count > 2)
    elif action != "profile":
        require(not row[1])
    if action == "promote":
        require(not conn.execute("SELECT 1 FROM memberships WHERE user_id=? AND active=1", (target,)).fetchone())
    if action in ("grant", "revoke"):
        member = conn.execute("SELECT role FROM memberships WHERE user_id=? AND company_id=? AND active=1",
                              (target, change.company)).fetchone()
        require(member == ((change.role,) if action == "revoke" else None))


def _load(conn, request_id):
    _uuid(request_id)
    row = conn.execute("""SELECT body FROM proposals WHERE request_id=? AND NOT EXISTS
        (SELECT 1 FROM decisions WHERE request_id=? AND outcome<>'approved')""",
        (request_id, request_id)).fetchone()
    require(row)
    body = json.loads(row[0])
    require(body["id"] == request_id and body["installation"] == _installation(conn))
    return body


def _recheck(conn, body):
    change = Change(**body["change"])
    require(body["issued"] <= time.time() < body["expires"])
    _validate(conn, body["requester"], change)
    require(_version(conn, body["requester"]) == body["maker_revision"]
            and _version(conn, change.target) == body["target_revision"])
    return change


def _review(body, user):
    c = Change(**body["change"])
    return Review(body["id"], digest(body), body["requester"], c.target, c.action, c.company,
                  c.role, c.login, c.display, body["expires"],
                  c.action != "second" and user not in (body["requester"], c.target))


def _decision(conn, body, outcome, reviewer, **evidence):
    now = int(time.time())
    require(now >= body["expires"] if outcome == "expired" else body["issued"] <= now < body["expires"])
    _insert(conn, "decisions", body["id"], outcome, reviewer, now,
           canonical(dict(request=digest(body), **evidence)).decode())


def _update(conn, change):
    target, action = change.target, change.action
    if action in ("grant", "revoke", "disable"):
        if action == "disable":
            companies = conn.execute("SELECT company_id FROM memberships WHERE user_id=? AND active=1",
                                     (target,)).fetchall()
            for company, in companies:
                _write(conn, "memberships", "UPDATE", target, """UPDATE memberships SET active=0,
                    revision=revision+1 WHERE user_id=? AND company_id=?""", (target, company))
        elif conn.execute("SELECT 1 FROM memberships WHERE user_id=? AND company_id=?",
                          (target, change.company)).fetchone():
            _write(conn, "memberships", "UPDATE", target, """UPDATE memberships SET active=?,role=?,
                revision=revision+1 WHERE user_id=? AND company_id=?""",
                (int(action == "grant"), change.role, target, change.company))
        else:
            require(action == "grant")
            _insert(conn, "memberships", target, change.company, change.role, 1, 1)
    elif action == "promote":
        _insert(conn, "global_roles", target, "Administrator")
    elif action == "demote":
        _write(conn, "global_roles", "DELETE", target, "DELETE FROM global_roles WHERE user_id=?", (target,))
    _write(conn, "users", "UPDATE", target, """UPDATE users SET authorization_revision=authorization_revision+1,
        display_name=coalesce(?,display_name),status=? WHERE user_id=?""",
        (change.display or None, "disabled" if action == "disable" else "enrolled", target))


class Administration(Authorization):
    def overview(self, token):
        with self._operation(token, read="directory.view") as (conn, actor):
            administrator(conn, actor, "security.history_view")
            users = tuple(conn.execute("""SELECT user_id,login,display_name,status,role_key
                FROM users LEFT JOIN global_roles USING(user_id) ORDER BY login_key"""))
            grants = tuple(conn.execute("SELECT user_id,company_id,role,active FROM memberships ORDER BY rowid"))
            pending = tuple(_review(json.loads(body), actor) for body, in conn.execute("""
                SELECT body FROM proposals p WHERE expires>? AND NOT EXISTS
                (SELECT 1 FROM decisions d WHERE d.request_id=p.request_id) ORDER BY rowid""", (time.time(),)))
            return users, grants, pending

    def signing_request(self, token, request_id):
        """Recover the exact bytes for a pending owner-controlled role change."""
        with self._operation(token, read="proposal.view", details=dict(request=request_id)) as (conn, actor):
            administrator(conn, actor, "admin.approve")
            body = _load(conn, request_id)
            change = _recheck(conn, body)
            require(change.action in ("grant", "revoke", "promote", "demote"))
            return canonical(body)

    def request(self, token, change, proof):
        request_id = uuid4().hex
        with self._operation(token, ("administration.requested", request_id)) as (conn, actor):
            _validate(conn, actor, change)
            self._auth._consume(proof, change.intent())
            issued = int(time.time())
            authority = "owner+operator" if change.action == "second" else "admin.approve"
            body = dict(id=request_id, installation=_installation(conn), requester=actor,
                        maker_revision=_version(conn, actor), target_revision=_version(conn, change.target),
                        permission=_PERMISSIONS[change.action], authority=authority,
                        issued=issued, expires=issued + 900, change=asdict(change))
            message = canonical(body)
            _insert(conn, "proposals", body["id"], actor, change.target, issued, issued + 900,
                   message.decode(), change.handoff or None)
            return message

    def expire(self, token, request_id):
        with self._operation(token, ("administration.expired", request_id)) as (conn, actor):
            administrator(conn, actor, "admin.approve")
            _decision(conn, _load(conn, request_id), "expired", actor)

    def decide(self, token, review, accept, proof, *, owner_signature=None):
        require(type(review) is Review and type(accept) is bool)
        require(type(review.action) is str and review.action in _PERMISSIONS)
        event = "administration." + (review.action if accept else "rejected")
        if accept and review.action in _HANDOFF:
            event += ".approved"
        with self._operation(token, (event, review.request_id)) as (conn, actor):
            administrator(conn, actor, "admin.approve")
            body = _load(conn, review.request_id)
            current = _review(body, actor)
            require(current.can_review and current == review)
            require(not conn.execute("SELECT 1 FROM decisions WHERE request_id=?", (body["id"],)).fetchone())
            self._auth._consume(proof, current.intent(accept))
            change = _recheck(conn, body)
            evidence = dict(revision=_version(conn, actor))
            if not accept:
                _decision(conn, body, "rejected", actor, **evidence)
            elif change.action in _HANDOFF:
                _decision(conn, body, "approved", actor, **evidence)
            else:
                if change.action in ("grant", "revoke", "promote", "demote"):
                    anchor = read_record(self._auth._vault / "installation.json")
                    rbac_store.signatures(anchor, canonical(body), {"owner": owner_signature})
                    evidence["owner"] = owner_signature.hex()
                _update(conn, change)
                _decision(conn, body, "consumed", actor, **evidence)


def _recipient(conn, vault, request_id, secret, proofs):
    require(revision(conn) in (RBAC, JOURNAL))
    body = _load(conn, request_id)
    change = _recheck(conn, body)
    require(change.action in _HANDOFF and type(secret) is bytes and len(secret) == 32
            and secrets.compare_digest(sha256(secret).hexdigest(), change.handoff))
    rbac_store.signatures(read_record(vault / "installation.json"), canonical(body), proofs)
    if change.action != "second":
        row = conn.execute("""SELECT reviewer,evidence FROM decisions WHERE request_id=?
            AND outcome='approved'""", (request_id,)).fetchone()
        require(row and row[0] not in (change.target, body["requester"]))
        administrator(conn, row[0], "admin.approve")
        require(json.loads(row[1]) == dict(request=digest(body), revision=_version(conn, row[0])))
    return body, change


def complete_enrollment(database, request_id, secret, password, *, owner_signature, operator_signature):
    """Separate supervised recipient ceremony. No login session or password returned."""
    scope = None
    require(_HASH_SLOT.acquire(blocking=False))
    try:
        path = Path(database).absolute()
        vault = Path(read_record(startup_pin(path))["custody"])
        proofs = dict(owner=owner_signature, operator=operator_signature)
        with lock(vault / "verification.lock"):
            with exclusive(path, vault) as args, writer(path) as conn:
                auth_store._current(conn, *args)
                if revision(conn) == JOURNAL:
                    scope = journal_schema.scope(conn)
                _, change = _recipient(conn, vault, request_id, secret, proofs)
                if change.action == "enable":
                    old, rev = conn.execute("SELECT verifier,credential_revision FROM credentials WHERE user_id=?",
                                            (change.target,)).fetchone()
            if change.action == "enable":
                require(not identity.verify_password(password, old, revision=rev, expected_revision=rev))
            encoded = identity.hash_password(password)
            with exclusive(path, vault) as args:
                with writer(path) as conn:
                    _, state = auth_store._current(conn, *args)
                    body, change = _recipient(conn, vault, request_id, secret, proofs)
                    if revision(conn) == JOURNAL:
                        with journal.mutation(args, conn, state, "administration.recipient", request=request_id):
                            return _complete(conn, body, change, encoded, proofs)
                    user = _complete(conn, body, change, encoded, proofs)
                    expected = rbac_store._pending(conn, vault)
                rbac_store._confirm(args, expected, state["buckets"], state["failures"], state["attempted"])
                return user
    except journal.Pending:
        raise PendingEvidence() from None
    except Exception as exc:
        if scope and isinstance(exc, (Denied, identity.IdentityError, Quarantine)):
            try:
                journal_store._append(vault, scope, "recipient.denied", "denied",
                                      source="unverified", params=dict(reason="refused"))
            except Exception:
                pass  # no result is released
        raise Denied() from None
    finally:
        _HASH_SLOT.release()


def _complete(conn, body, change, encoded, proofs):
    user = change.target
    if change.action == "enable":
        conn.create_function("credential_change", 3, lambda u, rev, v: u == user and v == encoded)
        require(conn.execute("""UPDATE credentials SET verifier=?,
            credential_revision=credential_revision+1 WHERE user_id=? AND credential_revision=?""",
            (encoded, user, body["target_revision"][1])).rowcount == 1)
        conn.create_function("credential_change", 3, None)
        _update(conn, change)
    else:
        _insert(conn, "users", user, change.login, identity.login_key(change.login),
               change.display, "enrolled", 1)
        _insert(conn, "principals", user, change.person)
        _insert(conn, "credentials", user, encoded, 1)
        if change.action == "second":
            _insert(conn, "global_roles", user, "Administrator")
    _decision(conn, body, "consumed", None, **{k: v.hex() for k, v in proofs.items()})
    return user
