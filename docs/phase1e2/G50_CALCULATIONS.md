# Phase 1E.2 — G50 monthly calculation integrity

## ISS-005

The engine filtered the returned rows by month but continued calculating through December. It then used December’s running credit for the monthly total. It also pooled opening credit across the fiscal year and grouped postings by month number alone.

The report now reads validated lines from the fiscal start through the selected month’s last day, capped at the fiscal end. It processes calendar months in chronological order and sets `totals["ending_credit"]` to the last returned row’s `tva_credit_out`. Annual totals sum movements and monthly amounts due. Closing credit is a balance.

For example, January deductible VAT of 19,000.00 DZD carries through November with no activity. December collected VAT of 50,000.00 DZD leaves 31,000.00 payable and zero closing credit. January still closes at 19,000.00. The annual report closes at zero.

## Calculation

- The previous month’s closing credit starts at zero for each fiscal year. Add the net debit of opening-journal account 44567 once in its posting month and floor incoming credit at zero. Other 44567 postings remain excluded. Other mapped accounts retain their existing treatment across journals.
- Collected VAT is net credit on 4457-prefixed accounts. Deductible VAT is net debit on 44562 and 44566-prefixed accounts. Subtract both deductions and incoming credit from collected VAT. A positive result is payable and a negative result becomes positive closing credit.
- Add monthly nonnegative net credits on the 442, 444 and 447 prefixes to VAT payable for total taxes due. Validated reversals contribute inverse movements in their own period. Drafts are excluded. Calculations use exact Decimal DZD over schema v6 integer centimes.

## Periods and presentation

`month=None` includes every month intersecting the fiscal year, with inclusive date boundaries and carryforward through empty months. Rows retain numeric `month` and add `period` (YYYY-MM). For a monthly report, an integer 1–12 must occur exactly once. Invalid types, including booleans, out-of-range values, absent months and repeated months raise `AccountingValidationError`. Repeated months remain separate in the annual view and are omitted from the selector. A missing year returns empty rows and totals.

The Arabic, French and English table, Excel and PDF use one report snapshot. Refresh to include later edits. Exports identify company, fiscal year, dates and selection. Incoming credit, VAT payable, closing credit and total due have separate columns. The totals row leaves incoming credit blank and shows the final closing balance. Missing or mismatched context clears the table and disables exports.

These calculations preserve the existing account mappings. Tax recognition, deductibility, filing eligibility, payment timing and regulatory compliance require professional verification. No migration or changes to entries are required.
