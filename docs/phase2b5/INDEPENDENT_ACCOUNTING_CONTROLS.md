# G32 and G03 | Proposed independent checks

Pin one company, year, inclusive dates, approved schedule/step and chart revisions, accounting head, policy, cutoff and source digest. Compare header-first traversal (all entries including empty headers, then lines by parent) against a separate line-first scan with owner and missing-parent diagnostics. Reconcile these to independently materialized journal, auxiliary, grand livre, trial and party outputs. Both existing engine reports use _fetch_posted_lines. Comparing them alone misses shared omissions. Keep an independent fixture oracle from literal inputs and raw SQLite rows.

Use arbitrary-precision integer centimes. Store movements as separate gross debit/credit and net position as debit minus credit. Reject out-of-range stored amounts. Never use overflowing SQL SUM, REAL or rounding. Opening is earlier carry and the applicable opening journal per existing book convention. Bridge monthly AN separately. Compute closing per account from opening plus movement, split by sign, then sum sides. Show opposite party positions separately. Do not assume a party-level gross position equals the net control. Include inactive history and zero-net gross activity.

|ID|Independent comparison|T10 perturbation to detect|
|---|---|---|
|1|Each voucher's ordered lines against both stored sides, counts and balance|Alter one stored total|
|2|Journal sides and membership against assigned validated headers for interval|Move a credit to a different journal|
|3|All voucher IDs, counts, gross totals and line keys to auxiliary journal detail|Drop one balanced voucher|
|4|Trial movement sides to each other and complete source movements|Exclude an inactive detail|
|5|Ledger movement sides to each other and independent line population|Duplicate a balanced pair|
|6|Every journal and aggregate to ledger on each side by line|Swap journal tags on equal amounts|
|7|Ledger closing debit/credit to trial by account and grand total|Shift closing amount to a neighbor|
|8|Supplier and customer separately, by control and party, opening, movements, closing and unassigned amounts|Net two opposite parties or omit a required party|
|9|Each account's debit and credit to source facts|Omit a zero-net account from the output|
|10|Each class's two sides and counts to constituent accounts and whole books|Misclassify an account without changing totals|

Record expected/actual counts and sides, exact deltas, multiset of (entry ID, line ID, ordinal, journal, account identity, party, day, sides), explicit missing/extra IDs and per-dimension proof. Hash canonical ordered detail and retain it with its input snapshot. No test forces debit=credit within an account or class. Items 9–10 require professional interpretation. List drafts outside validated movements and compare their identities and projected disposition too.

Run on projected impact, then independently on stored rows before seal, after commit under exclusion and before any final issue. Include every affected month and forward opening/closing dependency and both rollover years. A refusal cannot persist a successful run. Retain failed comparison evidence in B-linked protected artifacts. Post-commit discrepancy blocks the affected scope under an external hold, records control.incident and preserves the actual commit. No repair by rewriting history. A missing proof or failed incident publication blocks dependent access.

## Clearance decision gate

Use chart_review.clearance with scoped year-to-cutoff and reviewed positive age threshold. Keep line IDs, signed amounts, first relevant date, cutoff, party, evidence and decision. A warning and hold may refer to the same line. Never sum findings as ledger movements. Shared reference and zero net across vouchers indicate only a candidate. Preserve unsupported legs individually.

Require reciprocal evidence for 18/181, originating document and definitive destination for 47/471, both actual legs and timing for 58/581, cash count and explanation for credit 53, stock records, receipts, invoices and cutoff evidence for 38 and other flagged items. Inventory/cutoff is additional review outside today's clearance scanner. Cash age begins at first included activity. No statutory age inferred. Pending or unsupported findings, missing-party exceptions and unresolved required dispositions stop finalization and closing. No inferred offset right, automatic clearing or adjustment. Keep ISS-011.
