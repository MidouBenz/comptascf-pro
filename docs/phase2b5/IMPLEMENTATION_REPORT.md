# Phase 2B.5 | Contract revision B

**Only the [joint specification](JOINT_V9_PERSISTENCE_CONTRACT.md) is proposed.** The code, v7 production schema, v8 candidates, source inventory, fixtures and tests remain unchanged. No execution authority, approved successor hash, signed successor, accounting certification, Windows acceptance or gap closure.

## Review disposition

Revision B continues proposal 817e46385210aa24185c8902706f1c2c4c3d38a0 on its existing branch. Changes are confined to this documentation directory. The [validation report](VALIDATION_REPORT.md) separates document checks from the original regression. [Development custody](DEVELOPMENT_CUSTODY.md), [historical adoption](HISTORICAL_ADOPTION.md) and [control permissions](INDEPENDENT_ACCOUNTING_CONTROLS.md) resolve the three policy dependencies without granting execution. Protected Excel, inverse posting, general adjustments, manual openings and corrections, master mutations, definitive issue and production activation remain frozen. Operational coverage is partial. No gap is closed.

## Repository verification and inspection

Initial worktree on work at `da574ee9dff6aa231faf2d7c95b715a02bdc3b65` was clean. Local origin/main was stale at cc584ff. Verified remote main and both lightweight tags phase2b4-complete and phase2b4_1-complete at the full baseline, fetched main without tags and created phase2b5-accounting-periods-v9 there. Merge #18 second parent and remote PR head both `6cacb18c8e5263ef117fc50515adf83d53041acf`. No prior task branch, checkout, stash, Phase 2B.5 commit or PR found in the local inventory, remote heads and GitHub PR search.

Read AGENTS.md and requirements.txt. Review references below are pinned to that baseline. Document numbers denote the matching filenames in each folder.

|Sources|Findings used|
|---|---|
|docs/phase2a 10, 11, 12_VALIDATION_REPORT.md accounting observations and 13|OD probe, timing, reversible flag, 186-event historic sample distinct from the regression fixture, art 12 controls and professional questions|
|docs/phase2b0 05, 06, 08, 10, 11, 13, 14, 15|Scoped matrix, dual stores, calendar, logical model, migration, T09/T10/T15 and ADR 12 coupling|
|docs/phase2b3 architecture, actor boundary, event schema, operation CSV, checkpoints, historical evidence, operational journal, restart, candidate revision and backup|Private writer, checkpoints, failure and copy boundaries|
|docs/phase2b4 SCHEMA_V9_AND_PERIOD_DEPENDENCIES, SECURITY_ACTIVATION_GATES, CLEARANCE_AND_SUSPENSE_CONTROLS, OPENING_BALANCE_POLICY, PRIOR_RESULT_ORIGIN_DESIGN, SUPPORTING_EVIDENCE_AND_SOURCE_LINEAGE|Shared persistence gate, exclusions, historic postings and decision requirements|
|docs/phase2b4_1 DEFERRED_V9_PERSISTENCE_CONTRACT, VALIDATION_REPORT, LEGACY_COMPATIBILITY_TRANSITION, VALIDATION_PATH_COVERAGE, PROSPECTIVE_CHART_POLICY, REFERENCE_CHART_COMPLETION and SCFD_RELEASE|No retroactive authority, prospective locator and reference limits, regression and release comparison|
|app/database.py, accounting_engine.py, closing.py, closing_guards.py, posting_guards.py, posting_policy.py, reversals.py, audit.py, party_guards.py|Draft promotion, deletion order, shared reporting source, party exception and exact annual trigger group|
|app/importers.py, import_batches.py, import_history.py, chart_policy.py, chart_review.py|Private import plan, original rows and fingerprints, protected eligibility and clearance findings|
|app/schema.py, schema.sql, candidate.py, candidate_schema.py, snapshots.py, backup.py, migrate.py|Exact object recognition, holds, location, version-specific checks and recovery limits|
|app/authorization.py, permissions.py, rehearsal.py, authentication.py, auth_store.py, administration.py, rbac_schema.py, rbac_store.py|Roles, person identity, step-up, ownership, current publication|
|app/journal.py, journal_schema.py, journal_store.py, event_format.py, release.py|Order of intent and commit, seven gates, deferred links, typed digests, versioned encoding, retention and restart|
|main.py, app/ui/security.py, app/ui/dossiers_view.py, app/ui/journals_entry_view.py, app/i18n.py|Restricted dispatch, separate legacy commands, language and reminder gaps|
|tests/test_phase2b2a_identity.py, test_phase2b2b_authentication.py and test_phase2b3_event_journal.py|Synthetic conversion, preserved rows, signed checkpoints, post-commit failures and independent financial assertions|

## Traceability and residual decisions

|Gap|Review evidence|Acceptance still due|
|---|---|---|
|G03|[Clearance](INDEPENDENT_ACCOUNTING_CONTROLS.md), P30|T08/T10 dispositions, cutoff evidence and sign-off|
|G30|[Lifecycle](PERIOD_LIFECYCLE_AND_TRANSITIONS.md), P05–18, P25–33|T09/T10 schedule, chronology, acknowledgment, locks and correction decisions|
|G31|[Lineage](OPENING_CONTRIBUTOR_LINEAGE.md), P33–36|T10/T15 conservation, recovery, two rollovers, reviewed external reconciliation and later 2C tie|
|G32|[Control oracles](INDEPENDENT_ACCOUNTING_CONTROLS.md), P38|T10 independent failures and professional interpretation|
|G33|[Monthly projection](MONTHLY_CENTRALIZATION_CONTRACT.md), P39|T10 draft perimeter, AN bridge and edition history|
|G34|P39–40 and monthly evidence contract|T10 provisional proof, T13 future issue and reissue, later archive and output work|

Cross-checks cover the 45 writer and enforcement rows, 99 journal/denial rows (all 56 predecessor event kinds, 24 new conditional kinds and 19 additional denied routes), 27 proposed table keys, named index columns, local document links and artifact hashes. They check the proposal structurally. SQL checks were limited to EXPLAIN and structural comparisons. Execution and runtime verification remain pending.

The [release inventory](RELEASE_INVENTORY.json) is an unsigned checkpoint inventory only. It hashes the other proposal files using SHA-256 on LF-normalized bytes and pins the reproduced predecessor inventory. The [literal SQL](SCHEMA_SQL_REVIEW.md) and [predicted catalog](SCHEMA_OBJECTS.csv) are review material only. No installed SCFE schema, executable release or actual successor fingerprint is claimed. Keep the PR in draft and await independent supervisor and explicit owner approval on this branch.
