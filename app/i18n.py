"""Trilingual internationalization (Arabic, French, English) and formatting helpers."""

from __future__ import annotations

from decimal import Decimal

LANGUAGES = {
    "ar": "العربية",
    "fr": "Français",
    "en": "English",
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "app_title": {
        "ar": "محاسب برو — النظام المحاسبي المالي (SCF)",
        "fr": "ComptaSCF Pro — Comptabilité Générale (SCF)",
        "en": "ComptaSCF Pro — General Accounting (SCF)",
    },
    "subtitle": {
        "ar": "برنامج محاسبة مكتبي متكامل",
        "fr": "Logiciel de comptabilité générale",
        "en": "Desktop General Accounting Suite",
    },
    # Whole-database backup and recovery
    "bk_backup": {
        "ar": "النسخ الاحتياطي والاستعادة",
        "fr": "Sauvegarde et restauration",
        "en": "Backup && Restore",
    },
    "bk_action": {"ar": "العملية", "fr": "Opération", "en": "Operation"},
    "bk_pending": {
        "ar": "أكمل التعديلات المعلقة قبل الاستعادة.",
        "fr": "Terminez les modifications en cours avant de restaurer.",
        "en": "Finish pending edits before restoring.",
    },
    "bk_restored": {
        "ar": "تمت استعادة قاعدة البيانات والتحقق منها.",
        "fr": "Base restaurée et vérifiée.",
        "en": "Database restored and verified.",
    },
    "bk_last": {
        "ar": "آخر نسخة تلقائية ناجحة",
        "fr": "Dernière sauvegarde automatique réussie",
        "en": "Last successful automatic backup",
    },
    "bk_scope": {
        "ar": "تشمل النسخة جميع الشركات والسنوات وسجل التدقيق. احتفظ بملفَي ‎.bak و‎.json معًا.",
        "fr": "Chaque sauvegarde inclut tous les dossiers, exercices et événements d’audit. Conservez les fichiers .bak et .json ensemble.",
        "en": "Backups include all companies, years and audit history. Keep the .bak and .json files together.",
    },
    "bk_create": {
        "ar": "إنشاء نسخة…",
        "fr": "Créer une sauvegarde…",
        "en": "Create backup…",
    },
    "bk_verify": {
        "ar": "فحص نسخة…",
        "fr": "Vérifier une sauvegarde…",
        "en": "Verify backup…",
    },
    "bk_integrity": {
        "ar": "فحص القاعدة الحالية",
        "fr": "Vérifier la base active",
        "en": "Check live database",
    },
    "bk_restore": {
        "ar": "استعادة…",
        "fr": "Restaurer…",
        "en": "Restore…",
    },
    "bk_daily": {
        "ar": "يوميًا أثناء تشغيل التطبيق",
        "fr": "Chaque jour si ouvert",
        "en": "Daily while open",
    },
    "bk_keep": {
        "ar": "عدد النسخ المحفوظة",
        "fr": "Copies à conserver",
        "en": "Copies to keep",
    },
    "bk_folder": {
        "ar": "المجلد…",
        "fr": "Dossier…",
        "en": "Folder…",
    },
    "bk_history": {
        "ar": "سجل العمليات",
        "fr": "Historique des opérations",
        "en": "Operation history",
    },
    "bk_manual": {
        "ar": "يدوي",
        "fr": "Manuelle",
        "en": "Manual",
    },
    "bk_automatic": {
        "ar": "تلقائي",
        "fr": "Automatique",
        "en": "Automatic",
    },
    "bk_pre-restore": {
        "ar": "قبل الاستعادة",
        "fr": "Avant restauration",
        "en": "Before restore",
    },
    "bk_rollback": {
        "ar": "استرجاع",
        "fr": "Récupération",
        "en": "Recovery",
    },
    "bk_retention": {
        "ar": "الاحتفاظ",
        "fr": "Conservation",
        "en": "Retention",
    },
    "bk_removed": {
        "ar": "حُذفت",
        "fr": "Supprimée",
        "en": "Removed",
    },
    "bk_verified": {
        "ar": "تم التحقق",
        "fr": "Vérifiée",
        "en": "Verified",
    },
    "bk_failed": {
        "ar": "فشل",
        "fr": "Échec",
        "en": "Failed",
    },
    "bk_size": {
        "ar": "بايت",
        "fr": "Octets",
        "en": "Bytes",
    },
    "bk_schema": {
        "ar": "المخطط",
        "fr": "Schéma",
        "en": "Schema",
    },
    "bk_path": {
        "ar": "الملف",
        "fr": "Fichier",
        "en": "File",
    },
    "bk_progress": {
        "ar": "العملية جارية… اترك التطبيق مفتوحًا.",
        "fr": "Opération en cours… Laissez l’application ouverte.",
        "en": "Working… Please leave the application open.",
    },
    "bk_warning": {
        "ar": "هل تريد استبدال قاعدة البيانات بالكامل لكل الشركات والسنوات؟ قد تغيب القيود وأحداث التدقيق الأحدث. سيتم الاحتفاظ بنسخة من القاعدة الحالية بعد التحقق منها. أغلق التطبيقات الأخرى أولًا. سيُغلق التطبيق لإعادة تشغيله.",
        "fr": "Remplacer toute la base de tous les dossiers et exercices ? Des écritures et événements d’audit récents peuvent disparaître. Une sauvegarde vérifiée de la base actuelle sera conservée. Fermez les autres clients. L’application se fermera pour redémarrage.",
        "en": "Replace the complete database for all companies and years? Newer records and audit events may be absent. A verified pre-restore backup will be retained. Close other clients first. The application will close for restart.",
    },
    "bk_restart": {
        "ar": "أعد تشغيل التطبيق. عند الحاجة إلى الاسترجاع، راجع BACKUP_RESTORE.md.",
        "fr": "Relancez l’application. Si une récupération est nécessaire, consultez BACKUP_RESTORE.md.",
        "en": "Restart the application. If recovery is required, follow BACKUP_RESTORE.md.",
    },
    "bk_help": {
        "ar": "تحقق من ملفَي النسخة وصلاحيات المجلد والمساحة المتاحة والاتصالات المفتوحة.",
        "fr": "Vérifiez les deux fichiers, les droits du dossier, l’espace libre et les clients ouverts.",
        "en": "Check the backup pair, folder permissions, free space and open clients.",
    },
    "bk_legacy": {
        "ar": "قم بترحيل نسخة معزولة فقط وأنشئ نسخة احتياطية جديدة بالإصدار السابع.",
        "fr": "Migrez uniquement une copie isolée et créez une sauvegarde v7.",
        "en": "Migrate only an isolated copy and create a new v7 backup.",
    },
    "bk_saved": {
        "ar": "حُفظت إعدادات النسخ الاحتياطي.",
        "fr": "Préférences enregistrées.",
        "en": "Backup preferences saved.",
    },
    # Navigation
    "nav_dashboard": {"ar": "لوحة التحكم", "fr": "Tableau de bord", "en": "Dashboard"},
    "nav_dossiers": {"ar": "الملفات والسنوات", "fr": "Dossiers & Exercices", "en": "Companies & Years"},
    "nav_accounts": {"ar": "المخطط المحاسبي", "fr": "Plan Comptable", "en": "Chart of Accounts"},
    "nav_tiers": {"ar": "المتعاملون (الزبائن/الموردون)", "fr": "Tiers & Auxiliaires", "en": "Third Parties (AR/AP)"},
    "nav_entries": {"ar": "إدخال القيود", "fr": "Saisie d'écritures", "en": "Journal Entries"},
    "nav_journals": {"ar": "اليوميات", "fr": "Journaux", "en": "Journals"},
    "nav_ledger": {"ar": "دفتر الأستاذ", "fr": "Grand Livre", "en": "General Ledger"},
    "nav_balance": {"ar": "ميزان المراجعة", "fr": "Balance Générale", "en": "Trial Balance"},
    "nav_bilan": {"ar": "الميزانية (Bilan)", "fr": "Bilan (Actif/Passif)", "en": "Balance Sheet"},
    "nav_tcr": {"ar": "حساب النتائج (TCR)", "fr": "Compte de Résultats (TCR)", "en": "Income Statement (TCR)"},
    "nav_g50": {"ar": "التصريح الجبائي G50", "fr": "Déclaration G50 / TVA", "en": "Tax Return G50 / VAT"},
    "nav_audit": {"ar": "سجل التدقيق", "fr": "Journal d’audit", "en": "Audit history"},
    "audit_event": {"ar": "الحدث", "fr": "Événement", "en": "Event"},
    "audit_id": {"ar": "معرّف السجل", "fr": "ID de l’objet", "en": "Entity ID"},
    "audit_operation": {"ar": "معرّف العملية", "fr": "ID de l’opération", "en": "Operation ID"},
    "audit_start": {"ar": "بداية التدقيق", "fr": "Début du suivi", "en": "History since"},
    "audit_time": {"ar": "الوقت (UTC)", "fr": "Date et heure (UTC)", "en": "Time (UTC)"},
    "audit_before": {"ar": "قبل", "fr": "Avant", "en": "Before"},
    "audit_after": {"ar": "بعد", "fr": "Après", "en": "After"},
    "audit_older": {"ar": "الأقدم", "fr": "Plus anciens", "en": "Older"},
    "audit_newer": {"ar": "الأحدث", "fr": "Plus récents", "en": "Newer"},
    "audit_invalid": {"ar": "تحقق من التواريخ والمعرّف.", "fr": "Vérifiez les dates et l’identifiant.", "en": "Check the dates and entity ID."},
    "audit_company": {"ar": "المؤسسة", "fr": "Société", "en": "Company"},
    "audit_fiscal_year": {"ar": "السنة المالية", "fr": "Exercice", "en": "Fiscal year"},
    "audit_account": {"ar": "الحساب", "fr": "Compte", "en": "Account"},
    "audit_reversed": {"ar": "عُكس", "fr": "Contre-passée", "en": "Reversed"},
    "reverse_entry": {"ar": "عكس القيد", "fr": "Contre-passer", "en": "Reverse entry"},
    "reversal_date": {"ar": "تاريخ العكس", "fr": "Date de contre-passation", "en": "Reversal date"},
    "reversal_reason": {"ar": "سبب العكس", "fr": "Motif de contre-passation", "en": "Reason for reversal"},
    "reversal_confirm": {
        "ar": "سيبقى القيد الأصلي دون تغيير. سيُنشأ قيد معتمد جديد يعكس جميع سطور القيد الأصلي.",
        "fr": "L’écriture originale restera inchangée. Une nouvelle écriture validée inversera toutes ses lignes.",
        "en": "The original entry will remain unchanged. A new validated entry will reverse every line.",
    },
    "reversal_created": {
        "ar": "تم اعتماد قيد العكس {number}.",
        "fr": "Contre-passation {number} validée.",
        "en": "Reversal {number} validated.",
    },
    "reversed_by": {
        "ar": "عُكس هذا القيد · عرض {number}",
        "fr": "Écriture déjà contre-passée · Voir {number}",
        "en": "Already reversed · View {number}",
    },
    "reversal_of": {
        "ar": "قيد عكسي · عرض الأصل {number}",
        "fr": "Contre-passation · Voir l’original {number}",
        "en": "Reversal · View original {number}",
    },
    "err_reversal_invalid": {
        "ar": "لا يمكن عكس هذا القيد. تحقق من القيد والسنة المالية وأي عكس سابق.",
        "fr": "Contre-passation impossible. Vérifiez l’écriture, l’exercice et les contre-passations existantes.",
        "en": "Cannot reverse this entry. Check the entry, fiscal year and any previous reversal.",
    },
    "err_reversal_date": {
        "ar": "اختر تاريخًا من تاريخ القيد الأصلي إلى نهاية السنة المالية.",
        "fr": "Choisissez une date entre celle de l’écriture et la fin de l’exercice.",
        "en": "Choose a date from the original entry date through the end of the fiscal year.",
    },
    "err_reversal_reason": {
        "ar": "أدخل سبب العكس بحروف أو أرقام.",
        "fr": "Indiquez un motif contenant des lettres ou des chiffres.",
        "en": "Enter a reason containing letters or numbers.",
    },
    "audit_journal": {"ar": "اليومية", "fr": "Journal", "en": "Journal"},
    "audit_third_party": {"ar": "المتعامل", "fr": "Tiers", "en": "Third party"},
    "audit_entry": {"ar": "القيد", "fr": "Écriture", "en": "Entry"},
    "audit_entry_line": {"ar": "سطر القيد", "fr": "Ligne d’écriture", "en": "Entry line"},
    "audit_created": {"ar": "إنشاء", "fr": "Création", "en": "Created"},
    "audit_updated": {"ar": "تعديل", "fr": "Modification", "en": "Updated"},
    "audit_deleted": {"ar": "حذف", "fr": "Suppression", "en": "Deleted"},
    "audit_closed": {"ar": "إغلاق", "fr": "Clôture", "en": "Closed"},
    "audit_reopened": {"ar": "إعادة فتح", "fr": "Réouverture", "en": "Reopened"},
    "audit_validated": {"ar": "ترحيل", "fr": "Validation", "en": "Posted"},
    # Common actions
    "language": {"ar": "اللغة", "fr": "Langue", "en": "Language"},
    "theme_dark": {"ar": "الوضع الداكن", "fr": "Mode sombre", "en": "Dark Mode"},
    "theme_light": {"ar": "الوضع الفاتح", "fr": "Mode clair", "en": "Light Mode"},
    "sec_general": {"ar": "عام", "fr": "GÉNÉRAL", "en": "GENERAL"},
    "sec_accounting": {"ar": "المحاسبة والقيود", "fr": "COMPTABILITÉ", "en": "ACCOUNTING"},
    "sec_reports": {"ar": "التقارير والقوائم", "fr": "ÉTATS & RAPPORTS", "en": "REPORTS & STATEMENTS"},
    "chart_perf": {"ar": "الأداء المالي (المداخيل / المصاريف / النتيجة)", "fr": "Performance Financière (Produits / Charges / Résultat)", "en": "Financial Performance (Revenue / Expenses / Net)"},
    "chart_classes": {"ar": "توزيع الأرصدة حسب الأصناف (1-7)", "fr": "Répartition par Classe SCF (1-7)", "en": "SCF Class Breakdown (1-7)"},
    "active_dossier": {"ar": "الملف النشط", "fr": "Dossier actif", "en": "Active Company"},
    "active_year": {"ar": "السنة المالية", "fr": "Exercice", "en": "Fiscal Year"},
    "search": {"ar": "بحث...", "fr": "Rechercher...", "en": "Search..."},
    "add": {"ar": "إضافة", "fr": "Ajouter", "en": "Add"},
    "new": {"ar": "جديد", "fr": "Nouveau", "en": "New"},
    "edit": {"ar": "تعديل", "fr": "Modifier", "en": "Edit"},
    "save": {"ar": "حفظ", "fr": "Enregistrer", "en": "Save"},
    "delete": {"ar": "حذف", "fr": "Supprimer", "en": "Delete"},
    "cancel": {"ar": "إلغاء", "fr": "Annuler", "en": "Cancel"},
    "refresh": {"ar": "تحديث", "fr": "Actualiser", "en": "Refresh"},
    "filter": {"ar": "تصفية", "fr": "Filtrer", "en": "Filter"},
    "export_pdf": {"ar": "تصدير PDF", "fr": "Exporter PDF", "en": "Export PDF"},
    "export_excel": {"ar": "تصدير Excel", "fr": "Exporter Excel", "en": "Export Excel"},
    "parent_code": {"ar": "الحساب الأب", "fr": "Compte parent", "en": "Parent account"},
    "excel_row": {"ar": "السطر", "fr": "Ligne", "en": "Row"},
    "excel_structure": {"ar": "استخدم ورقة Excel واحدة دون خلايا مدمجة", "fr": "Utilisez une seule feuille Excel sans cellules fusionnées", "en": "Expected one valid Excel worksheet without merged cells"},
    "excel_formula": {"ar": "استبدل الصيغ والأخطاء بقيم ثابتة", "fr": "Remplacez les formules et erreurs par des valeurs fixes", "en": "Replace formula or error cells with literal values"},
    "excel_empty": {"ar": "لا توجد بيانات للاستيراد", "fr": "Aucune donnée à importer", "en": "No data rows to import"},
    "excel_column": {"ar": "عمود مجهول أو مكرر أو بدون عنوان", "fr": "Colonne inconnue, répétée ou sans titre", "en": "Unknown, duplicate or unnamed column"},
    "excel_missing": {"ar": "عمود أو حقل مطلوب", "fr": "Colonne ou valeur obligatoire manquante", "en": "Missing required column or value"},
    "excel_invalid": {"ar": "قيمة غير صالحة", "fr": "Valeur incorrecte", "en": "Invalid value"},
    "excel_date": {"ar": "تاريخ غير صالح، استخدم YYYY-MM-DD", "fr": "Date invalide, utilisez AAAA-MM-JJ", "en": "Invalid calendar date, use YYYY-MM-DD"},
    "excel_group": {"ar": "تجميع غير واضح، استخدم voucher_id مستقلا لكل قيد ووحّد بياناته", "fr": "Regroupement ambigu, utilisez un voucher_id distinct par pièce et des en-têtes cohérents", "en": "Ambiguous voucher grouping. Use a distinct voucher_id per voucher and consistent headers"},
    "excel_amount": {"ar": "تحقق من المبلغ وحدوده ودقة السنتيم", "fr": "Vérifiez le montant, la limite et la précision au centime", "en": "Check debit/credit amount, range and centime precision"},
    "excel_side": {"ar": "يجب أن يكون أحد المبلغين فقط موجبا", "fr": "Un seul montant positif par ligne, débit ou crédit", "en": "Enter exactly one positive debit or credit per line"},
    "excel_balance": {"ar": "قيد غير متوازن", "fr": "Pièce déséquilibrée", "en": "Unbalanced voucher"},
    "excel_scope": {"ar": "تحقق من المؤسسة والسنة المالية", "fr": "Vérifiez la société et l’exercice", "en": "Invalid company or fiscal year"},
    "excel_pending": {"ar": "توجد عملية معلّقة", "fr": "Transaction en cours", "en": "Pending transaction"},
    "excel_changed": {"ar": "تغير الملف أو البيانات، أعد المعاينة", "fr": "Fichier ou données modifiés, actualisez l’aperçu", "en": "File or records changed. Review a new preview"},
    "excel_failed": {"ar": "فشل الاستيراد ولم يُحفظ أي سجل", "fr": "Import échoué, aucun enregistrement sauvegardé", "en": "Import failed. No records committed"},
    "excel_history": {"ar": "تعذر التحقق من سجل الاستيراد", "fr": "Historique d’import incohérent", "en": "Unable to verify import history"},
    "excel_repeat": {"ar": "سبق استيراد هذا الملف لهذه المؤسسة والسنة", "fr": "Ce fichier a déjà été importé pour cette société et cet exercice", "en": "Duplicate file already imported for this company and fiscal year"},
    "excel_journal": {"ar": "يومية مجهولة أو غير محددة", "fr": "Journal inconnu ou ambigu", "en": "Unknown or ambiguous journal"},
    "excel_tiers": {"ar": "متعامل مجهول أو غير محدد", "fr": "Tiers inconnu ou ambigu", "en": "Unknown or ambiguous third party"},
    "excel_duplicate": {"ar": "قيد مكرر في الملف أو في استيراد سابق", "fr": "Pièce en double dans ce fichier ou un import précédent", "en": "Duplicate voucher within file or previous import"},
    "excel_conflict": {"ar": "تكرار محتمل، راجع القيد الموجود", "fr": "Doublon possible, vérifiez l’écriture existante", "en": "Possible duplicate. Review existing entry"},
    "excel_master_duplicate": {"ar": "رمز مكرر أو متعارض", "fr": "Code répété ou en conflit", "en": "Duplicate or conflicting code"},
    "excel_parent": {"ar": "حساب أب مجهول أو ارتباط دائري", "fr": "Compte parent inconnu ou référence circulaire", "en": "Missing or circular parent account"},
    "excel_voucher": {"ar": "القيد", "fr": "Pièce", "en": "Voucher"},
    "excel_counts": {"ar": "عدد القيود {count} · الأسطر {lines}", "fr": "Pièces {count} · Lignes {lines}", "en": "Vouchers {count} · Lines {lines}"},
    "excel_confirm": {"ar": "هل تريد استيراد جميع السجلات؟", "fr": "Importer tous les enregistrements ?", "en": "Import all records?"},
    "excel_updates": {"ar": "تحديثات", "fr": "Mises à jour", "en": "Updates"},
    "import_excel": {"ar": "استيراد من Excel", "fr": "Importer Excel", "en": "Import Excel"},
    "download_template": {"ar": "تنزيل نموذج Excel", "fr": "Télécharger Modèle", "en": "Download Template"},
    "choose_file": {"ar": "اختيار ملف Excel", "fr": "Choisir fichier Excel", "en": "Choose Excel File"},
    "preview": {"ar": "معاينة البيانات", "fr": "Aperçu des données", "en": "Data Preview"},
    "confirm_import": {"ar": "تأكيد الاستيراد", "fr": "Confirmer l'import", "en": "Confirm Import"},
    "import_success": {"ar": "تم الاستيراد بنجاح:", "fr": "Importé avec succès :", "en": "Imported successfully:"},
    "rows_loaded": {"ar": "عدد الأسطر المقروءة", "fr": "Lignes chargées", "en": "Rows loaded"},
    "default_journal": {"ar": "اليومية الافتراضية", "fr": "Journal par défaut", "en": "Default Journal"},
    "status_on_import": {"ar": "حالة القيود", "fr": "Statut à l'import", "en": "Import Status"},
    "close": {"ar": "إغلاق", "fr": "Fermer", "en": "Close"},
    "confirm": {"ar": "تأكيد", "fr": "Confirmer", "en": "Confirm"},
    "warning": {"ar": "تنبيه", "fr": "Avertissement", "en": "Warning"},
    "error": {"ar": "خطأ", "fr": "Erreur", "en": "Error"},
    "success": {"ar": "نجاح", "fr": "Succès", "en": "Success"},
    "info": {"ar": "معلومة", "fr": "Information", "en": "Information"},
    "yes": {"ar": "نعم", "fr": "Oui", "en": "Yes"},
    "no": {"ar": "لا", "fr": "Non", "en": "No"},
    "all": {"ar": "الكل", "fr": "Tous", "en": "All"},
    "status": {"ar": "الحالة", "fr": "Statut", "en": "Status"},
    "actions": {"ar": "إجراءات", "fr": "Actions", "en": "Actions"},
    "currency_unit": {"ar": "دج", "fr": "DA", "en": "DZD"},
    # Dashboard
    "kpi_total_actif": {"ar": "إجمالي الأصول", "fr": "Total Actif", "en": "Total Assets"},
    "kpi_revenue": {"ar": "رقم الأعمال (الصنف 7)", "fr": "Produits (Classe 7)", "en": "Revenue (Class 7)"},
    "kpi_expenses": {"ar": "الأعباء (الصنف 6)", "fr": "Charges (Classe 6)", "en": "Expenses (Class 6)"},
    "kpi_net_result": {"ar": "النتيجة الصافية", "fr": "Résultat Net", "en": "Net Income"},
    "kpi_treasury": {"ar": "الخزينة (البنك + الصندوق)", "fr": "Trésorerie (512+53)", "en": "Cash & Bank"},
    "kpi_entries_count": {"ar": "عدد القيود", "fr": "Écritures saisies", "en": "Journal Entries"},
    "recent_entries": {"ar": "آخر القيود المحاسبية", "fr": "Dernières écritures", "en": "Recent Journal Entries"},
    "quick_actions": {"ar": "اختصارات سريعة", "fr": "Actions rapides", "en": "Quick Actions"},
    "class_summary": {"ar": "ملخص الأصناف المحاسبية", "fr": "Synthèse par classe", "en": "Summary by Class"},
    # Dossiers & Fiscal Years
    "companies": {"ar": "ملفات المؤسسات", "fr": "Dossiers Entreprises", "en": "Companies"},
    "fiscal_years": {"ar": "السنوات المالية", "fr": "Exercices Comptables", "en": "Fiscal Years"},
    "company_code": {"ar": "الرمز", "fr": "Code", "en": "Code"},
    "company_name": {"ar": "اسم المؤسسة", "fr": "Raison sociale", "en": "Company Name"},
    "nif": {"ar": "الرقم الجبائي (NIF)", "fr": "NIF", "en": "Tax ID (NIF)"},
    "nis": {"ar": "رقم الإحصاء (NIS)", "fr": "NIS", "en": "Stat ID (NIS)"},
    "rc": {"ar": "السجل التجاري (RC)", "fr": "Registre Commerce", "en": "Trade Reg (RC)"},
    "ai": {"ar": "مادة الضريبة (AI)", "fr": "Article Imposition", "en": "Tax Article (AI)"},
    "address": {"ar": "العنوان", "fr": "Adresse", "en": "Address"},
    "activity": {"ar": "النشاط", "fr": "Activité", "en": "Business Activity"},
    "currency": {"ar": "العملة", "fr": "Devise", "en": "Currency"},
    "year_label": {"ar": "السنة", "fr": "Exercice", "en": "Year"},
    "start_date": {"ar": "تاريخ البداية", "fr": "Date début", "en": "Start Date"},
    "end_date": {"ar": "تاريخ النهاية", "fr": "Date fin", "en": "End Date"},
    "closed": {"ar": "مغلقة", "fr": "Clôturé", "en": "Closed"},
    "open": {"ar": "مفتوحة", "fr": "Ouvert", "en": "Open"},
    "activate_dossier": {"ar": "تفعيل الملف والسنة", "fr": "Activer ce dossier", "en": "Set Active"},
    "close_year": {"ar": "إغلاق السنة وترحيل الأرصدة", "fr": "Clôturer & Générer À-nouveaux", "en": "Close Year & Roll Over"},
    "bk_pre-closing": {
        "ar": "نسخة قبل الإغلاق",
        "fr": "Avant clôture",
        "en": "Pre-closing backup",
    },
    "close_year_confirm": {
        "ar": "سيتم قفل السنة نهائيًا بعد حفظ نسخة احتياطية محمية والتحقق منها. ستُرحّل أرصدة الأصناف 1–5 والنتيجة (120/129) دون توزيعها. هل تريد المتابعة؟",
        "fr": "Une sauvegarde protégée et vérifiée est obligatoire. L’exercice sera verrouillé définitivement. Les soldes des classes 1 à 5 et le résultat (120/129) seront reportés sans affectation. Continuer ?",
        "en": "A verified, protected backup is required. This will permanently lock the year and carry classes 1–5 and the result (120/129) forward without allocation. Continue?",
    },
    "close_summary": {
        "ar": "قيود الافتتاح {count} · الأسطر {lines}\nالمدين = الدائن = {amount} دج",
        "fr": "Écritures AN {count} · Lignes {lines}\nDébit = crédit = {amount} DZD",
        "en": "Opening entries {count} · Lines {lines}\nDebit = credit = {amount} DZD",
    },
    "close_done": {
        "ar": "أُغلقت سنة {source} وطُوبقت أرصدة الحسابات والمتعاملين لسنة {next}.",
        "fr": "Exercice {source} clôturé. Soldes des comptes et des tiers rapprochés pour {next}.",
        "en": "Year {source} closed. Account and third-party balances reconciled for {next}.",
    },
    "close_refresh": {
        "ar": "تعذّر تحديث العرض. أعد فتح الملف.",
        "fr": "Actualisation impossible. Rouvrez le dossier.",
        "en": "Refresh failed. Reopen the company.",
    },
    "err_context": {
        "ar": "السياق المحاسبي غير صالح أو تغيّر. تحقق من المؤسسة والسنة المالية والسجل المحدد.",
        "fr": "Contexte comptable invalide ou modifié. Vérifiez le dossier, l’exercice et la sélection.",
        "en": "Invalid or changed accounting context. Check the company, fiscal year and selected record.",
    },
    "no_year": {
        "ar": "لا توجد سنة مالية. أضف سنة من شاشة المؤسسات.",
        "fr": "Aucun exercice. Ajoutez un exercice dans les dossiers.",
        "en": "No fiscal year. Add one in Dossiers.",
    },
    "close_scope": {
        "ar": "تحقق من المؤسسة والسنة المحددة.",
        "fr": "Vérifiez le dossier et l’exercice sélectionnés.",
        "en": "Check the selected company and fiscal year.",
    },
    "close_dates": {
        "ar": "تحقق من تواريخ السنة {detail}.",
        "fr": "Vérifiez les dates de l’exercice {detail}.",
        "en": "Check fiscal year dates for {detail}.",
    },
    "close_overlap": {
        "ar": "توجد سنة مكررة أو متداخلة. راجع {detail}.",
        "fr": "Exercice existant ou chevauchement. Vérifiez {detail}.",
        "en": "Existing or overlapping fiscal year. Review {detail}.",
    },
    "close_drafts": {
        "ar": "راجع المسودات قبل الإغلاق. عددها {detail}.",
        "fr": "Examinez les brouillons avant clôture ({detail}).",
        "en": "Review the remaining draft entries before closing ({detail}).",
    },
    "close_entry": {
        "ar": "راجع تاريخ القيد {detail} ويوميته وتوازنه.",
        "fr": "Vérifiez la date, le journal et l’équilibre de l’écriture {detail}.",
        "en": "Check the date, journal, lines and totals of entry {detail}.",
    },
    "close_account": {
        "ar": "راجع تفعيل الحساب {detail} وتصنيفه وطبيعته.",
        "fr": "Vérifiez l’activation, la classe et le sens du compte {detail}.",
        "en": "Check the active detail account, class and normal side for {detail}.",
    },
    "close_party": {
        "ar": "تحقق من الحساب والمتعامل داخل المؤسسة ({detail}).",
        "fr": "Vérifiez le compte et le tiers du dossier ({detail}).",
        "en": "Check the account and company’s third party ({detail}).",
    },
    "close_journal": {
        "ar": "تحقق من وجود يومية AN من نوع الافتتاح.",
        "fr": "Vérifiez la présence du journal AN de type ouverture.",
        "en": "Check that journal AN exists and has type opening.",
    },
    "close_pending": {
        "ar": "أكمل التعديلات واستخدم قاعدة بيانات محفوظة على القرص.",
        "fr": "Terminez les modifications et utilisez une base sur disque.",
        "en": "Finish pending edits and use a file database.",
    },
    "close_limit": {
        "ar": "يتجاوز قيد الافتتاح حد 64 بت بالسنتيم.",
        "fr": "L’écriture AN dépasse la limite de 64 bits en centimes.",
        "en": "The opening entry exceeds the 64-bit centime limit.",
    },
    "close_changed": {
        "ar": "تغيرت البيانات. أعد الفحص قبل الإغلاق.",
        "fr": "Données modifiées. Relancez le contrôle avant clôture.",
        "en": "Data changed. Repeat the closing review.",
    },
    "close_mismatch": {
        "ar": "فشلت مطابقة الأرصدة. راجع القيود.",
        "fr": "Échec du rapprochement. Vérifiez les écritures.",
        "en": "Reconciliation failed. Review the entries.",
    },
    "close_history": {
        "ar": "تعذّر تأكيد سجل التدقيق. راجع قاعدة البيانات.",
        "fr": "Historique incomplet. Vérifiez la base.",
        "en": "Could not confirm the audit history. Check the database.",
    },
    "close_backup": {
        "ar": "تعذّر التحقق من النسخة المحمية. راجع ملفاتها.",
        "fr": "Vérification de la sauvegarde protégée impossible. Vérifiez les fichiers.",
        "en": "Could not verify the protected backup. Check the backup files.",
    },
    "close_failed": {
        "ar": "تعذّر إغلاق السنة.",
        "fr": "Clôture impossible.",
        "en": "Could not close the fiscal year.",
    },
    "err_duplicate_opening": {
        "ar": "أرصدة الافتتاح المرحلة مقفلة.",
        "fr": "Les à-nouveaux reportés sont verrouillés.",
        "en": "The carried opening balances are locked.",
    },
    "seed_scf": {"ar": "تهيئة المخطط SCF", "fr": "Initialiser SCF", "en": "Seed SCF"},
    # Plan Comptable
    "account_code": {"ar": "رقم الحساب", "fr": "N° Compte", "en": "Account Code"},
    "label_ar": {"ar": "التسمية بالعربية", "fr": "Libellé (AR)", "en": "Label (AR)"},
    "label_fr": {"ar": "التسمية بالفرنسية", "fr": "Libellé (FR)", "en": "Label (FR)"},
    "label_en": {"ar": "التسمية بالإنجليزية", "fr": "Libellé (EN)", "en": "Label (EN)"},
    "account_class": {"ar": "الصنف", "fr": "Classe", "en": "Class"},
    "account_type": {"ar": "النوع", "fr": "Type", "en": "Type"},
    "detail": {"ar": "تفصيلي (قابل للقيد)", "fr": "Détail (imputable)", "en": "Detail (postable)"},
    "summary": {"ar": "تجميعي", "fr": "Collectif / Regroupement", "en": "Summary"},
    "normal_side": {"ar": "الطبيعة", "fr": "Sens normal", "en": "Normal Side"},
    "debit_side": {"ar": "مدين", "fr": "Débiteur", "en": "Debit"},
    "credit_side": {"ar": "دائن", "fr": "Créditeur", "en": "Credit"},
    "party_line": {
        "ar": "السطر {line} · الحساب {code} · {error}",
        "fr": "Ligne {line} · Compte {code} · {error}",
        "en": "Line {line} · Account {code} · {error}",
    },
    "err_party_required": {
        "ar": "هذا الحساب يتطلب اختيار متعامل.",
        "fr": "Tiers obligatoire. Sélectionnez un tiers pour ce compte.",
        "en": "A third party is required. Select one for this account.",
    },
    "err_party_owner": {
        "ar": "اختر متعاملاً صالحاً من هذه المؤسسة.",
        "fr": "Sélectionnez un tiers valide de ce dossier.",
        "en": "Select a valid third party from this company.",
    },
    "err_party_flag": {
        "ar": "يجب أن تكون قيمة إلزامية المتعامل 0 أو 1.",
        "fr": "L’indicateur de tiers obligatoire doit valoir 0 ou 1.",
        "en": "Set the third-party requirement to 0 or 1.",
    },
    "err_party_configuration": {
        "ar": "لا يمكن تغيير إلزامية المتعامل. راجع القيود التي تستخدم هذا الحساب.",
        "fr": "Modification du tiers obligatoire impossible. Vérifiez les écritures de ce compte.",
        "en": "Cannot change the third-party requirement. Review entries using this account.",
    },
    "close_missing_party": {
        "ar": "تعذّر الإقفال. راجع الأرصدة دون متعامل إلزامي في الحسابات {detail}.",
        "fr": "Clôture bloquée. Vérifiez les soldes sans tiers obligatoire des comptes {detail}.",
        "en": "Closing blocked. Review balances missing a required third party on accounts {detail}.",
    },
    "tiers_required": {"ar": "يتطلب متعامل", "fr": "Auxiliaire requis", "en": "Requires Third Party"},
    "all_classes": {"ar": "كل الأصناف (1-7)", "fr": "Toutes les classes (1-7)", "en": "All Classes (1-7)"},
    # Tiers
    "tiers_code": {"ar": "رمز المتعامل", "fr": "Code Tiers", "en": "Party Code"},
    "tiers_name": {"ar": "الاسم / المؤسسة", "fr": "Nom / Raison sociale", "en": "Name"},
    "tiers_type": {"ar": "النوع", "fr": "Catégorie", "en": "Type"},
    "client": {"ar": "زبون", "fr": "Client", "en": "Customer"},
    "supplier": {"ar": "مورد", "fr": "Fournisseur", "en": "Supplier"},
    "employee": {"ar": "أجير", "fr": "Salarié", "en": "Employee"},
    "other": {"ar": "آخر", "fr": "Autre", "en": "Other"},
    "phone": {"ar": "الهاتف", "fr": "Téléphone", "en": "Phone"},
    "linked_account": {"ar": "الحساب المرتبط", "fr": "Compte rattaché", "en": "Linked Account"},
    # Journals & Entries
    "journal": {"ar": "اليومية", "fr": "Journal", "en": "Journal"},
    "journal_code": {"ar": "رمز اليومية", "fr": "Code", "en": "Code"},
    "journal_type": {"ar": "نوع اليومية", "fr": "Type", "en": "Type"},
    "entry_number": {"ar": "رقم القيد", "fr": "N° Pièce", "en": "Entry No."},
    "entry_date": {"ar": "التاريخ", "fr": "Date", "en": "Date"},
    "reference": {"ar": "المرجع / الفاتورة", "fr": "Référence", "en": "Reference"},
    "description": {"ar": "البيان العام", "fr": "Libellé pièce", "en": "Description"},
    "line_label": {"ar": "البيان", "fr": "Libellé ligne", "en": "Line Memo"},
    "debit": {"ar": "مدين", "fr": "Débit", "en": "Debit"},
    "credit": {"ar": "دائن", "fr": "Crédit", "en": "Credit"},
    "balance": {"ar": "الرصيد", "fr": "Solde", "en": "Balance"},
    "difference": {"ar": "الفرق (التوازن)", "fr": "Écart", "en": "Difference"},
    "balanced": {"ar": "متوازن ✓", "fr": "Équilibré ✓", "en": "Balanced ✓"},
    "unbalanced": {"ar": "غير متوازن ✗", "fr": "Déséquilibré ✗", "en": "Out of Balance ✗"},
    "add_line": {"ar": "إضافة سطر", "fr": "Ajouter ligne", "en": "Add Line"},
    "remove_line": {"ar": "حذف سطر", "fr": "Supprimer ligne", "en": "Remove Line"},
    "auto_balance": {"ar": "موازنة تلقائية", "fr": "Équilibrer", "en": "Auto-Balance"},
    "save_draft": {"ar": "حفظ كمسودة", "fr": "Enregistrer Brouillard", "en": "Save Draft"},
    "save_validate": {"ar": "حفظ وترحيل", "fr": "Valider l'écriture", "en": "Post Entry"},
    "draft": {"ar": "مسودة", "fr": "Brouillard", "en": "Draft"},
    "validated": {"ar": "مرحّل", "fr": "Validé", "en": "Posted"},
    "new_entry": {"ar": "قيد جديد", "fr": "Nouvelle écriture", "en": "New Entry"},
    "duplicate_entry": {"ar": "تكرار القيد", "fr": "Dupliquer", "en": "Duplicate"},
    "validate_selected": {"ar": "ترحيل المحدد", "fr": "Valider", "en": "Post"},
    "entries_list": {"ar": "سجل القيود المحاسبية", "fr": "Liste des écritures", "en": "Journal Entries Register"},
    "tiers_col": {"ar": "المتعامل", "fr": "Tiers", "en": "Third Party"},
    # Grand Livre & Balance
    "from_account": {"ar": "من حساب", "fr": "Du compte", "en": "From Account"},
    "to_account": {"ar": "إلى حساب", "fr": "Au compte", "en": "To Account"},
    "from_date": {"ar": "من تاريخ", "fr": "Du", "en": "From"},
    "to_date": {"ar": "إلى تاريخ", "fr": "Au", "en": "To"},
    "hide_zero": {"ar": "إخفاء الحسابات الصفرية", "fr": "Masquer soldes nuls", "en": "Hide zero balances"},
    "opening_debit": {"ar": "رصيد أول مدة مدين", "fr": "Ouverture Débit", "en": "Opening Debit"},
    "opening_credit": {"ar": "رصيد أول مدة دائن", "fr": "Ouverture Crédit", "en": "Opening Credit"},
    "period_debit": {"ar": "حركة مدين", "fr": "Mouvement Débit", "en": "Period Debit"},
    "period_credit": {"ar": "حركة دائن", "fr": "Mouvement Crédit", "en": "Period Credit"},
    "closing_debit": {"ar": "رصيد ختامي مدين", "fr": "Solde Débiteur", "en": "Closing Debit"},
    "closing_credit": {"ar": "رصيد ختامي دائن", "fr": "Solde Créditeur", "en": "Closing Credit"},
    "running_balance": {"ar": "الرصيد التراكمي", "fr": "Solde progressif", "en": "Running Balance"},
    "totals": {"ar": "المجاميع", "fr": "Totaux", "en": "Totals"},
    # Bilan & TCR & G50
    "bilan_actif": {"ar": "الأصول (ACTIF)", "fr": "ACTIF", "en": "ASSETS (ACTIF)"},
    "bilan_passif": {"ar": "الخصوم (PASSIF)", "fr": "PASSIF", "en": "LIABILITIES & EQUITY (PASSIF)"},
    "gross_amount": {"ar": "المبلغ الإجمالي", "fr": "Brut", "en": "Gross"},
    "amort_prov": {"ar": "الاهتلاك والمؤونات", "fr": "Amort. & Prov.", "en": "Depr. & Prov."},
    "net_amount": {"ar": "الصافي", "fr": "Net", "en": "Net"},
    "rubrique": {"ar": "البيان / البند", "fr": "Rubrique", "en": "Line Item"},
    "amount": {"ar": "المبلغ", "fr": "Montant", "en": "Amount"},
    "tcr_title": {"ar": "جدول حسابات النتائج (TCR)", "fr": "Tableau des Comptes de Résultats (TCR)", "en": "Income Statement (TCR)"},
    "g50_month": {"ar": "الشهر", "fr": "Mois", "en": "Month"},
    "g50_tva_collected": {"ar": "TVA محصلة (4457)", "fr": "TVA Collectée (4457)", "en": "VAT Collected (4457)"},
    "g50_tva_ded_immo": {"ar": "TVA مسترجعة تثبيتات (44562)", "fr": "TVA Déductible Immo (44562)", "en": "VAT Deductible Assets (44562)"},
    "g50_tva_ded_goods": {"ar": "TVA مسترجعة سلع وخدمات (44566)", "fr": "TVA Déductible Biens/Serv (44566)", "en": "VAT Deductible Goods/Serv (44566)"},
    "g50_tva_precompte": {"ar": "رصيد TVA الوارد", "fr": "Crédit TVA entrant", "en": "Incoming VAT credit"},
    "g50_tva_net": {"ar": "TVA واجبة الدفع", "fr": "TVA à payer", "en": "VAT payable"},
    "g50_tva_credit_out": {"ar": "رصيد TVA المرحّل", "fr": "Crédit TVA à reporter", "en": "Closing VAT credit"},
    "g50_irg_salaires": {"ar": "ضريبة الرواتب IRG (442)", "fr": "IRG Salaires (442)", "en": "Payroll Tax IRG (442)"},
    "g50_ibs": {"ar": "أقساط IBS / الضرائب (444)", "fr": "IBS / Impôts résultats (444)", "en": "Corporate Tax IBS (444)"},
    "g50_tap_other": {"ar": "ضرائب ورسوم أخرى (447)", "fr": "Autres impôts & taxes (447)", "en": "Other Taxes (447)"},
    "g50_total_due": {"ar": "المبلغ الإجمالي للتصريح G50", "fr": "Total à décaisser G50", "en": "Total Due G50"},
    "full_year": {"ar": "كامل السنة", "fr": "Année complète", "en": "Full Year"},
    # Errors & Validations
    "err_unbalanced": {
        "ar": "القيد غير متوازن! يجب أن يتساوى مجموع المدين مع مجموع الدائن.",
        "fr": "L'écriture est déséquilibrée ! Total Débit doit égaler Total Crédit.",
        "en": "Entry is out of balance! Total Debit must equal Total Credit.",
    },
    "err_min_lines": {
        "ar": "يجب أن يحتوي القيد على سطرين على الأقل بمبالغ غير صفرية.",
        "fr": "L'écriture doit contenir au moins deux lignes non nulles.",
        "en": "Entry must contain at least two non-zero lines.",
    },
    "err_validated_readonly": {
        "ar": "القيد المعتمد للقراءة فقط. لا يمكن تعديله أو حذفه.",
        "fr": "Écriture validée en lecture seule. Modification et suppression impossibles.",
        "en": "Validated entries are read-only. You cannot edit or delete them.",
    },
    "err_invalid_posting": {
        "ar": "تعذّر اعتماد القيد. راجع الحسابات والمتعاملين ومبالغ السطور والمجاميع.",
        "fr": "Validation impossible. Vérifiez les comptes, les tiers, les montants et les totaux.",
        "en": "Cannot validate this entry. Check the accounts, third parties, amounts and totals.",
    },
    "err_closed_year": {
        "ar": "السنة المالية مغلقة ولا يمكن التعديل عليها.",
        "fr": "Cet exercice est clôturé et ne peut pas être modifié.",
        "en": "This fiscal year is closed and cannot be modified.",
    },
    "err_date_range": {
        "ar": "تاريخ القيد خارج حدود السنة المالية النشطة.",
        "fr": "La date de l'écriture est hors de l'exercice actif.",
        "en": "Entry date is outside the active fiscal year range.",
    },
    "err_account_invalid": {
        "ar": "يرجى اختيار حساب تفصيلي صالح في كل سطر.",
        "fr": "Veuillez sélectionner un compte imputable valide sur chaque ligne.",
        "en": "Please select a valid detail account on each line.",
    },
    "msg_saved": {"ar": "تم الحفظ بنجاح.", "fr": "Enregistré avec succès.", "en": "Saved successfully."},
    "msg_exported": {"ar": "تم التصدير بنجاح إلى:", "fr": "Exporté avec succès vers :", "en": "Successfully exported to:"},
}


