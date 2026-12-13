# Restart and reconciliation

A restart with incomplete lifecycle evidence denies protected startup. A custodian runs the offline procedure explicitly. Authentication never retries a mutation. On an incident, stop all clients and preserve both databases, sidecars, parent directories, installation pin, maintenance and restore markers, vault including signed approvals, seals, attempts, proofs and every backup and manifest. Do not clear a hold or edit a counter.

## Offline procedure on disposable fixtures

Call app.journal_store.verify(path, vault, expected_witness=independent_digest) with the latest independently retained seal digest where available. Without that argument verification is local only. Check the returned generation against custody records and compare both tips. An exception means stop and investigate.

Call app.journal_store.reconcile(path, vault) under exclusive custody. The algorithm verifies current security publication, identity, schema, original history, stream prefixes, sequence and links. Every terminal refers to one intent. Every acknowledged write must match the next committed A header and its digest. No second pending business operation may overtake the first.

| Result or interruption | Interpretation |
|---|---|
| current | No unresolved operation. A second reconciliation makes no change. |
| reconciled | An exact unmatched committed header was found. Append one reconciliation receipt. For a staged retention copy, verify its signed manifest, selected prefix, contents and file digest before recording the receipt. |
| no_commit | Only an intent or uncertain observation exists and current independently checked local state still matches the exact pre-write binding. Append absence of a committed change in that history. Do not replay it. |
| Pending security checkpoint, interrupted conversion or restored database | Refuse reconciliation. Even a matching-looking user row cannot release a pending external security publication. Custodians must investigate the verified predecessor, approvals, state and both histories offline. |
| Missing staged or published file, foreign seal, generation change, unexplained tail, missing sidecar or broken chain | Stop. Preserve uncertainty. No automatic publication, truncation, restore or re-signing. |

The same A protocol covers password replacement, administrative changes and recipient completion. An approved but unconsumed request still needs the intended recipient and valid evidence. An acknowledgment grants no permissions. A committed operation with a completed security checkpoint and a missing B acknowledgment can be resolved without credentials or repeat execution. Recovering a failed security-state publication or establishing a successor generation remains outside this rehearsal.
