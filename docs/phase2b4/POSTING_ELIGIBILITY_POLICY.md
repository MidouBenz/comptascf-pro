# Eligibility by operation

> Historical review at a722976. For the corrective build and its current rules see [Phase 2B.4.1](../phase2b4_1/POSTING_EVIDENCE_POLICY.md).

|Stage|Decision under the writer|
|---|---|
|v7 save and validation|Verify company, open fiscal year, ISO date bounds, owned journal, active detail master, code and hierarchy, configured party and exact centimes. Validate stored draft again. Block class 6/7 in AN and opening-type journals.|
|SCFD prepare|Same base checks plus verified current session, membership, draft permission, unchanged seed and ancestry, no flagged or unknown code, no opening. Missing documentary data may remain in a draft.|
|SCFD validate|Reread the draft, check provenance and dated locator, require description and economically distinct positions. Require the supervisor to differ from original preparer and last editor. No combined save.|
|Excel|v7 only. Preview resolves proposed masters and lines. Private plan binds revision, file, scope, year and resolved identities. Revalidate before the first write. Preserve repeated rows. Validated imports reject empty positions.|
|Historical inverse|v7 exact full inverse and existing missing-party exception only. Preserve dates, labels, party, source and signed cents. No general inactive exception.|
|Generated AN|v7 only. Compare authorized closing proposal, current year state and actual output. Reject inactive residuals and performance. No extra AN after rollover.|
|Corrections, transfers, settlements|Standalone adjustment authority and item allocation are unavailable. A coded reason alone cannot authorize a posting.|

The economic test sums signed integer centimes per (account, party) after preserving each line. If all positions net to zero, reject at protected validation. Different legitimate customer balances may offset within one control account. No matching by label alone or global account uniqueness. Further distinctions require approved, stored position dimensions.

## Explicit compatibility constraints

Existing v7 API and interactive ordinary posting continue to accept blank references and all-zero positions. chart_review.inventory reports both. Phase 1A.2 test_exact_balancing_and_atomic_edit and test_reports_accumulate_centimes_beside_large_balance post without metadata. Phase 1D test_zero_and_non_calendar_period uses D530 C530. Phase 1A.3 test_excel_round_trip_and_editor_at_storage_limit requires the historical IMP-001 import marker for an omitted column. The marker is never documentary proof. Retain these fixtures pending an explicit owner decision on a breaking v7 evidence contract. Use the SCFD protected boundary to test the strict rule now. Never use a legacy result as an approval.

SCFD draft input gains optional reference, description and document date. The old five-argument synthetic voucher is still tested as an incomplete draft. tests.event_journal_demo.voucher now supplies the synthetic dated contribution identified by SYN-723 so test_distinct_checker exercises successful evidence-backed validation. Its maker/checker assertions and all original regression files are unchanged.

The current rehearsal enforces one fixed observed chart against the open year. A general dated policy selector, independent local-code approvals and lock exceptions need the approved persistence contract. Policy functions return facts or raise validation keys. Protected callers receive a generic denial to prevent disclosure. See POSTING_ENFORCEMENT_MATRIX.csv for every execution boundary.

## Decision on already-inactive inverses

The ordinary v7 service now prevents deactivation of used accounts, so this change cannot disable an otherwise valid reversal through that service. An older file can already have an inactive balance. Phase 1B.3 test_unavailable_account_and_invalid_historical_date explicitly requires can_reverse_entry to return false, a failed write and an unchanged snapshot for this state. The original phase1b1_validate trigger also requires active detail. Retain both guarantees. chart_review.inverse_review can derive an exact ordered proposal from a scoped, validated, unreversed source, with original line IDs, amounts swapped, original party (including NULL), valid date and explanation. It cannot authorize a write.

Before a successor can execute this exception, the supervisor must approve a separate operation contract. Require a fresh independent actor decision bound to the exact original, evidence date, reason, immutable chart meaning, fiscal eligibility, permitted NULLs and complete line image. Require a one-use authority, matching audit links and atomic inverse relationship. Reject arbitrary substitutes, partial inverses, new activity and repeated approvals. The owner must separately approve a versioned guard transition and new regression expectations while preserving the old fixture. No general reactivation or SQL bypass is permitted.
