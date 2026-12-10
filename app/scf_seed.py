"""Algerian SCF (Système Comptable Financier) Chart of Accounts, Journals, and Demo Dossier."""

from __future__ import annotations

# Each tuple: (code, label_ar, label_fr, label_en, class_num, parent_code, account_type, normal_side, is_tiers_required)
# account_type: 'summary' (collectif/regroupement) or 'detail' (imputable)
# normal_side: 'D' (Débiteur) or 'C' (Créditeur)
SCF_ACCOUNTS: list[tuple[str, str, str, str, int, str, str, str, int]] = [
    # --- CLASSE 1: COMPTES DE CAPITAUX ---
    ("10", "رأس المال والاحتياطات وما يماثلها", "Capital, réserves et assimilés", "Capital, Reserves and Similar", 1, "", "summary", "C", 0),
    ("101", "رأس المال الصادر", "Capital émis (ou capital social)", "Issued Capital", 1, "10", "detail", "C", 0),
    ("104", "علاوات مرتبطة برأس المال", "Primes liées au capital social", "Share Premium", 1, "10", "detail", "C", 0),
    ("106", "الاحتياطات (القانونية، النظامية، الاختيارية)", "Réserves (légale, statutaire, ordinaire)", "Reserves", 1, "10", "detail", "C", 0),
    ("11", "الترحيل من جديد", "Report à nouveau", "Retained Earnings", 1, "", "summary", "C", 0),
    ("110", "ترحيل من جديد (رصيد دائن)", "Report à nouveau (solde créditeur)", "Retained Earnings (Credit)", 1, "11", "detail", "C", 0),
    ("119", "ترحيل من جديد (رصيد مدين)", "Report à nouveau (solde débiteur)", "Accumulated Deficit (Debit)", 1, "11", "detail", "D", 0),
    ("12", "نتيجة السنة المالية", "Résultat de l'exercice", "Net Income for the Period", 1, "", "summary", "C", 0),
    ("120", "نتيجة السنة المالية (ربح)", "Résultat de l'exercice (bénéfice)", "Net Profit", 1, "12", "detail", "C", 0),
    ("129", "نتيجة السنة المالية (خسارة)", "Résultat de l'exercice (perte)", "Net Loss", 1, "12", "detail", "D", 0),
    ("13", "المنتوجات والأعباء المؤجلة", "Produits et charges différés", "Deferred Income and Charges", 1, "", "summary", "C", 0),
    ("131", "إعانات التجهيز", "Subventions d'équipement", "Equipment Grants", 1, "13", "detail", "C", 0),
    ("15", "المؤونات للأعباء - الخصوم غير الجارية", "Provisions pour charges - passifs non courants", "Provisions - Non-current Liabilities", 1, "", "summary", "C", 0),
    ("151", "مؤونات الأخطار", "Provisions pour risques", "Provisions for Risks", 1, "15", "detail", "C", 0),
    ("158", "مؤونات أخرى للأعباء", "Autres provisions pour charges", "Other Provisions for Charges", 1, "15", "detail", "C", 0),
    ("16", "الاقتراضات والديون المماثلة", "Emprunts et dettes assimilées", "Borrowings and Financial Debt", 1, "", "summary", "C", 0),
    ("164", "الاقتراضات لدى مؤسسات القرض", "Emprunts auprès des établissements de crédit", "Bank Loans", 1, "16", "detail", "C", 0),
    ("165", "الودائع والكفالات المقبوضة", "Dépôts et cautionnements reçus", "Deposits Received", 1, "16", "detail", "C", 0),

    # --- CLASSE 2: COMPTES D'IMMOBILISATIONS ---
    ("20", "التثبيتات المعنوية", "Immobilisations incorporelles", "Intangible Assets", 2, "", "summary", "D", 0),
    ("204", "برمجيات المعلوماتية وما شابهها", "Logiciels informatiques et assimilés", "Computer Software", 2, "20", "detail", "D", 0),
    ("207", "فارق الشراء (الشهرة)", "Écart d'acquisition (Goodwill)", "Goodwill", 2, "20", "detail", "D", 0),
    ("21", "التثبيتات العينية", "Immobilisations corporelles", "Property, Plant and Equipment", 2, "", "summary", "D", 0),
    ("211", "الأراضي", "Terrains", "Land", 2, "21", "detail", "D", 0),
    ("213", "البناءات", "Constructions", "Buildings", 2, "21", "detail", "D", 0),
    ("215", "المنشآت التقنية، المعدات والأدوات الصناعية", "Installations techniques, matériel et outillage", "Plant & Machinery", 2, "21", "detail", "D", 0),
    ("218", "التثبيتات العينية الأخرى", "Autres immobilisations corporelles", "Other Tangible Assets", 2, "21", "summary", "D", 0),
    ("2182", "معدات النقل", "Matériel de transport", "Transport Equipment", 2, "218", "detail", "D", 0),
    ("2183", "أثاث ومعدات المكتب والإعلام الآلي", "Matériel de bureau et matériel informatique", "Office & IT Equipment", 2, "218", "detail", "D", 0),
    ("23", "التثبيتات الجاري إنجازها", "Immobilisations en cours", "Assets Under Construction", 2, "", "summary", "D", 0),
    ("232", "التثبيتات العينية الجاري إنجازها", "Immobilisations corporelles en cours", "Tangible Assets in Progress", 2, "23", "detail", "D", 0),
    ("26", "المساهمات والحسابات الدائنة الملحقة", "Participations et créances rattachées", "Investments in Subsidiaries", 2, "", "summary", "D", 0),
    ("261", "سندات المساهمة", "Titres de participation", "Equity Investments", 2, "26", "detail", "D", 0),
    ("27", "التثبيتات المالية الأخرى", "Autres immobilisations financières", "Other Financial Assets", 2, "", "summary", "D", 0),
    ("275", "الودائع والكفالات المدفوعة", "Dépôts et cautionnements versés", "Security Deposits Paid", 2, "27", "detail", "D", 0),
    ("28", "اهتلاك التثبيتات", "Amortissements des immobilisations", "Accumulated Depreciation", 2, "", "summary", "C", 0),
    ("2804", "اهتلاك برمجيات المعلوماتية", "Amortissements des logiciels informatiques", "Amortization of Software", 2, "28", "detail", "C", 0),
    ("2813", "اهتلاك البناءات", "Amortissements des constructions", "Depreciation of Buildings", 2, "28", "detail", "C", 0),
    ("2815", "اهتلاك المعدات والأدوات", "Amortissements matériel et outillage", "Depreciation of Machinery", 2, "28", "detail", "C", 0),
    ("28182", "اهتلاك معدات النقل", "Amortissements matériel de transport", "Depreciation of Vehicles", 2, "28", "detail", "C", 0),
    ("28183", "اهتلاك معدات المكتب والإعلام الآلي", "Amortissements matériel de bureau et info", "Depreciation of Office & IT", 2, "28", "detail", "C", 0),

    # --- CLASSE 3: COMPTES DE STOCKS ET EN-COURS ---
    ("30", "مخزونات البضائع", "Stocks de marchandises", "Merchandise Inventory", 3, "", "summary", "D", 0),
    ("300", "بضائع مخزنة", "Marchandises", "Merchandise Goods", 3, "30", "detail", "D", 0),
    ("31", "المواد الأولية واللوازم", "Matières premières et fournitures", "Raw Materials & Supplies", 3, "", "summary", "D", 0),
    ("310", "مواد أولية", "Matières premières", "Raw Materials", 3, "31", "detail", "D", 0),
    ("32", "التموينات الأخرى", "Autres approvisionnements", "Other Supplies", 3, "", "summary", "D", 0),
    ("321", "مواد قابلة للاستهلاك", "Matières consommables", "Consumable Materials", 3, "32", "detail", "D", 0),
    ("322", "لوازم قابلة للاستهلاك", "Fournitures consommables", "Consumable Supplies", 3, "32", "detail", "D", 0),
    ("35", "مخزونات المنتجات", "Stocks de produits", "Finished Goods Inventory", 3, "", "summary", "D", 0),
    ("355", "المنتجات المصنعة", "Produits finis", "Finished Products", 3, "35", "detail", "D", 0),
    ("38", "المشتريات المخزنة", "Achats stockés", "Purchases to Stock", 3, "", "summary", "D", 0),
    ("380", "بضائع مخزنة (حساب وسيط)", "Marchandises stockées", "Merchandise Purchases", 3, "38", "detail", "D", 0),
    ("381", "مواد أولية ولوازم مخزنة", "Matières premières et fournitures stockées", "Raw Materials Purchases", 3, "38", "detail", "D", 0),
    ("382", "تموينات أخرى مخزنة", "Autres approvisionnements stockés", "Other Supplies Purchases", 3, "38", "detail", "D", 0),
    ("39", "خسائر القيمة عن المخزونات", "Pertes de valeur sur stocks", "Inventory Impairment", 3, "", "summary", "C", 0),
    ("390", "خسائر القيمة عن مخزونات البضائع", "Pertes de valeur sur stocks de marchandises", "Merchandise Impairment", 3, "39", "detail", "C", 0),

    # --- CLASSE 4: COMPTES DE TIERS ---
    ("40", "الموردون والحسابات الملحقة", "Fournisseurs et comptes rattachés", "Suppliers and Related Accounts", 4, "", "summary", "C", 0),
    ("401", "موردو المخزونات والخدمات", "Fournisseurs de stocks et services", "Trade Suppliers", 4, "40", "detail", "C", 1),
    ("404", "موردو التثبيتات", "Fournisseurs d'immobilisations", "Fixed Asset Suppliers", 4, "40", "detail", "C", 1),
    ("408", "موردو الفواتير التي لم تصل", "Fournisseurs - factures non parvenues", "Accrued Supplier Invoices", 4, "40", "detail", "C", 0),
    ("409", "الموردون المدينون (التسبيقات)", "Fournisseurs débiteurs : avances et acomptes", "Supplier Advances", 4, "40", "detail", "D", 1),
    ("41", "الزبائن والحسابات الملحقة", "Clients et comptes rattachés", "Customers and Related Accounts", 4, "", "summary", "D", 0),
    ("411", "الزبائن", "Clients", "Trade Customers", 4, "41", "detail", "D", 1),
    ("416", "الزبائن المشكوك فيهم", "Clients douteux", "Doubtful Customers", 4, "41", "detail", "D", 1),
    ("418", "الزبائن - منتوجات لم تعد فواتيرها", "Clients - produits non encore facturés", "Unbilled Receivables", 4, "41", "detail", "D", 0),
    ("419", "الزبائن الدائنون (التسبيقات)", "Clients créditeurs : avances reçues", "Customer Advances", 4, "41", "detail", "C", 1),
    ("42", "المستخدمون والحسابات الملحقة", "Personnel et comptes rattachés", "Employees and Related Accounts", 4, "", "summary", "C", 0),
    ("421", "المستخدمون - الأجور المستحقة", "Personnel - rémunérations dues", "Salaries Payable", 4, "42", "detail", "C", 0),
    ("425", "المستخدمون - التسبيقات الممنوحة", "Personnel - avances et acomptes accordés", "Employee Advances", 4, "42", "detail", "D", 0),
    ("43", "الهيئات الاجتماعية والحسابات الملحقة", "Organismes sociaux et comptes rattachés", "Social Security & Agencies", 4, "", "summary", "C", 0),
    ("431", "الضمان الاجتماعي (CNAS)", "Sécurité sociale (CNAS)", "Social Security (CNAS)", 4, "43", "detail", "C", 0),
    ("432", "الهيئات الاجتماعية الأخرى (CACOBATPH...)", "Autres organismes sociaux", "Other Social Agencies", 4, "43", "detail", "C", 0),
    ("44", "الدولة والجماعات العمومية والهيئات الدولية", "État, collectivités publiques et organismes", "State & Tax Authorities", 4, "", "summary", "C", 0),
    ("442", "الدولة - الضرائب والرسوم القابلة للتحصيل (IRG)", "État - impôts et taxes recouvrables (IRG)", "Payroll Withholding Tax (IRG)", 4, "44", "detail", "C", 0),
    ("444", "الدولة - الضرائب على النتائج (IBS)", "État - impôts sur les résultats (IBS)", "Corporate Income Tax (IBS)", 4, "44", "detail", "C", 0),
    ("445", "الدولة - الرسوم على رقم الأعمال (TVA)", "État - taxes sur le chiffre d'affaires (TVA)", "Value Added Tax (TVA)", 4, "44", "summary", "C", 0),
    ("44562", "الرسم على القيمة المضافة المسترجع على التثبيتات", "TVA déductible sur immobilisations", "VAT Deductible on Fixed Assets", 4, "445", "detail", "D", 0),
    ("44566", "الرسم على القيمة المضافة المسترجع على السلع والخدمات", "TVA déductible sur biens et services", "VAT Deductible on Goods & Services", 4, "445", "detail", "D", 0),
    ("44567", "قرض الرسم على القيمة المضافة (Précompte)", "Crédit de TVA à reporter (Précompte)", "VAT Credit Carryforward", 4, "445", "detail", "D", 0),
    ("4457", "الرسم على القيمة المضافة المحصل", "TVA collectée", "VAT Collected", 4, "445", "detail", "C", 0),
    ("4458", "رسوم على رقم الأعمال للتسوية", "Taxes sur le CA à régulariser ou en attente", "VAT Payable / Clearing", 4, "445", "detail", "C", 0),
    ("447", "الضرائب والرسوم الأخرى والحسابات المماثلة", "Autres impôts, taxes et versements assimilés", "Other Taxes & Levies", 4, "44", "detail", "C", 0),
    ("45", "المجمع والشركاء", "Groupe et associés", "Group and Shareholders", 4, "", "summary", "C", 0),
    ("455", "الشركاء - الحسابات الجارية", "Associés - comptes courants", "Shareholders Current Accounts", 4, "45", "detail", "C", 0),
    ("46", "المدينون المختلفون والدائنون المختلفون", "Débiteurs divers et créditeurs divers", "Sundry Debtors and Creditors", 4, "", "summary", "D", 0),
    ("467", "الحسابات الأخرى المدينة أو الدائنة", "Autres comptes débiteurs ou créditeurs", "Sundry Debtors/Creditors", 4, "46", "detail", "D", 0),
    ("48", "الأعباء والمنتوجات المعاينة مسبقا", "Charges ou produits constatés d'avance", "Prepayments & Deferred Revenue", 4, "", "summary", "D", 0),
    ("486", "أعباء معاينة مسبقا", "Charges constatées d'avance", "Prepaid Expenses", 4, "48", "detail", "D", 0),
    ("487", "منتوجات معاينة مسبقا", "Produits constatés d'avance", "Deferred Income", 4, "48", "detail", "C", 0),
    ("49", "خسائر القيمة عن حسابات الغير", "Pertes de valeur sur comptes de tiers", "Allowance for Doubtful Accounts", 4, "", "summary", "C", 0),
    ("491", "خسائر القيمة عن حسابات الزبائن", "Pertes de valeur sur comptes clients", "Allowance for Bad Debts", 4, "49", "detail", "C", 0),

    # --- CLASSE 5: COMPTES FINANCIERS ---
    ("50", "القيم المنقولة للتوظيف", "Valeurs mobilières de placement", "Marketable Securities", 5, "", "summary", "D", 0),
    ("503", "أسهم أو سندات أخرى للتوظيف", "Autres actions ou titres conférant un droit de propriété", "Short-Term Securities", 5, "50", "detail", "D", 0),
    ("51", "البنوك والمؤسسات المالية وما يماثلها", "Banques, établissements financiers et assimilés", "Banks & Financial Institutions", 5, "", "summary", "D", 0),
    ("512", "البنوك الحسابات الجارية", "Banques comptes courants", "Bank Current Accounts", 5, "51", "detail", "D", 0),
    ("517", "الهيئات المالية الأخرى (CCP)", "Autres organismes financiers (CCP)", "Postal Checking Account (CCP)", 5, "51", "detail", "D", 0),
    ("519", "المساهمات البنكية الجارية", "Concours bancaires courants", "Bank Overdrafts", 5, "51", "detail", "C", 0),
    ("53", "الصندوق", "Caisse", "Cash on Hand", 5, "", "summary", "D", 0),
    ("530", "الصندوق الرئيسي (دج)", "Caisse principale (DZD)", "Main Cash Register", 5, "53", "detail", "D", 0),
    ("58", "التحويلات الداخلية", "Virements internes", "Internal Transfers", 5, "", "summary", "D", 0),
    ("581", "تحويلات الأموال", "Virements de fonds", "Cash/Bank Internal Transfers", 5, "58", "detail", "D", 0),

    # --- CLASSE 6: COMPTES DE CHARGES ---
    ("60", "المشتريات المستهلكة", "Achats consommés", "Purchases Consumed", 6, "", "summary", "D", 0),
    ("600", "مشتريات البضائع المبيعة", "Achats de marchandises vendues", "Cost of Goods Sold", 6, "60", "detail", "D", 0),
    ("601", "مواد أولية مستهلكة", "Matières premières", "Raw Materials Consumed", 6, "60", "detail", "D", 0),
    ("602", "تموينات أخرى مستهلكة", "Autres approvisionnements", "Other Supplies Consumed", 6, "60", "detail", "D", 0),
    ("605", "مشتريات المعدات والتجهيزات والأشغال", "Achats de matériels, équipements et travaux", "Equipment & Work Purchases", 6, "60", "detail", "D", 0),
    ("607", "مشتريات غير مخزنة من المواد واللوازم (ماء، كهرباء، وقود)", "Achats non stockés de matières et fournitures", "Utilities, Fuel & Non-stocked Supplies", 6, "60", "detail", "D", 0),
    ("61", "الخدمات الخارجية", "Services extérieurs", "External Services", 6, "", "summary", "D", 0),
    ("613", "الإيجارات", "Locations", "Rent Expense", 6, "61", "detail", "D", 0),
    ("615", "الصيانة والإصلاحات والرعاية", "Entretien, réparations et maintenance", "Repairs & Maintenance", 6, "61", "detail", "D", 0),
    ("616", "أقساط التأمينات", "Primes d'assurances", "Insurance Premiums", 6, "61", "detail", "D", 0),
    ("62", "الخدمات الخارجية الأخرى", "Autres services extérieurs", "Other External Services", 6, "", "summary", "D", 0),
    ("622", "أجور الوسطاء والأتعاب", "Rémunérations d'intermédiaires et honoraires", "Professional & Legal Fees", 6, "62", "detail", "D", 0),
    ("623", "الإشهار والنشر والعلاقات العامة", "Publicité, publication, relations publiques", "Advertising & Marketing", 6, "62", "detail", "D", 0),
    ("624", "نقل السلع والنقل الجماعي للمستخدمين", "Transports de biens et transport collectif du personnel", "Freight & Transport", 6, "62", "detail", "D", 0),
    ("625", "التنقلات والمهمات والاستقبالات", "Déplacements, missions et réceptions", "Travel & Entertainment", 6, "62", "detail", "D", 0),
    ("626", "مصاريف البريد والاتصالات السلكية واللاسلكية", "Frais postaux et de télécommunications", "Postage & Telecom", 6, "62", "detail", "D", 0),
    ("627", "الخدمات المصرفية وما شابهها", "Services bancaires et assimilés", "Bank Charges", 6, "62", "detail", "D", 0),
    ("63", "أعباء المستخدمين", "Charges de personnel", "Personnel Expenses", 6, "", "summary", "D", 0),
    ("631", "أجور المستخدمين", "Rémunérations du personnel", "Salaries & Wages", 6, "63", "detail", "D", 0),
    ("635", "الاشتراكات المدفوعة للهيئات الاجتماعية", "Cotisations aux organismes sociaux", "Employer Social Contributions", 6, "63", "detail", "D", 0),
    ("64", "الضرائب والرسوم والمدفوعات المماثلة", "Impôts, taxes et versements assimilés", "Taxes & Duties", 6, "", "summary", "D", 0),
    ("642", "الضرائب والرسوم غير المسترجعة على رقم الأعمال", "Impôts et taxes non récupérables sur CA", "Turnover & Local Taxes", 6, "64", "detail", "D", 0),
    ("645", "الضرائب والرسوم الأخرى (حقوق الطابع...)", "Autres impôts et taxes (droits de timbre...)", "Stamp Duty & Other Taxes", 6, "64", "detail", "D", 0),
    ("65", "الأعباء العملياتية الأخرى", "Autres charges opérationnelles", "Other Operating Expenses", 6, "", "summary", "D", 0),
    ("652", "نواقص القيم عن خروج أصول مثبتة غير مالية", "Moins-values sur sorties d'actifs immobilisés", "Loss on Asset Disposal", 6, "65", "detail", "D", 0),
    ("657", "الأعباء الاستثنائية للتسيير الجاري", "Charges exceptionnelles de gestion courante", "Exceptional Operating Charges", 6, "65", "detail", "D", 0),
    ("66", "الأعباء المالية", "Charges financières", "Financial Expenses", 6, "", "summary", "D", 0),
    ("661", "أعباء الفوائد", "Charges d'intérêts", "Interest Expense", 6, "66", "detail", "D", 0),
    ("666", "خسائر الصرف", "Pertes de change", "Foreign Exchange Losses", 6, "66", "detail", "D", 0),
    ("68", "المخصصات للاهتلاكات والمؤونات وخسائر القيمة", "Dotations aux amortissements, provisions et pertes de valeur", "Depreciation & Provisions Expense", 6, "", "summary", "D", 0),
    ("681", "مخصصات الاهتلاكات والمؤونات - الأصول غير الجارية", "Dotations aux amortissements - actifs non courants", "Depreciation Expense (Fixed Assets)", 6, "68", "detail", "D", 0),
    ("685", "مخصصات الاهتلاكات والمؤونات - الأصول الجارية", "Dotations aux provisions - actifs courants", "Bad Debt & Current Provisions", 6, "68", "detail", "D", 0),
    ("69", "الضرائب على النتائج وما يماثلها", "Impôts sur les résultats et assimilés", "Income Tax Expense", 6, "", "summary", "D", 0),
    ("695", "الضرائب على الأرباح المبنية على نتائج الأنشطة العادية (IBS)", "Impôts sur les bénéfices (IBS)", "Corporate Income Tax (IBS)", 6, "69", "detail", "D", 0),

    # --- CLASSE 7: COMPTES DE PRODUITS ---
    ("70", "المبيعات من البضائع والمنتجات المصنعة والخدمات", "Ventes de marchandises et produits fabriqués, services", "Sales & Revenue", 7, "", "summary", "C", 0),
    ("700", "مبيعات البضائع", "Ventes de marchandises", "Sales of Merchandise", 7, "70", "detail", "C", 0),
    ("701", "مبيعات المنتجات تامة الصنع", "Ventes de produits finis", "Sales of Finished Goods", 7, "70", "detail", "C", 0),
    ("706", "تقديم الخدمات الأخرى", "Autres prestations de services", "Services Rendered", 7, "70", "detail", "C", 0),
    ("709", "التخفيضات والتنزيلات والحسومات الممنوحة", "Rabais, remises et ristournes accordés", "Sales Discounts Allowed", 7, "70", "detail", "D", 0),
    ("72", "الإنتاج المخزن أو المنتقص من المخزون", "Production stockée ou déstockée", "Change in Finished Goods Inventory", 7, "", "summary", "C", 0),
    ("724", "تغيرات المخزونات من المنتجات", "Variation de stocks de produits", "Inventory Variation", 7, "72", "detail", "C", 0),
    ("73", "الإنتاج المثبت", "Production immobilisée", "Own Work Capitalized", 7, "", "summary", "C", 0),
    ("732", "الإنتاج المثبت للأصول العينية", "Production immobilisée d'actifs corporels", "Capitalized Tangible Production", 7, "73", "detail", "C", 0),
    ("74", "إعانات الاستغلال", "Subventions d'exploitation", "Operating Subsidies", 7, "", "summary", "C", 0),
    ("748", "إعانات الاستغلال الأخرى", "Autres subventions d'exploitation", "Other Operating Grants", 7, "74", "detail", "C", 0),
    ("75", "المنتوجات العملياتية الأخرى", "Autres produits opérationnels", "Other Operating Income", 7, "", "summary", "C", 0),
    ("752", "فوائض القيمة عن خروج أصول مثبتة غير مالية", "Plus-values sur sorties d'actifs immobilisés", "Gain on Asset Disposal", 7, "75", "detail", "C", 0),
    ("758", "منتوجات التسيير الجاري الأخرى", "Autres produits de gestion courante", "Miscellaneous Operating Income", 7, "75", "detail", "C", 0),
    ("76", "المنتوجات المالية", "Produits financiers", "Financial Income", 7, "", "summary", "C", 0),
    ("762", "عائدات الأصول المالية", "Revenus des actifs financiers", "Interest & Investment Income", 7, "76", "detail", "C", 0),
    ("766", "أرباح الصرف", "Gains de change", "Foreign Exchange Gains", 7, "76", "detail", "C", 0),
    ("78", "الاسترجاعات عن خسائر القيمة والمؤونات", "Reprises sur pertes de valeur et provisions", "Reversal of Provisions & Impairment", 7, "", "summary", "C", 0),
    ("781", "استرجاعات الاستغلال عن خسائر القيمة والمؤونات - أصول غير جارية", "Reprises d'exploitation - actifs non courants", "Reversal of Non-Current Provisions", 7, "78", "detail", "C", 0),
    ("785", "استرجاعات الاستغلال عن خسائر القيمة والمؤونات - أصول جارية", "Reprises d'exploitation - actifs courants", "Reversal of Current Provisions", 7, "78", "detail", "C", 0),
]

