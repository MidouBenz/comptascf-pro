# Credentials and dependency review

## Password input

Use the complete Python string, encoded strictly as UTF-8. Require at least 15 Unicode code points for creation and reject more than 4,096 encoded bytes. Reject invalid Unicode, single repeated characters and exact matches from a small offline common-password set in `app.identity`. That illustrative set has limited language and breach coverage. Review a larger local dataset, licensing and updates before deployment. No remote checks, composition quotas, periodic expiry, whitespace removal, truncation or normalization. Passphrases, Arabic, spaces and pasted text are supported at the primitive boundary. No Qt credential form exists.

Never record inputs, PHC strings, handoff secrets, session capabilities or arbitrary exception data in telemetry or support material. Python strings, encoded bytes, native library buffers, Qt widgets and clipboard copies cannot be reliably erased. Minimize lifetime, restrict debugging and dumps and protect memory, swap, staging directories and media. SQLite and snapshots are unencrypted. A copy permits offline guessing.

## Argon2id

Use argon2-cffi's high-level hasher with Argon2id v19, 65,536 KiB, three passes, one lane, independent random 16-byte salts and 32-byte output. Store its ASCII PHC encoding. Before native verification require a bounded full match including algorithm, version, exact costs, canonical unpadded Base64, salt and digest lengths. Reject malformed or excessive parameters. A two-pass variant with all other parameters identical is recognized only to test upgrade detection. It cannot be created or accepted in a sealed 2B.2A store. Never substitute algorithms when installation or allocation fails.

The primitive checks an expected positive integer revision against a supplied credential snapshot and uses library verification. Wrong passwords or stale revisions return false. Malformed verifiers fail explicitly. This primitive authenticates no caller. Phase 2B.2B must read authoritative state, use uniform outward failures, equivalent work for unknown or disabled identities, throttle persistently, limit concurrent allocations and recheck status and both revisions before issuing authority. Use a fresh salt and conditional revision update for rehash after successful authentication.

## Linux wheel inventory

|Distribution|Installed version|License in wheel metadata|Purpose|
|---|---|---|---|
|argon2-cffi|25.1.0|MIT|Password API|
|argon2-cffi-bindings|25.1.0|MIT|Native Argon2 binding|
|cryptography|51.0.1|Apache-2.0 OR BSD-3-Clause|Ed25519 verification|
|cffi|2.1.1|MIT-0|Native interface|
|pycparser|3.12|BSD-3-Clause|C parser dependency|

The first three packages are pinned in requirements. The Windows validation command also fixes the observed transitive versions. Linux x86-64 binary installation and dependency checks succeeded. No private signing keys are installed. Verify upstream artifacts, hashes, bundled libargon2 and OpenSSL notices and applicable redistribution terms separately. Before packaging, lock and review all wheels per platform, preserve licenses, test frozen native imports, offline installation and upgrades and rehearse failure with a missing binding. Windows builds, binary hashes, slow-machine and concurrent-memory qualification remain pending. See [validation](VALIDATION_REPORT.md).
