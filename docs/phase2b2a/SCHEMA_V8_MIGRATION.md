# Isolated v8 candidate migration

**Do not run on operational data.** Production remains schema 7. `app.migrate` still targets the approved versions through v7. Desktop startup never prepares v8. Only the [supervised maintenance API](FIRST_ADMIN_ENROLLMENT.md) prepares an isolated copy. The `v8-2B.2A` format is disposable. See [joint release criteria](SECURITY_ACTIVATION_GATES.md).

## Source and transaction

* Start with restricted, local synthetic storage. Keep backups and original environments separately. A new candidate requires an absent target with no SQLite sidecars. Migration requires an existing regular single-link file. Backup names and targets with snapshot manifests are refused. A missing or zero-byte migration source cannot start enrollment.
* Reserve operation, exclusive database lifetime and custody locks in that order. Refuse unresolved restores. Create a persistent maintenance hold outside the database and establish fresh random installation and lineage identifiers. A preexisting verified candidate with matching custody and keys is a migration no-op, including after enrollment. A no-op never issues a challenge or unlocks the installation.
* Under one `BEGIN IMMEDIATE` with foreign keys, recursive triggers and full synchronous writes, recognize approved legacy v0 and v1–7 definitions. Require the full named DDL inventory, including original trigger text. Allow historical indentation variation in tables. Reject custom extensions for candidate review. The existing production legacy converter retains its own supported extension behavior.
* Check integrity, foreign keys, integrity rules and exact posting totals. Before conversion a separate SQLite reader copies the committed image including WAL content. Reopen the unique pre-v8 backup, check schema and integrity, compare ordered schema and typed row digests, and retain its file SHA-256. Preserve this file after subsequent failure. Reuse the existing v0–7 steps in the same transaction. Legacy REAL conversion still requires unambiguous integer centimes. Keep the v4 audit rebuild checks. For a fresh installation construct the empty v7 base inside that transaction without demo records.
* Validate the v7 base including reversal, closing and import history. Record the original audit high-water event ID (zero if empty) and SHA-256 over typed length-framed rows in table name and rowid order, including rowids and sqlite_sequence. Add candidate objects and the pending singleton. Set `user_version=8` transactionally. Reinspect definitions, original digest, identity relationships, checks, FK and integrity before commit. Independently reopen and verify the external binding before writing verification evidence. Enrollment requires that evidence.
* On transaction failure SQLite rolls back the changes. Retain any hold, isolated copy, evidence and verified predecessor. An interruption after commit without external verification stays blocked. Do not clear the hold or retry as a fresh installation. Investigate offline and rebuild a new isolated rehearsal from a verified original under new authorization. No down-migration.

## Additive objects

|Object|Purpose|
|---|---|
|users|Immutable UUID, original login, unique normalized key, separate display name, status and authorization revision|
|credentials|One user FK, encoded Argon2id verifier and credential revision|
|global_roles|User FK and unique composite global Administrator assignment|
|installation_state|Format, installation, lineage, origin, source version, predecessor digest, historical cutoff and digest, custody commitment, pending or sealed status, consumed ID and first user FK|

All four are STRICT tables. The 109 existing triggers remain. An additional 45 triggers freeze inserts, updates and deletes on the 15 original application tables. Twelve guard the four new tables, allowing only single bootstrap inserts and the one pending-to-sealed update on the maintenance connection. One additional guard freezes the historical boundary and trust fields. There are 167 triggers in total. SQLite internal sequence state is verified in the history digest. The freeze is temporary until the jointly approved full write invariant exists. Schema modification, custom callback registration and arbitrary host code are outside the DML boundary.

No historical user, operation, session or station is inferred. Preserve every original NULL actor, existing operation identifier, JSON snapshot, centime amount, fingerprint and sequence. The boundary is metadata, never retroactive attribution.

## Backup and recovery

The manual snapshot path supports candidate capture and offline verification. It checks version, exact triggers, schema, identity cardinality, canonical login, verifier profile, historical digest, foreign keys and integrity. It compares the staged typed contents including principal and credential rows against the pinned source before publication. Existing manifest fields contain file checksum, size, schema, kind and timestamp only. Restrict every copy like the original. Verification does not authenticate provenance or the external installation.

Candidate automatic rotation and pre-closing are blocked. The production restore service rejects a candidate source or destination. A v7 backup cannot downgrade a held candidate. Ordinary v7 restore still requires confirmation, exclusive access, a verified pre-restore backup, durable markers and verified installation or rollback. Preserve pre-restore evidence and all pre-migration backups. An externally restored image remains unusable for accounting. Never restore the vault from the database backup.

Future recovery must invalidate sessions, disable restored credentials and grants, verify independent current authority, preserve revocations, investigate losses, fork the generation and reconcile both histories. Require the [activation matrix](SECURITY_ACTIVATION_GATES.md) and 2B.6 recovery drills. There is no complete rollback protection against coordinated replacement of local files.
