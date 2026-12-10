# Database Schema Documentation — ComptaSCF Pro (Phase 0 Baseline)

**Engine:** SQLite 3 (`sqlite3` stdlib)  
**Foreign Keys:** `PRAGMA foreign_keys = ON;` (`app/database.py:29`)  
**Journal Mode:** Default (`DELETE` rollback journal; `WAL` not enabled)

---

## 1. Entity-Relationship Overview

```
companies (1) ──< (N) fiscal_years (1) ──< (N) entries (1) ──< (N) entry_lines
    │                                         ▲                      │
    ├──< (N) accounts                         │ (journal_id)         │ (tiers_id, ON DELETE SET NULL)
    ├──< (N) journals ────────────────────────┘                      ▼
    └──< (N) tiers <─────────────────────────────────────────────────┘

settings (standalone key-value table)
```

---

## 2. Table Definitions (Exact DDL from `app/database.py:39-142`)

### 2.1 `settings`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `key` | `TEXT` | `PRIMARY KEY` | Stores `language`, `theme`, `active_company_id`, `active_fiscal_year_id` |
| `value` | `TEXT` | `NOT NULL` | String-encoded setting value |

### 2.2 `companies`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | |
| `code` | `TEXT` | `NOT NULL UNIQUE` | Uppercase company identifier |
| `name` | `TEXT` | `NOT NULL` | Raison sociale |
| `nif` | `TEXT` | `DEFAULT ''` | Numéro d'Identification Fiscale |
| `nis` | `TEXT` | `DEFAULT ''` | Numéro d'Identification Statistique |
| `rc` | `TEXT` | `DEFAULT ''` | Registre de Commerce |
| `ai` | `TEXT` | `DEFAULT ''` | Article d'Imposition |
| `address` | `TEXT` | `DEFAULT ''` | |
| `activity` | `TEXT` | `DEFAULT ''` | |
| `currency` | `TEXT` | `DEFAULT 'DZD'` | |
| `created_at` | `TEXT` | `DEFAULT CURRENT_TIMESTAMP` | |

### 2.3 `fiscal_years`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | |
| `company_id` | `INTEGER` | `NOT NULL REFERENCES companies(id) ON DELETE CASCADE` | **Risk (`ISS-012`)** |
| `year_label` | `TEXT` | `NOT NULL` | `UNIQUE(company_id, year_label)` |
| `start_date` | `TEXT` | `NOT NULL` | No ISO-date `CHECK` constraint |
| `end_date` | `TEXT` | `NOT NULL` | No ISO-date or `start_date <= end_date` constraint |
| `is_closed` | `INTEGER` | `NOT NULL DEFAULT 0` | `0` open, `1` closed |
| `created_at` | `TEXT` | `DEFAULT CURRENT_TIMESTAMP` | |

### 2.4 `accounts`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | |
| `company_id` | `INTEGER` | `NOT NULL REFERENCES companies(id) ON DELETE CASCADE` | |
| `code` | `TEXT` | `NOT NULL` | `UNIQUE(company_id, code)` |
| `label_ar` | `TEXT` | `NOT NULL DEFAULT ''` | |
| `label_fr` | `TEXT` | `NOT NULL DEFAULT ''` | |
| `label_en` | `TEXT` | `NOT NULL DEFAULT ''` | |
| `class_num` | `INTEGER` | `NOT NULL` | Should be `1..7` (no DB `CHECK`) |
| `parent_code` | `TEXT` | `DEFAULT ''` | Not FK-enforced |
| `account_type` | `TEXT` | `NOT NULL DEFAULT 'detail'` | `'detail'` or `'summary'` (no DB `CHECK`) |
| `normal_side` | `TEXT` | `NOT NULL DEFAULT 'D'` | `'D'` or `'C'` (no DB `CHECK`) |
| `is_tiers_required` | `INTEGER` | `NOT NULL DEFAULT 0` | Stored, not enforced in `save_entry` (`ADD-05`) |
| `is_active` | `INTEGER` | `NOT NULL DEFAULT 1` | |

### 2.5 `tiers`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | |
| `company_id` | `INTEGER` | `NOT NULL REFERENCES companies(id) ON DELETE CASCADE` | |
| `code` | `TEXT` | `NOT NULL` | `UNIQUE(company_id, code)` |
| `name` | `TEXT` | `NOT NULL` | |
| `tiers_type` | `TEXT` | `NOT NULL DEFAULT 'client'` | `client`/`supplier`/`employee`/`other` (no DB `CHECK`) |
| `nif`, `rc`, `phone`, `address` | `TEXT` | `DEFAULT ''` | |
| `account_code` | `TEXT` | `NOT NULL DEFAULT '411'` | Not FK-enforced to `accounts` |

