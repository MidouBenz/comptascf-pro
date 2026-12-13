# G24 opening controls

|Origin|Support and current decision|
|---|---|
|Initial|Dated schedule, opening date, new dossier and reviewed source. opening_origin checks date, company, open year, category and amounts as a proposal. Establishing a new dossier and approving that schedule require future authority.|
|Generated|Existing v7 closing creates the contiguous successor, uses AN on day one, compares each ordered position and both centime totals, and records fiscal_closings. Only the immutable source/destination link establishes generated origin.|
|Correction|Require source opening, decision date, reason, authority, distinct reviewer, period eligibility and exact adjustments. No enabled dedicated path.|
|Ordinary|SCFD refuses AN and opening-type journals. In v7 the application rejects performance lines under either indicator at preparation, validation and Excel preview/commit. Neither an AN label nor an AN-looking reference proves a generated opening.|

Keep legacy balance-only manual openings under review. Historical AN and manual 44567 VAT balances, including midyear entries in test_phase1e2_g50, are preserved. No inference of initial authorization from a journal code. Existing service protections prevent additional openings after rollover and preserve auxiliary balances. A zero closing proposal creates no opening lines. The year-end proposal can show inactive residuals. Posting them is refused before backup. Missing mandatory parties cannot be invented.

Direct SQL has the original v7 guarantees only. chart_review.inventory identifies unverified manual openings and performance lines for review. Require professional guidance on historical performance corrections, VAT source documentation and AN eligibility before conversion. No contributor allocations, monthly locks or security-candidate rollover.