def tr(key: str, lang: str = "ar") -> str:
    """Translate a UI key into the requested language."""
    entry = TRANSLATIONS.get(key)
    if not entry:
        return key
    return entry.get(lang) or entry.get("fr") or entry.get("en") or key


def is_rtl(lang: str) -> bool:
    """Return True for right-to-left languages."""
    return lang == "ar"


def account_label(acc: dict, lang: str = "ar") -> str:
    """Pick localized account label from a dict/row."""
    if lang == "ar":
        return acc.get("label_ar") or acc.get("label_fr") or acc.get("label_en") or ""
    if lang == "en":
        return acc.get("label_en") or acc.get("label_fr") or acc.get("label_ar") or ""
    return acc.get("label_fr") or acc.get("label_ar") or acc.get("label_en") or ""


def journal_name(j: dict, lang: str = "ar") -> str:
    """Pick localized journal name."""
    if lang == "ar":
        return j.get("name_ar") or j.get("name_fr") or j.get("name_en") or ""
    if lang == "en":
        return j.get("name_en") or j.get("name_fr") or j.get("name_ar") or ""
    return j.get("name_fr") or j.get("name_ar") or j.get("name_en") or ""


def fmt_amount(value: Decimal | float | int | None) -> str:
    """Format monetary amount with space thousands separator and 2 decimals (LTR-isolated for RTL UI)."""
    if value is None or abs(value) < Decimal("0.005"):
        value = 0
    formatted = f"{value:,.2f}".replace(",", " ")
    return f"\u2066{formatted}\u2069"
