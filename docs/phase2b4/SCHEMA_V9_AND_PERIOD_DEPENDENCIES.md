# Persistence decision before implementation

Keep production v7 and the existing disposable v8 SCFD (application_id 0x53434644). No v9 identity is allocated. No v9 DDL, migration, production switch or new master write gate is installed. Unknown versions remain rejected. The sealed predecessor path remains SCFC → SCFD with two signatures. This phase uses the existing immutable accounting images, an in-memory versioned chart projection and a bounded dated source locator in the rehearsal reference field. Historical fields retain their original interpretation.

## Why a conversion is blocked

Phase 2B.0 [model](../phase2b0/10_PROPOSED_DATA_MODEL.md), [migration](../phase2b0/11_MIGRATION_STRATEGY.md) and decision 12 couple governed v9 writing to approved period controls. SCFD fingerprints every business object and matches predecessor signatures, audit cutoff, history, security publication, generation and two journal heads. Installing additional tables or enabling master triggers on this revision would invalidate its exact contract. Accounting dates, recording order and schedule validity are separate. A chart change cannot decide whether a backdated validation or inverse crosses a locked boundary.

Independent supervisors must approve a combined conversion contract including

* Dossier lineage, immutable account IDs, non-overlapping validity and version approval, original observations with unknown effective dates, permanent supersession links and evidence for moves. Require the reviewed interpretations in ACCOUNT_SEMANTIC_AMBIGUITIES.
* Dated voucher source and validation facts with immutable draft snapshots, operation links and sequence. One authorized schedule revision per company/year, covering every day without overlap. Verify old and new dates and affected line parents. Define exceptions, chronology, transition proof, contributor and settlement conservation, year and period lock precedence.
* A distinct isolated header ID, accepted exact DDL and freeze list, new typed history coverage, predecessor and successor reader compatibility, dual-signed custody transition binding both stream heads, installation, revisions, retained witnesses and recovery holds. Require verified recovery across interrupted publication before any cutover.

No authority to infer schedules, enable a partial rollout, sign a successor checkpoint, or convert an installation follows from this proposal. The next decision belongs to the owner after security and accounting review.
