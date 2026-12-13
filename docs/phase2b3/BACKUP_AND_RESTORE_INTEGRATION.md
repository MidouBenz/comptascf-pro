# Backup, publication and recovery

Conversion retains a manually verified SCFC snapshot inside the private vault. It uses SQLite backup under writer exclusion, typed source comparison, exact schema and integrity checks, checksum and manifest, synchronized publication and reopening. Normal v7 backup, replacement and daily settings paths remain closed to the held candidate. BackupService records attempted SCFD backup, integrity and restore refusals using stable codes when evidence is available.

## Retaining operational evidence on synthetic fixtures

Both custodians verify the exact selected heads and independently sign the bytes from journal_store.backup_request(path, vault). backup_journal requires both signatures for this cut and this fixed local destination. A signed selection serves as the edition reference. The operation UUID names a unique .journal.bak file under custody. No user path is accepted.

B records intent with the authorization digest. Copy the committed journal including that intent into a private stage. Compare all logical events, synchronize and digest the stage. Append a staged observation. Preserve the signed manifest and publish without replacing another file. Verify scope, signed authorization, expected prefix and staged checksum against the published artifact, then append the receipt. A crash after publication can be reconciled without republishing. An absent file leaves a hold. A staged digest alone proves no release. The copy excludes its own subsequent staged and verified observations. Preserve those in the original B history.

## Recovery hold

* Single-source rewinds conflict with the retained tip, seals, security binding, header receipts or current history. Replaced credentials, consumed handoffs, revocations, disabled accounts and proposals are covered by security digests. A restore marker blocks startup before authentication.
* Preserve existing verified pre-restore copies and previous journal history. Do not replace B alongside A. A full local rewind, including every witness, can defeat purely local checks. Require an independent current witness, determine intervening losses and preserve both branches.
* Future recovery must authorize an explicit successor generation, isolate credentials and grants, review pending approvals and consumed evidence, verify identity succession, reconstruct links and test a clean recovery before any release. SCFD provides no restore entry point or automated repair.

Retained local rehearsal images are unencrypted. They have the same physical risk as their source. Independent protected backup, encryption, archive custody and destination approval are outstanding. Accounting export, printing, inspection and regulatory publication remain gated.
