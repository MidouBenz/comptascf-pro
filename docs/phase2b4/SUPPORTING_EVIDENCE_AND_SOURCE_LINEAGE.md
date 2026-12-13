# G43 initial contract

> Historical review at a722976. For the corrective build and its current rules see [Phase 2B.4.1](../phase2b4_1/POSTING_EVIDENCE_POLICY.md).

Source describes category, reference, document date, source ID, optional origin, batch, worksheet coordinates, optional SHA-256, original identity and operation. It validates form only. Do not collect unrelated personal data. The reference must contain a letter or number. Reject control characters, edge spaces and the reserved v7 import marker. Bounded reference and description checks cannot decide economic truth or legal sufficiency.

For ordinary SCFD vouchers, store the actual ISO document date, a space and document identifier in entries.reference. Keep the description in its existing field. Document date and entry date are separate. Do not guess one from the other. On validation reread both fields and check again. Original draft images, replacements and deletion are preserved by audit_log, with the committed actor and linkage in operations and audit_links. Neither electronic stream contains those texts. Only the restricted journal projection is available to SCFD users.

For isolated v7 review, posting_policy.trace selects scoped immutable header images by entry ID or reference. It returns event and operation IDs, original import batch, digest, voucher identity, reversal endpoints and generated source year where recorded. A reference search can yield several events and entries. Inspect all revisions by ID. A missing historical event remains unknown.

importers.source_rows accepts the retained workbook and parsing defaults. Verify ownership before reading bytes. Require the original batch SHA-256 and exactly one matching original voucher fingerprint. Return worksheet coordinates in order including repeated lines. A changed file or unmatched parse fails. Coordinates are reconstructed from retained input and are unavailable from v7 alone. Never use a digest to attest authenticity.

Reversals preserve the original reference and require an explanatory reason, inverse link and applicable date. Generated AN uses the existing closing reference and immutable closing link. Initial balances need a dated opening schedule. A future correction also needs its exact source, authority, reason and approval. No arbitrary generated operation is supported. Durable normalized evidence, archive, inspection, export and complete G50 lineage remain pending. Verify current law, including orders under Decree 09-110 art 25 and Phase 2B.0 F01–F12.
