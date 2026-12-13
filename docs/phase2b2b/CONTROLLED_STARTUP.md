# Controlled startup and explicit revision

|Input or state|Outcome|
|---|---|
|Default unbound empty location or approved v7|Existing unsecured legacy initialization or operation. The normal database lifetime guard checks for holds and restore markers.|
|Deliberately new security rehearsal|Use isolated preparation and named enrollment. No enrollment on desktop startup.|
|Pending, sealed 2A without approval, unsupported revision or incomplete evidence|Stop. No shell, demo data, automatic conversion or login grant.|
|Verified revised v8|Show only the development login. Fresh proof and validation are required before showing the user name and self-service controls.|
|Missing file, invalid location, changed lineage, inconsistent pin, interrupted restore or stale checkpoint|Quarantine and preserve all evidence. Never retry through legacy startup.|

The default desktop checks a startup pin outside the data directory at `.comptascf-security.json` under the installation root. Custom isolated paths use a sibling with suffix `.security.json` appended to the database name. Preparation writes the pin before conversion. The independent maintenance hold remains mandatory. Either record blocks ordinary database sessions and production restore. A surviving v8 image is rejected for accounting even without either record. The only explicit path switch, `--security DATABASE`, always requires valid security state and cannot select legacy operation. Other switches are refused. An unbound v7 installation has no historical proof of provenance. Coordinated removal of every independent indicator plus replacement of the data cannot be distinguished from unbound legacy storage. Protect the installation root separately and require external custody before release.

## Sealed 2A to 2B

Only use reviewed disposable copies. Keep both original custodian keys separate. Finish pending enrollment under [the existing protocol](../phase2b2a/FIRST_ADMIN_ENROLLMENT.md). An approved original sealed 2A may predate the routing pin. No previous enrollment record needs to be discarded.

1. Under independent custody verify the installation, prior snapshot, external receipts and current principal and verifier provenance. Obtain `app.auth_store.upgrade_request(database, custody)`. Both original custodians must independently verify and sign the exact canonical bytes, covering purpose, anchor, receipt and typed security-table digest. Do not sign an untrusted restored image.
2. Call `app.auth_store.upgrade(database, custody, owner_signature=..., operator_signature=...)`. It recomputes the request, verifies both signatures, retains a verified manual snapshot with a full schema and row comparison under writer exclusion and records one external approval and routing commitment. It checkpoints to DELETE journal mode, revalidates and transactionally replaces only the candidate credential update guard and sets SQLite application ID `0x53434642` (SCFB). The original signed format field remains `v8-2B.2A`. User version stays 8. Old candidates have application ID zero and the original exact guard. Unknown or inconsistent combinations fail validation.
3. The service reopens, verifies again and publishes a custody checkpoint. Login requires agreement of all records. A failure after approval leaves the installation blocked. Preserve the backup, working file, sidecars, maintenance directory, startup pin and vault. Do not repeat the transition, clear evidence or downgrade. If trust cannot be established, keep it quarantined pending separately authorized recovery.

No user, role or session table was added. All 109 accounting triggers and 45 freeze triggers remain. There are still 167 triggers. Manual snapshots can verify either candidate format offline. The normal restore service cannot install either or overwrite a held target. An intact backup alone proves neither currency nor authorization.

## Isolated Linux rehearsal

From the repository in a trusted interactive terminal with the reviewed Python 3.12 dependencies, run the following. Enter a unique disposable passphrase twice. Never supply a real password. The script creates a new private temporary folder only, generates two ephemeral synthetic signing keys, performs the supervised protocol locally for the fixture, signs the revision and prints only the candidate path. Both keys exist in one process for testing. This cannot demonstrate real separation of duties.

```sh
candidate=$(.venv/bin/python -m tests.security_demo) && .venv/bin/python main.py --security "$candidate"
```

Use a graphical desktop and sign in as `Demo.1`. Check Arabic RTL, French and English, visibility, paste, Tab and Enter. Lock and reauthenticate, change the passphrase, verify the previous one fails and sign out. Relaunch the same path and expect a fresh prompt. Keep the whole temporary folder private. Never use this fixture for real data. See [Windows commands](VALIDATION_REPORT.md).
