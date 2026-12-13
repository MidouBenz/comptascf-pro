# Development inventory and update contents · G39 and G41

[SCFD_RELEASE.json](SCFD_RELEASE.json) records build 2B.3-dev.1, production schema 7, development schema 8-SCFD, policy 2B.3/1, journal format 1, supported event codes and SCFC-only conversion. The engine has no independent release number, so its source digest identifies it. app.release.inventory computes SHA-256 by root-relative path over LF-normalized Python application files, schema.sql, main.py, requirements.txt and the [operation inventory](EVENT_OPERATION_COVERAGE_MATRIX.csv). The outer digest uses candidate.canonical over the inventory. Compare in a clean worktree with Python 3.12.

```powershell
python -c "import json,pathlib; from app import release,candidate; m=json.loads(pathlib.Path('docs/phase2b3/SCFD_RELEASE.json').read_text()); assert release.inventory()==m['inventory'] and candidate.digest(m['inventory'])==m['digest']; print(m['digest'])"
```

The source manifest is unsigned. It does not attest to publisher identity, binary provenance, dependencies installed or runtime integrity. A malicious change to the manifest and application together requires independent detection. Retain an independently reviewed release digest, source revision, applicable procedures, dependency provenance and signed distribution evidence before release.

## Separate Article 22 model

app.release.update_record models a distinct update-content/1 record. It accepts a previously reviewed source digest and requires an exact match to the computed inventory. It carries the previous version, destination build, random update UUID, authority reference, fixed change summary, migration reference, occurrence time and applied, failed or rolled_back outcome. test_release_and_coverage exercises all three and rejects a wrong digest.

This is a model for a future trusted installer. Its authority and outcome arguments are inputs to that model, never operational authorization. There is no automatic updater, durable production software-update ledger or authenticated publisher in SCFD. A signed development database conversion is recorded as an Article 18 operation. It cannot by itself prove that an application update was applied. The future installer must verify the signed package, bind the initiating authority, retain each update's actual content, record failure and reversion independently and link the resulting identity to the operational journal.
