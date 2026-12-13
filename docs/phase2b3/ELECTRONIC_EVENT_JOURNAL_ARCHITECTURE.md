# Phase 2B.3 electronic event journal

**Decision for review** — Keep v7 as the existing unauthenticated production format. Hold every v8 database outside normal startup. Only an explicitly signed SCFD rehearsal can run the four voucher commands and the read services below. There is no production switch.

## Basis and open interpretation

[Phase 2A sources](../phase2a/02_REGULATORY_SOURCES.md), [computerized accounting review](../phase2a/13_COMPUTERIZED_ACCOUNTING_COMPLIANCE.md) and [requirements D03, D10, D13 and P09](../phase2b0/02_REGULATORY_REQUIREMENTS_MATRIX.csv) report checks against the supplied published text. Under Decree 09-110, JO 21 p5, Art 18 covers every software operation, author, workstation, date and time, type and relevant data or parameters. Arts 7–8 concern documentation and procedures. Art 22 on p6 addresses reliability, update contents and deviations. The [release and update model](RELEASE_INVENTORY_AND_UPDATE_JOURNAL.md) and [settings review](SETTINGS_AND_DEVIATIONS.md) address those separate concerns.

This phase relies on the prior published-text review. No independent currency or amendment check was performed. Counsel and accounting professionals must resolve applicability, granularity, failures, automation, workstation equivalence, lawful processing, retention, disclosure and acceptability of a projected file. No FEC format, publisher undertaking, legal timestamp or compliance finding is implied.

## Evidence by authority

| Source | Location | Authoritative fact |
|---|---|---|
| A | Accounting database, operations and audit_links | Committed voucher effects and attributable security transitions in the same SQLite commit as their rows |
| B | Private custody directory, operational.sqlite | Intent, failure, denial, authentication, session events, reads, file staging and receipts, reconciliation |
| Custody | Startup pin, hold, signed predecessor approvals, checkpoint.json, event-head.json and signed seals | Installation binding, current local security state, verified stream prefixes and publication holds |

The inherited random installation ID is the station reference. A distinct signed generation separates the initial SCFD history from any future recovery. No hostnames, personal machine names, network or hardware identifiers are collected. Optional labels remain unconfigured. A moved database, wrong vault, inconsistent pin or foreign generation stops the rehearsal. A copied whole environment needs independent clone detection and supervised succession. Use one local installation, never shared network SQLite.

## Supported flows

* The [transaction boundary](ACTOR_ATTRIBUTION_AND_TRANSACTION_BOUNDARY.md) covers new draft creation, replacement, deletion and independent validation. Ordinary v7 controls, closing and batch counts are unchanged.
* The signed first enrollment still predates the journal. Conversion verifies its receipt and records that verification at conversion time. Existing nominations and decisions survive. SCFD records later requests, expiry, approval, rejection, recipient completion, role, membership, profile, enablement and disablement changes and credential replacement.
* [Consultation](JOURNAL_CONSULTATION_AND_PRIVACY.md) separates restricted security metadata from company history. Only scoped trial totals, including a same-company comparison, are available as rehearsal report data.
* [Failure policy](OPERATIONAL_JOURNAL_AND_FAILURE_POLICY.md), [reconciliation](RESTART_RECONCILIATION.md) and [retention](BACKUP_AND_RESTORE_INTEGRATION.md) describe boundaries between SQLite, the filesystem and the custodians.

[Coverage inventory](EVENT_OPERATION_COVERAGE_MATRIX.csv) includes 145 inherited associations in original order, 56 stable SCFD event types and nine separately blocked routes. Inherited rows retain legacy and future requirements. Service-specific rows specify the actual rehearsal. A test of a refusal establishes only that boundary. Helpers inherit the calling service's checks. A diagnostic permission check never authorizes an operation. Every production v8 row remains blocked. See the [activation gates](SECURITY_ACTIVATION_GATES.md).
