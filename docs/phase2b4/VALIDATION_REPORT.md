# Phase 2B.4 independent review packet

> Historical review at a722976. For the corrective build and its current rules see [Phase 2B.4.1](../phase2b4_1/CORRECTIVE_IMPLEMENTATION_REPORT.md).

Review branch phase2b4-chart-posting-controls. Resolve the implementation ID with `git rev-parse HEAD` against the reviewed Draft PR. The starting remote main and tag phase2b3-complete resolved to 1f688f377ad8c99aebaa5d4247e9b2df172e0adf, merge #17 including 9ef8805. No production migration or live data. The Linux checks below used disposable SQLite databases, in-process synthetic credentials, temporary signing keys and Qt offscreen. No Windows results are asserted.

## Linux verification

Run from the repository root with Python 3.12 and requirements.txt installed in .venv.

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs tests/test_phase2b4_chart_posting.py
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs tests/test_phase2b3_event_journal.py
QT_QPA_PLATFORM=offscreen .venv/bin/python -m tests.chart_baseline_probes
QT_QPA_PLATFORM=offscreen .venv/bin/python -m tests.chart_posting_demo
```

|Check|Result|
|---|---|
|CPython 3.12.14 approved baseline before changes|665 passed, one strict XFAIL in 268.41 s. Compilation passed.|
|Complete implementation|729 passed, one strict XFAIL in 348.55 s. Zero unexpected failures, skips or XPASS.|
|Dedicated suite|64 passed in 20.57 s, including three Qt languages, adverse inactive fixtures, current inventory, two successive annual rolls and signed conversion fingerprint comparison.|
|Phase 2B.3 independent rerun|76 passed in 87.58 s including fault, wrong actor, revocation, acknowledgment restart and non-duplication tests.|
|Compilation and disposable demo|Passed. Withheld an incomplete protected validation, then committed 7.23 on each side with the trusted supervisor, one validation audit link and no pending acknowledgment.|
|Windows|Pending. Follow [the pinned worktree guide](WINDOWS_VERIFICATION_GUIDE.md).|

The sole strict XFAIL remains test_iss011_bilan_handles_all_scf_balance_sheet_classes. No change to existing regression assertions, markers, statement mappings or the 154-account seed. The reusable synthetic rehearsal voucher now includes an explicit dated reference and purpose. The new suite exercises the previous incomplete call separately. See [compatibility constraints](POSTING_ELIGIBILITY_POLICY.md) and [legacy alias](ACCOUNT_HIERARCHY_AND_LIFECYCLE.md).

## Reproduction and scope

The same synthetic probes ran against the approved baseline before edits and against this branch. To reproduce the baseline independently, save the absolute path of tests/chart_baseline_probes.py and the virtual environment interpreter, use a separate detached checkout of the approved tag as the working directory and set PYTHONPATH to that checkout only when executing the saved script. A clean git archive replay of the approved tag produced identical baseline output. The probes cover the v7 API. Additional protected and diagnostic outcomes below come from the named tests. A/P denotes net assets and equity plus liabilities in DZD. X denotes net income. Statement targets remain those of [Phase 2A](../phase2a/09_ACCOUNTING_TEST_SCENARIOS.md).

|Case|Before|Current evidence and remaining work|
|---|---|---|
|S01 D512 C181 50,000, then matching leg|A/P 50,000/0 then 0/0|Same statement results. A separate dated replay identified line 2 at −5,000,000 centimes, then lines 2 and 3 as a zero match candidate after one day. test_clearance covers the decision logic. Mandatory finalization workflow pending.|
|S02 D241 C101 and D241 C181 for 50|A/P 0/50 and 0/0 despite gross trial 50/50|Both new 241 masters rejected. Preserve historic unassigned codes for review.|
|S03 D411001 C700 40|Missing party accepted, A/P 40/40 and X 40|New subdivision inherits mandatory party. Missing and foreign parties fail. A valid owned customer replay returned A/P 40/40 and X 40. See test_mandatory_subdivision_and_excel.|
|S17 D512 C7X or C710 10|Both included X 10|New 7X malformed and 71 unassigned rejected. Existing malformed history identified without edits.|
|S22 three separate 10 cases|471 and 581 each A/P 10/10. Credit 530 A/P 0/0 and X −10|Statements unchanged. Suspense ageing, unmatched transfer and credit cash review now available. No clearance posting or automated classification.|
|S23 100 capital, 10 unpaid, 5 premium|A/P 95/90, closing 105/105|Same. 103/104, 106 and 109 screened. Target 95/95 remains unmet.|
|S24 D512 C101 10|Cross-company request refused. Used deactivation led to closing 0/10.|Scope denial preserved. Service refuses used deactivation. Reconstructed already-inactive state retains 10/10 and all preflight positions. An inactive residual cannot be rolled forward.|
|S25 separate blank reference, self-offset and AN D512 C700 10|All accepted. AN opening debit and X both 10.|SCFD validation refuses first two. v7 ordinary direct save retains both with review findings. Validated Excel rejects empty positions. AN performance rejected by v7 and Excel. SCFD disallows AN.|
|T08 chart, historical and posting perimeter|Unversioned seed, known reproduction gaps|Partial. Inventory, synthetic usage, history protection, party rules, review queue, strict protected evidence and opening tests. Inactive inverse execution, approved version transitions and legacy evidence convergence outstanding.|
|T15 maintenance and release|SCFC to SCFD signed conversion, existing release and deviation controls|Partial. Rechecked predecessor images, signed backups, original SQL, corruption and interruption behavior, current settings, release digest and chain version continuity. External settings coverage, signed distribution, reversion orchestration, successor conversion and target OS proof pending.|

## Independent reconciliation

test_financial_history reads validated integer lines from the reopened synthetic candidate, groups balances by code, calculates net activity, and compares the known demo asset and claim components with fixed centime expectations. The second fixture exercises nonempty import, reversal and closing history. See [preservation checks](MIGRATION_AND_HISTORICAL_PRESERVATION.md).

|Measure in DZD|Expected|Observed|Difference|
|---|---:|---:|---:|
|Opening debit and credit, each|2,200,000.00|2,200,000.00|0.00|
|Period debit and credit, each|4,307,000.00|4,307,000.00|0.00|
|Closing debit and credit, each|4,069,000.00|4,069,000.00|0.00|
|Assets|3,321,200.00|3,321,200.00|0.00|
|Liabilities and equity|3,321,200.00|3,321,200.00|0.00|
|Net income|202,200.00|202,200.00|0.00|

All 13 entries, 38 lines, 232 audit records, NULL actors, seed definitions, numbering and original SQL objects preserved. No foreign-key errors or failed integrity checks. The adverse inactive data and 7.23 rehearsal operation are separate from this baseline.

## Gap disposition

|Gap|What can be verified|What still needs review or implementation|
|---|---|---|
|G03|Read-only interim and year-end findings for 18/47/58 and cash|Allocation evidence, accountant dispositions and enforceable finalization|
|G04|Strict SCFD validation, economic position tests, Excel position checks and v7 review|Legacy direct blank and zero positions, v7 import marker and authorized exceptional purposes|
|G05|Inactive historical inclusion and guarded deactivation tested on v7 readers|Existing inactive corrections and business retirement authority|
|G12|Complete seed comparison, 14 absent families, versioned read projections and historical observations|Semantic approvals, durable applicability and supersession|
|G13|Hierarchy, company, inheritance, review flags and posting guards|Legacy alias intake and configurable legacy root exceptions, master approval path|
|G24|Performance rejection, proposal validation, existing rollover and VAT continuity|Authorized initial and corrected opening evidence, contributor detail|
|G43|Structured source checks, audit, reversal, closing and retained workbook trace|Normalized persistence, archival authority and inspection|
|G10|Design and existing two-year gain/loss fixture|Professional result, allocation, settlement and presentation decisions|

Read [the 38-path matrix](POSTING_ENFORCEMENT_MATRIX.csv), [v9 decision](SCHEMA_V9_AND_PERIOD_DEPENDENCIES.md) and [activation gates](SECURITY_ACTIVATION_GATES.md) together. Production remains v7. Rehearsal stays v8 SCFD with 189 triggers including 109 originals and three separate operational protections. The unsigned 70-artifact release digest is recorded in SCFD_RELEASE.json. No v9, no statement correction, no recovery authorization or production sign-off. Independent supervisor findings and explicit owner approval remain pending.

## Decisions requested for review

1. **Accountant and owner** — classify each disputed meaning with business evidence before any supersession. Confirm six mandatory roots, local extension policy, parent treatment and disposition of legacy non-prefix aliases. Confirm the evidence threshold, distinct position dimensions and supported correction categories.
2. **Supervisor and owner** — decide whether a future governed contract may retire the v7 blank-reference, IMP-001 and zero-position cases. Approve an exact-source inactive inverse design only with a separately reviewed guard transition. Keep the current fixtures as historical expectations.
3. **Accountant** — document clearance thresholds, close versus warning treatment, initial opening authority, correction evidence, 44567 continuity, prior-result lots, allocation and loss decisions for each legal form.
4. **Security and architecture reviewers** — decide the combined chart, evidence, schedule, transition and signed custody contract. Confirm external evidence storage, recovery, release approval, authorized scope and prior-stream compatibility. Keep conversion blocked pending review.
5. **Legal and privacy reviewers** — verify effective SCF and sector-specific provisions, supporting-document form, retention, inspection, event content, release and deviation records, and implementing texts under Decree 09-110. Source summaries derive from Phase 2A. No fresh Gazette or current-law certification was obtained.
