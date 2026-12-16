# SCFE/1 | Literal SQL for review only

**Unapproved. Do not execute.** This document defines the proposed target objects. It contains no migration sequence, executable module, database or runtime authority. See the [manifest](SCHEMA_MANIFEST.md) for the unchanged base, exact inventory, functions and verification boundary. Each fenced block uses LF. The terminating semicolon delimits a definition and is excluded from catalog SQL. Retain the internal statement semicolons in triggers.

## Evidence tables

```sql
CREATE TABLE v9_boundary (
    singleton INTEGER NOT NULL CHECK (singleton>0),
    conversion TEXT NOT NULL CHECK (length(conversion)=32 AND instr(conversion,char(0))=0 AND conversion NOT GLOB '*[^0-9a-f]*' AND substr(conversion,13,1)='4' AND substr(conversion,17,1) IN ('8','9','a','b')),
    predecessor TEXT NOT NULL CHECK (length(predecessor)=64 AND instr(predecessor,char(0))=0 AND predecessor NOT GLOB '*[^0-9a-f]*'),
    release TEXT NOT NULL CHECK (length(release)=64 AND instr(release,char(0))=0 AND release NOT GLOB '*[^0-9a-f]*'),
    schema_hash TEXT NOT NULL CHECK (length(schema_hash)=64 AND instr(schema_hash,char(0))=0 AND schema_hash NOT GLOB '*[^0-9a-f]*'),
    a_seq INTEGER NOT NULL CHECK (a_seq>0),
    a_tip TEXT NOT NULL CHECK (length(a_tip)=64 AND instr(a_tip,char(0))=0 AND a_tip NOT GLOB '*[^0-9a-f]*'),
    b_seq INTEGER NOT NULL CHECK (b_seq>0),
    b_tip TEXT NOT NULL CHECK (length(b_tip)=64 AND instr(b_tip,char(0))=0 AND b_tip NOT GLOB '*[^0-9a-f]*'),
    witness TEXT NOT NULL CHECK (length(witness)=64 AND instr(witness,char(0))=0 AND witness NOT GLOB '*[^0-9a-f]*'),
    cutoff INTEGER NOT NULL CHECK (cutoff>=0),
    audit TEXT NOT NULL CHECK (length(audit)=64 AND instr(audit,char(0))=0 AND audit NOT GLOB '*[^0-9a-f]*'),
    history TEXT NOT NULL CHECK (length(history)=64 AND instr(history,char(0))=0 AND history NOT GLOB '*[^0-9a-f]*'),
    security TEXT NOT NULL CHECK (length(security)=64 AND instr(security,char(0))=0 AND security NOT GLOB '*[^0-9a-f]*'),
    approval TEXT NOT NULL CHECK (length(approval)=64 AND instr(approval,char(0))=0 AND approval NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (singleton),
    UNIQUE (conversion),
    UNIQUE (op),
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (singleton=1)
) STRICT;

CREATE TABLE v9_legacy (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    flag INTEGER NOT NULL CHECK (flag IN (0,1)),
    kind TEXT NOT NULL CHECK (kind IN ('linked','flagged','open')),
    image TEXT NOT NULL CHECK (length(image)=64 AND instr(image,char(0))=0 AND image NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y),
    UNIQUE (y),
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((flag=0 AND kind='open') OR (flag=1 AND kind IN ('linked','flagged')))
) STRICT;

CREATE TABLE v9_request (
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER CHECK (y>0),
    kind TEXT NOT NULL CHECK (kind IN ('chart','schedule','restrict','release','resolve_edit','resolve_delete','resolve_validate','clearance','finalize','close')),
    subject TEXT NOT NULL CHECK (json_valid(subject)),
    reason TEXT NOT NULL CHECK (length(reason) BETWEEN 1 AND 240 AND trim(reason)=reason AND instr(reason,char(0))=0),
    revision TEXT NOT NULL CHECK (length(revision)=64 AND instr(revision,char(0))=0 AND revision NOT GLOB '*[^0-9a-f]*'),
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    maker TEXT NOT NULL CHECK (length(maker)=32 AND instr(maker,char(0))=0 AND maker NOT GLOB '*[^0-9a-f]*' AND substr(maker,13,1)='4' AND substr(maker,17,1) IN ('8','9','a','b')),
    person TEXT NOT NULL CHECK (length(person)=32 AND instr(person,char(0))=0 AND person NOT GLOB '*[^0-9a-f]*' AND substr(person,13,1)='4' AND substr(person,17,1) IN ('8','9','a','b')),
    credential INTEGER NOT NULL CHECK (credential>0),
    authorization INTEGER NOT NULL CHECK (authorization>0),
    membership INTEGER NOT NULL CHECK (membership>0),
    issued TEXT NOT NULL CHECK (length(issued)=32 AND instr(issued,char(0))=0 AND issued GLOB '????-??-??T??:??:??.??????+00:00'),
    expires TEXT NOT NULL CHECK (length(expires)=32 AND instr(expires,char(0))=0 AND expires GLOB '????-??-??T??:??:??.??????+00:00'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (q),
    UNIQUE (op),
    FOREIGN KEY (person) REFERENCES principals(person) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (maker) REFERENCES users(user_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((kind='chart')=(y IS NULL)),
    CHECK (issued<expires),
    CHECK (json_type(subject)='object')
) STRICT;

CREATE TABLE v9_decision (
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    verdict TEXT NOT NULL CHECK (verdict IN ('execute','reject')),
    checker TEXT NOT NULL CHECK (length(checker)=32 AND instr(checker,char(0))=0 AND checker NOT GLOB '*[^0-9a-f]*' AND substr(checker,13,1)='4' AND substr(checker,17,1) IN ('8','9','a','b')),
    person TEXT NOT NULL CHECK (length(person)=32 AND instr(person,char(0))=0 AND person NOT GLOB '*[^0-9a-f]*' AND substr(person,13,1)='4' AND substr(person,17,1) IN ('8','9','a','b')),
    credential INTEGER NOT NULL CHECK (credential>0),
    authorization INTEGER NOT NULL CHECK (authorization>0),
    membership INTEGER NOT NULL CHECK (membership>0),
    proof TEXT NOT NULL CHECK (length(proof)=64 AND instr(proof,char(0))=0 AND proof NOT GLOB '*[^0-9a-f]*'),
    at TEXT NOT NULL CHECK (length(at)=32 AND instr(at,char(0))=0 AND at GLOB '????-??-??T??:??:??.??????+00:00'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (q),
    UNIQUE (op),
    FOREIGN KEY (person) REFERENCES principals(person) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (checker) REFERENCES users(user_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE v9_schedule (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    rev INTEGER NOT NULL CHECK (rev>0),
    prior INTEGER CHECK (prior>0),
    first TEXT NOT NULL CHECK (length(first)=10 AND instr(first,char(0))=0 AND first>='0001-01-01' AND date(first,'+0 days') IS first),
    last TEXT NOT NULL CHECK (length(last)=10 AND instr(last,char(0))=0 AND last>='0001-01-01' AND date(last,'+0 days') IS last),
    calendar TEXT NOT NULL CHECK (calendar IN ('month','exception')),
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    inventory TEXT NOT NULL CHECK (length(inventory)=64 AND instr(inventory,char(0))=0 AND inventory NOT GLOB '*[^0-9a-f]*'),
    disposition TEXT CHECK (length(disposition)=64 AND instr(disposition,char(0))=0 AND disposition NOT GLOB '*[^0-9a-f]*'),
    PRIMARY KEY (c, y, rev),
    UNIQUE (q),
    FOREIGN KEY (c,y,prior) REFERENCES v9_schedule(c,y,rev) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (first<=last),
    CHECK ((rev=1 AND prior IS NULL) OR (rev>1 AND prior IS NOT NULL AND prior=rev-1))
) STRICT;

CREATE TABLE v9_period (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    rev INTEGER NOT NULL CHECK (rev>0),
    n INTEGER NOT NULL CHECK (n>0),
    first TEXT NOT NULL CHECK (length(first)=10 AND instr(first,char(0))=0 AND first>='0001-01-01' AND date(first,'+0 days') IS first),
    last TEXT NOT NULL CHECK (length(last)=10 AND instr(last,char(0))=0 AND last>='0001-01-01' AND date(last,'+0 days') IS last),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, rev, n),
    UNIQUE (c, y, rev, first),
    UNIQUE (c, y, rev, last),
    FOREIGN KEY (c,y,rev) REFERENCES v9_schedule(c,y,rev) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (first<=last)
) STRICT;

CREATE TABLE v9_transition (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    rev INTEGER NOT NULL CHECK (rev>0),
    n INTEGER NOT NULL CHECK (n>0),
    step INTEGER NOT NULL CHECK (step>0),
    was TEXT NOT NULL CHECK (was IN ('OPEN','RESTRICTED')),
    becomes TEXT NOT NULL CHECK (becomes IN ('OPEN','RESTRICTED','LOCKED')),
    effective TEXT NOT NULL CHECK (length(effective)=10 AND instr(effective,char(0))=0 AND effective>='0001-01-01' AND date(effective,'+0 days') IS effective),
    at TEXT NOT NULL CHECK (length(at)=32 AND instr(at,char(0))=0 AND at GLOB '????-??-??T??:??:??.??????+00:00'),
    cutoff INTEGER NOT NULL CHECK (cutoff>=0),
    drafts INTEGER NOT NULL CHECK (drafts>=0),
    controls TEXT NOT NULL CHECK (length(controls)=64 AND instr(controls,char(0))=0 AND controls NOT GLOB '*[^0-9a-f]*'),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, rev, n, step),
    UNIQUE (q),
    UNIQUE (op),
    FOREIGN KEY (c,y,rev,n) REFERENCES v9_period(c,y,rev,n) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((was='OPEN' AND becomes='RESTRICTED') OR (was='RESTRICTED' AND becomes IN ('OPEN','LOCKED'))),
    CHECK (becomes<>'LOCKED' OR drafts=0)
) STRICT;

CREATE TABLE v9_clearance (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    item TEXT NOT NULL CHECK (length(item)=32 AND instr(item,char(0))=0 AND item NOT GLOB '*[^0-9a-f]*' AND substr(item,13,1)='4' AND substr(item,17,1) IN ('8','9','a','b')),
    cutoff TEXT NOT NULL CHECK (length(cutoff)=10 AND instr(cutoff,char(0))=0 AND cutoff>='0001-01-01' AND date(cutoff,'+0 days') IS cutoff),
    category TEXT NOT NULL CHECK (category IN ('liaison','suspense','transfer','cash','inventory','cutoff')),
    age INTEGER NOT NULL CHECK (age>=0),
    finding TEXT NOT NULL CHECK (length(finding)=64 AND instr(finding,char(0))=0 AND finding NOT GLOB '*[^0-9a-f]*'),
    disposition TEXT NOT NULL CHECK (disposition IN ('verified','held')),
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, item),
    UNIQUE (q),
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE v9_clearance_line (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    item TEXT NOT NULL CHECK (length(item)=32 AND instr(item,char(0))=0 AND item NOT GLOB '*[^0-9a-f]*' AND substr(item,13,1)='4' AND substr(item,17,1) IN ('8','9','a','b')),
    line INTEGER NOT NULL CHECK (line>0),
    amount INTEGER NOT NULL,
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, item, line),
    FOREIGN KEY (c,y,item) REFERENCES v9_clearance(c,y,item) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (line) REFERENCES entry_lines(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE v9_identity (
    c INTEGER NOT NULL CHECK (c>0),
    account INTEGER NOT NULL CHECK (account>0),
    code TEXT NOT NULL,
    image TEXT NOT NULL CHECK (length(image)=64 AND instr(image,char(0))=0 AND image NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, account),
    UNIQUE (c, code),
    UNIQUE (account),
    FOREIGN KEY (account) REFERENCES accounts(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE v9_observation (
    c INTEGER NOT NULL CHECK (c>0),
    account INTEGER NOT NULL CHECK (account>0),
    obs TEXT NOT NULL CHECK (length(obs)=32 AND instr(obs,char(0))=0 AND obs NOT GLOB '*[^0-9a-f]*' AND substr(obs,13,1)='4' AND substr(obs,17,1) IN ('8','9','a','b')),
    audit INTEGER CHECK (audit>0),
    side TEXT NOT NULL CHECK (side IN ('current','before','after')),
    image TEXT NOT NULL CHECK (length(image)=64 AND instr(image,char(0))=0 AND image NOT GLOB '*[^0-9a-f]*'),
    known_from TEXT CHECK (length(known_from)=10 AND instr(known_from,char(0))=0 AND known_from>='0001-01-01' AND date(known_from,'+0 days') IS known_from),
    source TEXT CHECK (length(source)=64 AND instr(source,char(0))=0 AND source NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, account, obs),
    UNIQUE (obs),
    UNIQUE (audit, side),
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (audit) REFERENCES audit_log(event_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((side='current')=(audit IS NULL)),
    CHECK ((known_from IS NULL)=(source IS NULL))
) STRICT;

CREATE TABLE v9_chart (
    c INTEGER NOT NULL CHECK (c>0),
    ver INTEGER NOT NULL CHECK (ver>0),
    prior INTEGER CHECK (prior>0),
    first TEXT NOT NULL CHECK (length(first)=10 AND instr(first,char(0))=0 AND first>='0001-01-01' AND date(first,'+0 days') IS first),
    last TEXT NOT NULL CHECK (length(last)=10 AND instr(last,char(0))=0 AND last>='0001-01-01' AND date(last,'+0 days') IS last),
    reference TEXT NOT NULL CHECK (length(reference)=64 AND instr(reference,char(0))=0 AND reference NOT GLOB '*[^0-9a-f]*'),
    policy TEXT NOT NULL CHECK (length(policy)=64 AND instr(policy,char(0))=0 AND policy NOT GLOB '*[^0-9a-f]*'),
    source TEXT NOT NULL CHECK (length(source)=64 AND instr(source,char(0))=0 AND source NOT GLOB '*[^0-9a-f]*'),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, ver),
    UNIQUE (c, first),
    UNIQUE (q),
    FOREIGN KEY (c,prior) REFERENCES v9_chart(c,ver) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (first<=last),
    CHECK ((ver=1 AND prior IS NULL) OR (ver>1 AND prior IS NOT NULL AND prior=ver-1))
) STRICT;

CREATE TABLE v9_meaning (
    c INTEGER NOT NULL CHECK (c>0),
    ver INTEGER NOT NULL CHECK (ver>0),
    account INTEGER NOT NULL CHECK (account>0),
    code TEXT NOT NULL CHECK (length(code) BETWEEN 1 AND 160 AND trim(code)=code AND instr(code,char(0))=0),
    parent INTEGER CHECK (parent>0),
    class INTEGER NOT NULL CHECK (class>0),
    kind TEXT NOT NULL CHECK (kind IN ('detail','summary')),
    side TEXT NOT NULL CHECK (side IN ('D','C')),
    party INTEGER NOT NULL CHECK (party IN (0,1)),
    active INTEGER NOT NULL CHECK (active IN (0,1)),
    ar TEXT NOT NULL CHECK (length(ar) BETWEEN 1 AND 240 AND trim(ar)=ar AND instr(ar,char(0))=0),
    fr TEXT NOT NULL CHECK (length(fr) BETWEEN 1 AND 240 AND trim(fr)=fr AND instr(fr,char(0))=0),
    en TEXT NOT NULL CHECK (length(en) BETWEEN 1 AND 240 AND trim(en)=en AND instr(en,char(0))=0),
    meaning TEXT NOT NULL CHECK (length(meaning)=64 AND instr(meaning,char(0))=0 AND meaning NOT GLOB '*[^0-9a-f]*'),
    source TEXT NOT NULL CHECK (length(source)=64 AND instr(source,char(0))=0 AND source NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, ver, account),
    UNIQUE (c, ver, code),
    FOREIGN KEY (c,ver) REFERENCES v9_chart(c,ver) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,account) REFERENCES v9_identity(c,account) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,ver,parent) REFERENCES v9_meaning(c,ver,account) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (class BETWEEN 1 AND 7 AND substr(code,1,1)=CAST(class AS TEXT) AND length(code)>=2 AND code NOT GLOB '*[^0-9]*'),
    CHECK (parent IS NULL OR parent<>account),
    CHECK (kind='summary' OR length(code)>2)
) STRICT;

CREATE TABLE v9_revision (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    entry INTEGER NOT NULL CHECK (entry>0),
    r INTEGER NOT NULL CHECK (r>0),
    previous INTEGER CHECK (previous>0),
    action TEXT NOT NULL CHECK (action IN ('create','edit','delete','generated')),
    journal INTEGER NOT NULL CHECK (journal>0),
    number TEXT NOT NULL CHECK (length(number) BETWEEN 1 AND 160 AND trim(number)=number AND instr(number,char(0))=0),
    day TEXT NOT NULL CHECK (length(day)=10 AND instr(day,char(0))=0 AND day>='0001-01-01' AND date(day,'+0 days') IS day),
    audit INTEGER NOT NULL CHECK (audit>0),
    capture INTEGER NOT NULL CHECK (capture>0),
    at TEXT NOT NULL CHECK (length(at)=32 AND instr(at,char(0))=0 AND at GLOB '????-??-??T??:??:??.??????+00:00'),
    chart INTEGER NOT NULL CHECK (chart>0),
    schedule INTEGER NOT NULL CHECK (schedule>0),
    period INTEGER NOT NULL CHECK (period>0),
    maker TEXT NOT NULL CHECK (length(maker)=32 AND instr(maker,char(0))=0 AND maker NOT GLOB '*[^0-9a-f]*' AND substr(maker,13,1)='4' AND substr(maker,17,1) IN ('8','9','a','b')),
    editor TEXT NOT NULL CHECK (length(editor)=32 AND instr(editor,char(0))=0 AND editor NOT GLOB '*[^0-9a-f]*' AND substr(editor,13,1)='4' AND substr(editor,17,1) IN ('8','9','a','b')),
    image TEXT NOT NULL CHECK (length(image)=64 AND instr(image,char(0))=0 AND image NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    predecessor TEXT CHECK (length(predecessor)=64 AND instr(predecessor,char(0))=0 AND predecessor NOT GLOB '*[^0-9a-f]*'),
    PRIMARY KEY (c, y, entry, r),
    UNIQUE (audit),
    UNIQUE (c, y, capture),
    UNIQUE (op),
    FOREIGN KEY (c,y,entry,previous) REFERENCES v9_revision(c,y,entry,r) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (journal) REFERENCES journals(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,chart) REFERENCES v9_chart(c,ver) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,y,schedule,period) REFERENCES v9_period(c,y,rev,n) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (audit) REFERENCES audit_log(event_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (maker) REFERENCES users(user_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (editor) REFERENCES users(user_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((r=1 AND previous IS NULL) OR (r>1 AND previous IS NOT NULL AND previous=r-1)),
    CHECK (action NOT IN ('create','generated') OR r=1),
    CHECK ((predecessor IS NOT NULL)=(action='edit' AND r=1)),
    CHECK (action<>'delete' OR r>1)
) STRICT;

CREATE TABLE v9_source (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    entry INTEGER NOT NULL CHECK (entry>0),
    r INTEGER NOT NULL CHECK (r>0),
    category TEXT NOT NULL CHECK (category IN ('voucher','rollover','import','reversal','initial','correction','unfinished')),
    doc_day TEXT CHECK (length(doc_day)=10 AND instr(doc_day,char(0))=0 AND doc_day>='0001-01-01' AND date(doc_day,'+0 days') IS doc_day),
    ref TEXT CHECK (length(ref) BETWEEN 1 AND 160 AND trim(ref)=ref AND instr(ref,char(0))=0),
    source_id TEXT CHECK (length(source_id) BETWEEN 1 AND 160 AND trim(source_id)=source_id AND instr(source_id,char(0))=0),
    purpose TEXT CHECK (length(purpose) BETWEEN 1 AND 240 AND trim(purpose)=purpose AND instr(purpose,char(0))=0),
    batch TEXT CHECK (length(batch)=32 AND instr(batch,char(0))=0 AND batch NOT GLOB '*[^0-9a-f]*'),
    file_hash TEXT CHECK (length(file_hash)=64 AND instr(file_hash,char(0))=0 AND file_hash NOT GLOB '*[^0-9a-f]*'),
    original INTEGER CHECK (original>0),
    evidence TEXT CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, entry, r),
    FOREIGN KEY (c,y,entry,r) REFERENCES v9_revision(c,y,entry,r) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (batch) REFERENCES import_batches(operation_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((category='unfinished' AND doc_day IS NULL AND ref IS NULL AND source_id IS NULL AND evidence IS NULL) OR (category<>'unfinished' AND doc_day IS NOT NULL AND ref IS NOT NULL AND source_id IS NOT NULL AND evidence IS NOT NULL)),
    CHECK ((category='import')=(batch IS NOT NULL) AND (batch IS NULL)=(file_hash IS NULL)),
    CHECK ((category IN ('rollover','reversal','correction'))=(original IS NOT NULL))
) STRICT;

CREATE TABLE v9_source_line (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    entry INTEGER NOT NULL CHECK (entry>0),
    r INTEGER NOT NULL CHECK (r>0),
    ordinal INTEGER NOT NULL CHECK (ordinal>0),
    line INTEGER NOT NULL CHECK (line>0),
    audit INTEGER NOT NULL CHECK (audit>0),
    chart INTEGER NOT NULL CHECK (chart>0),
    account INTEGER NOT NULL CHECK (account>0),
    party INTEGER CHECK (party>0),
    debit INTEGER NOT NULL CHECK (debit>=0),
    credit INTEGER NOT NULL CHECK (credit>=0),
    sheet TEXT CHECK (length(sheet) BETWEEN 1 AND 160 AND trim(sheet)=sheet AND instr(sheet,char(0))=0),
    coordinate INTEGER CHECK (coordinate>0),
    original_line INTEGER CHECK (original_line>0),
    image TEXT NOT NULL CHECK (length(image)=64 AND instr(image,char(0))=0 AND image NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, entry, r, ordinal),
    UNIQUE (c, y, entry, r, line),
    UNIQUE (audit),
    FOREIGN KEY (c,y,entry,r) REFERENCES v9_source(c,y,entry,r) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,chart,account) REFERENCES v9_meaning(c,ver,account) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (party) REFERENCES tiers(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (audit) REFERENCES audit_log(event_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((debit=0)<>(credit=0)),
    CHECK ((sheet IS NULL)=(coordinate IS NULL)),
    CHECK (coordinate IS NULL OR coordinate>=2)
) STRICT;

CREATE TABLE v9_validation (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    entry INTEGER NOT NULL CHECK (entry>0),
    r INTEGER NOT NULL CHECK (r>0),
    day TEXT NOT NULL CHECK (length(day)=10 AND instr(day,char(0))=0 AND day>='0001-01-01' AND date(day,'+0 days') IS day),
    schedule INTEGER NOT NULL CHECK (schedule>0),
    period INTEGER NOT NULL CHECK (period>0),
    chart INTEGER NOT NULL CHECK (chart>0),
    seq INTEGER NOT NULL CHECK (seq>0),
    at TEXT NOT NULL CHECK (length(at)=32 AND instr(at,char(0))=0 AND at GLOB '????-??-??T??:??:??.??????+00:00'),
    validator TEXT NOT NULL CHECK (length(validator)=32 AND instr(validator,char(0))=0 AND validator NOT GLOB '*[^0-9a-f]*' AND substr(validator,13,1)='4' AND substr(validator,17,1) IN ('8','9','a','b')),
    audit INTEGER NOT NULL CHECK (audit>0),
    policy TEXT NOT NULL CHECK (length(policy)=64 AND instr(policy,char(0))=0 AND policy NOT GLOB '*[^0-9a-f]*'),
    proof TEXT NOT NULL CHECK (length(proof)=64 AND instr(proof,char(0))=0 AND proof NOT GLOB '*[^0-9a-f]*'),
    q TEXT CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, entry),
    UNIQUE (entry),
    UNIQUE (c, y, seq),
    UNIQUE (audit),
    UNIQUE (op),
    FOREIGN KEY (c,y,entry,r) REFERENCES v9_source(c,y,entry,r) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,y,schedule,period) REFERENCES v9_period(c,y,rev,n) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,chart) REFERENCES v9_chart(c,ver) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (entry) REFERENCES entries(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (validator) REFERENCES users(user_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (audit) REFERENCES audit_log(event_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE v9_run (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    run_id TEXT NOT NULL CHECK (length(run_id)=32 AND instr(run_id,char(0))=0 AND run_id NOT GLOB '*[^0-9a-f]*' AND substr(run_id,13,1)='4' AND substr(run_id,17,1) IN ('8','9','a','b')),
    first TEXT NOT NULL CHECK (length(first)=10 AND instr(first,char(0))=0 AND first>='0001-01-01' AND date(first,'+0 days') IS first),
    last TEXT NOT NULL CHECK (length(last)=10 AND instr(last,char(0))=0 AND last>='0001-01-01' AND date(last,'+0 days') IS last),
    stage TEXT NOT NULL CHECK (stage IN ('projected','stored','review')),
    revision TEXT NOT NULL CHECK (length(revision)=64 AND instr(revision,char(0))=0 AND revision NOT GLOB '*[^0-9a-f]*'),
    inputs TEXT NOT NULL CHECK (length(inputs)=64 AND instr(inputs,char(0))=0 AND inputs NOT GLOB '*[^0-9a-f]*'),
    entries INTEGER NOT NULL CHECK (entries>=0),
    lines INTEGER NOT NULL CHECK (lines>=0),
    result TEXT NOT NULL CHECK (result IN ('pass','fail')),
    proof TEXT NOT NULL CHECK (length(proof)=64 AND instr(proof,char(0))=0 AND proof NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, run_id),
    UNIQUE (run_id),
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (first<=last)
) STRICT;

CREATE TABLE v9_comparison (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    run_id TEXT NOT NULL CHECK (length(run_id)=32 AND instr(run_id,char(0))=0 AND run_id NOT GLOB '*[^0-9a-f]*' AND substr(run_id,13,1)='4' AND substr(run_id,17,1) IN ('8','9','a','b')),
    test INTEGER NOT NULL CHECK (test>0),
    ordinal INTEGER NOT NULL CHECK (ordinal>0),
    dimension TEXT NOT NULL CHECK (length(dimension)=64 AND instr(dimension,char(0))=0 AND dimension NOT GLOB '*[^0-9a-f]*'),
    expected_d TEXT NOT NULL CHECK (instr(expected_d,char(0))=0 AND (expected_d='0' OR (expected_d GLOB '[1-9]*' AND expected_d NOT GLOB '*[^0-9]*') OR (expected_d GLOB '-[1-9]*' AND substr(expected_d,2) NOT GLOB '*[^0-9]*'))),
    expected_c TEXT NOT NULL CHECK (instr(expected_c,char(0))=0 AND (expected_c='0' OR (expected_c GLOB '[1-9]*' AND expected_c NOT GLOB '*[^0-9]*') OR (expected_c GLOB '-[1-9]*' AND substr(expected_c,2) NOT GLOB '*[^0-9]*'))),
    actual_d TEXT NOT NULL CHECK (instr(actual_d,char(0))=0 AND (actual_d='0' OR (actual_d GLOB '[1-9]*' AND actual_d NOT GLOB '*[^0-9]*') OR (actual_d GLOB '-[1-9]*' AND substr(actual_d,2) NOT GLOB '*[^0-9]*'))),
    actual_c TEXT NOT NULL CHECK (instr(actual_c,char(0))=0 AND (actual_c='0' OR (actual_c GLOB '[1-9]*' AND actual_c NOT GLOB '*[^0-9]*') OR (actual_c GLOB '-[1-9]*' AND substr(actual_c,2) NOT GLOB '*[^0-9]*'))),
    delta_d TEXT NOT NULL CHECK (instr(delta_d,char(0))=0 AND (delta_d='0' OR (delta_d GLOB '[1-9]*' AND delta_d NOT GLOB '*[^0-9]*') OR (delta_d GLOB '-[1-9]*' AND substr(delta_d,2) NOT GLOB '*[^0-9]*'))),
    delta_c TEXT NOT NULL CHECK (instr(delta_c,char(0))=0 AND (delta_c='0' OR (delta_c GLOB '[1-9]*' AND delta_c NOT GLOB '*[^0-9]*') OR (delta_c GLOB '-[1-9]*' AND substr(delta_c,2) NOT GLOB '*[^0-9]*'))),
    expected_count INTEGER NOT NULL CHECK (expected_count>=0),
    actual_count INTEGER NOT NULL CHECK (actual_count>=0),
    membership TEXT NOT NULL CHECK (length(membership)=64 AND instr(membership,char(0))=0 AND membership NOT GLOB '*[^0-9a-f]*'),
    result TEXT NOT NULL CHECK (result IN ('pass','fail')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, run_id, test, ordinal),
    FOREIGN KEY (c,y,run_id) REFERENCES v9_run(c,y,run_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (test BETWEEN 1 AND 10),
    CHECK (result='fail' OR (delta_d='0' AND delta_c='0' AND expected_count=actual_count AND expected_d=actual_d AND expected_c=actual_c))
) STRICT;

CREATE TABLE v9_roll (
    c INTEGER NOT NULL CHECK (c>0),
    src INTEGER NOT NULL CHECK (src>0),
    dst INTEGER NOT NULL CHECK (dst>0),
    opening INTEGER CHECK (opening>0),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    reminder TEXT NOT NULL CHECK (length(reminder)=64 AND instr(reminder,char(0))=0 AND reminder NOT GLOB '*[^0-9a-f]*'),
    backup TEXT NOT NULL CHECK (length(backup)=64 AND instr(backup,char(0))=0 AND backup NOT GLOB '*[^0-9a-f]*'),
    controls TEXT NOT NULL CHECK (length(controls)=64 AND instr(controls,char(0))=0 AND controls NOT GLOB '*[^0-9a-f]*'),
    external_tie TEXT NOT NULL CHECK (length(external_tie)=64 AND instr(external_tie,char(0))=0 AND external_tie NOT GLOB '*[^0-9a-f]*'),
    at TEXT NOT NULL CHECK (length(at)=32 AND instr(at,char(0))=0 AND at GLOB '????-??-??T??:??:??.??????+00:00'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, src),
    UNIQUE (src),
    UNIQUE (dst),
    UNIQUE (opening),
    UNIQUE (q),
    UNIQUE (op),
    FOREIGN KEY (src) REFERENCES fiscal_closings(source_id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (src) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (dst) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (opening) REFERENCES entries(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (src<>dst)
) STRICT;

CREATE TABLE v9_position (
    c INTEGER NOT NULL CHECK (c>0),
    src INTEGER NOT NULL CHECK (src>0),
    pos INTEGER NOT NULL CHECK (pos>0),
    account INTEGER CHECK (account>0),
    party INTEGER CHECK (party>0),
    mode TEXT NOT NULL CHECK (mode IN ('balance','result')),
    net INTEGER NOT NULL,
    dest_line INTEGER CHECK (dest_line>0),
    allocation TEXT NOT NULL CHECK (allocation IN ('supported','unresolved','none')),
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, src, pos),
    UNIQUE (dest_line),
    FOREIGN KEY (c,src) REFERENCES v9_roll(c,src) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,account) REFERENCES v9_identity(c,account) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (party) REFERENCES tiers(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (src) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (dest_line) REFERENCES entry_lines(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((net=0)=(dest_line IS NULL)),
    CHECK ((account IS NULL)=(mode='result' AND net=0)),
    CHECK (mode='balance' OR party IS NULL)
) STRICT;

CREATE TABLE v9_contributor (
    c INTEGER NOT NULL CHECK (c>0),
    src INTEGER NOT NULL CHECK (src>0),
    pos INTEGER NOT NULL CHECK (pos>0),
    ordinal INTEGER NOT NULL CHECK (ordinal>0),
    entry INTEGER NOT NULL CHECK (entry>0),
    line INTEGER NOT NULL CHECK (line>0),
    account INTEGER NOT NULL CHECK (account>0),
    party INTEGER CHECK (party>0),
    ver INTEGER CHECK (ver>0),
    obs TEXT CHECK (length(obs)=32 AND instr(obs,char(0))=0 AND obs NOT GLOB '*[^0-9a-f]*' AND substr(obs,13,1)='4' AND substr(obs,17,1) IN ('8','9','a','b')),
    debit INTEGER NOT NULL CHECK (debit>=0),
    credit INTEGER NOT NULL CHECK (credit>=0),
    signed INTEGER NOT NULL,
    residual INTEGER,
    vat TEXT CHECK (length(vat)=64 AND instr(vat,char(0))=0 AND vat NOT GLOB '*[^0-9a-f]*'),
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, src, pos, ordinal),
    UNIQUE (c, src, line),
    FOREIGN KEY (c,src,pos) REFERENCES v9_position(c,src,pos) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,account) REFERENCES v9_identity(c,account) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,ver,account) REFERENCES v9_meaning(c,ver,account) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,account,obs) REFERENCES v9_observation(c,account,obs) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (party) REFERENCES tiers(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (src) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (entry) REFERENCES entries(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (line) REFERENCES entry_lines(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((debit=0)<>(credit=0)),
    CHECK (signed=debit-credit),
    CHECK ((ver IS NULL)<>(obs IS NULL)),
    CHECK (residual IS NULL OR residual BETWEEN min(0,signed) AND max(0,signed))
) STRICT;

CREATE TABLE v9_settlement (
    c INTEGER NOT NULL CHECK (c>0),
    src INTEGER NOT NULL CHECK (src>0),
    pos INTEGER NOT NULL CHECK (pos>0),
    allocation TEXT NOT NULL CHECK (length(allocation)=32 AND instr(allocation,char(0))=0 AND allocation NOT GLOB '*[^0-9a-f]*' AND substr(allocation,13,1)='4' AND substr(allocation,17,1) IN ('8','9','a','b')),
    leg INTEGER NOT NULL CHECK (leg>0),
    ordinal INTEGER NOT NULL CHECK (ordinal>0),
    day TEXT NOT NULL CHECK (length(day)=10 AND instr(day,char(0))=0 AND day>='0001-01-01' AND date(day,'+0 days') IS day),
    applied INTEGER NOT NULL,
    prior INTEGER NOT NULL,
    residual INTEGER NOT NULL,
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, src, pos, allocation, leg),
    UNIQUE (allocation, leg),
    FOREIGN KEY (c,src,pos,ordinal) REFERENCES v9_contributor(c,src,pos,ordinal) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (src) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (applied<>0 AND applied BETWEEN min(0,prior) AND max(0,prior) AND residual=prior-applied)
) STRICT;

CREATE TABLE v9_lot (
    c INTEGER NOT NULL CHECK (c>0),
    lot TEXT NOT NULL CHECK (length(lot)=32 AND instr(lot,char(0))=0 AND lot NOT GLOB '*[^0-9a-f]*' AND substr(lot,13,1)='4' AND substr(lot,17,1) IN ('8','9','a','b')),
    origin INTEGER CHECK (origin>0),
    recognized INTEGER NOT NULL CHECK (recognized>0),
    amount TEXT NOT NULL CHECK (instr(amount,char(0))=0 AND (amount='0' OR (amount GLOB '[1-9]*' AND amount NOT GLOB '*[^0-9]*') OR (amount GLOB '-[1-9]*' AND substr(amount,2) NOT GLOB '*[^0-9]*'))),
    policy TEXT NOT NULL CHECK (length(policy)=64 AND instr(policy,char(0))=0 AND policy NOT GLOB '*[^0-9a-f]*'),
    form TEXT CHECK (length(form)=64 AND instr(form,char(0))=0 AND form NOT GLOB '*[^0-9a-f]*'),
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, lot),
    UNIQUE (lot),
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (origin) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (recognized) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE v9_lot_link (
    c INTEGER NOT NULL CHECK (c>0),
    src INTEGER NOT NULL CHECK (src>0),
    pos INTEGER NOT NULL CHECK (pos>0),
    ordinal INTEGER NOT NULL CHECK (ordinal>0),
    lot TEXT NOT NULL CHECK (length(lot)=32 AND instr(lot,char(0))=0 AND lot NOT GLOB '*[^0-9a-f]*' AND substr(lot,13,1)='4' AND substr(lot,17,1) IN ('8','9','a','b')),
    amount INTEGER NOT NULL,
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, src, pos, ordinal, lot),
    FOREIGN KEY (c,src,pos,ordinal) REFERENCES v9_contributor(c,src,pos,ordinal) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,lot) REFERENCES v9_lot(c,lot) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (src) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE v9_lot_action (
    c INTEGER NOT NULL CHECK (c>0),
    lot TEXT NOT NULL CHECK (length(lot)=32 AND instr(lot,char(0))=0 AND lot NOT GLOB '*[^0-9a-f]*' AND substr(lot,13,1)='4' AND substr(lot,17,1) IN ('8','9','a','b')),
    step INTEGER NOT NULL CHECK (step>0),
    mode TEXT NOT NULL CHECK (mode IN ('outstanding','virtual','actual')),
    day TEXT CHECK (length(day)=10 AND instr(day,char(0))=0 AND day>='0001-01-01' AND date(day,'+0 days') IS day),
    authority TEXT CHECK (length(authority)=64 AND instr(authority,char(0))=0 AND authority NOT GLOB '*[^0-9a-f]*'),
    minutes TEXT CHECK (length(minutes)=64 AND instr(minutes,char(0))=0 AND minutes NOT GLOB '*[^0-9a-f]*'),
    entry INTEGER CHECK (entry>0),
    line INTEGER CHECK (line>0),
    prior TEXT NOT NULL CHECK (instr(prior,char(0))=0 AND (prior='0' OR (prior GLOB '[1-9]*' AND prior NOT GLOB '*[^0-9]*') OR (prior GLOB '-[1-9]*' AND substr(prior,2) NOT GLOB '*[^0-9]*'))),
    applied TEXT NOT NULL CHECK (instr(applied,char(0))=0 AND (applied='0' OR (applied GLOB '[1-9]*' AND applied NOT GLOB '*[^0-9]*') OR (applied GLOB '-[1-9]*' AND substr(applied,2) NOT GLOB '*[^0-9]*'))),
    residual TEXT NOT NULL CHECK (instr(residual,char(0))=0 AND (residual='0' OR (residual GLOB '[1-9]*' AND residual NOT GLOB '*[^0-9]*') OR (residual GLOB '-[1-9]*' AND substr(residual,2) NOT GLOB '*[^0-9]*'))),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, lot, step),
    FOREIGN KEY (c,lot) REFERENCES v9_lot(c,lot) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (entry) REFERENCES entries(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (line) REFERENCES entry_lines(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK ((mode='actual')=(entry IS NOT NULL) AND (line IS NULL)=(entry IS NULL)),
    CHECK (mode<>'actual' OR (day IS NOT NULL AND authority IS NOT NULL AND minutes IS NOT NULL))
) STRICT;

CREATE TABLE v9_classification (
    c INTEGER NOT NULL CHECK (c>0),
    y INTEGER NOT NULL CHECK (y>0),
    line INTEGER NOT NULL CHECK (line>0),
    part INTEGER NOT NULL CHECK (part>0),
    schedule INTEGER NOT NULL CHECK (schedule>0),
    amount INTEGER NOT NULL,
    instrument TEXT CHECK (length(instrument)=64 AND instr(instrument,char(0))=0 AND instrument NOT GLOB '*[^0-9a-f]*'),
    term TEXT CHECK (length(term)=64 AND instr(term,char(0))=0 AND term NOT GLOB '*[^0-9a-f]*'),
    event TEXT CHECK (length(event)=64 AND instr(event,char(0))=0 AND event NOT GLOB '*[^0-9a-f]*'),
    rights TEXT CHECK (length(rights)=64 AND instr(rights,char(0))=0 AND rights NOT GLOB '*[^0-9a-f]*'),
    lot TEXT CHECK (length(lot)=32 AND instr(lot,char(0))=0 AND lot NOT GLOB '*[^0-9a-f]*' AND substr(lot,13,1)='4' AND substr(lot,17,1) IN ('8','9','a','b')),
    evidence TEXT NOT NULL CHECK (length(evidence)=64 AND instr(evidence,char(0))=0 AND evidence NOT GLOB '*[^0-9a-f]*'),
    q TEXT NOT NULL CHECK (length(q)=32 AND instr(q,char(0))=0 AND q NOT GLOB '*[^0-9a-f]*' AND substr(q,13,1)='4' AND substr(q,17,1) IN ('8','9','a','b')),
    op TEXT NOT NULL CHECK (length(op)=32 AND instr(op,char(0))=0 AND op NOT GLOB '*[^0-9a-f]*' AND substr(op,13,1)='4' AND substr(op,17,1) IN ('8','9','a','b')),
    PRIMARY KEY (c, y, line, part),
    FOREIGN KEY (c,y,schedule) REFERENCES v9_schedule(c,y,rev) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c,lot) REFERENCES v9_lot(c,lot) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_decision(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (c) REFERENCES companies(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (y) REFERENCES fiscal_years(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (line) REFERENCES entry_lines(id) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (q) REFERENCES v9_request(q) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (op) REFERENCES operations(operation) ON DELETE NO ACTION ON UPDATE NO ACTION DEFERRABLE INITIALLY DEFERRED,
    CHECK (amount<>0)
) STRICT;
```

