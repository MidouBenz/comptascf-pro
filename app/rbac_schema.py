"""Extra objects for the signed, restricted SCFC development format."""
from app.identity import login_key, needs_rehash, validate_name
from app.schema import SchemaError

RBAC = 0x53434643
COMPANY_ROLES = ("Accountant", "Accounting_supervisor", "Read_only_auditor")
EXTRA = ("principals", "memberships", "proposals", "decisions")
# A private writer opens only the specific row/action needed for each statement.
_KEYS = {"principals": "user_id", "memberships": "user_id", "proposals": "request_id",
         "decisions": "request_id", "global_roles": "user_id", "users": "user_id",
         "credentials": "user_id"}


def tables():
    yield """CREATE TABLE principals (
        user_id TEXT PRIMARY KEY NOT NULL REFERENCES users(user_id),
        person TEXT NOT NULL UNIQUE CHECK(length(person)=32)
    ) STRICT"""
    yield f"""CREATE TABLE memberships (
        user_id TEXT NOT NULL REFERENCES users(user_id),
        company_id INTEGER NOT NULL REFERENCES companies(id),
        role TEXT NOT NULL CHECK(role IN {COMPANY_ROLES}),
        active INTEGER NOT NULL CHECK(active IN (0,1)),
        revision INTEGER NOT NULL CHECK(revision>0),
        PRIMARY KEY(user_id,company_id)
    ) STRICT"""
    yield """CREATE TABLE proposals (
        request_id TEXT PRIMARY KEY NOT NULL CHECK(length(request_id)=32),
        requester TEXT NOT NULL REFERENCES users(user_id),
        target TEXT NOT NULL CHECK(length(target)=32 AND target<>requester),
        issued INTEGER NOT NULL, expires INTEGER NOT NULL CHECK(expires=issued+900),
        body TEXT NOT NULL CHECK(json_valid(body)),
        handoff TEXT UNIQUE CHECK(length(handoff)=64)
    ) STRICT"""
    yield """CREATE TABLE decisions (
        request_id TEXT NOT NULL REFERENCES proposals(request_id),
        outcome TEXT NOT NULL CHECK(outcome IN ('approved','rejected','expired','consumed')),
        reviewer TEXT REFERENCES users(user_id),
        decided INTEGER NOT NULL,
        evidence TEXT NOT NULL CHECK(json_valid(evidence)),
        PRIMARY KEY(request_id,outcome)
    ) STRICT"""


def guard(table, action):
    key = _KEYS[table]
    ref = "OLD" if action == "DELETE" else "NEW"
    tests = [f"administration('{table}','{action}',{ref}.{key}) IS NOT 1"]
    if action == "INSERT":
        match = f"{key}=NEW.{key}"
        if table == "users":
            match += " OR login_key=NEW.login_key"
        if table == "principals":
            match += " OR person=NEW.person"
        if table == "memberships":
            match += " AND company_id=NEW.company_id"
        if table == "proposals":
            match += " OR handoff=NEW.handoff"
        if table == "decisions":
            match += " AND (outcome<>'approved' OR NEW.outcome NOT IN ('consumed','expired'))"
            tests.append("""EXISTS(SELECT 1 FROM proposals WHERE request_id=NEW.request_id
                AND NEW.reviewer IN (requester,target))""")
        tests.append(f"EXISTS(SELECT 1 FROM {table} WHERE {match} OR rowid=NEW.rowid)")
    elif action == "UPDATE":
        tests += ["NEW.rowid<>OLD.rowid", "NEW.user_id<>OLD.user_id"]
        if table == "users":
            tests += ["NEW.login<>OLD.login", "NEW.login_key<>OLD.login_key",
                      "NEW.authorization_revision<>OLD.authorization_revision+1",
                      "NEW.status NOT IN ('enrolled','disabled')",
                      "NEW.status='disabled' AND EXISTS(SELECT 1 FROM global_roles WHERE user_id=OLD.user_id)"]
        else:
            tests += ["NEW.company_id<>OLD.company_id", "NEW.revision<>OLD.revision+1",
                      "NEW.active=OLD.active", "NEW.active=0 AND NEW.role<>OLD.role"]
    elif table == "global_roles":
        tests += ["(SELECT count(*) FROM global_roles)<=2",
                  "OLD.user_id=(SELECT first_user_id FROM installation_state)"]
    if table in ("global_roles", "memberships") and action != "DELETE":
        other = "memberships" if table == "global_roles" else "global_roles"
        active = " AND active=1" if other == "memberships" else ""
        tests += [f"EXISTS(SELECT 1 FROM {other} WHERE user_id=NEW.user_id{active})",
                  "NOT EXISTS(SELECT 1 FROM users WHERE user_id=NEW.user_id AND status='enrolled')"]
    return "WHEN " + " OR ".join(tests)


def validate_people(conn, first, valid_uuid):
    invalid = SchemaError("Inconsistent authorization state.")
    rows = conn.execute("""SELECT user_id,person,login,login_key,display_name,status,verifier
        FROM users JOIN principals USING(user_id) JOIN credentials USING(user_id)""").fetchall()
    if not 1 <= len(rows) <= 128 or len(rows) != conn.execute("SELECT count(*) FROM users").fetchone()[0]:
        raise invalid
    for user, person, login, key, display, status, verifier in rows:
        validate_name(display)
        if (not valid_uuid(user) or not valid_uuid(person) or login_key(login) != key
                or status not in ("enrolled", "disabled") or needs_rehash(verifier)):
            raise invalid
    if (not conn.execute("SELECT 1 FROM global_roles WHERE user_id=?", (first,)).fetchone()
            or conn.execute("""SELECT 1 FROM users u LEFT JOIN global_roles g USING(user_id)
            LEFT JOIN memberships m ON m.user_id=u.user_id AND m.active=1
            WHERE (g.role_key IS NOT NULL AND m.active=1)
               OR (u.status<>'enrolled' AND (g.role_key IS NOT NULL OR m.active=1))""").fetchone()
            or (len(rows) > 1 and conn.execute("SELECT count(*) FROM global_roles").fetchone()[0] < 2)):
        raise invalid
