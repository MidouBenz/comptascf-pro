# Prospective voucher controls

This is the approved project rule for new validations. Legal sufficiency, retention and sector requirements still require professional review.

## A voucher's path

1. Resolve company, fiscal year, date, journal, account hierarchy, activity, ownership and mandatory parties. Validate balanced integer centimes. A draft may have an empty reference or a zero economic effect. Preserve every valid line. AN performance restrictions still apply during preparation.
2. On direct validated save, edited save or stored draft promotion, Database._post_draft rereads the actual persisted draft within the writer. It rechecks posting eligibility and calls posting_policy.final_validation before the status change. Failure rolls back the entire operation, including number allocation, replaced lines and audit writes. A failed promotion leaves an already-saved draft intact.
3. The interactive editor clears the reference when duplicating. Enter the new voucher's actual evidence. Save draft changes before validating the stored draft. Feedback for missing evidence and empty positions is available in Arabic, French and English.
4. Excel parsing leaves a missing reference empty. A voucher ID groups lines only. Preview resolves owned party IDs and checks each validated voucher. The writer revalidates the private plan and revision under BEGIN IMMEDIATE. The database checks the stored header and lines again. A failed batch leaves no accepted prefix, new number, accounting event or import history. Import as draft where review is needed.
5. Restricted SCFD retains the stricter dated locator, purpose, current membership, provenance and independent validator requirements. A valid source never overrides an ineligible account, wrong party, wrong scope or closed year. Keep reference text and descriptions out of the operational journal.

## Evidence and economic effect

The stored reference must contain a letter or number and no control or format characters. The common field check allows 171 characters to accommodate an ISO date, a space and the 160-character protected identifier. Existing input trimming remains in place. For placeholder comparison only, use Unicode compatibility normalization and case folding, inspect the identifier following a dated prefix and compare alphanumeric tokens. Reject IMP-001 and its equivalent punctuation or width variants, COPY, PLACEHOLDER, N/A, NONE, NULL and generated -COPY suffixes. These conservative screening choices may require review for an entity with colliding identifiers. No field is automatically replaced. Syntax alone cannot establish authenticity. Present a genuine supporting document and use a reviewed identifier.

Sum debit minus credit in Python integer centimes for each (account code, owned party ID or NULL) within the voucher. Reject if all net positions are zero, including multi-account circular cancellations. With two different customers on 411 the positions can remain distinct. A memo, label, reference, row index or voucher ID alone creates no new position. Repeated lines remain separate for fingerprints, audit and source tracing. No exception is offered for unstored cost centers, intent or a free-form purpose.

## Other operations

* **Historical inverse.** Only reverse_entry derives all lines by copying the original and swapping sides. It checks scope, date, explanation, availability, amounts and the original missing-party exception. An original NULL, blank or marker is copied literally. The existing phase1b3_record trigger requires the exact inverse image and audit operation. A failed link aborts the whole transaction. No ordinary caller can request an exemption.
* **AN.** Final validation requires a reference and preserves the existing class 6/7 restriction. The generated v7 rollover uses its source closing, exact proposal and immutable destination link. No new manual correction or allocation authority. No SCFD opening.
* **Historical trace.** source_rows verifies original workbook SHA-256 and voucher fingerprint. Only a scoped immutable creation image can restore the original grouping reference during read-only reconstruction of an omitted column. This includes IMP-001. No new import derives evidence from that lookup.
* **Boundaries.** v7 application checks are unauthenticated. Direct SQLite access retains the original trigger guarantees only. No trigger replacement, schema change, special test mode or new protected operation.

See [path coverage](VALIDATION_PATH_COVERAGE.csv) for individual controls and [historical procedures](LEGACY_COMPATIBILITY_TRANSITION.md).
