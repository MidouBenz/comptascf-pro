CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    nif TEXT DEFAULT '',
    nis TEXT DEFAULT '',
    rc TEXT DEFAULT '',
    ai TEXT DEFAULT '',
    address TEXT DEFAULT '',
    activity TEXT DEFAULT '',
    currency TEXT DEFAULT 'DZD',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE fiscal_years (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    year_label TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    is_closed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(company_id, year_label)
);

CREATE TABLE accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    label_ar TEXT NOT NULL DEFAULT '',
    label_fr TEXT NOT NULL DEFAULT '',
    label_en TEXT NOT NULL DEFAULT '',
    class_num INTEGER NOT NULL,
    parent_code TEXT DEFAULT '',
    account_type TEXT NOT NULL DEFAULT 'detail',
    normal_side TEXT NOT NULL DEFAULT 'D',
    is_tiers_required INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    UNIQUE(company_id, code)
);

CREATE TABLE tiers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    tiers_type TEXT NOT NULL DEFAULT 'client',
    nif TEXT DEFAULT '',
    rc TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    address TEXT DEFAULT '',
    account_code TEXT NOT NULL DEFAULT '411',
    UNIQUE(company_id, code)
);

CREATE TABLE journals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    name_ar TEXT NOT NULL DEFAULT '',
    name_fr TEXT NOT NULL DEFAULT '',
    name_en TEXT NOT NULL DEFAULT '',
    journal_type TEXT NOT NULL DEFAULT 'general',
    counterpart_account TEXT DEFAULT '',
    UNIQUE(company_id, code)
);

CREATE TABLE entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    fiscal_year_id INTEGER NOT NULL REFERENCES fiscal_years(id) ON DELETE CASCADE,
    journal_id INTEGER NOT NULL REFERENCES journals(id),
    entry_number TEXT NOT NULL,
    entry_date TEXT NOT NULL,
    reference TEXT DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'validated',
    total_debit_centimes INTEGER NOT NULL DEFAULT 0 CHECK(typeof(total_debit_centimes) = 'integer' AND total_debit_centimes >= 0),
    total_credit_centimes INTEGER NOT NULL DEFAULT 0 CHECK(typeof(total_credit_centimes) = 'integer' AND total_credit_centimes >= 0),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(fiscal_year_id, entry_number)
);

CREATE TABLE entry_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    line_no INTEGER NOT NULL,
    account_code TEXT NOT NULL,
    tiers_id INTEGER REFERENCES tiers(id) ON DELETE SET NULL,
    label TEXT NOT NULL DEFAULT '',
    debit_centimes INTEGER NOT NULL DEFAULT 0 CHECK(typeof(debit_centimes) = 'integer' AND debit_centimes >= 0),
    credit_centimes INTEGER NOT NULL DEFAULT 0 CHECK(typeof(credit_centimes) = 'integer' AND credit_centimes >= 0)
);

CREATE INDEX idx_accounts_company_code ON accounts(company_id, code);
CREATE INDEX idx_entries_fy_date ON entries(fiscal_year_id, entry_date);
CREATE INDEX idx_lines_entry ON entry_lines(entry_id);
CREATE INDEX idx_lines_account ON entry_lines(account_code);
