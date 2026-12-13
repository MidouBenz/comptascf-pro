# Phase 2B.4.1 verification

The starting checkout and remote branch were a722976c9d0ee7405e1bfbeb7c9668b90a5324ed. Remote main and phase2b3-complete resolved to 1f688f377ad8c99aebaa5d4247e9b2df172e0adf. Draft PR #18 targets main. All accounting exercises used temporary synthetic books. No live database was opened.

## Linux results

|Check|Observed|
|---|---|
|Complete reviewed parent before implementation|729 passed and one strict XFAIL in 433.44 s|
|Complete corrective suite|781 passed and one strict XFAIL in 512.97 s. No failures, other skips or XPASS. The 52 additions comprise 51 corrective cases and one historical NULL-reference reversal.|
|Phase 2B.4 dedicated|64 passed in 43.78 s|
|Phase 2B.4.1 dedicated|51 passed in 7.79 s|
|Phase 2B.3 event journal|76 passed in 133.38 s|
|Compilation, baseline probes and both demos|Passed|
|Windows|Corrective build unverified here. The reported 729 passes, one strict XFAIL and 16 manual checks belong to the reviewed parent.|

The initial corrective regression exposed an additional dependency on promoting a NULL-reference draft in Phase 1B.3. The updated test rejects that promotion and runs the original inverse and dated reporting assertions on both the repaired draft and a second historical fixture captured with the reviewed code. See [every changed expectation](REGRESSION_CONTRACT_CHANGES.md).

Reproduce from an isolated checkout with Python 3.12 and requirements.txt installed.

```bash
export QT_QPA_PLATFORM=offscreen
.venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m pytest -q -rxXs tests/test_phase2b4_chart_posting.py
.venv/bin/python -m pytest -q -rxXs tests/test_phase2b4_1_evidence.py
.venv/bin/python -m pytest -q -rxXs tests/test_phase2b3_event_journal.py
.venv/bin/python -m tests.chart_baseline_probes
.venv/bin/python -m tests.chart_posting_demo
.venv/bin/python -m tests.posting_evidence_demo
.venv/bin/python -m compileall -q app tests main.py
```

Follow the [Windows guide](WINDOWS_VERIFICATION_GUIDE.md) with the reviewed full head from GitHub. Record the exact SHA independently.

## Outcomes

* S25a and S25b previously succeeded in ordinary v7. The new probes return err_document_reference and err_empty_positions. S25c still returns err_opening_performance. Missing documentary evidence remains editable in drafts. The mixed workbook is refused at row 4 without a partial first voucher. Repairing the synthetic draft permits a one-centime post.
* S01 retains the original 50,000/0 imbalance before the matching leg and 0/0 afterwards. S02 and S17 still reject unassigned and malformed codes. S03 rejects missing customer evidence. S22 classifications remain for review. S23 stays at 95/90 against the unresolved 95/95 target. No change to financial statement formulas.
* S24 denies the wrong company and refuses deactivation of a used account. The adverse demo retains 1,973,510.00 DZD on inactive 512 after an additional synthetic transfer and refuses new activity. The 581 diagnostic reports company 1, year 1, line 40, −1,000 centimes and age 60 days. No automatic clearance. The separate SCFD demo rejects an incomplete voucher and checks the supervisor, audit link and both 7.23 DZD movements.
* A separate cross-release experiment used a clean archive of a722976 to create an isolated signed SCFD checkpoint and a legacy missing-column workbook import. The corrective reader verified the exact witness, reopened the candidate without a pending outcome or changed operation head, and recovered rows 2 and 3 from the retained workbook with the old IMP-001 audit image. Schema and rows of the legacy book matched before and after.
* The 178 reference rows include all 14 missing family summaries, 56 pending selections and 9 unassigned slots. No reference row can activate a master. Original premium label 104 and the separate 154-row seed survived selection unchanged.

## Independent financial checks

The original 13 entries, 38 lines and 232 audit records reconcile before and after the isolated predecessor conversion. test_financial_history independently sums stored centimes and groups the known assets and claims. The adverse inactive demo and frozen legacy cases do not contribute to the baseline.

|DZD|Expected|Observed|Difference|
|---|---:|---:|---:|
|Opening debit and credit, each|2,200,000.00|2,200,000.00|0.00|
|Period debit and credit, each|4,307,000.00|4,307,000.00|0.00|
|Closing debit and credit, each|4,069,000.00|4,069,000.00|0.00|
|Assets|3,321,200.00|3,321,200.00|0.00|
|Liabilities and equity|3,321,200.00|3,321,200.00|0.00|
|Net income|202,200.00|202,200.00|0.00|

All 109 original accounting trigger definitions hash to `4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2` using UTF-8 SQL ordered by name and joined by LF. SCFD retains 189 accounting database triggers and three separate operational protections. Tests cover schema and foreign-key integrity, original NULL actors, exact backups and table images including sequences, nonempty reversal, closing and import history, company isolation, independent actor linkage, publication failures and restart without duplicate posting.

These checks do not authorize production use, a legal conclusion, a merge or a new phase.
