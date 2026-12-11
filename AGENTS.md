# ComptaSCF Pro — AGENTS.md

## Project
Algerian SCF desktop accounting application.
Stack: Python, PySide6, SQLite, pytest.
Preserve the existing architecture unless explicitly authorized.

## Governance
- ChatGPT is the strategic and technical supervisor.
- Codex is the implementation agent.
- The project owner approves changes and phase transitions.
- Execute only the explicitly authorized task.
- Never advance to another phase automatically.

## Source of Truth
- docs/phase0/KNOWN_ISSUES.md
- docs/phase0/PROJECT_ROADMAP.md
- docs/phase0/PHASE1A_IMPLEMENTATION_PLAN.md
- docs/phase1a1/COMPLETION.md
- Existing source code and regression tests.

## Accounting Integrity
- Preserve double-entry accounting invariants.
- Prevent cross-company and cross-year data leakage.
- Preserve existing accounting records and identifiers.
- Never silently round, truncate or discard financial data.
- Use atomic database transactions.
- Do not weaken existing integrity protections.
- Do not invent Algerian accounting or tax rules.
- Regulatory compliance requires professional verification.

## Data Safety
- Use temporary or synthetic databases for testing.
- Never access, upload or modify live accounting databases.
- Never commit credentials, API keys, databases or backups.
- Database migrations require explicit authorization.
- Preserve backward compatibility or report migration requirements.

## Git Workflow
- Work on a dedicated task branch.
- Preserve Git history and existing tags.
- Never force-push, reset destructively or discard user changes.
- Do not merge into main without owner approval.
- Submit changes for review through a Pull Request.

## Testing
- Add regression tests for every confirmed defect fixed.
- Never delete or weaken tests to obtain passing results.
- Convert expected failures only after implementing verified fixes.
- Run the complete test suite before delivery.

Linux cloud:
    QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
    .venv/bin/python -m compileall -q app tests main.py

Windows:
    python -m pytest -q -rxXs
    python -m compileall -q app tests main.py

Report Linux and Windows verification separately.

## Efficiency
- Inspect only files relevant to the authorized task.
- Avoid repeating completed audits.
- Avoid unrelated refactoring and dependency upgrades.
- Prefer minimal, maintainable changes.
- Do not generate extensive documentation unless requested.

## Delivery
Report concisely:
1. Changes implemented.
2. Files modified.
3. Test results.
4. Remaining risks and blockers.
5. Migration or compatibility implications.

Stop after completing the authorized task.