## Additional indexes

```sql
CREATE INDEX v9_period_end ON v9_period (c, y, rev, last);

CREATE INDEX v9_chart_end ON v9_chart (c, last);

CREATE INDEX v9_request_scope ON v9_request (c, y, kind, issued);

CREATE INDEX v9_observation_account ON v9_observation (c, account, audit);

CREATE INDEX v9_source_locator ON v9_source (c, y, source_id, doc_day);

CREATE INDEX v9_line_origin ON v9_source_line (c, y, line);

CREATE INDEX v9_validation_day ON v9_validation (c, y, day, seq);

CREATE INDEX v9_run_interval ON v9_run (c, y, first, last);

CREATE INDEX v9_contributor_entry ON v9_contributor (c, src, entry, line);

CREATE INDEX v9_settlement_item ON v9_settlement (c, src, pos, ordinal);

CREATE INDEX v9_lot_history ON v9_lot_link (c, lot, src);

CREATE INDEX v9_class_position ON v9_classification (c, y, lot, line);

CREATE UNIQUE INDEX v9_current_image ON v9_observation (c, account) WHERE side='current';

CREATE UNIQUE INDEX v9_balance_party ON v9_position (c, src, account, party) WHERE mode='balance' AND party IS NOT NULL;

CREATE UNIQUE INDEX v9_balance_no_party ON v9_position (c, src, account) WHERE mode='balance' AND party IS NULL;

CREATE UNIQUE INDEX v9_result_group ON v9_position (c, src) WHERE mode='result';
```

