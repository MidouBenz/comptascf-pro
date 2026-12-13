# Activation remains frozen

Four roles and the 44 Phase 2B.0 permission identifiers are unchanged. See [the permission matrix](../phase2b0/05_RBAC_PERMISSION_MATRIX.csv), [event coverage](../phase2b3/EVENT_OPERATION_COVERAGE_MATRIX.csv) and [path details](POSTING_ENFORCEMENT_MATRIX.csv). The latter lists target permissions. A v7 row has no trusted identity or RBAC guarantee. Original SQL guards remain the only direct-file coverage there.

|Boundary|Current assurance and limit|
|---|---|
|Legacy|Shared policy checks run in application writers. Dossier selection and fiscal scope are validated. SQL file access can bypass application-only changes. Do not distribute this development build as a governed deployment.|
|SCFD read|Chart consultation requires current membership, master.view and entry.view for the requested scope. It exposes codes and policy indicators only, after policy.check evidence with count and selection digest. No implicit admin access. The restricted shell clears the view on revocation.|
|SCFD accounting|Only draft.create, draft.edit, draft.delete and entry.validate. The session determines the actor. Verify company/year, current permissions, draft ownership, open context and exact allowed effects. An independent supervisor validates, distinct from preparer and last editor. No direct validated save.|
|SCFD evidence|Keep operational intent separate from transactional accounting evidence. Recheck under the reserved writer and connection-bound gate. Commit exact effects, linked audit rows and immutable operation together. Publish the current state and acknowledge. Withhold on failure. Reconcile missing acknowledgment from committed evidence with no duplicate posting. Preserve denial records, quarantine and recovery holds.|
|Frozen paths|account.journal_configure_seed belongs to the scoped supervisor in the template. No role has a live candidate implementation. Account and journal mutation, reversal, imports, AN, close, period changes and ordinary MainWindow remain unavailable. No generic callback or new authority.|
|Release|SCFD_RELEASE.json is an unsigned source inventory, build 2B.4-dev.1, policy 2B.4/1, format 1. It includes app sources, schema, entry point, requirements and coverage/reference CSVs. Verify against independently approved source. Previous 2B.3/1 records remain unchanged. Do not deploy an older reader on a stream containing new records.|

## Required before any production decision

* Complete authorization, mandatory actor coverage, effect verification, journal coverage and independent evidence review for every accounting operation. Approve maker/checker, exception and correction policies, chart transitions and period controls.
* Complete consistent recovery, archive and interrupted cutover orchestration. Protect external custody and enforce independent current-state rollback protection for all stores, witnesses and settings.
* Test Windows ACLs with distinct OS identities. Validate workstation lock, suspension, resume, session revocation, crash handling and privacy on the target platform. Protect binaries, configuration, dependencies and updates. Maintain and test a multilingual common-password blocklist.
* Require independent privacy, security, Algerian accounting and legal review. Verify effective texts, entity scope, document retention, inspection and output obligations. Record findings, evidence locations, unresolved deviations, supervisor review and explicit owner approval before activation.

No operating-system isolation, archive assurance, legal compliance or production approval follows from the Linux test results.
