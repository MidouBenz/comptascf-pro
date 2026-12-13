# Schema 8 development revision SCFD

Production user_version remains 7. All four development revisions retain user_version 8. No old identifier changes meaning. The unrevised enrollment format (application_id zero), SCFB and SCFC retain their previous isolated contracts. Only a verified, sealed SCFC is eligible for SCFD (0x53434644). Old readers reject the new identifier. An interrupted upgrade, unknown revision, reapplication, automatic migration, downgrade or direct skip is refused.

## Authorized isolated conversion

1. Create a synthetic working copy with the existing candidate, enrollment, authentication and RBAC procedures. Close clients. Never direct these tools to an owner's database.
2. Obtain app.journal.upgrade_request(path, vault). Verify the installation and both original independent pins, predecessor binding, authorization approval, boundary, historical digests and fresh generation. Both custodians sign the exact canonical bytes. No private key is installed.
3. Call upgrade with owner_signature and operator_signature. The procedure rechecks under exclusion, records approval, initializes B, records intent, retains a verified predecessor in the private vault and verifies the first enrollment receipt. It extends the startup pin and installs A in one SQLite transaction. It compares original security and history digests, appends the initial header and publishes a pending external state.
4. After commit, reopen and compare the expected security digest and publish the matching binding before acknowledgment. Verify both tips, the predecessor snapshot and approval independently. Any interruption requires the [restart procedure](RESTART_RECONCILIATION.md). Do not delete a pin, retry conversion or use a predecessor as an active database.

## Object audit

The 179 SCFC triggers grow to 189. All 109 accounting definitions and SCFC security guards remain. Of 45 business freeze triggers, exactly seven change from unconditional refusal to private positive gates. They cover entries INSERT, UPDATE and DELETE, entry_lines INSERT and DELETE, audit_log INSERT and audit_meta UPDATE. Ordinary clients lack the functions. The other 38 freezes remain unconditional.

New STRICT generation and operations tables each have three append or immutability guards. STRICT audit_links has three more plus an AFTER INSERT trigger on audit_log. Links have an operation index, primary audit ID, lineage, generation, FK to the original event and deferred header FK. No new unique index on audit_log, no change to before/after snapshots and no rewrite of reversal, import or close triggers. The independent B file has three additional guards excluded from the accounting count.
