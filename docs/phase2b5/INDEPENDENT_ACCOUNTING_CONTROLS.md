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

## Authority boundaries for T04 and T10

The [writer matrix](PERIOD_ENFORCEMENT_MATRIX.csv) gives the complete command grants. Each requires an authenticated, unrevoked session and active membership in the owning company. Every year grant requires that exact company/year lookup. Company selection and separately disclosed views keep their own checks.

**Mandatory internal checks.** For P12–15, P26–28, P30–31 and P33 the trusted handler computes the affected scope from its own plan. It alone may append projected/stored run and comparison rows, under the parent op, without an extra audit row or control.run intent. The checks add no grant requirement and confer no independent query capability. P30 and P31 still require period.finalize for the parent action. Child actions inherit the same boundary. Draft controls check candidate images separately from the unchanged validated population. Post-read proof is attached to the parent's B outcome. Return the command result or a safe denial only. Detailed comparisons require a separate read. Integrity failures can trigger a system-only incident and hold without delegating any accounting authority.

|Command|Exact conjunction beyond common checks|
|---|---|
|P12 / P13 / P14 / P15|Respectively draft.create / draft.edit / draft.delete / entry.validate in that year. Require verified ownership for edits/deletes or supervisory authority over a known maker. Independent supervisor validation and step-up.|
|P28|period.adjust AND the specific P13, P14 or P15 grant in the same year. Both supervisors authorize that exact subtype, revision and disposition. No P12 or free-form adjustment.|
|P31|period.finalize AND books.statements_g50_view AND entry.view in the source year. The latter two cover the disclosed monthly detail. Independent supervisors and all finalization predicates still apply.|
|P33|year.create_preflight for company AND year.close, books.statements_g50_view, entry.view on source AND period.restrict_release on successor. Both supervisors must pass. Check the destination permission template and reserved identity before creation, then actual owned year under the same transaction. P34 is a private generated effect. No manual draft command, extra control grant or general backup authority.|
|P38 control.run|Standalone review in one OPEN or RESTRICTED scope requires period.finalize AND books.statements_g50_view AND entry.view in that year. Authorize this reviewed calculation only. Persist stage review under its own operation and return a run ID. No lock, adjustment or automatic issue.|
|control.view|Existing minimized report only, with books.statements_g50_view AND entry.view per year. Includes qualified and locked history. B release only. No calculation command, A facts or access to raw personal evidence.|

P22 and P23 inherit the complete intended action conjunction and independent decision rules. No caller-supplied control scope on an embedded run. A read never confers execution. Test each grant omitted separately at policy evaluation even where today's fixed templates give all grants together.

|Role alone|Positive scenario|Negative scenario with zero unauthorized effects|
|---|---|---|
|Administrator|Authorized security.history_view for installation metadata|P12, P38, control.view and P31/P33 denied without scoped membership|
|Accountant|Create and edit own draft, delete a second draft, each with internal controls and no period.finalize. View an authorized control report.|Other maker's edit, P15, P28, P31, P33, P38 and injected extra comparison scope denied|
|Accounting_supervisor|Independently validate an eligible draft, perform P38, then separately review permitted P28/P31/P33 requests with all prerequisites|Self-validation, same-person approval, wrong year, locked P38, stale evidence or using control.run as finalization denied|
|Read_only_auditor|Read an authorized existing locked-source comparison with masked drill-through|All accounting writes, P38 execution and a cross-company report denied|
