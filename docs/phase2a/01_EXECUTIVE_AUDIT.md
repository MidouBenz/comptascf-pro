# 01 · Phase 2A decision brief

**Recommendation: withhold reliance on the generated statements as a complete normal SCF reporting set.** Preserve Phase 1. Seek independent accounting review and an explicit owner decision before implementation. This documentation-only audit covers individual general-purpose accounting at `7dbcad9625a79f0766909c2d32ed3e24b440b758` (phase1-complete). It gives no certification or assurance about particular entities. Source keys, edition limits and subsequent-law checks are in [02](02_REGULATORY_SOURCES.md).

### What changes the decision

[10](10_PRIORITIZED_GAP_REGISTER.csv) rates potential financial and control impact on supported inputs, independent of occurrence in any real dossier. **44 findings and review items — six critical, thirty high, seven medium, one low.** G01–G26 retain their original four critical, fifteen high, six medium and one low ratings. The test evidence in [12](12_VALIDATION_REPORT.md) uses synthetic data exclusively.

* **G01** A mismatched company and fiscal year can return another company's ledger, trial balance and KPI values via direct report calls. Startup normalizes saved selections. No ordinary UI route to a mismatch was established. This is a read boundary problem, distinct from posting guards.
* **G02** A nonzero 181 disappears. So can 103, 293 and several impairments. Two missing sides may leave a green equality badge. Account 18 must clear at close (A49 §18). The strict XFAIL captures the symptom, but forcing a permanent liability would conceal it.
* **G06** A concession posted D221 C229 100 disappears into a zero tangible asset balance instead of showing an asset and obligation. Bank impairment 591 is presented as treasury debt (A28–29,51 §22,62 §59).
* **G08** Unrelated 411 balances of +100 and −80 show only +20. With no offset rights, customer overpayments need separate presentation and year-end transfer (L4 art 15, A21 §220-5, A56 §41). Equivalent supplier losses occur despite correct party capture and rollover.
* High risks also include unsupported journal evidence, inactive accounts disappearing from the trial balance, manual AN affecting income, prior profit displayed as current, 13 treated as equity, missing maturity tests, omitted ordinary and extraordinary rows, no comparatives and three absent statement components. See [04](04_BALANCE_SHEET_AUDIT.md), [05](05_INCOME_STATEMENT_AUDIT.md) and [06](06_OTHER_FINANCIAL_STATEMENTS.md). None requires weakening immutability.

### Computerized accounting decision

[13](13_COMPUTERIZED_ACCOUNTING_COMPLIANCE.md) extends the review at `fc65cd9` to **all 26 articles** of Decree 09-110 as printed in JO 21, pp 4–6. G27–G44 add two critical, fifteen high and one medium item. Some require evidence from the entity or publisher. The figures measure review priority, not a count of proven statutory violations. G22 remains the original umbrella review.

* **G27–G29** (p5 arts 17–18). The executable lacks user authentication and function grants. All 186 sampled accounting events had a timestamp and none identified the author. The schema requires a null actor and has no workstation field. Report reads, exports and preferences produced no accounting events. Backup metadata sits in separate files.
* **G30–G35** (p4 arts 5–6, p5 arts 10–16, p6 art 24). Preserve validated-entry locks. Add period evidence and reminder, traceable opening detail, cross-book checks, monthly centralized journals, identifiable editions and independent voucher-level restitution.
* **G36–G44** (pp4–5 arts 7–9, pp5–6 arts 19–25). Separate immutable archive from backup. Verify recovery across database replacement, scheduled partial copies, exclusive capture, release reliability, settings and two-way supporting evidence. Obtain operator and publisher records and verify current fiscal procedures.

The [roadmap](11_PHASE2_IMPLEMENTATION_ROADMAP.md) places identity, history, accounting boundaries and recovery design before further write paths. No release assurance or publisher undertaking is justified by this audit. Keep the PR in draft for independent review.

### Chart reconciliation

