# Session revocation and stale work

SCFB retains its single-principal checkpoint and session contract. SCFC checks the full external security binding on every access. It then binds each in-memory session to the signed installation pin, actor UUID, credential and authorization revisions and enabled status. Unrelated proposals may change the file without unnecessarily signing everyone out. A fresh file mismatch still quarantines all callers. A changed principal is rejected by this or another instance at its next protected call. No remote push notification is assumed.

| Transition | Result |
|---|---|
| Role, membership, status or permitted profile change | Same writer changes effective state and increments the subject revision. Old sessions, pending work and step-ups cannot pass the next check. |
| Password change | Fresh salt and incremented credential revision. Local invalidation after publication, cross-instance invalidation on next use. Pending requests naming the old revision are stale. |
| Disable then enable | Active memberships revoked. Recipient re-enrollment advances both revisions. Old password, old session and previous assignments stay unusable. |
| Lock, logout, expiry, close | Discard the random handle and step-up, advance the submission epoch. Restart always requires login. |
| Broken pin, checkpoint, maintenance conflict or restore marker | Withhold data, invalidate the client on failed validation and investigate under quarantine. |

Desktop login uses the existing cancellable worker and final validation. The shell polls each second, closes the nonmodal panel on revocation and clears models and secrets. Login submission captures an epoch, and protected queued calls must retain the original token. Never substitute a newly logged-in token for delayed work. Administration uses synchronous bounded verification and refresh. Benchmark responsiveness on the target workstation. Background polls do not extend idle time. Default timeout is 15 minutes idle and 8 hours absolute. Existing clock, timer-gap and suspend defenses remain in place. Qt notifications do not establish native Windows session-lock coverage.

No automatic selection survives revocation. After login query choices again, match company and year together, discard invalid saved values and bind any future callback to the same session and selection generation. No shared preferences are used in this rehearsal.
