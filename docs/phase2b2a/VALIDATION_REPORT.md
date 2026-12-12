# Phase 2B.2A verification

The clean branch started at `516f8437697f8eeafaf0b95c04cf8e8a676b8eec`, verified against origin/main and phase2b1-complete. All databases, signing keys, nominations and passphrases used for verification were synthetic and disposable. No live database was accessed. No prior test file was changed.

## Linux x86-64

Python 3.12.14, Unicode 15.0.0, SQLite 3.53.1, PySide6 6.12.1, pytest 9.2.0. [Wheel inventory and outstanding packaging review](CREDENTIAL_SECURITY.md).

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
```

|Run|Passed|Strict XFAIL|Failures / skips / XPASS|
|---|---:|---:|---|
|Unmodified baseline, 100.99 s|449|1|0 / 0 / 0|
|Final with 38 new cases, 112.59 s|487|1|0 / 0 / 0|

Compilation exited zero. ISS-011, `test_iss011_bilan_handles_all_scf_balance_sheet_classes`, remains the sole expected failure.

The Linux credential probe generated a random passphrase, alternated hashing and correct verification, discarded one warm-up pair and timed five pairs with perf_counter. Median hash time was 417.6 ms and median verification was 354.7 ms. Process peak RSS was 79,220 KiB including Python. This small serial sample is specific to this cloud host. Measure concurrent memory pressure and latency on the slowest supported workstation before choosing final costs.

## Evidence

* The dedicated suite checks Unicode collisions, invalid input, password limits and exact preservation, salts, absent or malformed proofs, bounded cost refusal before native verification, revision mismatches and secret canaries. It exercises direct DML and REPLACE refusals and the unique key separately.
* Two contenders produce one sealed grant. A precommit interruption leaves no users and prevents automatic retry. Lost acknowledgement after commit reconciles the same ID without changing SQLite. Tampered evidence, signed requests from another installation, wrong or missing state, missing database, old pending images and replacement attempts cannot reopen enrollment. Offscreen startup refuses pending, sealed, missing-marker and mislabeled candidates before MainWindow or demo provisioning.
* Fresh initialization, all seven earlier sources v0–6 and v7 conversion, no-op, extra or missing triggers, unknown versions, damaged backup, late failure and snapshot verification are exercised. The late fault after candidate validation rolls back to the original schema and every row and retains the verified predecessor. Backup checks reject an invalid PHC and a structurally valid substituted display name. Existing v7 restore, recovery, posting, isolation and raw-write regressions remain in place.
* Whole-table comparison includes rowids, sequences, historical NULL actors, operation IDs, before/after JSON, entries, lines, inverse links, imports and fingerprints and closing history. The independent demo run saw 13 entries, 38 lines and 232 audit events on each side, with 232 populated operation IDs, zero non-NULL actors and cutoff 232. The 109 original trigger definitions in name order joined with one LF retain SHA-256 `4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2`. Total candidate triggers equal 167.
* The test-only read-only adapter reuses the scoped engine without exposing an accounting startup path. The two-company fixture retains separate 10.01 and 99.07 DZD movements and prior 7.23 DZD. Mixed contexts fail after migration and enrollment. No company grant exists.

### Synthetic demo in DZD

|Measure|v7|Candidate|Difference|
|---|---:|---:|---:|
|Opening debit and credit, each|2,200,000.00|2,200,000.00|0.00|
|Period debit and credit, each|4,307,000.00|4,307,000.00|0.00|
|Closing debit and credit, each|4,069,000.00|4,069,000.00|0.00|
|Assets|3,321,200.00|3,321,200.00|0.00|
|Liabilities and equity|3,321,200.00|3,321,200.00|0.00|
|Net income|202,200.00|202,200.00|0.00|

Independent checks grouped posted centimes by opening journal versus movement, netted each account for closing sides and reconstructed asset and claim totals using the fixture codes and class 6/7 income from the 2B.1 demo oracle. This demonstrates continuity for the fixture only.

## Windows verification required

Windows was not run. Use a disposable checkout at the reviewed head and an isolated local NTFS test directory. Check the parent and tag, use 64-bit CPython 3.12 and independently verify restricted ACLs and key custody. Do not launch the application against real data.

```powershell
git rev-parse HEAD HEAD^1 phase2b1-complete
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --only-binary=:all: -r requirements.txt cffi==2.1.1 pycparser==3.12
& $python -m pip check
& $python -m pip freeze
& $python -c "import sqlite3,unicodedata; print(sqlite3.sqlite_version,unicodedata.unidata_version)"
& $python -c "import secrets,time; from app.identity import hash_password,verify_password,needs_rehash; p=secrets.token_urlsafe(32); t=time.perf_counter(); h=hash_password(p); assert not needs_rehash(h) and verify_password(p,h,revision=1,expected_revision=1) and not verify_password(p+'x',h,revision=1,expected_revision=1); print('Argon2id probe seconds',time.perf_counter()-t)"
$env:QT_QPA_PLATFORM = "offscreen"
& $python -m pytest -q tests/test_phase2b2a_identity.py
& $python -m pytest -q -rxXs
& $python -m compileall -q app tests main.py
```

Require zero exit status from every command, matching test outcomes, trigger fingerprint and exact amounts. Verify exclusive locks, interrupted file publication, independent OS account denial, local clock assumptions, wheel hashes, native packaging and offline recovery on Windows. POSIX mode-bit assertions do not test a Windows DACL. Review [remaining gates](SECURITY_ACTIVATION_GATES.md) before any release decision.
