-- Approved Phase 1A.2 schema (84ca47f). No owner data.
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
                total_debit REAL NOT NULL DEFAULT 0.0,
                total_credit REAL NOT NULL DEFAULT 0.0,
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
                debit REAL NOT NULL DEFAULT 0.0,
                credit REAL NOT NULL DEFAULT 0.0
            );
CREATE INDEX idx_accounts_company_code ON accounts(company_id, code);
CREATE INDEX idx_entries_fy_date ON entries(fiscal_year_id, entry_date);
CREATE INDEX idx_lines_entry ON entry_lines(entry_id);
CREATE INDEX idx_lines_account ON entry_lines(account_code);
CREATE TRIGGER phase1a1_company_delete BEFORE DELETE ON companies WHEN EXISTS(SELECT 1 FROM entries WHERE company_id=OLD.id) OR EXISTS(SELECT 1 FROM fiscal_years WHERE company_id=OLD.id AND is_closed=1) BEGIN SELECT RAISE(ABORT, 'Integrity guard: company_delete'); END;
CREATE TRIGGER phase1a1_year_delete BEFORE DELETE ON fiscal_years WHEN OLD.is_closed=1 OR EXISTS(SELECT 1 FROM entries WHERE fiscal_year_id=OLD.id) BEGIN SELECT RAISE(ABORT, 'Integrity guard: year_delete'); END;
CREATE TRIGGER phase1a1_account_delete BEFORE DELETE ON accounts WHEN EXISTS(SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id WHERE e.company_id=OLD.company_id AND l.account_code=OLD.code) BEGIN SELECT RAISE(ABORT, 'Integrity guard: account_delete'); END;
CREATE TRIGGER phase1a1_account_update BEFORE UPDATE ON accounts WHEN (NEW.account_type='summary' OR NEW.company_id<>OLD.company_id OR NEW.code<>OLD.code) AND EXISTS(SELECT 1 FROM entry_lines l JOIN entries e ON e.id=l.entry_id WHERE e.company_id=OLD.company_id AND l.account_code=OLD.code) BEGIN SELECT RAISE(ABORT, 'Integrity guard: account_update'); END;
CREATE TRIGGER phase1a1_tiers_delete BEFORE DELETE ON tiers WHEN EXISTS(SELECT 1 FROM entry_lines WHERE tiers_id=OLD.id) BEGIN SELECT RAISE(ABORT, 'Integrity guard: tiers_delete'); END;
CREATE TRIGGER phase1a1_tiers_owner BEFORE UPDATE ON tiers WHEN NEW.company_id<>OLD.company_id AND EXISTS(SELECT 1 FROM entry_lines WHERE tiers_id=OLD.id) BEGIN SELECT RAISE(ABORT, 'Integrity guard: tiers_owner'); END;
CREATE TRIGGER phase1a1_journal_owner BEFORE UPDATE ON journals WHEN NEW.company_id<>OLD.company_id AND EXISTS(SELECT 1 FROM entries WHERE journal_id=OLD.id) BEGIN SELECT RAISE(ABORT, 'Integrity guard: journal_owner'); END;
CREATE TRIGGER phase1a1_year_owner BEFORE UPDATE ON fiscal_years WHEN NEW.company_id<>OLD.company_id AND EXISTS(SELECT 1 FROM entries WHERE fiscal_year_id=OLD.id) BEGIN SELECT RAISE(ABORT, 'Integrity guard: year_owner'); END;
CREATE TRIGGER phase1a1_entry_owner BEFORE UPDATE ON entries WHEN NEW.company_id<>OLD.company_id OR NEW.fiscal_year_id<>OLD.fiscal_year_id BEGIN SELECT RAISE(ABORT, 'Integrity guard: entry_owner'); END;
CREATE TRIGGER phase1a1_entry_insert BEFORE INSERT ON entries WHEN NEW.status NOT IN ('draft','validated') OR (NEW.entry_date IS NULL OR length(NEW.entry_date)<>10 OR substr(NEW.entry_date,1,4)='0000' OR date(NEW.entry_date,'+0 days') IS NULL OR date(NEW.entry_date,'+0 days')<>NEW.entry_date) OR NOT EXISTS(SELECT 1 FROM fiscal_years WHERE id=NEW.fiscal_year_id AND company_id=NEW.company_id AND NEW.entry_date BETWEEN start_date AND end_date) OR NOT EXISTS(SELECT 1 FROM journals WHERE id=NEW.journal_id AND company_id=NEW.company_id) BEGIN SELECT RAISE(ABORT, 'Integrity guard: entry_insert'); END;
CREATE TRIGGER phase1a1_year_insert BEFORE INSERT ON fiscal_years WHEN (NEW.start_date IS NULL OR length(NEW.start_date)<>10 OR substr(NEW.start_date,1,4)='0000' OR date(NEW.start_date,'+0 days') IS NULL OR date(NEW.start_date,'+0 days')<>NEW.start_date) OR (NEW.end_date IS NULL OR length(NEW.end_date)<>10 OR substr(NEW.end_date,1,4)='0000' OR date(NEW.end_date,'+0 days') IS NULL OR date(NEW.end_date,'+0 days')<>NEW.end_date) OR NEW.start_date>NEW.end_date BEGIN SELECT RAISE(ABORT, 'Integrity guard: year_insert'); END;
CREATE TRIGGER phase1a1_line_insert BEFORE INSERT ON entry_lines WHEN NOT EXISTS(SELECT 1 FROM entries e JOIN accounts a ON a.company_id=e.company_id AND a.code=NEW.account_code WHERE e.id=NEW.entry_id AND a.account_type='detail') OR (NEW.tiers_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM entries e JOIN tiers t ON t.company_id=e.company_id WHERE e.id=NEW.entry_id AND t.id=NEW.tiers_id)) BEGIN SELECT RAISE(ABORT, 'Integrity guard: line_insert'); END;
CREATE TRIGGER phase1a1_entry_update BEFORE UPDATE ON entries WHEN NEW.status NOT IN ('draft','validated') OR (NEW.entry_date IS NULL OR length(NEW.entry_date)<>10 OR substr(NEW.entry_date,1,4)='0000' OR date(NEW.entry_date,'+0 days') IS NULL OR date(NEW.entry_date,'+0 days')<>NEW.entry_date) OR NOT EXISTS(SELECT 1 FROM fiscal_years WHERE id=NEW.fiscal_year_id AND company_id=NEW.company_id AND NEW.entry_date BETWEEN start_date AND end_date) OR NOT EXISTS(SELECT 1 FROM journals WHERE id=NEW.journal_id AND company_id=NEW.company_id) BEGIN SELECT RAISE(ABORT, 'Integrity guard: entry_update'); END;
CREATE TRIGGER phase1a1_year_update BEFORE UPDATE ON fiscal_years WHEN (NEW.start_date IS NULL OR length(NEW.start_date)<>10 OR substr(NEW.start_date,1,4)='0000' OR date(NEW.start_date,'+0 days') IS NULL OR date(NEW.start_date,'+0 days')<>NEW.start_date) OR (NEW.end_date IS NULL OR length(NEW.end_date)<>10 OR substr(NEW.end_date,1,4)='0000' OR date(NEW.end_date,'+0 days') IS NULL OR date(NEW.end_date,'+0 days')<>NEW.end_date) OR NEW.start_date>NEW.end_date BEGIN SELECT RAISE(ABORT, 'Integrity guard: year_update'); END;
CREATE TRIGGER phase1a1_line_update BEFORE UPDATE ON entry_lines WHEN NOT EXISTS(SELECT 1 FROM entries e JOIN accounts a ON a.company_id=e.company_id AND a.code=NEW.account_code WHERE e.id=NEW.entry_id AND a.account_type='detail') OR (NEW.tiers_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM entries e JOIN tiers t ON t.company_id=e.company_id WHERE e.id=NEW.entry_id AND t.id=NEW.tiers_id)) BEGIN SELECT RAISE(ABORT, 'Integrity guard: line_update'); END;
