# Self-service change and recovery

## Available operation

Only the subject of a valid capability can change their password. The service reads the bound current revision, reserves an attempt, verifies the exact current password and rejects reuse of that same string. The existing creation policy requires 15 or more code points, at most 4,096 UTF-8 bytes, no single repeated character and no exact match in the small local blocklist. It generates a fresh independent Argon2id salt outside the database transaction.

The service reacquires exclusion, checks expiry, cancellation, identity, revision and reservation, then permits precisely the intended update on a private connection. The candidate trigger preserves user ID and rowid, requires a different verifier and increments the revision by one. The SQL predicate matches user, revision and verifier. A row-count mismatch aborts. Schema and contents are checked again. No account is enabled and no grant or accounting event is written.

Before commit the external checkpoint is replaced with a pending digest. After commit a separate writer reopens and verifies the exact expected result before publishing the new binding. The local session is revoked and all other clients fail validation on the changed binding. A precommit failure rolls back SQLite. A pending checkpoint after a crash on either side of commit blocks access, even if SQLite rolled back. Preserve all evidence. Never assume an error proves the old password is current. No automated retry or repair exists.

## Disabled transitions and future acceptance criteria

|Situation|Required design and acceptance test before enabling|
|---|---|
|Administrator reset|2B.2C must verify a fresh authorized requester, distinct approver and nominated recipient. Require expiring single-use handoff, recipient-chosen password, session invalidation and 2B.3 evidence. Reject self-approval, replay and a stale target revision.|
|Only administrator loses access|Start under offline quarantine with independent owner and operator custody. Verify separate externally retained key pins, the latest trusted principal checkpoint, fresh nonce, target UUID, installation, lineage, generation, purpose and expiry. Both custodians sign identical bytes. Permit only supervised credential re-enrollment for that identity. Test missing keys, one signature, substitution, duplicate consumption, crash reconciliation and no privilege expansion.|
|Restore with old credentials or disabled users|Retain verified pre-restore evidence and deny all recovered credentials, sessions and grants. Compare the current external revocation inventory, restriction orders and later history. Fork a new generation, reconcile losses, require fresh enrollment and independent regrant. Test same-inode rollback, foreign lineage, interrupted restore and inability to reactivate a disabled principal.|
|Missing state, keys or trust|Keep the installation closed. Escalate to independently verified disaster recovery with matched off-device evidence. Test deletion of users, pins and receipts, marker substitution and an untrusted backup. None may grant a replacement identity.|

The current recovery entry point only raises a denial and emits an ephemeral rejection descriptor. No general reset, automatic credential restoration, security question, emergency password or marker-reset path exists. Enrollment receipt reconciliation in 2B.2A only acknowledges a matching existing grant. It cannot repair a 2B.2B checkpoint or establish current recovery authority.
