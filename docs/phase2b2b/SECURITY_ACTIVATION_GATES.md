# Production activation remains blocked

The proposed joint v8 cutover still applies. This development revision exercises authentication only. Never promote a rehearsal or issue a compliance claim from these results.

|Gate|Evidence still required|
|---|---|
|2B.2C authorization|Default denial at every service, transaction, queued operation and output. Verify explicit company membership, scoped grants, independent approvals, separation of duties and current revisions. No inherited company access for global administrators.|
|2B.3 accountability|Connection-bound actor, session and operation checks with mandatory atomic append and exact audit links. Prove independent SQL refusal and rollback before lifting any freeze. Protect operational intent, outcomes, privacy consultation and update history with reconciliation and retention review. Preserve historical NULL actors.|
|Recovery|Approve independent key custody, non-replayable external checkpoints, backup encryption, escrow, generation succession, verified pre-restore copies and clean-machine recovery drills. Preserve existing restore markers and rollback behavior. See [recovery criteria](PASSWORD_CHANGE_AND_RECOVERY.md).|
|Workstation|Verify Windows ACLs, session-lock notifications and suspend/resume, trusted time, protected storage, dependency provenance, offline packaging, native binary hashes and target latency and memory limits. Expand the common-password blocklist with a licensed, maintained, multilingual local source.|
|Release|Independent security integration review, privacy and accounting review, Linux and independent Windows results and explicit owner approval.|

## Windows deployment boundary

Use separate named standard users, custodians and a trusted maintenance or service identity. On local NTFS protect the installation directory and its parent, machine-scoped custody (for example under ProgramData), routing pin, database and SQLite sidecars, maintenance locks and history, snapshot directories, staging, temporary files, dumps and recovery media. Disable unsafe inherited permissions. Restrict create, replace, rename, delete-child, change-permission and ownership rights as well as read/write. Protect code, dependencies and launch configuration against substitution. Keep signing keys outside the installation under separate OS or hardware-backed custody. Use managed device encryption, separately encrypted removable backups and independent protected recovery keys.

Test with distinct OS identities on a disposable installation. Record effective permissions and denial of unauthorized reads, writes, renames, deletion, replacement and key use, including through parent directories. Verify the authorized identity can acquire locks, persist and reopen checkpoints and recover interrupted operations under the approved procedure. Repeat after installation, upgrade and restore. A single account, a POSIX mode check or an ACL listing alone is insufficient.

This in-process application needs file access under its execution identity. A person with equivalent file or process control can read unencrypted SQLite, guess offline, alter code or roll back local evidence. A privileged Windows administrator can defeat application checks. Mutually untrusted users require separately trusted execution and storage. Local timestamps, digests and file identifiers aid mismatch detection only. Complete rollback resistance requires an independent current witness.

No passwords are written to settings or managed clipboard history. The application does not transmit credentials. Protect the OS clipboard, input methods, crash dumps, swap and debugger access. Python, Qt and native hashing libraries may retain copies in memory. Restrict names, verifier material, custody records, attempt metadata and snapshots to their authorized purpose. Review retention, access records and lawful disposition independently.
