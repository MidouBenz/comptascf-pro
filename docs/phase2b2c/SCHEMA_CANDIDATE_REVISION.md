# Explicit development revision and evidence

Production stays at user_version 7. All development formats retain user_version 8. The original installation format and signed first nomination are unchanged.

| application_id | Accepted path |
|---|---|
| 0 | Phase 2B.2A preparation and first supervised enrollment. No direct SCFC upgrade. |
| 0x53434642 (SCFB) | Existing authentication rehearsal. Convert only after the signed [2B.2B procedure](../phase2b2b/CONTROLLED_STARTUP.md). |
| 0x53434643 (SCFC) | Restricted authorization rehearsal only. No automatic conversion, second conversion or downgrade. |
| Other or inconsistent | Stop and preserve artifacts. |

## Conversion on an isolated fixture

1. Establish current predecessor provenance and review both pinned keys outside the application. Call app.rbac_store.upgrade_request(database, custody). Both original custodians independently verify and sign the exact canonical bytes covering purpose, identity, anchor, signed authentication predecessor and checkpoint binding. Do not sign an unverified restore.
2. Pass owner_signature and operator_signature to app.rbac_store.upgrade. Under the maintenance, lifetime and custody locks and the SQLite writer it recomputes the request, verifies signatures, retains a verified manual predecessor snapshot and compares all objects and typed rows. Verify the returned Snapshot independently with snapshots.verify and a full comparison. The authorization approval and startup commitment are external. The original hold remains.
3. The transaction adds four STRICT tables and twelve triggers, replaces only the necessary candidate identity write guards, links the original administrator to its signed reference, checks unchanged original identity rows and updates application_id. All 109 accounting triggers and 45 business freezes remain. The SCFC total is 179. No sequence allocation or historical attribution occurs.
4. Publish a pending external digest before commit. Reopen the exact candidate, recheck signed custody, schema, history, FK and integrity, compare the pending digest and publish the matched checkpoint. Preserve installation attempt state. An interrupted conversion needs offline investigation. Never clear pins or sign a retry to force access.

## Durable state

* principals maps each immutable user to a unique accountable person reference. Users and current credentials retain their original fields. Global roles accept only Administrator.
* memberships stores a fixed role, composite user/company key, active state and revision. Active assignments exclude global roles. Regrant updates a revoked row. Prior changes survive in the proposal and decision evidence.
* proposals stores the immutable target, maker, request ID, expiry, canonical changes, scope and revision evidence. The unique handoff commitment prevents reuse. decisions records approvals, rejections, expiry and consumption. Enrollment consumes an approved request or the two-signature bootstrap exception. No reset grant exists.
* SQL guards require the private connection's specific table, action and key for supported administrative mutations. Ordinary connections have no such callback. Credential updates retain the exact old revision and one-step trigger. Application policy selects the action and authorizes it before opening the guard. A process controlling SQLite functions, files or DDL can defeat application controls.

Every rehearsal security transition records the request or outcome in the same transaction as its effect. Missing evidence aborts. Before commit, the external pending checkpoint covers all eight security tables. The confirmed binding includes that state, predecessor chain and file metadata. A crash before publication may leave a committed or rolled-back database and an unresolved pending record. Preserve the entire directory, vault, pin, predecessor and sidecars. No automatic repair or retry. This protocol cannot make two files atomic.

Legacy restore rejects candidates and held targets. Protected SCFC snapshot creation, automated backups and normal backup settings/history are closed. Low-level integrity inspection remains available for trusted offline maintenance. A database-only rewind of assignments, disablement, consumed approvals or credentials conflicts with current external state. Replacing the entire installation and witness together is outside this guarantee. See [recovery gates](SECURITY_ACTIVATION_GATES.md).
