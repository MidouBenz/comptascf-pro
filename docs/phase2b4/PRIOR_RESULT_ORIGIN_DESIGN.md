# G10 contract proposed for 2C and 2D

Design for independent review, with no executable allocation or statement change. A46 §§11–12 and D10 arts 12,17 require attention to vintage. The seed uses local 120 and 129. Do not derive legal distributability or decision date from a code.

|Fact|Required fields and invariant|
|---|---|
|Result lot|Lineage, company, immutable lot, source year, recognition year, calculation snapshot, signed integer centimes (profit positive), source activity IDs, applicable policy and legal form. Retain unknown origin explicitly.|
|Settlement|Lot, mode outstanding/virtual/actual, date, operation, actual entry and line IDs if posted, amount, prior residual, resulting residual. Virtual presentation never generates ledger activity.|
|Opening|Lot, linked source year and destination, closing ID, AN entry and line, account revision, signed carried cents. Retain separate lots on the same code.|
|Decision|Lot, decision date, authority and minutes reference, legal-form review, allocation or loss treatment, affected cents, approval and posting IDs. No implicit allocation to 11.|

Per lot reconcile brought forward plus recognized less supported disposals to residual. No duplicate settlement or allocation across lots. 2D computes earned X from period activity before actual settlement. 2C consumes that same X once, separating prior unallocated equity and reconciling actual class 12 postings. Never add both an earned amount and its settled representation.

S15 fixture for review — prior gain 100, next year expense 30. First AN D512 C120 100. New X −30. Without allocation the next AN has D512 70, D129 30, C120 100. Keep prior 100 separate. The approved demo successor has 202,200 prior result and zero new earnings. The existing Bilan caption remains unresolved. Review loss decisions and entity-specific approvals before implementation.
