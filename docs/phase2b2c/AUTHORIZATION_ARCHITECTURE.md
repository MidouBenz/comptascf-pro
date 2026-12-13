# Authorization review · Phase 2B.2C

| Mode | Available surface |
|---|---|
| Production v7 | Existing unauthenticated desktop. Phase 2B.1 company and fiscal checks remain data integrity controls. |
| Development v8 | Only sealed SCFB authentication or separately [signed SCFC](SCHEMA_CANDIDATE_REVISION.md) security rehearsal. Use disposable data. Startup does not promote a candidate. |
| Future integrated deployment | Closed. No switch, login, approval, migration or role releases accounting. See [release gates](SECURITY_ACTIVATION_GATES.md). |

The installation pin routes startup ahead of ordinary initialization. The maintenance hold and schema checks independently refuse accounting. A missing pin cannot unlock an intact candidate. An unmarked v7 copy with every independent indicator removed has no provable provenance. Protect the installation root separately.

## Decision and integration contract

* Construct one Authentication per desktop client. Pass the opaque handle to Administration or Authorization methods. The service owns locking, session lookup, checks, SQLite writer and result. A caller supplies an operation's inputs only. Never expose the connection, a permission list or a deferred SQL callback.
* The private operation scope serializes the session guard, maintenance, lifetime, custody and BEGIN IMMEDIATE. It validates the pin, signed chain, physical file, journal mode, history, restore markers, schema, integrity and current external security digest. It then compares the random session, process, live enabled subject, deadlines and revisions. The connection reads the required role and membership. Administrative writes check the session again before publication. Failure denies the operation. See [sessions](SESSION_REVOCATION.md).
* Authorization.choices returns only active memberships and their company IDs, labels, roles and matching year IDs and labels in one snapshot. Zero grants gives an empty tuple. No shared v7 preference participates. Discard previous choices on revocation and require a fresh query. The shell offers no accounting selector.
* Scope contains untrusted identifiers. Positive integer, company, year, journal, party, account and entry ownership checks take place on the current snapshot. A comparison requires two independently eligible same-company years. Never accept an owner, preparer or editor from a form. Keep Phase 2B.1 line, link, selection-revision and nested-dialog protections at future integration.
* rehearse checks template and target eligibility. rehearse_posting additionally checks the import template and each draft action and denies combined validation even by a supervisor who just prepared the voucher. Their sole successful result is the diagnostic string `conditional-only`. **Never branch to execution on this result.** accounting rechecks and refuses even eligible roles. No accounting row, report, print or file is produced. Database refuses a held candidate and SQLite freezes business DML independently.
* Phase 2B.3 must bind each real operation to an internally selected permission, actual resolved rows, person, live session reference, installation, generation, operation and exact effect set on its private connection. Keep the decision, actor checks, audit links and mandatory append in one transaction. For outputs recheck scope, rights, disclosure, recipient, cutoff, generation and selection just before publication. Require durable intent, outcome and receipt. No caller-set SQL identity.

## Policy limits and unresolved decisions

[The role matrix](RBAC_PERMISSION_MATRIX.csv) reproduces [05](../phase2b0/05_RBAC_PERMISSION_MATRIX.csv) exactly. The immutable Python catalog is checked against all 176 cells. An Allow cell is a ceiling subject to the listed conditions. Request cannot execute directly. Unknown identifiers and unsupported combinations deny.

The rehearsal makes the following restrictive choices pending owner and reviewer confirmation.

* One accountable person reference per identity. The first signed user ID doubles as its reference. Other references require external identity verification. No simultaneous global and active business role. One role per company, with a revoke before replacement. Separate companies may have different roles. No editable templates. Preserve first administrator and at least two after bootstrap.
* The matrix lacks separate directory and profile verbs. Use restricted global security metadata for the directory, and the user administration request ceiling for display-name corrections only. Require a different reviewer and fresh requester too. Login and person references never change. The first signed name stays pinned. Standalone reset, privacy and inspection mandates stay closed.
* Company-owner evidence is modeled by an installation owner signature over the precise proposal on fixtures whose owner represents both companies. A real company-specific mandate registry and independent verification remain unresolved. No company creation or issuer inheritance. Only transient shell language preferences are available.
* Unknown-preparer drafts receive supervisor review only. Own-draft edits require reliable stored identity. Distinct validation excludes preparer and last editor. Historical ownership is unknown. No edit, delete, validation or posting runs without attribution. No report calculations, mappings, historical actors or ISS-011 changed.

## Reading the enforcement inventory

[145 rows](AUTHORIZATION_ENFORCEMENT_MATRIX.csv) cover the 44 primary decisions plus 101 associations across all 56 groups in the [Phase 2B.1 inventory](../phase2b1/CONTEXT_COVERAGE_MATRIX.csv). Shared functions inherit their calling use case. Match only the relevant rows within a shared group, then require all applicable grants together. An import needs preview/commit and each underlying master or year action. A report needs read plus issue for editions and export for a file. A closing needs source and successor checks. Global backup covers every dossier and cannot be substituted for export.

The test anchors use the suffix after test_ in the 2C suite. Prior v7 references describe isolation and business tests. A catalog check proves the ceiling only. Blocked paths are covered by service refusal, startup exclusion or database freeze, without claiming individual production authorization hooks in legacy widgets. Offline integrity inspection and signed conversion are custody operations. Protected backup creation, reporting and regulatory release remain gated.
