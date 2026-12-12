# 06 · Electronic event journal | G28, G29, G41, G44

**Inherited requirement.** Decree 09-110 art 18, JO 21 p5, as reviewed in [Phase 2A §18](../phase2a/13_COMPUTERIZED_ACCOUNTING_COMPLIANCE.md), covers every software operation in the *journal électronique des événements*. Preserve author, workstation, date and time, type and data or parameters involved. File form, aggregation, automatic work, cancellations and failed attempts require professional confirmation. The following storage split, UTC, IDs and failure policy are engineering proposals. Maintain a named, independently readable journal file projected from both durable sources with a completeness index. Seek approval of this physical form before relying on it.

## Extend the v7 record without changing its meaning

`app/audit.py` takes ordered before/after JSON for seven tables. It recovers scope on cascading line deletion from the header deletion event. `phase1b2_append` and `authorize` protect the append window, `_append` checks skipped inserts, and `phase1b3_record` records the inverse. `actor_id` must be NULL, source is sqlite, and operation ID is nullable. Preserve those columns, values and triggers. In Phase 2A, 186 events had zero actors. A workstation label, company, first admin or nearby timestamp cannot identify them.

* Record the v7 boundary (database lineage, high water ID and verified snapshot digest) at conversion. For new operations use a unique 128-bit random operation ID compatible with the current token. Within the same writer transaction append an immutable operation header and explicit links to each affected audit event ID. Check operation, scope, actor and session binding, expected event set and no unlinked new row before commit. Never join by operation ID alone across restored histories. Historical rows display **unknown — pre-attribution**. A missing required new link is an integrity incident.
* Header contract — event UUID, lineage and generation, stream sequence, operation and parent IDs, UTC occurrence with subsecond precision, accountable principal and initiator for jobs, installation ID, non-secret session reference, company, year set, operation type/category, entity keys, bounded parameter evidence, outcome, reason where needed, app build, schema and policy versions. Link before/after references to existing snapshots. No duplication of free text. A failed login identifies the claimed identity only as unverified and has no invented authenticated author. Distinguish system scope from missing context.
* Add positive connection-bound checks modeled on `closing_allowed` plus append and conflict guards per [10](10_PROPOSED_DATA_MODEL.md). No change to the ordered list in `closing._finish` or counts in `commit_batch`. Move settings into managed writes. Never put security failures into a transaction about to roll back.

```mermaid
sequenceDiagram
  participant S as Service
  participant J as Protected operational journal
  participant D as Accounting SQLite
  S->>J: Durable intent with correlation ID
  S->>D: Reserve writer and recheck scope
  alt Checks and event links complete
    S->>D: Commit changes and immutable success together
    S->>J: Acknowledge committed ID
  else Rejection or rollback
    S->>D: Roll back any pending write
    S->>J: Append denial or confirmed failure
  end
```

**Two durable sources.** Keep the operational journal in an ACL-restricted local append-only store outside the database replacement path. Serialize its own short transactions. No assumption of atomic writes to two files. Record intent before consequential work and a final record after verification. The accounting commit is authoritative for accounting success. An outage after commit leaves pending reconciliation, never a second posting or a false failure. On restart match IDs to committed headers, manifests, restore markers and pre-restore copies. Deduplicate acknowledgments, preserve uncertain outcomes and block dependent activity until resolved. If evidence storage fails, withhold new protected work or disclosure, allow lock/logout and emergency containment, alert the custodian and register any unrecoverable gap. No promise to record an event when no medium works.

For a read, append scope and outcome before releasing data. A file needs intent, staged digest, release authorization and a verified publication receipt. A crash across publication requires checking the artifact. Keep read/preflight evidence external so `closing._revision` (`data_version`, `total_changes`) stays valid. Project a consistent high-water mark from each stream, distinguish referenced acknowledgments from distinct operations, and log journal consultation after its selected cutoff without recursively logging internal journal writes.

## Operation inventory for implementation

|Path|Minimum contextual evidence beyond header|Durable source|
|---|---|---|
|Entry, draft, lines, seed, account, journal, party, company and year CRUD|Action, IDs and links to affected rows, old/new eligibility, cascade coverage|Accounting commit|
|Validation, inverse, restricted adjustment|Decision, reason reference, original and generated IDs, effective date|Accounting commit|
|Period and annual close, preflight, AN|Proposed scope, reminder, reviewer, controls, backup ID, year pair and contributing lines|External preview and backup, accounting commit|
|Excel template, preview, cancel, commit|Mode, digest, parameters, counts, batch ID and voucher links, safe error code|External attempts, accounting commit|
|Login, delay, lock, unlock, logout, session expiry and unknown user|Verified status, reason code, installation, correlation, no secret|Operational|
|Enrollment, reset, grant/revoke and settings|Target, approver, revision, nonsecret differences including external preferences|DB changes with commit, external actions in operational store|
|Navigation to data, search, view, audit pages, print, export, reissue|Operation, approved purpose, scope, filter references, edition ID, recipient reference and result|Operational, linked edition record|
|Archive, recovery, backup, restore, retention and verification|Capture boundary, generation pair, job ID, manifest, marker stage, custody and result|Operational outside replacement|
|Migration, installer, update or reversion|Source and destination versions, verified release digest and linked update-content journal|Operational plus distinct art 22 journal|

Maintain a release inventory of each callable operation, input and negative outcome mapped to this table. New unclassified calls fail closed. Restrict logs to allowlisted IDs, reason codes and needed facts. Never capture passwords, hashes, recovery material, capability tokens, arbitrary exception text, workbook content or unnecessary personal fields. Existing `_FIELDS` includes party phone/address and tax identifiers. Restrict raw evidence, mask normal displays, prohibit new sensitive free-text uses and have counsel review existing snapshots before any future minimization change. Preserve originals and append protections.

## Installation and integrity

Generate a random installation UUID once with the OS CSPRNG. Store under machine-scoped, ACL-restricted Windows ProgramData outside the database and backup replacement, with creation time, release and optional nonpersonal station label. Register each installation separately. Do not derive identity from machine names, networks, MAC addresses, people or hardware serials. Rename and database relocation on the same installation keep the ID. Restoring a database retains historical stations and uses the executing installation for new events. Reinstall or replacement issues a new ID and documents succession. Re-enroll cloned or duplicate installations, quarantine ambiguous history. No shared SQLite network drive. Future stations need independent enrollment, distinct sequences and a supported coordination boundary.

Use immutable event UUIDs and per-stream counters to handle timestamp ties, clock rollback and reused SQLite IDs. Record anomalies. Consider canonical length-framed hash chains with periodic signed checkpoints under separate custody. Local hashes detect accidental change against a trusted reference. A privileged operator can rewrite both history and local anchors. Independent time or rollback assurance requires external witnesses or protected write-once custody. Protect and back up the operational store itself. See [07](07_PERSONAL_DATA_PROTECTION.md) for the distinct restricted-purpose privacy log.
