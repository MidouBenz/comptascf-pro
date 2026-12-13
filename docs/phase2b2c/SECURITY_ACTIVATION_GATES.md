# Production remains closed

Only the isolated authorization rehearsal is submitted for review. No product release, FEC implementation, regulatory conclusion or approval for the next phase follows.

## Evidence boundary for Phase 2B.3

| Service event | Current evidence and failure behavior |
|---|---|
| Enrollment, enable, disable, profile, role and membership requests | Immutable proposals with requester, target, installation, changes, expiry and revisions. Reject failed inserts. |
| Independent decisions and final recipient actions | Decisions keyed by request and outcome. Recheck reviewer and revision, append with the effect. External custody signatures for recipient completion and owner evidence for grants. No success release before verified checkpoint. |
| Denials, authentication, step-up, administrative decisions and revocation | Bounded local Authentication.events descriptors carry kind, UTC nanoseconds, correlation and optional non-secret session reference. Successful administrative requests and decisions correlate by request UUID. These diagnostics can be lost. |
| Reset or recovery | Unsupported requests are denied. No successful reset event or reset credential exists. A future reset needs request, distinct approval, recipient proof, credential change, revocation and final delivery evidence. |
| Business reads, attempts, writes and outputs | Withheld. Existing v7 audit stays intact and all historical actors remain NULL. |

The evidence tables are workflow state. They do not implement the [electronic event journal](../phase2b0/06_ELECTRONIC_EVENT_LOG_DESIGN.md). Require protected operational intent, denial and outcome streams, transaction-bound actor, station, installation, generation, session reference, sequence, UTC, operation ID, lawful parameter evidence and exact audit event links. Prove coverage, independent consultation, outage behavior, reconciliation after interruption and retention. Never log passwords, verifiers, raw handles, signing keys or personal payloads in operational diagnostics. Keep lock and containment available on evidence failure.

## Release checklist

* Integrate the fixed catalog with every protected service, worker, accounting transaction, output, administrative and maintenance path. Preserve all company isolation and maker checks. Require trusted draft preparer and last editor, period controls, independent totals, output scope and disclosure approval. Complete mandatory Phase 2B.3 append and actor checks before lifting any freeze.
* Verify external enrollment, person uniqueness, company-owner authority, role combinations, staffing, recipient verification and recovery custody. Do not enable resets or final-administrator replacement under ordinary permissions.
* Phase 2B.6 must independently witness the latest revocation inventory and journal high-water marks, protect keys, encrypt backups and test restoration on a clean machine. Preserve verified pre-restore copies. Quarantine restored principals, memberships, roles, sessions, pending requests and consumed evidence. Reject old credentials and reset evidence. Establish a new generation, reconcile intervening losses and require supervised enrollment and reviewed regrants. Test missing, old, interrupted and foreign checkpoints including replacement of all local artifacts.
* Verify distinct Windows identities and NTFS ACLs on parent folders, code, launch configuration, DB, sidecars, pin, custody, maintenance, backups, restore areas, logs, temporary files and dumps. Test unauthorized read, overwrite, delete-child, rename, replacement, permission change and key use. Verify authorized lock, sync and reopen. Repeat after upgrade and restore. Test native lock, fast user switching and suspend/resume before repaint. Require trusted time, protected executable and dependency distribution, offline wheel and binary provenance and resource qualification.
* Expand and maintain the multilingual password blocklist. Review custody, privacy notices, lawful bases, masking, restrictions, evidence access, retention and disclosure mandates independently. Obtain independent security, privacy and accounting integration review, Linux and native Windows evidence and explicit owner approval.

SQLite protects integrity against ordinary application errors. OS file protection and external custody are separate controls. A privileged host administrator or anyone controlling the application process can defeat local protections. Mutually untrusted workstation users require separately trusted execution and storage under a reviewed deployment architecture.
