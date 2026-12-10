# Changelog — ComptaSCF Pro

## [Phase 0 — Baseline Audit & Stabilization] — 2026-12-10

### Added (Non-Production Audit Artifacts & Safety Controls Only)
- Initialized Git repository on branch `main` and tagged untouched baseline at `9deb22e07f8cee94ff50259b013b94b7dbe2c88f` (`phase0-baseline`).
- Added `.gitignore` excluding `.venv/`, `data/`, `*.db`, caches, logs, builds, and credentials.
- Preserved untouched live local database snapshot at `data/compta_scf.db.phase0_snapshot` (untracked).
- Added isolated diagnostic & defect-reproduction test suite `tests/test_phase0_diagnostics.py` (15 strict `XFAIL` diagnostic checks using temporary databases).
- Added Phase 0 documentation & audit suite under `docs/phase0/`:
  - `PROJECT_INVENTORY.md`
  - `ARCHITECTURE_AUDIT.md`
  - `DATABASE_SCHEMA.md`
  - `BASELINE_AUDIT.md`
  - `KNOWN_ISSUES.md`
  - `REGULATORY_REQUIREMENTS_MATRIX.md`
  - `TEST_REPORT.md`
  - `PROJECT_ROADMAP.md`
  - `PHASE1A_IMPLEMENTATION_PLAN.md`
  - `BASELINE_MANIFEST.json`
  - `CHANGELOG.md`
  - `PHASE0_COMPLETION_REPORT.md`
  - `logs/pytest_baseline.log`

### Production Code Changes
- **None.** Zero changes were made to `main.py` or any module in `app/` during Phase 0.
