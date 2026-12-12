# 05 · Compte de résultats par nature

Use 02 for source keys. Compare app/accounting_engine.py get_tcr (lines 275–357) and TcrView.refresh_data with A21–22 §§230-1–8, A26 and A30. D denotes net debit, C net credit. An expense appears as a positive amount subtracted in the formulas. Preserve negative signs on rebates, releases and reversed activity. Each row through VII follows the **published account table** for the stated prefixes. This verifies classification arithmetic on appropriately posted entries, without validating underlying recognition.

|Displayed key or missing row|Application and target, including conditions|Specific support in addition to A26,30|
|---|---|---|
|70|C70 including debit 709 as a reduction. Validate delivery, service cutoff and tax basis. Separate material ancillary activity. Dashboard total_produits includes all income, unsuitable as turnover.|A6 §§111-2–3, A44,64 §70, D11 art 27 including VAT status exceptions|
|72|C72 including 723/724. Credit build-up positive, debit drawdown negative. Purchased goods consumption belongs in 60.|A54 class 3, A64 §72|
|73|C73 eligible own work only. Retain related expense lines.|A52 §23, A64 §73|
|74|C74 operating subsidies. Investment grant release belongs in 75.|A12 §124, A45,46–47 §13, A64 §§74–75|
|I|70 + 72 + 73 + 74. Correct for posted inputs.|A30|
|60|D60 net of rebates and adjustments, including 603/609 if used. Do not treat all 38 purchases as consumed.|A43,53–54 class 3, A62 §60|
|61_62 and II|D61 + D62 net of 619/629. II = 60 + 61_62. Bank service fees differ from interest.|A43–44,62 §§61–62, A63 §66|
|III|I − II. Add gross margin analysis supported by sales and matching costs where applicable.|A21 §230.2|
|63,64 and IV|D63 and D64. IV = III − 63 − 64. Separate profit tax. English “EBITDA” risks implying equivalence to EBE.|A62–63 §§63–64|
|75,65|C75 and D65. Preserve signs of disposals and other operations. Unusual ordinary 657/757 do not qualify automatically for 67/77.|A21 §§230-4–5, A63 §65, A64–65 §75|
|68,78|D68 and C78. Even 686/786 follow these broad A30 rows. Verify disclosures for financial components. Add linked tangible/intangible depreciation and impairment detail. “Reversals” here means release of prior charges, distinct from inverse journal entries.|A21 §230.2, A53 §29, A62 §59, A63 §68, A65 §78|
|V|IV + 75 − 65 − 68 + 78. Correct by prefix. English EBIT label warrants review.|A30|
|76,66 and VI|C76 − D66. Interest, financial disposals and qualifying FX gains/losses. Exclude movements recognized directly in equity. Apply permitted offset tests only.|A13 §127-1, A18 §137, A22 §230-7, A63 §66, A65 §76|
|VII|V + VI. Ordinary before tax.|A30|
|69|Current D69 conflates tax types. Replace presentation with current D695 + D698 and deferred D692 + D693. Credit 692 is a benefit. Flag unclassified 69 and review employee participation per operating rule.|A16 §§134-1–3, A44,47 §13, A63 §69|
|Ordinary totals absent|Products = I + 75 + 78 + 76. Charges = II + 63 + 64 + 65 + 68 + 66 + both signed tax rows. Exclude 67/77 and unresolved codes.|A30, D11 art 28|
|VIII|Engine labels all-class profit VIII. Model VIII = ordinary products − ordinary charges = VII − both signed tax lines.|A26,30|
|77,67 and IX absent|C77 and D67 separately with nature and amount for **each** distinct exceptional event. IX = 77 − 67. Require event review, e.g. expropriation or unforeseeable natural disaster. Size alone is insufficient.|A21 §§230-4–5, A40,44–45,63 §67,65 §77|
|X absent|X = VIII + IX. Compare with independent C7 − D6 and with current-year equity result. An unexplained residual blocks completion even when net zero. XI, equity-method share and group/minority split are consolidated-only.|A26,30 footnote, D11 art 28|

### Reconciliation evidence

* Demo I 950,000 less II 521,000 (506,500 + 14,500) yields III 429,000. Less 226,800 personnel and zero 64 gives IV 202,200. V and VII remain 202,200, VI zero. No tax or extraordinary effect, hence model VIII and X coincide. This explains why demo tests miss row defects.
* Independent D670 30 D512 20 C770 50 on hypothetical separately supported events gives current VII and 69 zero but engine VIII +20. Model VIII zero, IX +20, X +20. Net and Bilan include the amount once. Equal extraordinary flows could conceal *both* omissions. An unapproved 7X credit also reaches the bottom line without a row. The Phase 0 expectation VII minus 69 always equals final profit is false. No change to ISS-011.
* A full same-period inverse of D530 100 C700 100 D600 50 C530 50 took net +50 to zero. Before the reversal cutoff the original remains. A journal correction must preserve dates and both posted entries. Do not automatically route it to 78. A manual opening D512 C700 10 was classified as opening by trial balance but produced N income 10. Require specific accounting review of opening journal use (D10 arts 12,17, A46 §12).
* Add N−1, period, note links and identification (A19–20 §§210-3–5, A23 §260.2). Provide ordinary income breakdown, material specific rows, and where applicable per-share result and proposed/voted dividends (A21 §§230.2–4). The optional A27 functional statement needs reliable cost allocation. No such dimension exists in v7.
