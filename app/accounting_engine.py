"""Core accounting engine: Grand Livre, Trial Balance, Bilan, TCR, G50/TVA, and Year-End Closing."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from app.database import AccountingValidationError, Database


class AccountingEngine:
    """Computes financial reports and executes fiscal period operations."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def _get_account_map(self, company_id: int) -> dict[str, dict[str, Any]]:
        return {a["code"]: a for a in self.db.get_accounts(company_id)}

    def _fetch_posted_lines(
        self,
        fiscal_year_id: int,
        from_date: str = "",
        to_date: str = "",
        include_drafts: bool = False,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT el.id, el.entry_id, el.line_no, el.account_code, el.tiers_id,
                   el.label, el.debit, el.credit,
                   e.entry_number, e.entry_date, e.reference, e.description, e.status,
                   j.code AS journal_code, j.journal_type,
                   t.code AS tiers_code, t.name AS tiers_name
            FROM entry_lines el
            JOIN entries e ON e.id = el.entry_id
            JOIN journals j ON j.id = e.journal_id
            LEFT JOIN tiers t ON t.id = el.tiers_id
            WHERE e.fiscal_year_id = ?
        """
        params: list[Any] = [fiscal_year_id]
        if not include_drafts:
            query += " AND e.status = 'validated'"
        if from_date:
            query += " AND e.entry_date >= ?"
            params.append(from_date)
        if to_date:
            query += " AND e.entry_date <= ?"
            params.append(to_date)
        query += " ORDER BY el.account_code ASC, e.entry_date ASC, e.id ASC, el.line_no ASC"
        return [dict(r) for r in self.db.conn.execute(query, params).fetchall()]

    def get_grand_livre(
        self,
        company_id: int,
        fiscal_year_id: int,
        from_account: str = "",
        to_account: str = "",
        from_date: str = "",
        to_date: str = "",
        include_drafts: bool = False,
    ) -> list[dict[str, Any]]:
        """Return General Ledger grouped by account with running balances."""
        fy = self.db.get_fiscal_year(fiscal_year_id)
        if not fy:
            return []
        acc_map = self._get_account_map(company_id)
        all_lines = self._fetch_posted_lines(
            fiscal_year_id,
            from_date="",
            to_date=to_date or fy["end_date"],
            include_drafts=include_drafts,
        )

        eff_from = from_date or fy["start_date"]
        grouped: dict[str, dict[str, Any]] = {}

        for ln in all_lines:
            code = ln["account_code"]
            if from_account and code < from_account.strip():
                continue
            if to_account and code > to_account.strip() + "zzzz":
                continue

            if code not in grouped:
                acc = acc_map.get(code, {})
                grouped[code] = {
                    "account_code": code,
                    "label_ar": acc.get("label_ar", ""),
                    "label_fr": acc.get("label_fr", ""),
                    "label_en": acc.get("label_en", ""),
                    "normal_side": acc.get("normal_side", "D"),
                    "opening_debit": 0.0,
                    "opening_credit": 0.0,
                    "period_debit": 0.0,
                    "period_credit": 0.0,
                    "closing_balance": 0.0,  # signed: >0 Debit, <0 Credit
                    "lines": [],
                }

            bucket = grouped[code]
            is_opening = (ln["journal_type"] == "opening") or (ln["entry_date"] < eff_from)
            if is_opening and not from_date:
                # AN lines appear in opening; if user selected full year, still show AN line or put in opening
                if ln["journal_type"] == "opening":
                    bucket["opening_debit"] += ln["debit"]
                    bucket["opening_credit"] += ln["credit"]
                else:
                    bucket["period_debit"] += ln["debit"]
                    bucket["period_credit"] += ln["credit"]
                bucket["lines"].append(ln)
            elif ln["entry_date"] < eff_from:
                bucket["opening_debit"] += ln["debit"]
                bucket["opening_credit"] += ln["credit"]
            else:
                if ln["journal_type"] == "opening" and eff_from == fy["start_date"]:
                    bucket["opening_debit"] += ln["debit"]
                    bucket["opening_credit"] += ln["credit"]
                else:
                    bucket["period_debit"] += ln["debit"]
                    bucket["period_credit"] += ln["credit"]
                bucket["lines"].append(ln)

        result: list[dict[str, Any]] = []
        for code in sorted(grouped.keys()):
            b = grouped[code]
            running = round(b["opening_debit"] - b["opening_credit"], 2)
            # Recompute progressive running balance line by line from opening if lines exclude opening
            # If opening lines are included inside b["lines"], start running from 0 for line display when eff_from == start_date
            if eff_from == fy["start_date"]:
                running_line = 0.0
            else:
                running_line = round(b["opening_debit"] - b["opening_credit"], 2)
            for ln in b["lines"]:
                running_line = round(running_line + ln["debit"] - ln["credit"], 2)
                ln["running_balance"] = running_line
            total_d = round(b["opening_debit"] + b["period_debit"], 2)
            total_c = round(b["opening_credit"] + b["period_credit"], 2)
            b["closing_balance"] = round(total_d - total_c, 2)
            b["total_debit"] = total_d
            b["total_credit"] = total_c
            result.append(b)
        return result

    def get_trial_balance(
        self,
        company_id: int,
        fiscal_year_id: int,
        class_num: int | None = None,
        from_date: str = "",
        to_date: str = "",
        hide_zero: bool = True,
        include_drafts: bool = False,
    ) -> dict[str, Any]:
        """Compute 6-column Trial Balance (Balance Générale)."""
        fy = self.db.get_fiscal_year(fiscal_year_id)
        if not fy:
            return {"rows": [], "totals": {}}

        eff_from = from_date or fy["start_date"]
        eff_to = to_date or fy["end_date"]

        accounts = self.db.get_accounts(company_id, class_num=class_num, only_detail=True)
        lines = self._fetch_posted_lines(
            fiscal_year_id,
            from_date="",
            to_date=eff_to,
            include_drafts=include_drafts,
        )

        agg: dict[str, dict[str, float]] = defaultdict(
            lambda: {"op_d": 0.0, "op_c": 0.0, "mv_d": 0.0, "mv_c": 0.0}
        )

        for ln in lines:
            c = ln["account_code"]
            if ln["entry_date"] < eff_from or (ln["journal_type"] == "opening" and eff_from == fy["start_date"]):
                agg[c]["op_d"] += ln["debit"]
                agg[c]["op_c"] += ln["credit"]
            else:
                agg[c]["mv_d"] += ln["debit"]
                agg[c]["mv_c"] += ln["credit"]

        rows: list[dict[str, Any]] = []
        totals = {
            "opening_debit": 0.0,
            "opening_credit": 0.0,
            "period_debit": 0.0,
            "period_credit": 0.0,
            "closing_debit": 0.0,
            "closing_credit": 0.0,
        }

        for acc in accounts:
            code = acc["code"]
            a = agg.get(code)
            if not a and hide_zero:
                continue
            op_net = round((a["op_d"] if a else 0.0) - (a["op_c"] if a else 0.0), 2)
            op_d = op_net if op_net > 0 else 0.0
            op_c = -op_net if op_net < 0 else 0.0
            mv_d = round(a["mv_d"], 2) if a else 0.0
            mv_c = round(a["mv_c"], 2) if a else 0.0
            cl_net = round((op_d + mv_d) - (op_c + mv_c), 2)
            cl_d = cl_net if cl_net > 0 else 0.0
            cl_c = -cl_net if cl_net < 0 else 0.0

            if hide_zero and op_d == 0 and op_c == 0 and mv_d == 0 and mv_c == 0 and cl_d == 0 and cl_c == 0:
                continue

            row = {
                "account_code": code,
                "class_num": acc["class_num"],
                "label_ar": acc["label_ar"],
                "label_fr": acc["label_fr"],
                "label_en": acc["label_en"],
                "opening_debit": op_d,
                "opening_credit": op_c,
                "period_debit": mv_d,
                "period_credit": mv_c,
                "closing_debit": cl_d,
                "closing_credit": cl_c,
                "net_balance": cl_net,
            }
            rows.append(row)
            totals["opening_debit"] = round(totals["opening_debit"] + op_d, 2)
            totals["opening_credit"] = round(totals["opening_credit"] + op_c, 2)
            totals["period_debit"] = round(totals["period_debit"] + mv_d, 2)
            totals["period_credit"] = round(totals["period_credit"] + mv_c, 2)
            totals["closing_debit"] = round(totals["closing_debit"] + cl_d, 2)
            totals["closing_credit"] = round(totals["closing_credit"] + cl_c, 2)

        return {"rows": rows, "totals": totals}

    def _get_account_net_balances(
        self,
        fiscal_year_id: int,
        to_date: str = "",
        include_drafts: bool = False,
    ) -> dict[str, float]:
        """Return signed net balance (debit - credit) per account_code."""
        lines = self._fetch_posted_lines(fiscal_year_id, to_date=to_date, include_drafts=include_drafts)
        balances: dict[str, float] = defaultdict(float)
        for ln in lines:
            balances[ln["account_code"]] += ln["debit"] - ln["credit"]
        return {k: round(v, 2) for k, v in balances.items() if abs(v) >= 0.005}

    @staticmethod
    def _sum_prefixes(
        balances: dict[str, float],
        prefixes: tuple[str, ...],
        credit_positive: bool = False,
    ) -> float:
        total = 0.0
        for code, val in balances.items():
            if code.startswith(prefixes):
                total += -val if credit_positive else val
        return round(total, 2)

    def get_tcr(
        self,
        fiscal_year_id: int,
        to_date: str = "",
        include_drafts: bool = False,
    ) -> dict[str, Any]:
        """Compute Algerian SCF Tableau des Comptes de Résultats (TCR)."""
        bal = self._get_account_net_balances(fiscal_year_id, to_date=to_date, include_drafts=include_drafts)

        # Class 7 products are credit-positive; Class 6 charges are debit-positive
        c70 = self._sum_prefixes(bal, ("70",), credit_positive=True)
        c72 = self._sum_prefixes(bal, ("72",), credit_positive=True)
        c73 = self._sum_prefixes(bal, ("73",), credit_positive=True)
        c74 = self._sum_prefixes(bal, ("74",), credit_positive=True)
        production_exercice = round(c70 + c72 + c73 + c74, 2)

        c60 = self._sum_prefixes(bal, ("60",), credit_positive=False)
        c61_62 = self._sum_prefixes(bal, ("61", "62"), credit_positive=False)
        consommation_exercice = round(c60 + c61_62, 2)

        valeur_ajoutee = round(production_exercice - consommation_exercice, 2)

        c63 = self._sum_prefixes(bal, ("63",), credit_positive=False)
        c64 = self._sum_prefixes(bal, ("64",), credit_positive=False)
        ebe = round(valeur_ajoutee - c63 - c64, 2)

        c75 = self._sum_prefixes(bal, ("75",), credit_positive=True)
        c65 = self._sum_prefixes(bal, ("65",), credit_positive=False)
        c68 = self._sum_prefixes(bal, ("68",), credit_positive=False)
        c78 = self._sum_prefixes(bal, ("78",), credit_positive=True)
        resultat_operationnel = round(ebe + c75 - c65 - c68 + c78, 2)

        c76 = self._sum_prefixes(bal, ("76",), credit_positive=True)
        c66 = self._sum_prefixes(bal, ("66",), credit_positive=False)
        resultat_financier = round(c76 - c66, 2)

        resultat_ordinaire = round(resultat_operationnel + resultat_financier, 2)

        c69 = self._sum_prefixes(bal, ("69",), credit_positive=False)
        resultat_net = round(resultat_ordinaire - c69, 2)

        total_produits = self._sum_prefixes(bal, ("7",), credit_positive=True)
        total_charges = self._sum_prefixes(bal, ("6",), credit_positive=False)
        # Ensure exact match with total class 7 - total class 6 (including any custom 7x/6x accounts)
        exact_net = round(total_produits - total_charges, 2)

        items = [
            {"key": "70", "ar": "المبيعات والمنتجات الملحقة (70)", "fr": "Ventes et produits annexes (70)", "en": "Sales & Revenue (70)", "amount": c70, "is_subtotal": False},
            {"key": "72", "ar": "الإنتاج المخزن أو المنتقص (72)", "fr": "Production stockée ou déstockée (72)", "en": "Inventory Change (72)", "amount": c72, "is_subtotal": False},
            {"key": "73", "ar": "الإنتاج المثبت (73)", "fr": "Production immobilisée (73)", "en": "Own Work Capitalized (73)", "amount": c73, "is_subtotal": False},
            {"key": "74", "ar": "إعانات الاستغلال (74)", "fr": "Subventions d'exploitation (74)", "en": "Operating Grants (74)", "amount": c74, "is_subtotal": False},
            {"key": "I", "ar": "I - إنتاج السنة المالية", "fr": "I - PRODUCTION DE L'EXERCICE", "en": "I - PRODUCTION OF THE PERIOD", "amount": production_exercice, "is_subtotal": True},
            {"key": "60", "ar": "المشتريات المستهلكة (60)", "fr": "Achats consommés (60)", "en": "Purchases Consumed (60)", "amount": c60, "is_subtotal": False},
            {"key": "61_62", "ar": "الخدمات الخارجية والاستهلاكات الأخرى (61-62)", "fr": "Services extérieurs et autres consommations (61-62)", "en": "External Services (61-62)", "amount": c61_62, "is_subtotal": False},
            {"key": "II", "ar": "II - استهلاك السنة المالية", "fr": "II - CONSOMMATION DE L'EXERCICE", "en": "II - CONSUMPTION OF THE PERIOD", "amount": consommation_exercice, "is_subtotal": True},
            {"key": "III", "ar": "III - القيمة المضافة للاستغلال (I - II)", "fr": "III - VALEUR AJOUTÉE D'EXPLOITATION (I - II)", "en": "III - VALUE ADDED (I - II)", "amount": valeur_ajoutee, "is_subtotal": True},
            {"key": "63", "ar": "أعباء المستخدمين (63)", "fr": "Charges de personnel (63)", "en": "Personnel Expenses (63)", "amount": c63, "is_subtotal": False},
            {"key": "64", "ar": "الضرائب والرسوم والمدفوعات المماثلة (64)", "fr": "Impôts, taxes et versements assimilés (64)", "en": "Taxes & Duties (64)", "amount": c64, "is_subtotal": False},
            {"key": "IV", "ar": "IV - إجمالي فائض الاستغلال (EBE)", "fr": "IV - EXCÉDENT BRUT D'EXPLOITATION (EBE)", "en": "IV - EBITDA (EBE)", "amount": ebe, "is_subtotal": True},
            {"key": "75", "ar": "المنتوجات العملياتية الأخرى (75)", "fr": "Autres produits opérationnels (75)", "en": "Other Operating Income (75)", "amount": c75, "is_subtotal": False},
            {"key": "65", "ar": "الأعباء العملياتية الأخرى (65)", "fr": "Autres charges opérationnelles (65)", "en": "Other Operating Expenses (65)", "amount": c65, "is_subtotal": False},
            {"key": "68", "ar": "مخصصات الاهتلاكات والمؤونات (68)", "fr": "Dotations aux amortissements et provisions (68)", "en": "Depreciation & Provisions (68)", "amount": c68, "is_subtotal": False},
            {"key": "78", "ar": "الاسترجاعات عن خسائر القيمة والمؤونات (78)", "fr": "Reprises sur pertes de valeur et provisions (78)", "en": "Reversals of Provisions (78)", "amount": c78, "is_subtotal": False},
            {"key": "V", "ar": "V - النتيجة العملياتية", "fr": "V - RÉSULTAT OPÉRATIONNEL", "en": "V - OPERATING INCOME (EBIT)", "amount": resultat_operationnel, "is_subtotal": True},
            {"key": "76", "ar": "المنتوجات المالية (76)", "fr": "Produits financiers (76)", "en": "Financial Income (76)", "amount": c76, "is_subtotal": False},
            {"key": "66", "ar": "الأعباء المالية (66)", "fr": "Charges financières (66)", "en": "Financial Expenses (66)", "amount": c66, "is_subtotal": False},
            {"key": "VI", "ar": "VI - النتيجة المالية", "fr": "VI - RÉSULTAT FINANCIER", "en": "VI - FINANCIAL RESULT", "amount": resultat_financier, "is_subtotal": True},
            {"key": "VII", "ar": "VII - النتيجة العادية قبل الضرائب (V + VI)", "fr": "VII - RÉSULTAT ORDINAIRE AVANT IMPÔTS", "en": "VII - PRE-TAX INCOME", "amount": resultat_ordinaire, "is_subtotal": True},
            {"key": "69", "ar": "الضرائب على النتائج (69)", "fr": "Impôts exigibles sur résultats (69)", "en": "Income Tax Expense (69)", "amount": c69, "is_subtotal": False},
            {"key": "VIII", "ar": "VIII - النتيجة الصافية للسنة المالية", "fr": "VIII - RÉSULTAT NET DE L'EXERCICE", "en": "VIII - NET INCOME", "amount": exact_net, "is_subtotal": True},
        ]

        return {
            "items": items,
            "total_produits": total_produits,
            "total_charges": total_charges,
            "net_result": exact_net,
            "production_exercice": production_exercice,
            "valeur_ajoutee": valeur_ajoutee,
            "ebe": ebe,
            "resultat_operationnel": resultat_operationnel,
        }

    def get_bilan(
        self,
        fiscal_year_id: int,
        to_date: str = "",
        include_drafts: bool = False,
    ) -> dict[str, Any]:
        """Compute Algerian SCF Balance Sheet (Bilan Actif & Passif) ensuring Actif Net == Passif."""
        bal = self._get_account_net_balances(fiscal_year_id, to_date=to_date, include_drafts=include_drafts)
        tcr = self.get_tcr(fiscal_year_id, to_date=to_date, include_drafts=include_drafts)

        # Helper to split mixed accounts (like 455, 467, 4458) by net sign
        def sum_debit_only(prefixes: tuple[str, ...]) -> float:
            return round(sum(v for c, v in bal.items() if c.startswith(prefixes) and v > 0), 2)

        def sum_credit_only(prefixes: tuple[str, ...]) -> float:
            return round(sum(-v for c, v in bal.items() if c.startswith(prefixes) and v < 0), 2)

        # --- ACTIF ---
        # Non-courant
        incorp_brut = self._sum_prefixes(bal, ("20",))
        incorp_amort = self._sum_prefixes(bal, ("280", "290"), credit_positive=True)
        corp_brut = self._sum_prefixes(bal, ("21", "22"))
        corp_amort = self._sum_prefixes(bal, ("281", "282", "291", "292"), credit_positive=True)
        immo_encours = self._sum_prefixes(bal, ("23",))
        immo_fin_brut = self._sum_prefixes(bal, ("26", "27"))
        immo_fin_prov = self._sum_prefixes(bal, ("296", "297"), credit_positive=True)

        anc_brut = round(incorp_brut + corp_brut + immo_encours + immo_fin_brut, 2)
        anc_amort = round(incorp_amort + corp_amort + immo_fin_prov, 2)
        anc_net = round(anc_brut - anc_amort, 2)

        # Courant
        stocks_brut = self._sum_prefixes(bal, ("30", "31", "32", "33", "34", "35", "36", "37", "38"))
        stocks_prov = self._sum_prefixes(bal, ("39",), credit_positive=True)

        clients_brut = sum_debit_only(("411", "413", "416", "418"))
        clients_prov = self._sum_prefixes(bal, ("491",), credit_positive=True)

        autres_debiteurs = round(
            sum_debit_only(("40", "41", "42", "43", "45", "46", "47", "48"))
            - sum_debit_only(("411", "413", "416", "418")),
            2,
        )
        impots_actif = sum_debit_only(("44",))

        dispo_brut = sum_debit_only(("5",))

        ac_brut = round(stocks_brut + clients_brut + autres_debiteurs + impots_actif + dispo_brut, 2)
        ac_amort = round(stocks_prov + clients_prov, 2)
        ac_net = round(ac_brut - ac_amort, 2)

        # Handle any unexpected Class 1/2/3/4/5 accounts not caught (safety check)
        total_actif_brut = round(anc_brut + ac_brut, 2)
        total_actif_amort = round(anc_amort + ac_amort, 2)
        total_actif_net = round(anc_net + ac_net, 2)

        actif_rows = [
            {"ar": "الأصول غير الجارية", "fr": "ACTIF NON COURANT", "en": "NON-CURRENT ASSETS", "brut": None, "amort": None, "net": None, "is_header": True},
            {"ar": "التثبيتات المعنوية (20)", "fr": "Immobilisations incorporelles (20)", "en": "Intangible Assets (20)", "brut": incorp_brut, "amort": incorp_amort, "net": round(incorp_brut - incorp_amort, 2), "is_header": False},
            {"ar": "التثبيتات العينية (21)", "fr": "Immobilisations corporelles (21)", "en": "Property, Plant & Equipment (21)", "brut": corp_brut, "amort": corp_amort, "net": round(corp_brut - corp_amort, 2), "is_header": False},
            {"ar": "التثبيتات الجاري إنجازها (23)", "fr": "Immobilisations en cours (23)", "en": "Assets Under Construction (23)", "brut": immo_encours, "amort": 0.0, "net": immo_encours, "is_header": False},
            {"ar": "التثبيتات المالية (26-27)", "fr": "Immobilisations financières (26-27)", "en": "Financial Assets (26-27)", "brut": immo_fin_brut, "amort": immo_fin_prov, "net": round(immo_fin_brut - immo_fin_prov, 2), "is_header": False},
            {"ar": "مجموع الأصول غير الجارية", "fr": "TOTAL ACTIF NON COURANT", "en": "TOTAL NON-CURRENT ASSETS", "brut": anc_brut, "amort": anc_amort, "net": anc_net, "is_subtotal": True},
            {"ar": "الأصول الجارية", "fr": "ACTIF COURANT", "en": "CURRENT ASSETS", "brut": None, "amort": None, "net": None, "is_header": True},
            {"ar": "المخزونات والمنتجات قيد التنفيذ (30-38)", "fr": "Stocks et en-cours (30-38)", "en": "Inventories (30-38)", "brut": stocks_brut, "amort": stocks_prov, "net": round(stocks_brut - stocks_prov, 2), "is_header": False},
            {"ar": "الزبائن والحسابات الملحقة (41)", "fr": "Clients et comptes rattachés (41)", "en": "Trade Receivables (41)", "brut": clients_brut, "amort": clients_prov, "net": round(clients_brut - clients_prov, 2), "is_header": False},
            {"ar": "المدينون الآخرون (409، 425، 46، 486)", "fr": "Autres débiteurs (409, 425, 46, 486)", "en": "Other Receivables & Prepayments", "brut": autres_debiteurs, "amort": 0.0, "net": autres_debiteurs, "is_header": False},
            {"ar": "الضرائب وما يماثلها (TVA 4456)", "fr": "Impôts et assimilés (TVA déductible 4456)", "en": "Tax & VAT Receivables (44)", "brut": impots_actif, "amort": 0.0, "net": impots_actif, "is_header": False},
            {"ar": "المتاحات وما يماثلها (البنك والصندوق 5)", "fr": "Disponibilités et assimilés (5)", "en": "Cash & Bank Equivalents (5)", "brut": dispo_brut, "amort": 0.0, "net": dispo_brut, "is_header": False},
            {"ar": "مجموع الأصول الجارية", "fr": "TOTAL ACTIF COURANT", "en": "TOTAL CURRENT ASSETS", "brut": ac_brut, "amort": ac_amort, "net": ac_net, "is_subtotal": True},
            {"ar": "المجموع العام للأصول", "fr": "TOTAL GÉNÉRAL ACTIF", "en": "TOTAL ASSETS", "brut": total_actif_brut, "amort": total_actif_amort, "net": total_actif_net, "is_total": True},
        ]

        # --- PASSIF ---
        capital_emis = self._sum_prefixes(bal, ("101",), credit_positive=True)
        primes_reserves = self._sum_prefixes(bal, ("104", "105", "106", "107", "108", "109"), credit_positive=True)
        ecarts_subv = self._sum_prefixes(bal, ("13", "14"), credit_positive=True)
        report_nouveau = self._sum_prefixes(bal, ("11",), credit_positive=True)
        resultat_reporte_12 = self._sum_prefixes(bal, ("12",), credit_positive=True)
        resultat_exercice = round(tcr["net_result"] + resultat_reporte_12, 2)

        capitaux_propres = round(capital_emis + primes_reserves + ecarts_subv + report_nouveau + resultat_exercice, 2)

        provisions_nc = self._sum_prefixes(bal, ("15",), credit_positive=True)
        emprunts_dettes_fin = self._sum_prefixes(bal, ("16", "17"), credit_positive=True)
        passif_non_courant = round(provisions_nc + emprunts_dettes_fin, 2)

        fournisseurs = sum_credit_only(("401", "403", "404", "405", "408"))
        personnel_soc = sum_credit_only(("42", "43"))
        impots_passif = sum_credit_only(("44",))
        autres_dettes = round(
            sum_credit_only(("40", "41", "45", "46", "47", "48")) - fournisseurs,
            2,
        )
        tresorerie_passif = sum_credit_only(("5",))
        passif_courant = round(fournisseurs + personnel_soc + impots_passif + autres_dettes + tresorerie_passif, 2)

        total_passif = round(capitaux_propres + passif_non_courant + passif_courant, 2)

        passif_rows = [
            {"ar": "رؤوس الأموال الخاصة", "fr": "CAPITAUX PROPRES", "en": "EQUITY", "net": None, "is_header": True},
            {"ar": "رأس المال الصادر (101)", "fr": "Capital émis (101)", "en": "Issued Capital (101)", "net": capital_emis, "is_header": False},
            {"ar": "العلاوات والاحتياطات (104-106)", "fr": "Primes et réserves (104-106)", "en": "Reserves & Share Premium", "net": primes_reserves, "is_header": False},
            {"ar": "إعانات وفروقات أخرى (13-14)", "fr": "Subventions et autres capitaux (13-14)", "en": "Grants & Other Equity (13-14)", "net": ecarts_subv, "is_header": False},
            {"ar": "الترحيل من جديد (11)", "fr": "Report à nouveau (11)", "en": "Retained Earnings (11)", "net": report_nouveau, "is_header": False},
            {"ar": "النتيجة الصافية للسنة المالية", "fr": "Résultat net de l'exercice", "en": "Net Income for the Period", "net": resultat_exercice, "is_header": False},
            {"ar": "مجموع رؤوس الأموال الخاصة", "fr": "TOTAL CAPITAUX PROPRES", "en": "TOTAL EQUITY", "net": capitaux_propres, "is_subtotal": True},
            {"ar": "الخصوم غير الجارية", "fr": "PASSIFS NON COURANTS", "en": "NON-CURRENT LIABILITIES", "net": None, "is_header": True},
            {"ar": "الاقتراضات والديون المالية (16-17)", "fr": "Emprunts et dettes financières (16-17)", "en": "Borrowings & Long-Term Debt (16-17)", "net": emprunts_dettes_fin, "is_header": False},
            {"ar": "المؤونات والمنتوجات المؤجلة (15)", "fr": "Provisions pour charges (15)", "en": "Provisions (15)", "net": provisions_nc, "is_header": False},
            {"ar": "مجموع الخصوم غير الجارية", "fr": "TOTAL PASSIFS NON COURANTS", "en": "TOTAL NON-CURRENT LIABILITIES", "net": passif_non_courant, "is_subtotal": True},
            {"ar": "الخصوم الجارية", "fr": "PASSIFS COURANTS", "en": "CURRENT LIABILITIES", "net": None, "is_header": True},
            {"ar": "الموردون والحسابات الملحقة (40)", "fr": "Fournisseurs et comptes rattachés (40)", "en": "Trade Payables (40)", "net": fournisseurs, "is_header": False},
            {"ar": "المستخدمون والهيئات الاجتماعية (42-43)", "fr": "Personnel et organismes sociaux (42-43)", "en": "Payroll & Social Security (42-43)", "net": personnel_soc, "is_header": False},
            {"ar": "الضرائب الدائنة (TVA / IRG / IBS 44)", "fr": "Impôts à payer (44)", "en": "Taxes Payable (44)", "net": impots_passif, "is_header": False},
            {"ar": "الديون الأخرى (419، 45، 46، 487)", "fr": "Autres dettes (419, 45, 46, 487)", "en": "Other Current Liabilities", "net": autres_dettes, "is_header": False},
            {"ar": "خزينة الخصوم (519)", "fr": "Trésorerie passif (519)", "en": "Bank Overdrafts (519)", "net": tresorerie_passif, "is_header": False},
            {"ar": "مجموع الخصوم الجارية", "fr": "TOTAL PASSIFS COURANTS", "en": "TOTAL CURRENT LIABILITIES", "net": passif_courant, "is_subtotal": True},
            {"ar": "المجموع العام للخصوم", "fr": "TOTAL GÉNÉRAL PASSIF", "en": "TOTAL LIABILITIES & EQUITY", "net": total_passif, "is_total": True},
        ]

        return {
            "actif": actif_rows,
            "passif": passif_rows,
            "total_actif_net": total_actif_net,
            "total_passif": total_passif,
            "balanced": abs(total_actif_net - total_passif) < 0.01,
        }

    def get_g50_summary(
        self,
        fiscal_year_id: int,
        month: int | None = None,
    ) -> dict[str, Any]:
        """Compute Algerian G50 Tax & VAT monthly declaration summary."""
        fy = self.db.get_fiscal_year(fiscal_year_id)
        if not fy:
            return {"rows": [], "totals": {}}

        lines = self._fetch_posted_lines(fiscal_year_id, include_drafts=False)
        monthly: dict[int, dict[str, float]] = {
            m: {
                "tva_collected": 0.0,
                "tva_ded_immo": 0.0,
                "tva_ded_goods": 0.0,
                "tva_precompte_in": 0.0,
                "tva_net_payable": 0.0,
                "tva_credit_out": 0.0,
                "irg_salaires": 0.0,
                "ibs": 0.0,
                "other_taxes": 0.0,
                "total_due": 0.0,
            }
            for m in range(1, 13)
        }

        prior_44567_opening = 0.0
        for ln in lines:
            if ln["journal_type"] == "opening" and ln["account_code"] == "44567":
                prior_44567_opening += ln["debit"] - ln["credit"]
                continue
            try:
                m_idx = int(ln["entry_date"][5:7])
            except (ValueError, IndexError):
                continue
            if m_idx not in monthly:
                continue
            code = ln["account_code"]
            if code.startswith("4457"):
                monthly[m_idx]["tva_collected"] += ln["credit"] - ln["debit"]
            elif code == "44562":
                monthly[m_idx]["tva_ded_immo"] += ln["debit"] - ln["credit"]
            elif code.startswith("44566"):
                monthly[m_idx]["tva_ded_goods"] += ln["debit"] - ln["credit"]
            elif code.startswith("442"):
                monthly[m_idx]["irg_salaires"] += ln["credit"] - ln["debit"]
            elif code.startswith("444"):
                monthly[m_idx]["ibs"] += ln["credit"] - ln["debit"]
            elif code.startswith("447"):
                monthly[m_idx]["other_taxes"] += ln["credit"] - ln["debit"]

        running_precompte = max(0.0, round(prior_44567_opening, 2))
        rows: list[dict[str, Any]] = []
        for m_idx in range(1, 13):
            d = monthly[m_idx]
            d["tva_precompte_in"] = round(running_precompte, 2)
            net_tva = round(
                d["tva_collected"] - d["tva_ded_immo"] - d["tva_ded_goods"] - running_precompte,
                2,
            )
            if net_tva >= 0:
                d["tva_net_payable"] = net_tva
                d["tva_credit_out"] = 0.0
                running_precompte = 0.0
            else:
                d["tva_net_payable"] = 0.0
                d["tva_credit_out"] = -net_tva
                running_precompte = -net_tva

            d["tva_collected"] = round(d["tva_collected"], 2)
            d["tva_ded_immo"] = round(d["tva_ded_immo"], 2)
            d["tva_ded_goods"] = round(d["tva_ded_goods"], 2)
            d["irg_salaires"] = round(max(0.0, d["irg_salaires"]), 2)
            d["ibs"] = round(max(0.0, d["ibs"]), 2)
            d["other_taxes"] = round(max(0.0, d["other_taxes"]), 2)
            d["total_due"] = round(
                d["tva_net_payable"] + d["irg_salaires"] + d["ibs"] + d["other_taxes"],
                2,
            )
            if month is None or month == m_idx:
                rows.append({"month": m_idx, **d})

        totals = {
            "tva_collected": round(sum(r["tva_collected"] for r in rows), 2),
            "tva_ded_immo": round(sum(r["tva_ded_immo"] for r in rows), 2),
            "tva_ded_goods": round(sum(r["tva_ded_goods"] for r in rows), 2),
            "tva_net_payable": round(sum(r["tva_net_payable"] for r in rows), 2),
            "irg_salaires": round(sum(r["irg_salaires"] for r in rows), 2),
            "ibs": round(sum(r["ibs"] for r in rows), 2),
            "other_taxes": round(sum(r["other_taxes"] for r in rows), 2),
            "total_due": round(sum(r["total_due"] for r in rows), 2),
            "ending_credit": round(running_precompte, 2),
        }
        return {"rows": rows, "totals": totals}

    def get_dashboard_kpis(self, company_id: int, fiscal_year_id: int) -> dict[str, Any]:
        """Compute KPI cards and class totals for Dashboard."""
        bilan = self.get_bilan(fiscal_year_id)
        tcr = self.get_tcr(fiscal_year_id)
        bal = self._get_account_net_balances(fiscal_year_id)
        treasury = round(sum(v for c, v in bal.items() if c.startswith(("512", "517", "53"))), 2)
        entries_count = self.db.conn.execute(
            "SELECT COUNT(*) AS cnt FROM entries WHERE fiscal_year_id = ?",
            (fiscal_year_id,),
        ).fetchone()["cnt"]

        class_totals = []
        for cls in range(1, 8):
            d_sum = 0.0
            c_sum = 0.0
            for code, val in bal.items():
                if code.startswith(str(cls)):
                    if val > 0:
                        d_sum += val
                    else:
                        c_sum += -val
            class_totals.append({"class_num": cls, "debit": round(d_sum, 2), "credit": round(c_sum, 2)})

        return {
            "total_actif": bilan["total_actif_net"],
            "revenue": tcr["total_produits"],
            "expenses": tcr["total_charges"],
            "net_result": tcr["net_result"],
            "treasury": treasury,
            "entries_count": entries_count,
            "class_totals": class_totals,
        }

    def close_fiscal_year(self, company_id: int, fiscal_year_id: int) -> int:
        """Close current fiscal year, create next year, and roll over classes 1-5 + net income (120/129) into AN."""
        fy = self.db.get_fiscal_year(fiscal_year_id)
        if not fy or fy["company_id"] != company_id:
            raise AccountingValidationError("Invalid fiscal year.")
        if fy["is_closed"]:
            raise AccountingValidationError("err_closed_year")

        drafts = self.db.conn.execute(
            "SELECT COUNT(*) AS cnt FROM entries WHERE fiscal_year_id = ? AND status = 'draft'",
            (fiscal_year_id,),
        ).fetchone()["cnt"]
        if drafts > 0:
            raise AccountingValidationError(
                f"Cannot close fiscal year: {drafts} draft entries must be posted or deleted first."
            )

        # Compute closing balances for classes 1-5 + net result
        bal = self._get_account_net_balances(fiscal_year_id)
        tcr = self.get_tcr(fiscal_year_id)
        net_result = tcr["net_result"]

        # Next year dates
        start_y = int(fy["start_date"][:4]) + 1
        next_label = str(start_y)
        next_start = f"{start_y}-01-01"
        next_end = f"{start_y}-12-31"

        existing_next = self.db.conn.execute(
            "SELECT id FROM fiscal_years WHERE company_id = ? AND year_label = ?",
            (company_id, next_label),
        ).fetchone()
        if existing_next:
            next_fy_id = int(existing_next["id"])
        else:
            next_fy_id = self.db.create_fiscal_year(company_id, next_label, next_start, next_end)

        # Build AN entry lines for next year
        an_journal = self.db.conn.execute(
            "SELECT id FROM journals WHERE company_id = ? AND code = 'AN'",
            (company_id,),
        ).fetchone()
        if not an_journal:
            j_id = self.db.upsert_journal(company_id, "AN", "الأرصدة الافتتاحية", "À-nouveaux", "Opening Balances", "opening", "")
        else:
            j_id = int(an_journal["id"])

        an_lines: list[dict[str, Any]] = []
        for code in sorted(bal.keys()):
            if code[0] in ("1", "2", "3", "4", "5"):
                val = round(bal[code], 2)
                if abs(val) < 0.005:
                    continue
                an_lines.append(
                    {
                        "account_code": code,
                        "tiers_id": None,
                        "label": f"À-nouveaux {fy['year_label']}",
                        "debit": val if val > 0 else 0.0,
                        "credit": -val if val < 0 else 0.0,
                    }
                )

        if abs(net_result) >= 0.005:
            if net_result > 0:
                an_lines.append(
                    {
                        "account_code": "120",
                        "tiers_id": None,
                        "label": f"Résultat bénéficiaire {fy['year_label']}",
                        "debit": 0.0,
                        "credit": round(net_result, 2),
                    }
                )
            else:
                an_lines.append(
                    {
                        "account_code": "129",
                        "tiers_id": None,
                        "label": f"Résultat déficitaire {fy['year_label']}",
                        "debit": round(-net_result, 2),
                        "credit": 0.0,
                    }
                )

        if len(an_lines) >= 2:
            self.db.save_entry(
                company_id=company_id,
                fiscal_year_id=next_fy_id,
                journal_id=j_id,
                entry_date=next_start,
                reference=f"AN-{next_label}",
                description=f"À-nouveaux de clôture {fy['year_label']}",
                lines=an_lines,
                status="validated",
            )

        self.db.set_fiscal_year_closed(fiscal_year_id, True)
        return next_fy_id
