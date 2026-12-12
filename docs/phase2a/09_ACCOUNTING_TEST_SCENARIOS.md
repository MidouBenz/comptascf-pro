# 09 · Future acceptance cases

Design only. Refer to 02 for page keys, 12 for the smaller set actually executed. Independent synthetic companies, validated, DZD, full calendar year, no taxes unless stated, documented transactions and no offset rights. D = debit, C = credit. Numbers after codes are amounts. Each slash separates vouchers unless a party is explicitly named. Use approved active detail accounts and same-company parties, including a configured party flag on custom trade accounts. A = net assets, P = equity plus liabilities, X = period result. For blocks inspect the ledger amount and exception before any final output. Blocking is proposed product behavior.

|Case|Journal or variation|Expected values and rationale|
|---|---|---|
|S01 liaison|D512 C181 50,000 / after documented matching leg D181 C512 50,000|Before match expose residual C50,000 and prevent finalization. After match 18 zero, A=P=0. No permanent debt invented. A49 §18.|
|S02 available and cancellation|D241 C101 50 / separately test D241 C181 50|Unassigned 241 D50 flagged, second fixture also 181 C50. Reject even if reported A=P=0. A39 §§311–312, A49 §18.|
|S03 valid subdivision|D411001 customer A C700 40|Clients and X 40, A=P=40. Unknown or absent mandatory party fails the configured policy. A39 §312-1, A28,55 §41.|
|S04 opposing clients|D411 A 100 C411 B 80 C700 20 / transfer overpayment D411 B C419 B 80|Before transfer show both exposures and request correction. After transfer clients 100, other debt 80, X 20. A=P=100. A21 §220-5, A56 §41.|
|S05 opposing suppliers|D600 20 D401 B 80 C401 A 100 / transfer supported advance D409 B C401 B 80|Other debtor 80, supplier 100, X −20, A=P=80. Never present only 20 payable. A28–29,55 §40.|
|S06 banks|D51201 100 C51202 40 C101 60 / D51201 C519 10|Distinct bank agreements. Cash 110, treasury liabilities 50, capital 60. A=P=110. Each credit facility counted once. A28–29,60–61 §51.|
|S07 fixed asset|D215 C404 supplier S 1,000 / D681 C2815 100 / D681 C2915 80 / D2915 C781 30|Assume supported impairment and recovery. Gross 1,000, accumulated 150, net 850, payable 1,000, X −150. A7 §§112-7–10, A28,53 §§28–29.|
|S08 construction|D232 C101 100 / D681 C293 15|Gross 100, impairment 15, no depreciation, net 85, X −15, P 85. A28,52–53 §§23,29.|
|S09 other claim|D467 C101 100 / D685 C496 20|Gross 100, allowance 20, A=P=80, X −20. A28,60 §49.|
|S10 stock variation|D355 C724 80 / D724 C355 30|Production variation +50, I=III=IV=V=X=50, stock 50. Reverse movements for depletion of existing stock. A30,54 class 3, A64 §72.|
|S11 provisions|D685 C481 30 / D481 C785 10|Document probable short-term cost and reduced estimate. Liability 20, V=X −20, A=P=0. A12 §125, A59 §48.|
|S12 financial activity|D512 C762 40 / D661 C512 15|V 0, VI=VII=X 25, cash 25. Sales zero. A30,63 §66,65 §76.|
|S13 taxes|D512 C700 100 / D695 C444 20 / D133 C692 6 / D693 C134 4|Independent eligible differences, no offset. Current 20, deferred −2, VIII=X=82. A=106, P=82+20+4. A16 §134, A30,47 §13.|
|S14 extraordinary|D512 C770 50 / D670 C512 30|Assume two qualifying, documented events. VII=VIII=0, IX=X=20. Repeat with 30 each, disclose both even when X=0. Repeat using 757/657 for qualifying ordinary items instead, V=20, IX=0. A21 §§230-4–5, A30,63,65.|
|S15 comparative profit|N−1 D512 C700 100 / close / N D600 C512 30|AN D512 C120 100. N−1 X 100, N X −30, cash 70, prior unallocated 100 distinct from current loss, A=P=70. Next AN D512 70 D129 30 C120 100 absent allocation. A19 §210-5, A46 §12, D10 art 17.|
|S16 inverse|D530 C700 100 / D600 C530 50 / reverse both following day|Day one X=50, day two X=0 and A=P=0. Gross movements 300 each for both days. No 78. D10 art 12, A21 §230-1.|
|S17 unknown income|D512 C7X 10, also try 710|Reject malformed input or flag legacy balance 10. No silent inclusion in X. 71 unlisted. A39 §311-1, A40 §312-3, A30.|
|S18 grant|D512 C131 100 / D131 C754 20|Assume established matching costs in underlying schedule. Incremental cash 100, deferred income 80, incremental V and X 20. A29,46–47 §13.|
|S19 concession|D221 C229 100|Before amortization gross land in concession 100 and other NC debt 100, X=0. A28–29,51 §22.|
|S20 liquidity|D512 C101 100 / D686 C591 10 / D503 C512 20|Assume qualifying bank impairment. Cash gross 80 net 70, placements 20, treasury debt 0, X −10. A28,60–62 §§50–51,59.|
|S21 maturity|D512 C164 120|Due 30 in six months, 90 later. Current 30, NC 90. Qualifying long-term refinancing with all three conditions moves 30 to NC. A=P=120. D10–11 arts 22–23.|
|S22 clearing and anomalies|Separate D512 C471 10, D512 C581 10 and D600 C530 10|Require allocation of suspense, completion evidence for transfer, and investigation of negative cash 10 respectively. No automatic overdraft. A59 §47, A61 §§53,58.|
|S23 capital|D512 90 D109 10 C101 100 / D512 C103 5|A=P=95, retain 100 issued, 10 deduction and 5 premium pending display sign/aggregation approval. Screen historical 104 separately. A29,40,45–46 §10.|
|S24 scope and completeness|Company A D512 C101 10. Request with company B and A year, then attempt deactivation of A's used 512.|Reject mismatch without revealing A data. Reject mutation or retain historic 10 each in A trial balance. L4–5 arts 19–20,24, D9 art 9.|
|S25 evidence|Try blank-reference D512 C101 10, D512 C512 10 without distinct auxiliaries and midyear AN D512 C700 10 separately|Require evidence and distinct accounts or documented subaccount distinction. Review AN, prevent unexplained 10 opening becoming earned income. L4 arts 16–18, D10 arts 12,17.|
|S26 rebates and own work|D512 C700 100 / D709 C512 5 / D215 C732 20 / D512 C748 10 / D613 C512 15 / D631 C512 30 / D642 C512 5|Assume qualifying production and subsidy. 70=95, I=125, II=15, III=110, IV=V=X=75. Cash 55 plus PPE 20. A26,30,62–64 §§61–74.|

For each future fixture reconcile the signed trial balance, all row contributions, gross/allowance/net columns and statement exports in all languages. Include paired omissions, opposite signs, one-cent boundaries, drafts, exact cutoff dates and N−1 absence. Keep ISS-011 strict until independently approved replacement tests demonstrate both valid interim accounting and safe finalization.
