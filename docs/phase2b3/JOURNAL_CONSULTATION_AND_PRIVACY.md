# Restricted journal consultation

In the disposable security shell choose the language, sign in and select Event journal. Enter inclusive UTC dates as YYYY-MM-DD and exact actor UUID, stable category, outcome or operation UUID. Select a company in the scope list. Search revalidates the session. Local timestamps are displayed with the selected locale. Stable operation and outcome codes are language-independent. Changing language, logout, lock, closing the shell and revocation at the next poll clear the dialog. Query work is synchronous and a dismissed dialog cannot refresh itself.

| Authority | Underlying selection |
|---|---|
| security.history_view | Global administrator. Only operational security and administration metadata with no company scope. No voucher or audit snapshots. |
| audit.view | Active supervisor or read-only auditor membership. Only the requested company's historical audit metadata and committed accounting headers. |
| Accountant, missing membership, unrecognized scope | No journal result. Visibility of a control confers no permission. |
| Custodian | Offline digest and pending verification under exclusion. No general end-user history grant. |

Consultation.view returns a serializable, minimized projection with scoped sequence bounds and last digest where available, generation, digest over the selected scope before filters, integrity and pending indicators and correlated rows. Use app.candidate.canonical on that returned dictionary for an independent local byte comparison. Historic snapshots remain withheld. The fingerprint changes with the authorized population. Historical rows have no new per-event digest. Sequence gaps can reflect other scopes. Global completeness requires separate full offline verification.

The service verifies the complete chains privately, queries by authorized scope, filters only within that scope, captures the selected cut then writes a minimized selection digest and count to B before releasing the result. No recursive logging of verification queries occurs. Company views count committed operations once. Security lifecycle rows distinguish intent from terminal evidence. A missing link, invalid chain or pending reconciliation blocks the result. The offline verifier reports pending state while the shell withholds the data. No independently distributed journal file or general export is enabled.

## Privacy

UUIDs remain linkable personal data. There is no arbitrary event text, password, verifier, enrollment secret, submitted login, session capability, workbook, raw exception or private key in the journal. Names, phone numbers, addresses, existing personal snapshots and signed workflow details stay outside the projection. Existing protected proposals, credentials, custody documents and retained backups require strict access. The administration directory has its own limited purpose. There is no telemetry.

Law 18-07 as amended and the separate restricted processing record described in [the privacy design](../phase2b0/07_PERSONAL_DATA_PROTECTION.md) require independent advice. The event projection does not grant access to a privacy carnet. Legal basis, notice, purposes, recipients, retention, erasure conflicts, disclosure and regulator procedures remain unresolved.
