# Master changes

Use unchanged ASCII decimal text, two or more digits in a named class 1–7 family. New two-digit accounts must be summaries. Significant internal and suffix zeros remain intact. No whitespace, punctuation, Unicode lookalikes or unassigned slot is normalized. Validate a declared parent in the same company, follow its chain, and reject cycles and non-prefixes. Intermediate prefixes need not exist. A detail may be a subdivision base while retaining its own transactions. An empty v7 parent remains a legacy root. No arbitrary parent ID or company travels across the protected boundary.

|Action|v7 service behavior|
|---|---|
|Create|Qt uses create-only with company audit revision under BEGIN IMMEDIATE. Existing upsert API retains explicit update semantics. Unique company/code, new row ID on recreation, full audit observations.|
|Correct labels, parent, side, grouping, party or activation|Reject changes on accounts or ancestors used by live lines or earlier audited lines, including deleted drafts. No separate description field. Unsupported account meanings need review. Closing and party triggers still apply.|
|Deactivate or reactivate|Unused masters only, with no current dependent child, journal, party or imported master on deactivation. Never clear a balance. Existing inactive history remains visible.|
|Delete|Unused only, subject to those dependencies. Preserve audit images. No ID recycling.|
|Supersede|Review proposal only, awaiting durable approved version transitions.|

Legacy import compatibility is narrow. Phase 1E.1 test_master_rollback_and_legitimate_upsert requires 5301 → 5302 → 530 in one file, forward references and replay. A same-family intra-file non-prefix alias can still be stored. It fails strict eligibility for new lines, appears in inventory as err_chart_parent and cannot be approved by the protected service. A change to reject that workbook at ingestion requires a supervisory decision and a replacement historical fixture. Missing parents, cycles and cross-family links fail preview.

The application can inspect line, reversal, opening, import, journal configuration, tier and accounting snapshot dependencies. It cannot prove absence of external report editions or documents in v7. No SCFD master DML is enabled, including for a supervisor. Independently review retention before any future deletion. SQL file access remains a separate risk.