### 2.6 `journals`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | |
| `company_id` | `INTEGER` | `NOT NULL REFERENCES companies(id) ON DELETE CASCADE` | |
| `code` | `TEXT` | `NOT NULL` | `UNIQUE(company_id, code)` |
| `name_ar`, `name_fr`, `name_en` | `TEXT` | `NOT NULL DEFAULT ''` | |
| `journal_type` | `TEXT` | `NOT NULL DEFAULT 'general'` | |
| `counterpart_account` | `TEXT` | `DEFAULT ''` | |

### 2.7 `entries`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | |
| `company_id` | `INTEGER` | `NOT NULL REFERENCES companies(id) ON DELETE CASCADE` | **Risk (`ISS-012`)** |
| `fiscal_year_id` | `INTEGER` | `NOT NULL REFERENCES fiscal_years(id) ON DELETE CASCADE` | **Risk (`ISS-012`)** |
| `journal_id` | `INTEGER` | `NOT NULL REFERENCES journals(id)` | Restricts journal deletion |
| `entry_number` | `TEXT` | `NOT NULL` | `UNIQUE(fiscal_year_id, entry_number)` |
| `entry_date` | `TEXT` | `NOT NULL` | No calendar date validation (`ISS-008`) |
| `reference` | `TEXT` | `DEFAULT ''` | |
| `description` | `TEXT` | `NOT NULL DEFAULT ''` | |
| `status` | `TEXT` | `NOT NULL DEFAULT 'validated'` | **Missing `CHECK(status IN ('draft','validated'))` (`ISS-009`)** |
| `total_debit` | `REAL` | `NOT NULL DEFAULT 0.0` | **IEEE-754 float (`ISS-010`)** |
| `total_credit` | `REAL` | `NOT NULL DEFAULT 0.0` | **IEEE-754 float (`ISS-010`)** |
| `created_at` | `TEXT` | `DEFAULT CURRENT_TIMESTAMP` | Missing `updated_at`, `validated_at`, `created_by` |

### 2.8 `entry_lines`
| Column | Type | Constraints | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | |
| `entry_id` | `INTEGER` | `NOT NULL REFERENCES entries(id) ON DELETE CASCADE` | |
| `line_no` | `INTEGER` | `NOT NULL` | |
| `account_code` | `TEXT` | `NOT NULL` | **No FK to `accounts(company_id, code)` (`ADD-01`)** |
| `tiers_id` | `INTEGER` | `REFERENCES tiers(id) ON DELETE SET NULL` | **Silent history loss risk if Tiers deleted via company or raw SQL** |
| `label` | `TEXT` | `NOT NULL DEFAULT ''` | |
| `debit` | `REAL` | `NOT NULL DEFAULT 0.0` | **IEEE-754 float (`ISS-010`)** |
| `credit` | `REAL` | `NOT NULL DEFAULT 0.0` | **IEEE-754 float (`ISS-010`)** |

---

## 3. Indexes & Missing Constraints Summary

Existing indexes:
- `idx_accounts_company_code` on `accounts(company_id, code)`
- `idx_entries_fy_date` on `entries(fiscal_year_id, entry_date)`
- `idx_lines_entry` on `entry_lines(entry_id)`
- `idx_lines_account` on `entry_lines(account_code)`

Missing schema integrity protections:
1. No `audit_log` table (`ISS-002`) or `schema_migrations` version table.
2. No `CHECK` constraints on `entries.status`, `debit >= 0`, `credit >= 0`, `NOT (debit > 0 AND credit > 0)`, `accounts.class_num BETWEEN 1 AND 7`.
3. `entries` stores `company_id` and `fiscal_year_id` redundantly without a composite FK ensuring `fiscal_years(id, company_id)` matches `entries(fiscal_year_id, company_id)`.
4. `ON DELETE CASCADE` from `companies` -> `fiscal_years` -> `entries` -> `entry_lines` allows catastrophic irreversible deletion of posted accounting ledgers (`ISS-012`).
5. No DB-level triggers blocking `UPDATE`/`DELETE` on `validated` entries or `closed` fiscal years.
