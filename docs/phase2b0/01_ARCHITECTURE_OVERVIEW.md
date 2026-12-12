# 01 · ComptaSCF Pro | Phase 2B.0 architecture for review

**Decision requested** — approve or revise the service boundaries and the order of work. Stop before implementation. The owner has approved continued work independent of the future Algerian FEC specification. All new controls and schema versions here are proposals. Nothing in this package authorizes a release, migration or undertaking of conformity.

**Reading key.** Observed means code at `c3f4096` or explicitly credited [Phase 2A evidence](../phase2a/12_VALIDATION_REPORT.md). [02](02_REGULATORY_REQUIREMENTS_MATRIX.csv) separates verified supplied text, inherited Phase 2A verification and provisional readings. Law is cited as published. Each design response is proposed future work. Open questions need the named reviewer. [13](13_IMPLEMENTATION_ROADMAP.md) assigns work and approval gates, [14](14_ACCEPTANCE_TEST_PLAN.md) specifies future evidence and [16](16_VALIDATION_REPORT.md) records actual checks. Preserve the [44 findings](../phase2a/10_PRIORITIZED_GAP_REGISTER.csv), including review items. Normal individual accounts are the working perimeter. Continue to withhold reliance on a complete SCF statement set.

## Review paths

* **Access and accountability** — [company context](03_COMPANY_ISOLATION_DESIGN.md), [authentication](04_AUTHENTICATION_AND_SESSION_DESIGN.md), [permission matrix](05_RBAC_PERMISSION_MATRIX.csv), [journal](06_ELECTRONIC_EVENT_LOG_DESIGN.md) and [privacy](07_PERSONAL_DATA_PROTECTION.md).
* **Accounting and preservation** — [periods](08_ACCOUNTING_PERIODS_DESIGN.md), [backup, archive and export](09_BACKUP_ARCHIVE_EXPORT_DESIGN.md), [data model](10_PROPOSED_DATA_MODEL.md) and [migration](11_MIGRATION_STRATEGY.md).
* **Independent challenge** — [threat model](12_THREAT_MODEL.md), [roadmap](13_IMPLEMENTATION_ROADMAP.md), [acceptance](14_ACCEPTANCE_TEST_PLAN.md), [decisions](15_ARCHITECTURAL_DECISIONS.md) and [validation](16_VALIDATION_REPORT.md).

## Observed dependencies

```mermaid
flowchart TD
  M[main.py] --> DB[Database and schema.initialize]
  M --> UI[MainWindow and views]
  UI --> DB
  UI --> E[AccountingEngine]
  UI --> X[exporters and view formatters]
  UI --> I[importers and excel_rows]
  I --> B[import_batches]
  B --> W[_atomic_write]
  E --> C[closing]
  C --> W
  C --> K[BackupService]
  UI --> K
  DB --> W
  W --> S[(SQLite v7)]
  E --> S
  UI -->|audit and opening SQL| S
  S --> A[guards and audit triggers]
  K --> V[snapshots and maintenance locks]
  V --> S
  G[migrate on isolated copy] --> S
```

* `Database` owns a long-lived connection, foreign keys, recursive triggers, maintenance session, SQLite authorizer and narrow closing/reversal callbacks. `schema.sql` supplies base objects. `schema.py` assembles generated protections. `migrate.py` and `snapshots.py` independently depend on version recognition. An extra trigger can invalidate backup checks even if startup succeeds.
* `AccountingEngine._fetch_posted_lines` feeds both books, net balances and G50. Bilan also calls TCR. Dashboard combines both with counts. Year-only reads plus independently selected company metadata explain G01. `_get_account_net_balances` discards party detail too early for G08. The journal register uses `Database.get_entries` separately.
* `import_batches.commit_batch`, `reverse_entry` and `closing._commit` share row events through `audit_meta.operation_id`. Closing verifies an ordered list and import verifies counts. `set_setting` commits separately. Maintenance JSON survives separately. Adding arbitrary rows to `audit_log` would break these contracts.

## Proposed modular monolith

|Boundary|Owns and may call|Must refuse|
|---|---|---|
|Presentation|Qt views request use cases and render immutable results via `i18n.tr`, preserving Arabic RTL, French and English|SQL, unscoped caches, policy decisions in translated captions|
|Local identity and authorization|Authenticate, issue revocable session handles, evaluate function plus company grants and separation rules under [03](03_COMPANY_ISOLATION_DESIGN.md)–[05](05_RBAC_PERMISSION_MATRIX.csv)|Caller-selected principal, implicit administrator posting|
|Application services|Resolve context, coordinate one transaction or a documented file workflow, return typed failures and scoped results|Nested commits, bypass via previews, background work or export shortcuts|
|Accounting|Keep money, posting, inverse, close and import invariants. Evaluate approved period, chart and evidence rules against supplied facts|Editing validated rows or inferring a tax rule from a caption|
|Regulatory and reporting|Own versioned classifications, period controls, reconciliations, edition readiness and evidence links|Unresolved amounts silently entering final documents|
|Persistence and journal|Private repositories, scoped reads, writer reservation, triggers, immutable operation links and separate security evidence per [06](06_ELECTRONIC_EVENT_LOG_DESIGN.md)|Generic connection handed to a view, commit without required evidence|
|Recovery and output|Separate whole-system maintenance from company archive, canonical export and report renderers per [09](09_BACKUP_ARCHIVE_EXPORT_DESIGN.md)|Reusing a backup as a company export or importing restored security blindly|

A composition root at startup wires local Python services. Reuse existing modules behind these boundaries incrementally. No network dependency, server, ORM or message broker for ordinary work. One supported local database host, cooperating processes and durable local files. Host ACLs and operator custody are essential. Arbitrary code running with database access can defeat in-process controls. See [threat model](12_THREAT_MODEL.md) and [decisions](15_ARCHITECTURAL_DECISIONS.md).

## Statement dependencies to preserve now

Keep the posted-line reader and exact integer-centime storage with Decimal calculations. Feed both a dated movement stream and an opening/closing position stream from the same authorized snapshot. Preserve line ID, gross sides, journal purpose, party, claim/instrument, maturity, vintage, settlement and evidence links before any netting. Use historical master versions even when future posting is disabled (G05). Keep current G50 timing independent of statement policy.

1. Compare the 154 [seed rows](../phase2a/03_CHART_OF_ACCOUNTS_AUDIT.csv) and local additions by dossier and vintage. Distinguish named framework, proposed detail, local, available, unlisted and explicitly reserved by verified authority. Phase 2A establishes no reserved list. Require decimal hierarchy, approved parent and party inheritance, label history, legal scope and normal side review. Keep existing 104 meaning pending evidence. Do not automatically create or repurpose accounts.
2. Treat [08 in Phase 2A](../phase2a/08_PROPOSED_STATEMENT_MAPPING.json) as review input only. A future reviewed dictionary will specify row ID, eligibility, exclusions, aggregation unit, sign, balance condition, linked adjustments, source and version. Split by documented rights and terms before testing balances. Tie each movement or position exactly once to a leaf or unresolved list within its statement. Keep controls separate from additive rows. Reject conflicts, absent evidence, cycles, duplicate contributions and paired omissions even when totals agree. Never plug 181. ISS-011 stays strict.
3. Bridge current result to Bilan once, separate from prior allocations. Preserve reported N−1, approved adaptations and notes separately from locked postings. Capture settlement splits and noncash items for cash flow, owner decisions and result vintages for equity, policy versions, commitments and schedule links for notes. Missing evidence remains explicit. These inputs precede the five outputs in 2C–2G. No mappings are adopted here.
