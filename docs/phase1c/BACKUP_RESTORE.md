# Phase 1C · Local backup and restore

**Backup & Restore covers every company and year**, including settings, numbering,
validated entries, audit events and reversal links. Keep the unencrypted files in a
private local directory with enough free space. Keep a separate offline copy.

## Create and check

Choose **Create backup** and a folder. Keep the UUID-named `.scf.bak` SQLite file
and its adjacent `.scf.bak.json` together. The manifest contains UTC `created`,
`kind` (manual, automatic or pre-restore), `schema`, byte `size` and `sha256`.
**Verify backup** checks the pair. **Check live database** checks the committed
database without restoring it.

SQLite Online Backup reads a committed transaction including WAL. A closed,
standalone staging file is checked before no-overwrite publication. The published
pair is checked again. Checks include SQLite integrity and foreign keys, approved
v4 tables, columns, indexes, triggers, audit metadata and reversal event links.
Custom triggers require review. Structural checks cannot establish accounting
correctness or regulatory compliance. SHA-256 detects discrepancies. Anyone with
write access to both files can replace both. Use trusted sources only.

For v0–v3, preserve the original, prepare a consistent **isolated copy**, and run
`python -m app.migrate "PATH_TO_ISOLATED_COPY"` following the approved migration
instructions. Resolve any refusal before proceeding. Create a fresh pair with
`BackupService(copy_path).create_backup(folder)` from `app.backup`. Future versions,
incomplete pairs and backups with sidecars are refused. Startup never migrates.

## Schedule and history

Enable daily backups, select a folder and retention count (1–365, default 7), and
save. The desktop checks at startup, on enabling and every 15 minutes while open.
It skips creation only if a managed backup from today (local time) for this database
and folder still matches its recorded file identity, manifest, checksum and structural
checks. Otherwise it creates a new pair and leaves damaged or replaced files alone.
No backups run while closed. A worker uses independent connections. Failures are
reported and can be retried. Only after verified publication does retention inspect
previous successful automatic records for this database and folder. It rechecks
identity, metadata and integrity. Changed, invalid, unrecognized, manual, migration
and pre-restore copies are left alone. A failed cleanup may leave extra copies.

`<database>.maintenance/` beside the database holds settings, locks, pre-restore
pairs and timestamped JSON history outside accounting history. The view shows
the latest 100 operations. History includes paths, UTC times, results and recovery
references, without accounting payloads. It is editable and may be incomplete
after a crash, permission failure or full disk. Protect this directory.

## Restore and recovery

1. Finish edits and close **all other instances and SQLite clients**. Choose
   **Restore**, review the file, date, type, schema, size and digest. Cancel is safe.
   Confirming replaces all history. Newer records and audit events may disappear
   from the active database. Restart the desktop after maintenance.
2. The selection is checked again. An operation lock serializes jobs. The UI closes
   its connection on the owning thread. Restore requires exclusive access to the
   lifetime lock shared by application connections and migrations. External tools
   and older versions do not honor this lock. An idle external handle cannot
   reliably be detected on Linux. Keep those clients closed throughout.
3. SQLite checkpoints WAL and switches to DELETE journaling. A writer reservation
   protects creation of the verified `pre-restore/` pair and staging of the selected
   bytes. Restore checks exclusive SQLite access, closes handles, refuses residual
   sidecars and replaces the database from the same directory. It reopens, checks
   structure and compares the installed digest. Verification failure triggers a
   verified staged rollback. Keep the pre-restore pair even after success.
4. A durable `restore.json` records the active path, source, candidate, pre-restore
   path, digests and phase before replacement. Any surviving marker, even unreadable,
   blocks startup and migration. **Do not remove sidecars or retry blindly.** Stop
   every client. Preserve the whole directory, marker, related backup pairs and
   any `.scf-part` files. Have an administrator verify isolated copies using
   `app.snapshots.verify(path)` for pairs and SQLite-aware recovery for live files.
   Compare the marker digests with independently trusted records. With owner approval,
   install a verified standalone copy in a clean location, archive the old files as
   a set and clear the marker only after offline verification. If identity or
   integrity is uncertain, keep startup blocked and seek specialist help.

Use a local filesystem with reliable locks and same-directory atomic replacement.
POSIX publication requires hard links. Windows uses LockFileEx and no-clobber rename,
and open handles can prevent replacement. Files are flushed and directories synced
on POSIX. Windows directory durability, hardware caches, power loss and filesystem
failure prevent absolute guarantees. A crash can leave staging files or an orphan
manifest. Never use those alone as evidence of success.

## Review

On Windows run `python -m pytest -q -rxXs` and `python -m compileall -q app tests main.py`.
On a disposable NTFS database also exercise two instances, a held external file
handle, WAL, cancellation, restore/restart, and interrupted recovery. The six
remaining strict XFAILs are ISS-004, ISS-005, ISS-006, ISS-007, ISS-011 and ADD-05.
