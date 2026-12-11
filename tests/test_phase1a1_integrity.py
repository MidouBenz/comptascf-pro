"""Phase 1A.1: isolated regression and legacy-schema checks."""
import sqlite3
import pytest
from app.database import Database, AccountingValidationError
from app.accounting_engine import AccountingEngine

@pytest.fixture
def env(tmp_path):
    db = Database(tmp_path / 'test.db')
    c, f = db.ensure_initial_data()
    other = db.create_company('OTHER', 'Other')
    db.seed_scf_accounts(other)
    db.seed_default_journals(other)
    of = db.create_fiscal_year(other, '2026', '2026-01-01', '2026-12-31')
    yield db, c, f, other, of
    db.close()

def journal(db, c):
    return next(j['id'] for j in db.get_journals(c) if j['code']=='OD')

def save(db,c,f,**kw):
    args=dict(company_id=c,fiscal_year_id=f,journal_id=journal(db,c),entry_date='2026-04-01',reference='T',description='Test',lines=[{'account_code':'530','debit':100},{'account_code':'512','credit':100}],status='draft')
    args.update(kw)
    return db.save_entry(**args)

def test_context_repair(env):
    db,c,f,o,of=env
    db.set_setting('active_company_id',str(c)); db.set_setting('active_fiscal_year_id',str(of))
    assert db.ensure_initial_data()==(c,f)
    assert db.get_setting('active_fiscal_year_id')==str(f)
    db.set_setting('active_company_id','invalid'); db.set_setting('active_fiscal_year_id','999999')
    assert db.ensure_initial_data()==(c,f)

def test_cross_year_and_journal(env):
    db,c,f,o,of=env
    eid=save(db,c,f); before=db.get_entry(eid)
    next_f=db.create_fiscal_year(c,'2027','2027-01-01','2027-12-31')
    with pytest.raises(AccountingValidationError): save(db,c,next_f,entry_id=eid,entry_date='2027-01-01')
    with pytest.raises(AccountingValidationError): save(db,c,f,journal_id=journal(db,o))
    assert db.get_entry(eid)==before

def test_foreign_tiers(env):
    db,c,f,o,of=env
    t=db.create_tiers(o,'T','Other customer')
    with pytest.raises(AccountingValidationError):
        save(db,c,f,lines=[{'account_code':'411','debit':100,'tiers_id':t},{'account_code':'512','credit':100}])
    eid=save(db,c,f)
    with pytest.raises(sqlite3.IntegrityError), db.conn:
        db.conn.execute('UPDATE entry_lines SET tiers_id=? WHERE entry_id=?',(t,eid))

def test_sql_guards(env):
    db,c,f,o,of=env
    eid=save(db,c,f)
    for sql, params in [
        ('DELETE FROM companies WHERE id=?',(c,)),
        ('DELETE FROM fiscal_years WHERE id=?',(f,)),
        ('UPDATE entries SET status=? WHERE id=?',('unknown',eid)),
        ('UPDATE entries SET entry_date=? WHERE id=?',('2026-02-30',eid)),
        ('UPDATE entries SET journal_id=? WHERE id=?',(journal(db,o),eid)),
        ('UPDATE entry_lines SET account_code=? WHERE entry_id=?',('999999',eid)),
        ('UPDATE accounts SET account_type=? WHERE company_id=? AND code=?',('summary',c,'530')),
        ('DELETE FROM accounts WHERE company_id=? AND code=?',(c,'530')),
    ]:
        with pytest.raises(sqlite3.IntegrityError), db.conn: db.conn.execute(sql,params)
    assert db.get_entry(eid)['status']=='draft'
    assert db.conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

def test_dates(env):
    db,c,f,o,of=env
    for bad in ('2026-02-29','2026-04-31','20260401','2026-4-01','0000-01-01'):
        with pytest.raises(AccountingValidationError): save(db,c,f,entry_date=bad)
        with pytest.raises(AccountingValidationError): db.create_fiscal_year(c,'bad',bad,'2026-12-31')
    with pytest.raises(AccountingValidationError): db.create_fiscal_year(c,'bad','2027-01-01','2026-12-31')
    assert save(db,c,f,entry_date='2026-02-28')
    with pytest.raises(AccountingValidationError): db.get_entries(f,from_date='2026-02-30')
    with pytest.raises(AccountingValidationError): db.get_entries(f,from_date='2026-04-01',to_date='2026-03-01')

def test_atomic_save_rollback(env):
    db,c,f,o,of=env
    eid=save(db,c,f); before=db.get_entry(eid); count=len(db.get_entries(f))
    db.conn.execute("CREATE TRIGGER test_fail BEFORE INSERT ON entry_lines WHEN NEW.line_no=2 BEGIN SELECT RAISE(ABORT,'injected failure'); END")
    db.conn.commit()
    with pytest.raises(AccountingValidationError, match="injected failure"): save(db,c,f,entry_id=eid,description='Changed')
    assert db.get_entry(eid)==before
    with pytest.raises(AccountingValidationError, match="injected failure"): save(db,c,f)
    assert len(db.get_entries(f))==count and not db.conn.in_transaction

def test_closed_empty_year_protected(env):
    db,c,f,o,of=env
    db.set_fiscal_year_closed(of,True)
    with pytest.raises(AccountingValidationError): db.delete_company(o)
    with pytest.raises(sqlite3.IntegrityError), db.conn: db.conn.execute('DELETE FROM fiscal_years WHERE id=?',(of,))

def test_existing_database_additive_install(env):
    db,c,f,o,of=env
    tables=[r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    def contents(conn): return {t:[tuple(r) for r in conn.execute(f'SELECT * FROM {t} ORDER BY rowid')] for t in tables}
    before=contents(db.conn)
    for name, in db.conn.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'phase1a1_%'").fetchall():
        db.conn.execute(f'DROP TRIGGER {name}')
    db.conn.commit()
    reopened=Database(db.db_path)
    try:
        assert contents(reopened.conn)==before
        assert reopened.conn.execute('PRAGMA foreign_key_check').fetchall()==[]
        assert reopened.conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert reopened.conn.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger' AND name LIKE 'phase1a1_%'").fetchone()[0]==15
    finally: reopened.close()

def test_demo_and_close_smoke(env):
    db,c,f,o,of=env
    eng=AccountingEngine(db)
    assert eng.get_tcr(f)['net_result']==202200
    assert len(db.get_entries(f))==13
    assert eng.close_fiscal_year(c,f)


def test_empty_company_can_be_deleted(env):
    db,c,f,o,of=env
    db.delete_company(o)
    assert db.get_company(o) is None
    assert db.get_fiscal_year(of) is None
    assert db.get_company(c) is not None
    assert len(db.get_entries(f))==13
    assert db.conn.execute('PRAGMA foreign_key_check').fetchall()==[]
