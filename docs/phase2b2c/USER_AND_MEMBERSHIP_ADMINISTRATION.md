# User and membership administration

Use only the [isolated rehearsal](VALIDATION_REPORT.md). Integration code lives in app.administration. An identity includes a stable UUID, reserved normalized login, display name, status, distinct person reference, authorization revision and current independently salted credential. The original Unicode and password rules apply. There is no identity deletion or login reuse.

| Command | Target and effect after authorization |
|---|---|
| second | A single supervised second administrator under the [bootstrap exception](DUAL_CONTROL_AND_BOOTSTRAP.md). |
| enroll | Recipient with an approved request chooses a private credential. Until completion only a proposal exists. Enrollment grants no membership or global privilege. |
| profile | Existing enrolled user other than the requester, reviewer or pinned first administrator. Only display_name may change. Revision advances internally. |
| disable | Non-administrator only. Preserve credentials and identity, revoke all active memberships and invalidate sessions. |
| enable | Disabled identity only. New supervised enrollment, new salt, reject current password reuse, advance both revisions. Never restore assignments automatically. |
| promote / demote | Global Administrator only. Require the owner signature and a different administrator. Promotion requires no active membership. Demotion cannot take the count below two or remove the first administrator. |
| grant / revoke | Exact company ID, person and fixed Accountant, Accounting_supervisor or Read_only_auditor role. Require a company-owner attestation and independent review. Revoke the matching active role first. Preserve the row and revision on revocation. |

A new membership starts at revision one. Revocation, including disablement, and later regrant each increment it. The user's authorization revision also changes. Previous proposal bodies and outcomes preserve the historical assignments. An auditor can read eligible masked evidence under the template. Accountants can prepare eligible drafts. Only supervisors qualify for conditional validation, close or accounting export. Administrators cannot select dossiers or post.

## Service and desktop

Use Administration.overview for a rechecked authorized directory, numeric membership references and outstanding reviews. The service returns no credentials, challenge digests or session tokens. Global administrative identifiers and pending display-name changes are sensitive. Limit them to administration. Never display tax IDs, phone numbers, account verifiers, keys or historical raw JSON here.

The restricted shell offers Users, Memberships, New request and Independent review in Arabic RTL, French and English. A requester may propose a display-name correction, disablement, grant or revocation. Pending rows show the requester and exact target login. Only a different eligible administrator can approve ordinary profile and disable changes here. Owner-controlled grants and role changes finish at the supervised service. signing_request recovers their exact canonical bytes by request ID for external verification. Enrollment and re-enrollment stay in the supervised API. No unrestricted reset or signing-key input appears in Qt. Language change closes the previous dialog. Lock, logout, shutdown and failed session polls clear the tables, request objects and inputs. Reopen or refresh after external changes.

The example in tests/rbac_demo.py exercises the service and UI using the same checks. A deployment still needs private recipient delivery, custodian authorization, tested ACLs, an independent current witness, privacy review, a controlled signing interface and mandatory journal coverage.