## Additional guards

```sql
CREATE TRIGGER v9_boundary_insert BEFORE INSERT ON v9_boundary
WHEN EXISTS (SELECT 1 FROM v9_boundary WHERE rowid=NEW.rowid
        OR (singleton=NEW.singleton)
        OR (conversion=NEW.conversion)
        OR (op=NEW.op))
  OR scfe_fact('v9_boundary', NEW.rowid, NEW.singleton, NEW.conversion, NEW.predecessor, NEW.release, NEW.schema_hash, NEW.a_seq, NEW.a_tip, NEW.b_seq, NEW.b_tip, NEW.witness, NEW.cutoff, NEW.audit, NEW.history, NEW.security, NEW.approval, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_boundary_update BEFORE UPDATE ON v9_boundary
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_boundary_delete BEFORE DELETE ON v9_boundary
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_legacy_insert BEFORE INSERT ON v9_legacy
WHEN EXISTS (SELECT 1 FROM v9_legacy WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y)
        OR (y=NEW.y))
  OR scfe_fact('v9_legacy', NEW.rowid, NEW.c, NEW.y, NEW.flag, NEW.kind, NEW.image, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_legacy_update BEFORE UPDATE ON v9_legacy
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_legacy_delete BEFORE DELETE ON v9_legacy
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_request_insert BEFORE INSERT ON v9_request
WHEN EXISTS (SELECT 1 FROM v9_request WHERE rowid=NEW.rowid
        OR (q=NEW.q)
        OR (op=NEW.op))
  OR scfe_fact('v9_request', NEW.rowid, NEW.q, NEW.c, NEW.y, NEW.kind, NEW.subject, NEW.reason, NEW.revision, NEW.evidence, NEW.maker, NEW.person, NEW.credential, NEW.authorization, NEW.membership, NEW.issued, NEW.expires, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_request_update BEFORE UPDATE ON v9_request
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_request_delete BEFORE DELETE ON v9_request
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_decision_insert BEFORE INSERT ON v9_decision
WHEN EXISTS (SELECT 1 FROM v9_decision WHERE rowid=NEW.rowid
        OR (q=NEW.q)
        OR (op=NEW.op))
  OR scfe_fact('v9_decision', NEW.rowid, NEW.q, NEW.verdict, NEW.checker, NEW.person, NEW.credential, NEW.authorization, NEW.membership, NEW.proof, NEW.at, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_decision_update BEFORE UPDATE ON v9_decision
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_decision_delete BEFORE DELETE ON v9_decision
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_schedule_insert BEFORE INSERT ON v9_schedule
WHEN EXISTS (SELECT 1 FROM v9_schedule WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND rev=NEW.rev)
        OR (q=NEW.q))
  OR scfe_fact('v9_schedule', NEW.rowid, NEW.c, NEW.y, NEW.rev, NEW.prior, NEW.first, NEW.last, NEW.calendar, NEW.evidence, NEW.q, NEW.op, NEW.inventory, NEW.disposition) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_schedule_update BEFORE UPDATE ON v9_schedule
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_schedule_delete BEFORE DELETE ON v9_schedule
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_period_insert BEFORE INSERT ON v9_period
WHEN EXISTS (SELECT 1 FROM v9_period WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND rev=NEW.rev AND n=NEW.n)
        OR (c=NEW.c AND y=NEW.y AND rev=NEW.rev AND first=NEW.first)
        OR (c=NEW.c AND y=NEW.y AND rev=NEW.rev AND last=NEW.last))
  OR scfe_fact('v9_period', NEW.rowid, NEW.c, NEW.y, NEW.rev, NEW.n, NEW.first, NEW.last, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_period_update BEFORE UPDATE ON v9_period
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_period_delete BEFORE DELETE ON v9_period
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_transition_insert BEFORE INSERT ON v9_transition
WHEN EXISTS (SELECT 1 FROM v9_transition WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND rev=NEW.rev AND n=NEW.n AND step=NEW.step)
        OR (q=NEW.q)
        OR (op=NEW.op))
  OR scfe_fact('v9_transition', NEW.rowid, NEW.c, NEW.y, NEW.rev, NEW.n, NEW.step, NEW.was, NEW.becomes, NEW.effective, NEW.at, NEW.cutoff, NEW.drafts, NEW.controls, NEW.q, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_transition_update BEFORE UPDATE ON v9_transition
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_transition_delete BEFORE DELETE ON v9_transition
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_clearance_insert BEFORE INSERT ON v9_clearance
WHEN EXISTS (SELECT 1 FROM v9_clearance WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND item=NEW.item)
        OR (q=NEW.q))
  OR scfe_fact('v9_clearance', NEW.rowid, NEW.c, NEW.y, NEW.item, NEW.cutoff, NEW.category, NEW.age, NEW.finding, NEW.disposition, NEW.evidence, NEW.q, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_clearance_update BEFORE UPDATE ON v9_clearance
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_clearance_delete BEFORE DELETE ON v9_clearance
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_clearance_line_insert BEFORE INSERT ON v9_clearance_line
WHEN EXISTS (SELECT 1 FROM v9_clearance_line WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND item=NEW.item AND line=NEW.line))
  OR scfe_fact('v9_clearance_line', NEW.rowid, NEW.c, NEW.y, NEW.item, NEW.line, NEW.amount, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_clearance_line_update BEFORE UPDATE ON v9_clearance_line
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_clearance_line_delete BEFORE DELETE ON v9_clearance_line
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_identity_insert BEFORE INSERT ON v9_identity
WHEN EXISTS (SELECT 1 FROM v9_identity WHERE rowid=NEW.rowid
        OR (c=NEW.c AND account=NEW.account)
        OR (c=NEW.c AND code=NEW.code)
        OR (account=NEW.account))
  OR scfe_fact('v9_identity', NEW.rowid, NEW.c, NEW.account, NEW.code, NEW.image, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_identity_update BEFORE UPDATE ON v9_identity
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_identity_delete BEFORE DELETE ON v9_identity
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_observation_insert BEFORE INSERT ON v9_observation
WHEN EXISTS (SELECT 1 FROM v9_observation WHERE rowid=NEW.rowid
        OR (c=NEW.c AND account=NEW.account AND obs=NEW.obs)
        OR (obs=NEW.obs)
        OR (audit=NEW.audit AND side=NEW.side)
        OR (side='current' AND NEW.side='current' AND c=NEW.c AND account=NEW.account))
  OR scfe_fact('v9_observation', NEW.rowid, NEW.c, NEW.account, NEW.obs, NEW.audit, NEW.side, NEW.image, NEW.known_from, NEW.source, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_observation_update BEFORE UPDATE ON v9_observation
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_observation_delete BEFORE DELETE ON v9_observation
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_chart_insert BEFORE INSERT ON v9_chart
WHEN EXISTS (SELECT 1 FROM v9_chart WHERE rowid=NEW.rowid
        OR (c=NEW.c AND ver=NEW.ver)
        OR (c=NEW.c AND first=NEW.first)
        OR (q=NEW.q))
  OR scfe_fact('v9_chart', NEW.rowid, NEW.c, NEW.ver, NEW.prior, NEW.first, NEW.last, NEW.reference, NEW.policy, NEW.source, NEW.q, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_chart_update BEFORE UPDATE ON v9_chart
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_chart_delete BEFORE DELETE ON v9_chart
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_meaning_insert BEFORE INSERT ON v9_meaning
WHEN EXISTS (SELECT 1 FROM v9_meaning WHERE rowid=NEW.rowid
        OR (c=NEW.c AND ver=NEW.ver AND account=NEW.account)
        OR (c=NEW.c AND ver=NEW.ver AND code=NEW.code))
  OR scfe_fact('v9_meaning', NEW.rowid, NEW.c, NEW.ver, NEW.account, NEW.code, NEW.parent, NEW.class, NEW.kind, NEW.side, NEW.party, NEW.active, NEW.ar, NEW.fr, NEW.en, NEW.meaning, NEW.source, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_meaning_update BEFORE UPDATE ON v9_meaning
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_meaning_delete BEFORE DELETE ON v9_meaning
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_revision_insert BEFORE INSERT ON v9_revision
WHEN EXISTS (SELECT 1 FROM v9_revision WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND entry=NEW.entry AND r=NEW.r)
        OR (audit=NEW.audit)
        OR (c=NEW.c AND y=NEW.y AND capture=NEW.capture)
        OR (op=NEW.op))
  OR scfe_fact('v9_revision', NEW.rowid, NEW.c, NEW.y, NEW.entry, NEW.r, NEW.previous, NEW.action, NEW.journal, NEW.number, NEW.day, NEW.audit, NEW.capture, NEW.at, NEW.chart, NEW.schedule, NEW.period, NEW.maker, NEW.editor, NEW.image, NEW.op, NEW.predecessor) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_revision_update BEFORE UPDATE ON v9_revision
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_revision_delete BEFORE DELETE ON v9_revision
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_source_insert BEFORE INSERT ON v9_source
WHEN EXISTS (SELECT 1 FROM v9_source WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND entry=NEW.entry AND r=NEW.r))
  OR scfe_fact('v9_source', NEW.rowid, NEW.c, NEW.y, NEW.entry, NEW.r, NEW.category, NEW.doc_day, NEW.ref, NEW.source_id, NEW.purpose, NEW.batch, NEW.file_hash, NEW.original, NEW.evidence, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_source_update BEFORE UPDATE ON v9_source
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_source_delete BEFORE DELETE ON v9_source
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_source_line_insert BEFORE INSERT ON v9_source_line
WHEN EXISTS (SELECT 1 FROM v9_source_line WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND entry=NEW.entry AND r=NEW.r AND ordinal=NEW.ordinal)
        OR (c=NEW.c AND y=NEW.y AND entry=NEW.entry AND r=NEW.r AND line=NEW.line)
        OR (audit=NEW.audit))
  OR scfe_fact('v9_source_line', NEW.rowid, NEW.c, NEW.y, NEW.entry, NEW.r, NEW.ordinal, NEW.line, NEW.audit, NEW.chart, NEW.account, NEW.party, NEW.debit, NEW.credit, NEW.sheet, NEW.coordinate, NEW.original_line, NEW.image, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_source_line_update BEFORE UPDATE ON v9_source_line
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_source_line_delete BEFORE DELETE ON v9_source_line
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_validation_insert BEFORE INSERT ON v9_validation
WHEN EXISTS (SELECT 1 FROM v9_validation WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND entry=NEW.entry)
        OR (entry=NEW.entry)
        OR (c=NEW.c AND y=NEW.y AND seq=NEW.seq)
        OR (audit=NEW.audit)
        OR (op=NEW.op))
  OR scfe_fact('v9_validation', NEW.rowid, NEW.c, NEW.y, NEW.entry, NEW.r, NEW.day, NEW.schedule, NEW.period, NEW.chart, NEW.seq, NEW.at, NEW.validator, NEW.audit, NEW.policy, NEW.proof, NEW.q, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_validation_update BEFORE UPDATE ON v9_validation
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_validation_delete BEFORE DELETE ON v9_validation
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_run_insert BEFORE INSERT ON v9_run
WHEN EXISTS (SELECT 1 FROM v9_run WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND run_id=NEW.run_id)
        OR (run_id=NEW.run_id))
  OR scfe_fact('v9_run', NEW.rowid, NEW.c, NEW.y, NEW.run_id, NEW.first, NEW.last, NEW.stage, NEW.revision, NEW.inputs, NEW.entries, NEW.lines, NEW.result, NEW.proof, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_run_update BEFORE UPDATE ON v9_run
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_run_delete BEFORE DELETE ON v9_run
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_comparison_insert BEFORE INSERT ON v9_comparison
WHEN EXISTS (SELECT 1 FROM v9_comparison WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND run_id=NEW.run_id AND test=NEW.test AND ordinal=NEW.ordinal))
  OR scfe_fact('v9_comparison', NEW.rowid, NEW.c, NEW.y, NEW.run_id, NEW.test, NEW.ordinal, NEW.dimension, NEW.expected_d, NEW.expected_c, NEW.actual_d, NEW.actual_c, NEW.delta_d, NEW.delta_c, NEW.expected_count, NEW.actual_count, NEW.membership, NEW.result, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_comparison_update BEFORE UPDATE ON v9_comparison
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_comparison_delete BEFORE DELETE ON v9_comparison
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_roll_insert BEFORE INSERT ON v9_roll
WHEN EXISTS (SELECT 1 FROM v9_roll WHERE rowid=NEW.rowid
        OR (c=NEW.c AND src=NEW.src)
        OR (src=NEW.src)
        OR (dst=NEW.dst)
        OR (opening=NEW.opening)
        OR (q=NEW.q)
        OR (op=NEW.op))
  OR scfe_fact('v9_roll', NEW.rowid, NEW.c, NEW.src, NEW.dst, NEW.opening, NEW.q, NEW.reminder, NEW.backup, NEW.controls, NEW.external_tie, NEW.at, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_roll_update BEFORE UPDATE ON v9_roll
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_roll_delete BEFORE DELETE ON v9_roll
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_position_insert BEFORE INSERT ON v9_position
WHEN EXISTS (SELECT 1 FROM v9_position WHERE rowid=NEW.rowid
        OR (c=NEW.c AND src=NEW.src AND pos=NEW.pos)
        OR (dest_line=NEW.dest_line)
        OR (mode='balance' AND NEW.mode='balance' AND c=NEW.c AND src=NEW.src AND account=NEW.account AND party IS NEW.party)
        OR (mode='result' AND NEW.mode='result' AND c=NEW.c AND src=NEW.src))
  OR scfe_fact('v9_position', NEW.rowid, NEW.c, NEW.src, NEW.pos, NEW.account, NEW.party, NEW.mode, NEW.net, NEW.dest_line, NEW.allocation, NEW.evidence, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_position_update BEFORE UPDATE ON v9_position
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_position_delete BEFORE DELETE ON v9_position
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_contributor_insert BEFORE INSERT ON v9_contributor
WHEN EXISTS (SELECT 1 FROM v9_contributor WHERE rowid=NEW.rowid
        OR (c=NEW.c AND src=NEW.src AND pos=NEW.pos AND ordinal=NEW.ordinal)
        OR (c=NEW.c AND src=NEW.src AND line=NEW.line))
  OR scfe_fact('v9_contributor', NEW.rowid, NEW.c, NEW.src, NEW.pos, NEW.ordinal, NEW.entry, NEW.line, NEW.account, NEW.party, NEW.ver, NEW.obs, NEW.debit, NEW.credit, NEW.signed, NEW.residual, NEW.vat, NEW.evidence, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_contributor_update BEFORE UPDATE ON v9_contributor
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_contributor_delete BEFORE DELETE ON v9_contributor
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_settlement_insert BEFORE INSERT ON v9_settlement
WHEN EXISTS (SELECT 1 FROM v9_settlement WHERE rowid=NEW.rowid
        OR (c=NEW.c AND src=NEW.src AND pos=NEW.pos AND allocation=NEW.allocation AND leg=NEW.leg)
        OR (allocation=NEW.allocation AND leg=NEW.leg))
  OR scfe_fact('v9_settlement', NEW.rowid, NEW.c, NEW.src, NEW.pos, NEW.allocation, NEW.leg, NEW.ordinal, NEW.day, NEW.applied, NEW.prior, NEW.residual, NEW.evidence, NEW.q, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_settlement_update BEFORE UPDATE ON v9_settlement
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_settlement_delete BEFORE DELETE ON v9_settlement
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_lot_insert BEFORE INSERT ON v9_lot
WHEN EXISTS (SELECT 1 FROM v9_lot WHERE rowid=NEW.rowid
        OR (c=NEW.c AND lot=NEW.lot)
        OR (lot=NEW.lot))
  OR scfe_fact('v9_lot', NEW.rowid, NEW.c, NEW.lot, NEW.origin, NEW.recognized, NEW.amount, NEW.policy, NEW.form, NEW.evidence, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_lot_update BEFORE UPDATE ON v9_lot
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_lot_delete BEFORE DELETE ON v9_lot
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_lot_link_insert BEFORE INSERT ON v9_lot_link
WHEN EXISTS (SELECT 1 FROM v9_lot_link WHERE rowid=NEW.rowid
        OR (c=NEW.c AND src=NEW.src AND pos=NEW.pos AND ordinal=NEW.ordinal AND lot=NEW.lot))
  OR scfe_fact('v9_lot_link', NEW.rowid, NEW.c, NEW.src, NEW.pos, NEW.ordinal, NEW.lot, NEW.amount, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_lot_link_update BEFORE UPDATE ON v9_lot_link
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_lot_link_delete BEFORE DELETE ON v9_lot_link
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_lot_action_insert BEFORE INSERT ON v9_lot_action
WHEN EXISTS (SELECT 1 FROM v9_lot_action WHERE rowid=NEW.rowid
        OR (c=NEW.c AND lot=NEW.lot AND step=NEW.step))
  OR scfe_fact('v9_lot_action', NEW.rowid, NEW.c, NEW.lot, NEW.step, NEW.mode, NEW.day, NEW.authority, NEW.minutes, NEW.entry, NEW.line, NEW.prior, NEW.applied, NEW.residual, NEW.q, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_lot_action_update BEFORE UPDATE ON v9_lot_action
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_lot_action_delete BEFORE DELETE ON v9_lot_action
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_classification_insert BEFORE INSERT ON v9_classification
WHEN EXISTS (SELECT 1 FROM v9_classification WHERE rowid=NEW.rowid
        OR (c=NEW.c AND y=NEW.y AND line=NEW.line AND part=NEW.part))
  OR scfe_fact('v9_classification', NEW.rowid, NEW.c, NEW.y, NEW.line, NEW.part, NEW.schedule, NEW.amount, NEW.instrument, NEW.term, NEW.event, NEW.rights, NEW.lot, NEW.evidence, NEW.q, NEW.op) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE evidence');
END;

CREATE TRIGGER v9_classification_update BEFORE UPDATE ON v9_classification
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_classification_delete BEFORE DELETE ON v9_classification
BEGIN
    SELECT RAISE(ABORT,'SCFE immutable');
END;

CREATE TRIGGER v9_entries_insert BEFORE INSERT ON entries
WHEN scfe_row('entries', 'INSERT', NEW.id, NEW.company_id, NEW.fiscal_year_id, NEW.journal_id, NEW.entry_number, NEW.entry_date, NEW.reference, NEW.description, NEW.status, NEW.total_debit_centimes, NEW.total_credit_centimes, NEW.created_at) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE scope');
END;

CREATE TRIGGER v9_entries_update BEFORE UPDATE ON entries
WHEN scfe_row('entries', 'UPDATE', OLD.id, OLD.company_id, OLD.fiscal_year_id, OLD.journal_id, OLD.entry_number, OLD.entry_date, OLD.reference, OLD.description, OLD.status, OLD.total_debit_centimes, OLD.total_credit_centimes, OLD.created_at, NEW.id, NEW.company_id, NEW.fiscal_year_id, NEW.journal_id, NEW.entry_number, NEW.entry_date, NEW.reference, NEW.description, NEW.status, NEW.total_debit_centimes, NEW.total_credit_centimes, NEW.created_at) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE scope');
END;

CREATE TRIGGER v9_entries_delete BEFORE DELETE ON entries
WHEN scfe_row('entries', 'DELETE', OLD.id, OLD.company_id, OLD.fiscal_year_id, OLD.journal_id, OLD.entry_number, OLD.entry_date, OLD.reference, OLD.description, OLD.status, OLD.total_debit_centimes, OLD.total_credit_centimes, OLD.created_at) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE scope');
END;

CREATE TRIGGER v9_entry_lines_insert BEFORE INSERT ON entry_lines
WHEN scfe_row('entry_lines', 'INSERT', NEW.id, NEW.entry_id, NEW.line_no, NEW.account_code, NEW.tiers_id, NEW.label, NEW.debit_centimes, NEW.credit_centimes) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE scope');
END;

CREATE TRIGGER v9_entry_lines_delete BEFORE DELETE ON entry_lines
WHEN scfe_row('entry_lines', 'DELETE', OLD.id, OLD.entry_id, OLD.line_no, OLD.account_code, OLD.tiers_id, OLD.label, OLD.debit_centimes, OLD.credit_centimes) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE scope');
END;

CREATE TRIGGER v9_audit_log_insert BEFORE INSERT ON audit_log
WHEN scfe_row('audit_log', 'INSERT', NEW.event_id, NEW.occurred_at, NEW.event_type, NEW.entity_type, NEW.entity_id, NEW.company_id, NEW.fiscal_year_id, NEW.before_json, NEW.after_json, NEW.actor_id, NEW.operation_id, NEW.source) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE scope');
END;

CREATE TRIGGER v9_audit_meta_update BEFORE UPDATE ON audit_meta
WHEN scfe_row('audit_meta', 'UPDATE', OLD.id, OLD.activated_at, OLD.operation_id, OLD.writing, NEW.id, NEW.activated_at, NEW.operation_id, NEW.writing) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE scope');
END;

CREATE TRIGGER v9_seal BEFORE INSERT ON operations
WHEN scfe_seal(NEW.seq,NEW.event,NEW.operation,NEW.body) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'SCFE incomplete');
END;
```

