# Settings inventory and deviations · G42

| Setting | Baseline and location | SCFD behavior and rationale |
|---|---|---|
| Company and fiscal year | v7 settings active_company_id and active_fiscal_year_id | Ignore dormant selections. Resolve company memberships and actual year ownership per operation to prevent cross-company leakage. |
| Accounting defaults, SCF mappings and numbering | v7 masters, settings, database rules and report code | Preserve historical rows, definitions and calculations. The rehearsal supports only existing eligible masters and open years. |
| Language and theme | v7 ar and light defaults | Security shell language is transient, Arabic first. No shared theme, context or language write. |
| Session and verification | Idle 900 seconds, absolute eight hours, proof 60 seconds, Argon2id and existing delays | Constructor override of idle time remains a development parameter. Enforce the inherited positive range. No preference can disable the checks. |
| Daily backup | Legacy external maintenance settings default off, automatic directory and seven retained | Dormant on v8. No ordinary backup configuration or automatic execution. A dual-signed retention copy stays inside the vault. |
| Journal | 10,000-event cap, DELETE mode, FULL sync, local custody | Fixed rehearsal defaults. No editable logging exclusions, actor labels or key settings. |
| Maintenance and policy | Pin, hold, restore marker and signed custody files | Integrity controls, never user preferences. A missing or inconsistent required record stops work. |

SettingsReview.deviations(token) automatically compares active rehearsal idle, event cap, SQLite synchronization and journal mode to versioned defaults. It returns only deviations with default and current values, through security.history_view and a B disclosure event. The session-created event includes the actual idle interval. A different idle value is for controlled timing tests. No persistent consequential setting can be changed through this service.

This limited report omits legacy dormant values, external deployment settings and future editable policies. A complete release-specific deviation report, two-person change service, rationale and operator review are still required. v7 remains unchanged.
