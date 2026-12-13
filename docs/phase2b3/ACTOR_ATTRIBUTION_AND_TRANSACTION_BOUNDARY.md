# Actor and transaction boundary

## Call path

Authentication owns one in-memory capability. Authorization._operation serializes its client guard, candidate.exclusive maintenance, lifetime and custody locks and a private BEGIN IMMEDIATE writer. The service verifies the pin, installation, predecessor signatures, generation, exact schema, historical boundary, current security checkpoint, both event chains and live principal. It compares the capability, process, deadlines and credential and authorization revisions. Ordinary callers receive neither SQL callbacks nor connections.

To preserve SCFC exclusion, the service reserves the writer before emitting intent. This avoids a gap between verifying current custody and serializing the intent. No business change precedes B's durable intent. Rehearsal checks the token and company, year, journal and entry ownership again under that same writer. Administrative calls execute their own checks, including proof consumption and independent review, inside the mutation. Check the session again after the operation. There is no execution grant from rehearse or rehearse_posting.

## Voucher evidence

Rehearsal.create and edit take dates and 2–100 balanced, nonzero lines for existing active detail accounts. The isolated service uses a fixed description, no free-text reference, and excludes opening journals. The existing Database._save_entry and _post_draft rules enforce exact centimes, dates, open years, required parties, owners and totals. Edit retains the journal. Delete requires correction, duplicate or replaced_draft. Period locking beyond existing year checks awaits separate approval.

Inside _authority the connection has foreign keys, recursive triggers, audit.authorize and two short-lived SQL functions. They bind the private operation to the expected entry action, status, company, year, parent, permitted child changes, lineage and generation. The next auto-increment IDs are predicted under writer exclusion. Running the ordinary row triggers produces the exact audit identity. A new AFTER INSERT trigger appends its deferred link. The parent deletion event precedes cascade deletions and supplies their scope through the original audit logic.

Before commit compare event order, IDs, counts, scope, operation and links to the predicted header and line set. Reject duplicate or missing links and all post-boundary unlinked rows. Reset audit_meta. The functions and row factory are cleared in finally before leaving the private writer. SQLite closes the connection on every exit. Nested attempts conflict with the independent file locks. The immutable header commits the actor, session, revisions, logical kind, affected entry, ordered evidence digest, history and security state. The verifier reopens both chains before committing and publishes security state before acknowledging success.

## Separation of duties

The first creation and last edit in verified A determine preparer and editor. Only the preparer or an authorized supervisor may change the draft. Validation requires an eligible supervisor different from both. Unknown historical drafts remain available for scoped review with changes blocked. Validated entries cannot be edited or deleted. Direct validated save, Excel execution, reversal, close, rollover and master changes have no SCFD execution path.

Administrative request UUIDs identify immutable proposals and decisions. The header includes the action, target and requester, reviewer where present, proof digest over the exact proposal digest and ordered outcomes, and resulting revisions where applicable. Owner and operator signatures remain in protected workflow evidence. Recipient completion uses the supervised handoff, never a fabricated session. Revoked memberships and obsolete credentials fail at the next validation. No reset or self-approval path was added.
