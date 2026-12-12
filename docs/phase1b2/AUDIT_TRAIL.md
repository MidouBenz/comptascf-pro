# Phase 1B.2 · Accounting audit history

## Activation and compatibility

Startup creates v3 only on an empty database. Close other applications and use a consistent **isolated copy** that includes committed WAL frames. With the project environment active, explicitly run the following command.

```sh
python -m app.migrate "/path/to/isolated-copy.db"
```

The [existing migration](../phase1a3/MIGRATION.md) holds the writer lock through preflight, verified online backup, upgrade and checks. It accepts v0, v1 and v2. The v0 conversion and [v2 posting guards](../phase1b1/POSTING.md) run first where required. The v3 step adds history without rewriting vouchers. All 42 prior guards remain. Failure rolls back all stages. Keep the verified `.pre-v3-*.bak` for isolated recovery at the original version. Repeating a completed migration does nothing. Earlier targets 1 and 2 remain available via `--target-version`.

Use SQLite with JSON functions. Version-aware v1 and v2 clients reject v3. Unversioned clients lack this startup check and must only use separate legacy copies. Never downgrade by editing `user_version`.

## Reading the log

**Audit history** shows the UTC activation time from `audit_meta.activated_at`. History begins when the v3 installation commits. Existing rows generate no backfill. The first change to an old row includes its previous state.

Select a company, optionally choose a year, event, entity ID and inclusive UTC dates (`YYYY-MM-DD`), then filter. All years includes company-wide events. Deleted companies and years remain selectable by ID. Select a row for both snapshots. Pages contain 50 events, newest first. The read-only `app.audit.history` API requires a company, accepts 1–200 rows and uses the last `(occurred_at, event_id)` pair as the next page's exclusive cursor.

## Schema and coverage

`app/audit.py` defines the exact DDL and snapshot field lists. No foreign keys link `audit_log` back to mutable records.

| Columns | Meaning |
| --- | --- |
| `event_id`, `occurred_at` | Increasing integer primary key and SQLite host UTC time as `YYYY-MM-DDTHH:MM:SS.sssZ`. ID orders ties. |
| `event_type`, `entity_type`, `entity_id` | Stable event code, entity prefix and integer row ID. Updates use the resulting identity and scope. |
| `company_id`, `fiscal_year_id` | Company and optional year. Year applies to fiscal years, entries and lines. Lines inherit scope from their header. |
| `before_json`, `after_json` | Compact SQLite JSON objects in fixed column order, including nulls. Absent sides use SQL NULL. Monetary fields are integer centimes through the signed 64-bit limit. Use integer-aware readers. |
| `operation_id`, `source`, `actor_id` | One random 32-digit hex token per desktop accounting method transaction, normally NULL for external SQL. Source is `sqlite`. Actor is always NULL because there is no authentication. |

Each row insert, update (including same-value updates) or delete emits one event with suffix `.created`, `.updated` or `.deleted`. Prefixes are `company`, `fiscal_year`, `account`, `journal`, `third_party` (tiers), `entry` and `entry_line`. Status transitions substitute `entry.validated`, `fiscal_year.closed` or `fiscal_year.reopened` for the update.

- Saving creates a draft and its lines. Immediate posting adds validation. Editing updates the draft, deletes its old lines and inserts new ones. Direct line updates produce `entry_line.updated`. Draft deletion records the header before the cascade so line deletions retain its scope.
- Excel imports use account and third-party upserts or entry saves. Demo seeding, opening entries and year closure use the same methods. Only SQLite emits events. Settings, reads and failed attempts are excluded.
- Desktop mutations use `BEGIN IMMEDIATE` and roll back on failure. Correlation metadata and events share the accounting transaction. Batch imports and year closing still span separate commits (ISS-006 and ADD-07).

## Direct SQL and limits

Enable foreign keys and recursive triggers. With foreign keys off SQLite omits cascades and can leave orphans. Only actual changes generate events. With recursion off the v2 guards reject possible key collisions, including conflicting UPSERTs. With recursion on, UPSERT updates emit one update, DO NOTHING emits none and allowed REPLACE collisions emit victim deletes plus the resulting insert or update.

Audit UPDATE and DELETE abort. The insert guard checks the primary key before REPLACE can bypass DELETE triggers and rejects extra unique indexes. Each writer trigger checks for a skipped append and aborts the statement. External clients must roll back on errors. Avoid OR FAIL, which can preserve earlier changes within a failed statement, custom triggers, disabled triggers and modified schema.

A transaction-local change to the singleton `audit_meta.writing` permits appends only during a row trigger in normal use. The desktop authorizer also blocks direct changes to that flag. An unrestricted SQL client can manipulate metadata and fabricate new events. File or schema administrators can alter history, clocks and protections. There is no cryptographic integrity or verified attribution. Protect database and backup access. Snapshots retain accounting text, tax identifiers and contact fields. Keep credentials out of accounting fields.

ISS-002 is now a regression test. Strict XFAILs remain for ISS-003, ISS-004, ISS-005, ISS-006, ISS-007, ISS-011 and ADD-05.