## Three replacement definitions

Only the following existing names change, exclusively in a separately approved staged successor. The original unconditional triggers remain in SCFD.

```sql
CREATE TRIGGER candidate_fiscal_years_insert BEFORE INSERT ON fiscal_years
WHEN scfe_close('fiscal_years', 'INSERT', NEW.id, NEW.company_id, NEW.year_label, NEW.start_date, NEW.end_date, NEW.is_closed, NEW.created_at) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'Candidate write blocked');
END;

CREATE TRIGGER candidate_fiscal_years_update BEFORE UPDATE ON fiscal_years
WHEN scfe_close('fiscal_years', 'UPDATE', OLD.id, OLD.company_id, OLD.year_label, OLD.start_date, OLD.end_date, OLD.is_closed, OLD.created_at, NEW.id, NEW.company_id, NEW.year_label, NEW.start_date, NEW.end_date, NEW.is_closed, NEW.created_at) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'Candidate write blocked');
END;

CREATE TRIGGER candidate_fiscal_closings_insert BEFORE INSERT ON fiscal_closings
WHEN scfe_close('fiscal_closings', 'INSERT', NEW.source_id, NEW.destination_id, NEW.opening_id, NEW.operation_id) IS NOT 1
BEGIN
    SELECT RAISE(ABORT,'Candidate write blocked');
END;
```
