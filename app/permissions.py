"""Fixed templates from Phase 2B.0 matrix 05. No editable grants."""
from types import MappingProxyType

from app.rbac_schema import COMPANY_ROLES

ADMIN = "Administrator"
ROLES = (ADMIN, *COMPANY_ROLES)
# A = allow subject to conditions, R = request only, - = prohibited.
CATALOG = MappingProxyType({
    "company.list_select": ("company", "-AAA"),
    "company.create": ("global", "R---"),
    "company.configure": ("company", "--A-"),
    "company.delete": ("company", "----"),
    "user.enroll_disable_enable": ("global", "R---"),
    "user.reset": ("global", "R---"),
    "credential.change_lock_logout": ("self", "AAAA"),
    "role.define_assign_revoke": ("global", "R---"),
    "membership.grant_revoke": ("global", "R---"),
    "admin.approve": ("global", "A---"),
    "master.view": ("company", "-AAA"),
    "account.journal_configure_seed": ("company", "--A-"),
    "party.create_edit": ("company", "-AA-"),
    "party.delete_unused": ("company", "--A-"),
    "entry.view": ("year", "-AAA"),
    "draft.create": ("year", "-AA-"),
    "draft.edit": ("year", "-AA-"),
    "draft.delete": ("year", "-AA-"),
    "entry.validate": ("year", "--A-"),
    "entry.reverse": ("year", "--A-"),
    "entry.modify_validated": ("year", "----"),
    "period.restrict_release": ("year", "--A-"),
    "period.adjust": ("year", "--A-"),
    "period.finalize": ("year", "--A-"),
    "year.create_preflight": ("company", "--A-"),
    "year.close": ("year", "--A-"),
    "books.statements_g50_view": ("year", "-AAA"),
    "report.issue_print_reissue": ("year", "--A-"),
    "accounting.export": ("year", "--A-"),
    "masters.export": ("company", "--A-"),
    "excel.preview_commit": ("company", "-AA-"),
    "audit.view": ("company", "--AA"),
    "audit.delete_edit": ("global", "----"),
    "security.history_view": ("global", "A---"),
    "backup.create_verify": ("global", "A---"),
    "backup.restore": ("global", "R---"),
    "archive.create_verify": ("year", "--A-"),
    "archive.retrieve": ("year", "--A-"),
    "archive.replace_delete": ("year", "----"),
    "preferences.language_theme": ("self", "AAAA"),
    "settings.system_backup": ("global", "R---"),
    "maintenance.upgrade": ("global", "R---"),
    "privacy.carnet_release": ("company", "----"),
    "inspection.disclose": ("company", "----"),
})