[03](03_CHART_OF_ACCOUNTS_AUDIT.csv) audits every SCF_ACCOUNTS tuple. All 154 codes unique, 49 summaries, 105 active-by-default detail candidates. No missing declared parent, class-digit mismatch or detail parent found. Of 70 possible pairs in classes 1–7, **61 named + 8 available + 1 unlisted**. The seed contains **47 named pairs**, 90 longer codes in the proposed list and 17 local extensions including 151, 120/129 and local VAT children. Summary 218 and 445 explain why there are 49 summaries. No seeded pair occupies an available or unlisted slot. No obsolete or reserved code established from these editions. Check later changes before release.

|Class|Named pairs seeded|Named pairs absent|Available or unlisted|Printed basis|
|---|---|---|---|---|
|1|10 11 12 13 15 16|17 participation debt, 18 liaison|14 19 available|A39–41|
|2|20 21 23 26 27 28|22 concession, 29 impairment|24 25 available|A39,41–42|
|3|30 31 32 35 38 39|33 goods in progress, 34 services in progress, 36 recovered stock, 37 outside stock|none|A39,42|
|4|40 41 42 43 44 45 46 48 49|47 suspense|none|A39,42–43|
|5|50 51 53 58|52 derivatives, 54 advances/accreditives, 59 impairment|55 56 57 available|A40,43|
|6|60 61 62 63 64 65 66 68 69|67 extraordinary expenses|none|A40,43–44|
|7|70 72 73 74 75 76 78|77 extraordinary income|79 available, 71 not listed|A40,44–45|

A39 §§311-1,312-1 makes the two-digit framework mandatory subject to specific provisions. The seed is incomplete as a reference chart. The framework does not compel activity, creation of unused posting accounts in every company, or mandatory use of every proposed child. Examples of absent *proposed* detail with operational value include 103, 133/134, 155, 167, 229, 238, 293, 417, 481, 495/496, 591, 692/693, 754 and 786. Assess obligations and necessary detail by entity. Classes 0/8/9 are optional ancillary possibilities (A40), outside the current first-digit restriction.

The CSV copies the three seed labels verbatim. official_scope_fr summarizes the printed French scope or identifies a local number. Official family and list status are checked against the French issue. Normal side is a working expectation, D/C allows either direction. The original seed side, posting type and party flag are application policy. Translations are not certified. Screening yielded 109 aligned in substance, 28 scope/routing reviews, 16 entity choices and one meaning conflict. An aligned code can still be routed incorrectly. Current destinations describe the engine, candidate destinations are descriptive and subject to [08](08_PROPOSED_STATEMENT_MAPPING.json). A shared summary does not authorize posting.

**Priority review.** 104 means share premium in all three seed labels versus valuation difference in A40,45–46 §10. A29 aggregation needs a documented bridge. 261 is narrower in A41 (subsidiaries), 48 omits provisions from its caption, 652/752 must distinguish non-financial assets, 681/685 labels narrow the official scope (A39,44–45). The six mandatory-party seeds are 401,404,409,411,416,419. Review unflagged 408/418 and custom children. No blanket statutory UI flag is asserted.

**Custom accounts.** Database.seed_scf_accounts skips existing codes. _upsert_account checks the first digit for class, accepts free-text parents and does not require the remaining code to be numeric. AccountsView._add_account/_edit_account allow direct master choices. importers._accounts also checks the leading digit, guesses side by prefix when blank (e.g. 409 defaults C instead of seed D, 709 defaults C instead of D), and _masters guards used master changes. An omitted party flag preserves an existing value but defaults to zero on creation. 411001 can post without a party by default. Require explicit reviewed inheritance and historical compatibility. Account labels and parent edits cannot repair hardcoded prefixes.

[07](07_ACCOUNTING_TREATMENT_GAPS.md) identifies where supporting workpapers are needed. [09](09_ACCOUNTING_TEST_SCENARIOS.md) defines future acceptance cases. [11](11_PHASE2_IMPLEMENTATION_ROADMAP.md) sets out proposed sequencing and review decisions. Stop at independent review.
