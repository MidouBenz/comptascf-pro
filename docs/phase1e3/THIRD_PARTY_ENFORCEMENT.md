# Phase 1E.3 · Required third parties (ADD-05)

## Entering and importing lines

Each active detail account belongs to a company. When its `is_tiers_required`
flag is 1, choose a third party from that company on every line. A flag of 0
allows a blank selection. A supplied ID must always belong to the company.
The party's type and default account impose no additional restrictions.

The journal editor marks required accounts and prompts in the party selector.
Check the line and account in the error, select a party and save again. Both
drafts and immediate validations go through the same check. Posting rechecks
stored lines. Choosing an opening journal gives no exemption.

In [Excel imports](../phase1e1/EXCEL_IMPORT.md), supply a company party code in
`tiers_code` on each mandatory row. Preview identifies the worksheet row and
account. The entire batch is checked again under the writer lock and each
voucher goes through entry validation. A failure rolls back the entries, audit
events, batch and fingerprints. Correct the file and preview again. File and
voucher identity, including repeated lines with explicit IDs, is unchanged.

A blank or omitted account import flag preserves the existing value and defaults
to 0 for a new account. Explicit flags must resolve to 0 or 1. An unused account
can change either way. Once used, a required account cannot be made optional.
An optional account can become mandatory only when all its lines already have
parties. Neither change is allowed for accounts used in closed years or linked
opening entries. These restrictions also apply to direct SQL updates.

## Migrating and recovering an isolated copy

Schema v7 adds persistent SQLite guards, a report view and a table used only
inside a reversal transaction. Startup checks the definitions and refuses older
schemas. The new step changes no accounting rows, sequences, flags or audit data.

1. Preserve the source and close its clients. Prepare a consistent isolated copy
   using SQLite backup, including committed WAL data. Never run the migration on
   live books or on the only copy of a backup.
2. Run `python -m app.migrate "PATH_TO_ISOLATED_COPY"`. The migrator accepts
   v0–v6, runs the existing preflight and creates a verified `.pre-v7-*.bak`
   before changing schema. Earlier steps still perform their own conversions,
   including exact v0 centime reconciliation. A nonbinary account flag requires
   review. A failure rolls back the transaction. Repeating on v7 is a no-op.
3. Keep the verified pre-migration file for recovery at its original version.
   Work on a separate copy if retrying. Check the report below and reconcile
   financial statements. Create and verify a fresh v7 backup pair before restore.
   [Backup verification](../phase1c/BACKUP_RESTORE.md) accepts v4–v7 pairs.
   Desktop restore requires a verified v7 pair. The migration backup is a
   standalone SQLite file.

## Reviewing historical gaps

The approved demo has no required-party gaps. The frozen migration fixture has
optional accounts 530 and 700. Older real-world entries can differ. On the
isolated v7 copy, run this read-only query with the company and year IDs bound.

```sql
SELECT entry_number, status, entry_id, line_no, line_id, account_code,
       debit_centimes, credit_centimes
FROM missing_required_parties
WHERE company_id = ? AND fiscal_year_id = ?
ORDER BY entry_id, line_no, line_id;
```

Validated entries stay readable and immutable. The view includes both sides of
a historical reversal even when the balance is zero. Join `entry_reversals` by
original or reversal entry ID to review the link. Migration creates no parties
or audit events. Supply the actual missing parties on an incomplete draft before
saving or posting. A failed edit leaves the draft intact.

## Exact reversals

Only a previously validated, unlinked source in the same company and open year
can be reversed. Existing date, journal, reason and opening-entry restrictions
still apply. No new ordinary entry can post with a required party missing, and
changing an account cannot create such a gap. A validated gap therefore comes
from pre-v7 history or an already linked inverse, which cannot be reversed again.

For a historical gap, the writer authorizes the original ID, draft inverse ID,
reason and audit operation on its connection. SQLite checks this authorization
before accepting a row in `pending_party_reversal`. A missing party is allowed
only on insertion of a matching inverse line with the same number, account,
NULL party and label, and exactly swapped integer centimes. Only that draft and
operation can post. The v4 reversal guard compares **all** lines both ways,
checks headers and audit events, then records the link and reversal event.
The writer clears the pending row before commit. A failure rolls everything
back. Startup and backup verification reject a persisted pending row.

Normal SQL clients cannot open this exception by choosing a journal, copying
lines or setting an audit token. These protections assume the approved schema
and trusted SQLite connection functions. A privileged client that changes
triggers or replaces application functions is outside this guarantee.

## Closing

Closing still rejects drafts. For classes 1–5 the proposal nets signed integer
centimes independently by account and party within the source company and
year. NULL remains a separate dimension. A nonzero NULL balance on a mandatory
account blocks closing and lists the accounts before the backup or any write.
Review the historical lines with the accountant. Use a full reversal only when
justified. A zero net, including an exact reversal, needs no opening line.

Valid nonzero balances retain their party IDs. Classes 6–7 retain the existing
annual result treatment. A required party on the result mapping still blocks
that mapping. Pre-closing backup, transaction recheck, dimensional reconciliation,
audit checks and closed-year guards continue to apply.
