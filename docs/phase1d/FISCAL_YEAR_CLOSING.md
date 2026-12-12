# Phase 1D · Closing and À-nouveaux

## Operator workflow

In **Companies**, select the source year and choose **Close Year & Roll Over**.
Review the company, dates, AN counts and totals. Cancel is the default and writes
nothing. Resolve drafts explicitly and correct invalid references before retrying.
Confirmation requires a protected backup and permanently locks the source.
The new year becomes active. **Journal Entries** opens its validated AN directly.

The destination must be new. It starts the day after the source ends, lasts to
the day before its anniversary (through February 28 for a February 29 start),
and uses its ending year as label. Existing labels and overlapping periods in
the company block closing. No current-date restriction applies. A populated
successor needs separate review. There is no automatic reuse, merge or reopening.

## Accounting basis and reconciliation

- ISS-004 arose because the old account-only sum discarded every party ID.
  Carry the nonzero debit-minus-credit balance of each class 1–5 account and
  party, including a distinct unassigned group. For example, 411 debits of
  100.00 for A, credits of 80.00 for B and 20.00 unassigned give three lines
  even though the account nets to zero. Historical missing IDs stay unassigned.
  This does not resolve ADD-05.
- As in the approved engine, TCR and SCF seed, net all class 7 income less
  class 6 expense. Credit profit to 120 or debit loss to 129 on a separate
  line. Require the corresponding active detail mapping and normal side.
  Carry existing 12 balances independently. No distribution, allocation,
  tax adjustment or rewrite of historical entries occurs. Prior result
  appropriation and Bilan presentation (including ISS-011) remain for
  accounting review. These are application conventions, without a compliance claim.
- Check each validated header, date, journal, account, party and line in
  integer centimes. Reject an opening above the signed 64-bit entry limit.
  Post one AN through the usual draft and validation checks, or none for
  all-zero balances. Compare the stored header and every ordered dimension
  and amount to the plan. Recheck source rows and the correlated audit events.
- The demo retains income of 202,200.00 DZD, assets and liabilities plus
  equity of 3,321,200.00 each, and trial balance opening, movement and closing
  of 2,200,000.00, 4,307,000.00 and 4,069,000.00 per side. The 16-line AN
  totals 3,321,200.00 per side. The new TCR begins at zero. Trial balance
  display nets by account, so opposing party balances can reduce displayed totals.

## Atomicity and recovery

ADD-07 in the Phase 0 known issues was three independent commits for year,
entry and status. After read-only preflight, Phase 1C verifies a whole-file
`pre-closing` pair under `<database>.maintenance/pre-closing/`. Automatic
retention ignores it. The external history records the backup outcome even if
closing later fails. Protect both unencrypted files and retain offline copies.

Check SQLite data_version and connection changes across preparation. Under
BEGIN IMMEDIATE, check for intervening commits, recompute eligibility and
balances, create the year, post and reconcile, link both years and the optional
opening, then close. Reverify the pair before commit. Stale state, lock failure,
missing audit events or any other failure abort the operation. One operation ID
joins UTC creation, line, posting and closing events. Actors remain null.

## Explicit schema v5 upgrade

V4 allowed raw reopening, draft insertion into closed years and journal
reclassification. It lacked a durable source/destination link for empty
rollovers. V5 adds an immutable fiscal_closings table and guards, preserving
prior rows, IDs, audit metadata and reversals. No historical links are inferred.
Legacy status flags on unlinked empty years or years with drafts retain their
old audited lifecycle. They cannot unlock a completed rollover. Shared display
names remain editable. Administrators controlling files, schema, connection
functions or restored history remain trusted.

Startup refuses older versions. Preserve the original and, only with approval,
run `python -m app.migrate "PATH_TO_ISOLATED_COPY"` on a consistent isolated
copy. Targets 1–4 remain available. Check the migration backup and reports.
V4 pairs can still be verified. To restore one, migrate a separate copy of its
verified database and create a fresh v5 pair via Phase 1C. Direct v4 replacement
is refused. Follow the [restore procedure](../phase1c/BACKUP_RESTORE.md).
