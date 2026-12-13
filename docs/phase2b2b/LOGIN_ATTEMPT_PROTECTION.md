# Bounded login attempts

The candidate supports exactly one principal. One installation-wide counter covers that account, unknown usernames, unlocks and verification for password changes. This avoids username-dependent delays and unbounded maps. The reviewed multi-user design will require separate account and installation limits.

|Consecutive reservations|Minimum spacing from last reservation|
|---|---|
|1–4|No extra wait|
|5|1 second|
|6–13|2, 4, 8, 16, 32, 64, 128, 256 seconds|
|14 or more|300 seconds|

A nonblocking process slot bounds simultaneous authentication hash allocations to one. A separate nonblocking vault file lock serializes participating processes throughout verification. Contenders fail or receive a temporary retry. No job queue accumulates and no SQLite write lock spans password hashing. Enrollment remains a separate supervised maintenance procedure.

Before hashing, the service atomically replaces and syncs the restricted external checkpoint with its binding, saturated count and UTC nanosecond start time. No submitted names or passwords are stored. A crash, interrupted submission, resource failure or rejected new password can consume a slot. Refused early retries do not extend the deadline. Verified login or completed change resets the counter. Wait for the indicated interval and retry with the current secret. There is no permanent disablement or unauthenticated reset. Sustained contention or attempts can still deny availability.

The service uses monotonic elapsed time as a lower bound on the wait for an observed reservation. On UTC regression it records an anomaly in memory and rebases the delay to a bounded full interval. A restart or another process must rely on persisted wall time. A forward change across restarts, deliberate clock manipulation, loss of local evidence or coordinated rollback can defeat timing protections. Protect the clock and external state independently. A database-only restore cannot clear attempts. Missing, malformed or mismatched checkpoints stop login. Never delete them to reset counters. The record size is bounded in normal operation. Inspect interrupted temporary publications offline.

Online limits do not protect copied verifiers from offline guessing. Review slow hardware, wider blocklist coverage, abuse handling and trusted time before deployment.
