# Operational journal and failure policy

B lives under the private vault and is opened read/write without creation. Only conversion initializes it. Each append takes the event lock, checks regular files and private storage, rejects sidecars, reserves a DELETE-mode SQLite writer with FULL synchronization, checks schema, integrity, chain, tip and seals, inserts a single immutable row and then atomically publishes the new local tip. A crash between these media can leave a mismatch. Quarantine such evidence. Filesystem, power-loss and Windows durability still require independent proof.

| Observation | Action |
|---|---|
| Invalid session or role | Refuse. Record stale or denied metadata if B is usable. Unknown and wrong logins share generic feedback and unverified identity. |
| Missing B, busy lock, read-only volume, disk full, corrupt chain, altered checkpoint or A unavailable | Refuse affected work or withhold the protected result. No recreation, v7 fallback, printed exception or assumed recording. Preserve all artifacts. |
| Rejected request or confirmed precommit exception | Roll back A, then append denied or failed in B. If that append fails, leave intent for investigation. |
| Commit raises or process dies | An uncertain observation may be possible. Preserve the intent and any pending external checkpoint. No negative inference from missing acknowledgment. |
| Commit succeeded but publication or acknowledgment failed | Withhold success. PendingEvidence is a refusal to release the result. Never ask the maker to resubmit. Follow the restart procedure. |
| Lock, exit, expiry or logout during outage | Revoke locally even when recording fails. The in-memory incident flag can record evidence.gap on a later successful emission. A process loss can lose this indication. |

SCFD keeps the 128-entry volatile diagnostic ring. Successful authentication, session creation, unlock and step-up require durable evidence before returning the capability or proof. Login failures, verification refusals, recovery rejections, stale handles, lock, expiration and revocation use bounded observations. Unknown accounts pay the same bounded Argon2id verification cost as invalid passwords. No submitted name enters B. Existing attempt reservation, verification slot, per-subject counters, installation delays and monotonically checked session limits remain.

The disposable store caps the stream at 10,000 events. It reserves terminal capacity for pending operations and fails closed on exhaustion. Stop the rehearsal before the limit. Preserve the entire fixture under custody and use a new disposable fixture for a new test run. Never delete history to free capacity. Full verification is linear in history and sustained attempts can still deny service. Production needs load tests, rate controls, capacity monitoring and approved sealed rotation and retention. No claim of complete capture when every evidence medium is unavailable.