# Default Journals: (code, name_ar, name_fr, name_en, journal_type, counterpart_account)
DEFAULT_JOURNALS: list[tuple[str, str, str, str, str, str]] = [
    ("AN", "الأرصدة الافتتاحية (À-nouveaux)", "À-nouveaux", "Opening Balances", "opening", ""),
    ("AC", "يومية المشتريات", "Journal des Achats", "Purchases Journal", "purchase", "401"),
    ("VT", "يومية المبيعات", "Journal des Ventes", "Sales Journal", "sales", "411"),
    ("BQ", "يومية البنك", "Journal de Banque", "Bank Journal", "bank", "512"),
    ("CA", "يومية الصندوق", "Journal de Caisse", "Cash Journal", "cash", "530"),
    ("PA", "يومية الأجور", "Journal de Paie", "Payroll Journal", "payroll", "421"),
    ("OD", "العمليات المختلفة", "Opérations Diverses", "General / Misc Journal", "general", ""),
]


def seed_demo_data(db) -> tuple[int, int]:
    """Create a realistic sample Algerian company (SARL El Amal Commerce, 2026) with balanced entries."""
    company_id = db.create_company(
        code="DEMO01",
        name="SARL El Amal Commerce",
        nif="001916099123456",
        nis="099816099123456",
        rc="16/00-0987654B19",
        ai="16123456789",
        address="Rue Didouche Mourad, Alger Centre",
        activity="Commerce de gros matériel informatique",
        currency="DZD",
    )
    db.seed_scf_accounts(company_id)
    db.seed_default_journals(company_id)

    fy_id = db.create_fiscal_year(
        company_id=company_id,
        year_label="2026",
        start_date="2026-01-01",
        end_date="2026-12-31",
    )

    # Create sample Tiers (Suppliers & Customers)
    f1 = db.create_tiers(company_id, "F001", "EURL TechnoGross Algérie", "supplier", "001516000112233", "16/00-112233B15", "021 60 11 22", "Bab Ezzouar, Alger", "401")
    f2 = db.create_tiers(company_id, "F002", "SPA Équipements Bureau", "supplier", "001216000445566", "16/00-445566B12", "021 71 33 44", "Hydra, Alger", "404")
    f3 = db.create_tiers(company_id, "F003", "SONELGAZ / Algérie Télécom", "supplier", "000116000778899", "16/00-778899B01", "021 80 00 00", "Alger", "401")
    c1 = db.create_tiers(company_id, "C001", "SARL Atlas Distribution", "client", "002016000334455", "16/00-334455B20", "023 45 67 89", "Blida", "411")
    c2 = db.create_tiers(company_id, "C002", "SPA Numidia Services", "client", "001831000556677", "31/00-556677B18", "041 22 33 44", "Oran", "411")

    journals = {j["code"]: j["id"] for j in db.get_journals(company_id)}

    # 1. Opening Balance (AN) on 2026-01-01: Capital 2,000,000 + Bank 1,500,000 + Stock 500,000
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["AN"],
        entry_date="2026-01-01",
        reference="AN-2026",
        description="Bilan d'ouverture / الأرصدة الافتتاحية 2026",
        status="validated",
        lines=[
            {"account_code": "512", "tiers_id": None, "label": "Solde initial Banque BNA", "debit": 1500000.00, "credit": 0.0},
            {"account_code": "530", "tiers_id": None, "label": "Solde initial Caisse", "debit": 150000.00, "credit": 0.0},
            {"account_code": "300", "tiers_id": None, "label": "Stock initial marchandises", "debit": 550000.00, "credit": 0.0},
            {"account_code": "101", "tiers_id": None, "label": "Capital social", "debit": 0.0, "credit": 2000000.00},
            {"account_code": "106", "tiers_id": None, "label": "Réserves légales", "debit": 0.0, "credit": 200000.00},
        ],
    )

    # 2. Purchase of IT Fixed Asset (2183) with VAT 19% (44562)
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["AC"],
        entry_date="2026-01-15",
        reference="FA-2026-014",
        description="Acquisition serveurs et PC bureau",
        status="validated",
        lines=[
            {"account_code": "2183", "tiers_id": None, "label": "Serveurs et postes informatiques", "debit": 300000.00, "credit": 0.0},
            {"account_code": "44562", "tiers_id": None, "label": "TVA déductible sur immo 19%", "debit": 57000.00, "credit": 0.0},
            {"account_code": "404", "tiers_id": f2, "label": "SPA Équipements Bureau", "debit": 0.0, "credit": 357000.00},
        ],
    )

    # 3. Payment of Asset Supplier via Bank
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["BQ"],
        entry_date="2026-01-20",
        reference="CHQ-8801",
        description="Règlement facture FA-2026-014",
        status="validated",
        lines=[
            {"account_code": "404", "tiers_id": f2, "label": "Règlement SPA Équipements Bureau", "debit": 357000.00, "credit": 0.0},
            {"account_code": "512", "tiers_id": None, "label": "Chèque BNA n°8801", "debit": 0.0, "credit": 357000.00},
        ],
    )

    # 4. Merchandise Purchase (380 -> 300/600 simplified for perpetual/demo, let's record 380 + 44566 / 401 and stock entry 300 / 380)
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["AC"],
        entry_date="2026-02-05",
        reference="FA-TG-102",
        description="Achat marchandises informatiques",
        status="validated",
        lines=[
            {"account_code": "380", "tiers_id": None, "label": "Achat lots ordinateurs portables", "debit": 400000.00, "credit": 0.0},
            {"account_code": "44566", "tiers_id": None, "label": "TVA déductible 19%", "debit": 76000.00, "credit": 0.0},
            {"account_code": "401", "tiers_id": f1, "label": "EURL TechnoGross Algérie", "debit": 0.0, "credit": 476000.00},
        ],
    )
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["OD"],
        entry_date="2026-02-05",
        reference="BS-001",
        description="Entrée en stock marchandises FA-TG-102",
        status="validated",
        lines=[
            {"account_code": "300", "tiers_id": None, "label": "Mise en stock", "debit": 400000.00, "credit": 0.0},
            {"account_code": "380", "tiers_id": None, "label": "Solde compte achats stockés", "debit": 0.0, "credit": 400000.00},
        ],
    )

    # 5. Rent & Telecom Expenses (Feb 2026)
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["AC"],
        entry_date="2026-02-12",
        reference="FT-ALGTEL-02",
        description="Facture Internet & Électricité",
        status="validated",
        lines=[
            {"account_code": "626", "tiers_id": None, "label": "Frais télécommunications Fibre", "debit": 12000.00, "credit": 0.0},
            {"account_code": "607", "tiers_id": None, "label": "Électricité & Gaz", "debit": 18000.00, "credit": 0.0},
            {"account_code": "44566", "tiers_id": None, "label": "TVA déductible 19%", "debit": 5700.00, "credit": 0.0},
            {"account_code": "401", "tiers_id": f3, "label": "SONELGAZ / Algérie Télécom", "debit": 0.0, "credit": 35700.00},
        ],
    )

    # 6. Merchandise Sale (VT) + Cost of Goods Sold (600 / 300)
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["VT"],
        entry_date="2026-02-18",
        reference="FV-2026-001",
        description="Vente matériel informatique SARL Atlas",
        status="validated",
        lines=[
            {"account_code": "411", "tiers_id": c1, "label": "SARL Atlas Distribution", "debit": 833000.00, "credit": 0.0},
            {"account_code": "700", "tiers_id": None, "label": "Ventes de marchandises HT", "debit": 0.0, "credit": 700000.00},
            {"account_code": "4457", "tiers_id": None, "label": "TVA collectée 19%", "debit": 0.0, "credit": 133000.00},
        ],
    )
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["OD"],
        entry_date="2026-02-18",
        reference="SORTIE-001",
        description="Sortie stock marchandises vendues FV-2026-001",
        status="validated",
        lines=[
            {"account_code": "600", "tiers_id": None, "label": "Coût d'achat marchandises vendues", "debit": 480000.00, "credit": 0.0},
            {"account_code": "300", "tiers_id": None, "label": "Sortie stock", "debit": 0.0, "credit": 480000.00},
        ],
    )

    # 7. Customer Payment by Bank + Service Sale in March
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["BQ"],
        entry_date="2026-02-25",
        reference="VIR-ATLAS-01",
        description="Encaissement client SARL Atlas",
        status="validated",
        lines=[
            {"account_code": "512", "tiers_id": None, "label": "Virement reçu BNA", "debit": 833000.00, "credit": 0.0},
            {"account_code": "411", "tiers_id": c1, "label": "Règlement FV-2026-001", "debit": 0.0, "credit": 833000.00},
        ],
    )
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["VT"],
        entry_date="2026-03-10",
        reference="FV-2026-002",
        description="Prestation installation réseau SPA Numidia",
        status="validated",
        lines=[
            {"account_code": "411", "tiers_id": c2, "label": "SPA Numidia Services", "debit": 297500.00, "credit": 0.0},
            {"account_code": "706", "tiers_id": None, "label": "Prestations de services HT", "debit": 0.0, "credit": 250000.00},
            {"account_code": "4457", "tiers_id": None, "label": "TVA collectée 19%", "debit": 0.0, "credit": 47500.00},
        ],
    )

    # 8. Payroll (PA) for March 2026 + Bank Charges
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["PA"],
        entry_date="2026-03-28",
        reference="PAIE-03-2026",
        description="Comptabilisation paie Mars 2026",
        status="validated",
        lines=[
            {"account_code": "631", "tiers_id": None, "label": "Salaires bruts Mars 2026", "debit": 180000.00, "credit": 0.0},
            {"account_code": "635", "tiers_id": None, "label": "Charges patronales CNAS 26%", "debit": 46800.00, "credit": 0.0},
            {"account_code": "431", "tiers_id": None, "label": "CNAS retenue 9% + part patronale 26%", "debit": 0.0, "credit": 63000.00},
            {"account_code": "442", "tiers_id": None, "label": "IRG sur salaires", "debit": 0.0, "credit": 18500.00},
            {"account_code": "421", "tiers_id": None, "label": "Salaires nets à payer", "debit": 0.0, "credit": 145300.00},
        ],
    )
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["BQ"],
        entry_date="2026-03-31",
        reference="AGIOS-03",
        description="Frais de tenue de compte BNA",
        status="validated",
        lines=[
            {"account_code": "627", "tiers_id": None, "label": "Commissions bancaires", "debit": 2500.00, "credit": 0.0},
            {"account_code": "512", "tiers_id": None, "label": "Prélèvement BNA", "debit": 0.0, "credit": 2500.00},
        ],
    )
    # 9. Petty cash office supplies
    db.save_entry(
        company_id=company_id,
        fiscal_year_id=fy_id,
        journal_id=journals["CA"],
        entry_date="2026-03-18",
        reference="PC-012",
        description="Fournitures de bureau en espèces",
        status="validated",
        lines=[
            {"account_code": "602", "tiers_id": None, "label": "Papeterie et consommables", "debit": 8500.00, "credit": 0.0},
            {"account_code": "530", "tiers_id": None, "label": "Paiement Caisse", "debit": 0.0, "credit": 8500.00},
        ],
    )

    return company_id, fy_id
