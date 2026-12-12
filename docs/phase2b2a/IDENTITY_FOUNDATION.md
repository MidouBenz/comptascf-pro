# Identity foundation for independent review

Only the isolated [candidate](SCHEMA_V8_MIGRATION.md) has principals. No production migration, login or company access is available. See the [activation matrix](SECURITY_ACTIVATION_GATES.md), [custody protocol](FIRST_ADMIN_ENROLLMENT.md), [credentials](CREDENTIAL_SECURITY.md) and [validation evidence](VALIDATION_REPORT.md).

## Stable identity

A fresh random UUIDv4 in lowercase 32-hex form identifies a principal independently of the login and display name. SQLite stores the original login and a unique comparison key. Identity, credential and grant records cannot be edited, deleted or replaced through candidate DML. References use foreign keys with no delete cascade. Keep disabled and retired identities and their names reserved when adding lifecycle management.

The status vocabulary is pending, enrolled, disabled and retired. The candidate accepts exactly zero users before sealing and exactly one enrolled principal afterward. No status grants a session. Authorization revision on the principal and credential revision on the one current credential both start at 1. There are no change or reset paths yet.

## Comparison policy

Pin the candidate to Python 3.12 with Unicode database 15.0.0. Refuse identity processing on another Unicode version. Review collisions before changing versions. Input and result are each limited to 128 code points. Reject empty names, surrounding whitespace, Unicode C categories including format and bidi controls, and line or paragraph separators. Keep display names intact, including internal spaces, and require a letter.

For login comparison apply NFKC, full case folding, then NFKC again. Map decimal digits to ASCII by value. Require at least one letter and only one letter script, identified by the Latin or Arabic Unicode name prefix. Permit decimal digits and interior dots, underscores and hyphens. Require alphanumeric ends. Reject tatweel, remaining combining marks and other characters. Thus decomposed and composed French accents collide, as do compatibility forms and alternate decimal digits. Arabic users can use an unvocalized login and a separate display name. This policy cannot eliminate all visual confusables. Independently verify the intended person. These transformations never apply to passwords.

## Authority

The only grant is the global `Administrator` key from the [review matrix](../phase2b0/05_RBAC_PERMISSION_MATRIX.csv). It is inert. No permission catalog, membership, company role, inherited company access or temporary authorization decision exists. Phase 2B.2C must separate global privileges from company membership and scoped assignments and require independent approval and explicit permissions. Do not treat dossier selection or the current v7 context checks as proof of authority.

Protect identifiers, nomination records, recovery material and backups as personal data. Restrict access to the specific provisioning or recovery purpose. Do not include any credential record in ordinary reports, logs or exports. Retention, restriction orders, custody review and the independent privacy journal remain open.
