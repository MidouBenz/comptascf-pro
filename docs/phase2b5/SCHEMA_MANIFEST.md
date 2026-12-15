# Proposed schema manifest | 9-SCFE/1

Review notation only. No installable DDL or runtime object is supplied. The following closed catalog specifies the proposed column order, types, keys, constraints, named indexes and trigger expansion. Produce and independently compare literal sqlite_schema inventories after authorization and before any conversion.

## Base and notation

Use the exact [predecessor inventory](HISTORICAL_PRESERVATION_REPORT.md) including sqlite_sequence, autoindexes and missing_required_parties. Keep B unchanged structurally. In A retain every base object except the three candidate predicate substitutions below. No new view, user-defined unique index on an old table, virtual table, ALTER of existing columns or seed change.

Every relation below is a STRICT rowid table with literal name prefixed by `v9_`. Space separates columns. All are NOT NULL except suffix ? on the type. No defaults, AUTOINCREMENT, implicit timestamp or cascade. P and U denote PRIMARY KEY and UNIQUE in listed order. Each arrow is a deferred, initially deferred NO ACTION foreign key. Targets in this catalog use the prefix. Others are existing tables. If target columns are omitted use its P. Each `op:O` (including named columns of type O) references operations(operation), each V references users(user_id), each Q references request(q), each C references companies(id), each Y references fiscal_years(id), each L references entry_lines(id), each E references entries(id), each A references audit_log(event_id). These FKs apply even inside composite keys. Only durable validated facts use L/E.

* INTEGER types I signed, N nonnegative, K strictly positive, B in {0,1}. C/Y/A/L/E are K. TEXT types H lower-case 64 hex, U4 canonical UUIDv4 32 lower-case hex, O/V/Q U4, D real round-tripping YYYY-MM-DD, Z exact UTC per journal, Tn meaningful trimmed text of 1 to n Unicode code points, J canonical JSON object, W canonical signed decimal integer string (0 or optional minus and nonzero leading digit followed by digits). Braced lists are exact case-sensitive TEXT enums. For J require json_valid and reject duplicate keys, floats, unknown or missing fields by the payload rules below. Historical images are byte-preserved via evidence references, never normalized as new text.
* Each row with c,y requires matching owner of y. Each additional year, account, journal, source entry, line, party, operation, request, observation, parent, linked audit event or decision must resolve in its stated scope. Check by the insert gate and independent reread even where a single-column legacy FK exists. A scope unequal to the operation's is illegal except the explicitly ordered close pair and the installation-wide migration inventory. Rollover may reference its single close decision from the successor schedule, generated validation and contributor records. A request for a successor binds the predicted ID in its payload before the year exists.
* Column domains and equalities are mandatory. Use native STRICT, NOT NULL, PK, UNIQUE, FK, enum/range, length, null-pair and same-row arithmetic checks within safe bounds. The insert predicate below also enforces every domain, including canonical syntax, cross-row rules and exact integer comparisons. Derive aggregate values with arbitrary-precision integers. A future literal manifest must pin the exact SQL spelling, SQLite version and resulting hashes. There is no approved successor hash yet.

## Installation, decisions and periods

```text
boundary singleton:K conversion:U4 predecessor:H release:H schema_hash:H a_seq:K a_tip:H b_seq:K b_tip:H witness:H cutoff:N audit:H history:H security:H approval:H op:O
 P(singleton) U(conversion) U(op)
legacy c:C y:Y flag:B kind:{linked,flagged,open} image:H op:O
 P(c,y) U(y)
request q:U4 c:C y:Y? kind:{chart,schedule,restrict,release,resolve_edit,resolve_delete,resolve_validate,clearance,finalize,close} subject:J reason:T240 revision:H evidence:H maker:V person:U4 credential:K authorization:K membership:K issued:Z expires:Z op:O
 P(q) U(op) (person)->principals(person)
decision q:Q verdict:{execute,reject} checker:V person:U4 credential:K authorization:K membership:K proof:H at:Z op:O
 P(q) U(op) (person)->principals(person)
schedule c:C y:Y rev:K prior:K? first:D last:D calendar:{month,exception} evidence:H q:Q op:O
 P(c,y,rev) U(q) (c,y,prior)->schedule
period c:C y:Y rev:K n:K first:D last:D op:O
 P(c,y,rev,n) U(c,y,rev,first) U(c,y,rev,last) (c,y,rev)->schedule
transition c:C y:Y rev:K n:K step:K was:{OPEN,RESTRICTED} becomes:{OPEN,RESTRICTED,LOCKED} effective:D at:Z cutoff:N drafts:N controls:H q:Q op:O
 P(c,y,rev,n,step) U(q) U(op) (c,y,rev,n)->period
clearance c:C y:Y item:U4 cutoff:D category:{liaison,suspense,transfer,cash,inventory,cutoff} age:N finding:H disposition:{verified,held} evidence:H q:Q op:O
 P(c,y,item) U(q)
clearance_line c:C y:Y item:U4 line:L amount:I op:O
 P(c,y,item,line) (c,y,item)->clearance
```

singleton=1. Boundary pins approved source and target manifests, both predecessor heads and current audit cutoff in addition to installation_state's earlier boundary. Exactly one legacy row per original year. A linked source requires flag=1. A destination alone is not closed. Chart is the sole company-only request (y NULL). Store each actor's real principals.person pair. Both must match the user, differ across the decision and pass fresh membership checks. Request has 900-second maximum lifetime. Validate issue < expiry and issue ≤ decision < expiry. Only one terminal decision, with execute and all authorized effects in its op or reject with none. An expired or stale request never executes.

subject is the canonical plan object with exact keys `scope, target, before, after, inputs, reminder`. scope is ordered company and year IDs, target the matrix resource keys, before/after the corresponding ordered old/new row projections or empty arrays, inputs the ordered supporting SHA-256 references, reminder the close acknowledgment digest or null. Use placeholders for operation-generated values as specified in [journal](JOURNAL_CONTRACT.md). Keep detail artifacts under restricted custody and verify their availability. Enforce exact correspondence of kind, subject, revision, effective scope, q, decision.op and effect set. No free-form patch mechanism.

For a chart or schedule the decision and all newly adopted rows share the same operation. first ≤ last. Revision 1 has NULL prior, later prior=rev−1 and current. Enforce the full [partition and state rules](PERIOD_LIFECYCLE_AND_TRANSITIONS.md) before permitting the header. Reject intersecting periods within a revision on insert (old.first ≤ new.last and new.first ≤ old.last). step is prior maximum + 1 starting at 1. Explicitly test was against current state and the allowed pair. A clearance must identify every and only the original lines, signed debit less credit, cutoff, age basis and documentary findings. Held never clears. Supersede a finding only by a fresh request naming its previous decision and current evidence.

## Master meaning and voucher facts

```text
identity c:C account:K code:T160 image:H op:O
 P(c,account) U(c,code) U(account) (account)->accounts(id)
observation c:C account:K obs:U4 audit:A? side:{current,before,after} image:H known_from:D? source:H? op:O
 P(c,account,obs) U(obs) U(audit,side)
chart c:C ver:K prior:K? first:D last:D reference:H policy:H source:H q:Q op:O
 P(c,ver) U(c,first) U(q) (c,prior)->chart
meaning c:C ver:K account:K code:T160 parent:K? class:K kind:{detail,summary} side:{D,C} party:B active:B ar:T240 fr:T240 en:T240 meaning:H source:H op:O
 P(c,ver,account) U(c,ver,code) (c,ver)->chart (c,account)->identity (c,ver,parent)->meaning
revision c:C y:Y entry:K r:K previous:K? action:{create,edit,delete,generated} journal:K number:T160 day:D audit:A capture:K at:Z chart:K schedule:K period:K maker:V editor:V image:H op:O
 P(c,y,entry,r) U(audit) U(c,y,capture) U(op) (c,y,entry,previous)->revision (journal)->journals(id) (c,chart)->chart (c,y,schedule,period)->period
source c:C y:Y entry:K r:K category:{voucher,rollover,import,reversal,initial,correction,unfinished} doc_day:D? ref:T160? source_id:T160? purpose:T240? batch:O? file_hash:H? original:K? evidence:H? op:O
 P(c,y,entry,r) (c,y,entry,r)->revision (batch)->import_batches(operation_id)
source_line c:C y:Y entry:K r:K ordinal:K line:K audit:A chart:K account:K party:K? debit:N credit:N sheet:T160? coordinate:K? original_line:K? image:H op:O
 P(c,y,entry,r,ordinal) U(c,y,entry,r,line) U(audit) (c,y,entry,r)->source (c,chart,account)->meaning (party)->tiers(id)
validation c:C y:Y entry:E r:K day:D schedule:K period:K chart:K seq:K at:Z validator:V audit:A policy:H proof:H q:Q? op:O
 P(c,y,entry) U(entry) U(c,y,seq) U(audit) U(op) (c,y,entry,r)->source (c,y,schedule,period)->period (c,chart)->chart
```

Use observation.audit NULL iff current, one current per identity. Every surviving before/after image must be retrievable by hash and event, even for deleted accounts (no live FK). Require known_from and source both NULL at conversion. No implicit effective date. If a historical value cannot fit a new domain retain the original, inventory by hash and hold affected adoption. Refuse unsafe conversion where faithful identity is impossible. No truncation. chart follows the same predecessor rule as schedule, first ≤ last and no same-company interval overlap across versions. Enforce [chart rules](JOINT_V9_PERSISTENCE_CONTRACT.md) including 1–7 class matching first digit, unique code-to-identity correspondence and strict acyclic prefix inheritance.

For a generated opening require a real reviewed closing document (document date, reference, ID, purpose and evidence), separate from its effective day and generated AN reference. For each action capture the header event, exact new lines (deleted images for delete) and corresponding line events. Match line IDs, order and images, one positive side per line, matching chart, party and schedule. Preserve displaced lines via previous revision and operation audit group. First r=1 with NULL previous, then contiguous and no revision after validation or delete. First edit of an attributable SCFD draft binds the predecessor audit chain in image proof. No deletion of an unadopted draft. Number stays fixed. Add one source per revision. Unfinished is draft-only with no locator. Ordinary validation requires complete source fields through purpose plus evidence, generated requires the linked source year in original and authorized close document. No batch, sheet, coordinate, file_hash or original_line on these paths. Other categories reserved and rejected. A generated revision binds requester and executor with q on validation. Ordinary validator must differ by person from maker and editor. Verify actual validation event image, input revision and exact applicability again, including schedule and chart. A closing operation generates at most one AN.

## Controls, opening, settlement and classification

```text
run c:C y:Y run_id:U4 first:D last:D stage:{projected,stored,review} revision:H inputs:H entries:N lines:N result:{pass,fail} proof:H op:O
 P(c,y,run_id) U(run_id)
comparison c:C y:Y run_id:U4 test:K ordinal:K dimension:H expected_d:W expected_c:W actual_d:W actual_c:W delta_d:W delta_c:W expected_count:N actual_count:N membership:H result:{pass,fail} op:O
 P(c,y,run_id,test,ordinal) (c,y,run_id)->run
roll c:C src:Y dst:Y opening:E? q:Q reminder:H backup:H controls:H external_tie:H at:Z op:O
 P(c,src) U(src) U(dst) U(opening) U(q) U(op) (src)->fiscal_closings(source_id)
position c:C src:Y pos:K account:K? party:K? mode:{balance,result} net:I dest_line:L? allocation:{supported,unresolved,none} evidence:H op:O
 P(c,src,pos) U(dest_line) (c,src)->roll (c,account)->identity (party)->tiers(id)
contributor c:C src:Y pos:K ordinal:K entry:E line:L account:K party:K? ver:K? obs:U4? debit:N credit:N signed:I residual:I? vat:H? evidence:H op:O
 P(c,src,pos,ordinal) U(c,src,line) (c,src,pos)->position (c,account)->identity (c,ver,account)->meaning (c,account,obs)->observation (party)->tiers(id)
settlement c:C src:Y pos:K allocation:U4 leg:K ordinal:K day:D applied:I prior:I residual:I evidence:H q:Q op:O
 P(c,src,pos,allocation,leg) U(allocation,leg) (c,src,pos,ordinal)->contributor
lot c:C lot:U4 origin:Y? recognized:Y amount:W policy:H form:H? evidence:H op:O
 P(c,lot) U(lot)
lot_link c:C src:Y pos:K ordinal:K lot:U4 amount:I op:O
 P(c,src,pos,ordinal,lot) (c,src,pos,ordinal)->contributor (c,lot)->lot
lot_action c:C lot:U4 step:K mode:{outstanding,virtual,actual} day:D? authority:H? minutes:H? entry:E? line:L? prior:W applied:W residual:W q:Q op:O
 P(c,lot,step) (c,lot)->lot
classification c:C y:Y line:L part:K schedule:K amount:I instrument:H? term:H? event:H? rights:H? lot:U4? evidence:H q:Q op:O
 P(c,y,line,part) (c,y,schedule)->schedule (c,lot)->lot
```

Each run covers one owned interval, first ≤ last, all ten test IDs 1–10 with contiguous detail ordinals, exact actual minus expected differences and membership evidence. Provide reconstructible typed input and difference sets by digest. A missing group fails. Post-commit and read-only runs use the same proof shape in protected B-linked artifacts, never amend A. Check roll against the exact four-column closing tuple including nullable opening, matching destination owner, contiguous dates and same operation. A position has dest_line NULL iff net zero. Enforce one balance position per (account, party including NULL), one separate result group if performance contributors exist. Account NULL iff zero result group. See [lineage](OPENING_CONTRIBUTOR_LINEAGE.md) for zero result, unknown allocations, original line coverage and conservation. Exactly one ver or obs per contributor. Require sequential allocation legs, paired proof and no repeated application. Reconcile lot_link splits and lot_action residual sequence. Actual mode requires dated decision and matching validated entry/line. Only supported outstanding facts can be retained in rollover. Disallow independent settlements, allocation postings, virtual presentation and classification writes in this revision. Future classification parts would require exact signed sum and side by source line. No schedule, term, rights or result inference.

## Explicit non-unique indexes

Each line is index name, table (prefix implicit on table), then ascending columns with BINARY collation. No other added indexes beyond P/U autoindexes.

```text
v9_period_end period c y rev last
v9_chart_end chart c last
v9_request_scope request c y kind issued
v9_observation_account observation c account audit
v9_source_locator source c y source_id doc_day
v9_line_origin source_line c y line
v9_validation_day validation c y day seq
v9_run_interval run c y first last
v9_contributor_entry contributor c src entry line
v9_settlement_item settlement c src pos ordinal
v9_lot_history lot_link c lot src
v9_class_position classification c y lot line
```

## Exact trigger families and positive predicates

All definitions below are proposed row triggers. T is the full physical table name. A is the uppercase action and a its lower-case spelling. `values(X)` expands to every X.column argument in declared order (including NULLs, excluding implicit rowid). Use OLD only for DELETE, NEW only for INSERT, OLD then NEW for UPDATE. The predicate must return integer 1. Missing functions, NULL, exception, exhausted authority or any mismatch abort the operation. Check independent BEFORE predicates without assuming a firing order. A parent deletion may trigger its audit before the parent gate. Match nested audit effects to the prepared plan and check their durable order at seal.

|Instances|Name, timing and target|Complete refusal rule|
|---|---|---|
|27 × 1|T_insert BEFORE INSERT on each new T|Abort with `SCFE evidence` if a P or U collision exists, an explicit rowid conflicts, or `scfe_fact(T,NEW.rowid,values(NEW)) IS NOT 1`. Collision means an existing row with every column in that key equal and non-NULL. Also reject a second current observation by (c,account) or duplicate balance position with NULL party.|
|27 × 2|T_update BEFORE UPDATE and T_delete BEFORE DELETE on each new T|Always abort with `SCFE immutable`.|
|7|v9_T_a BEFORE A on each of the exact seven journal_schema.GATES pairs|Abort with `SCFE scope` when `scfe_row(T,A,images) IS NOT 1`. images expands to values for OLD/NEW as above. Keep each existing candidate_T_a invoking journal_gate too.|
|3 substitutions|candidate_fiscal_years_insert, candidate_fiscal_years_update, candidate_fiscal_closings_insert BEFORE respective action on named table|Retain the original candidate_schema body raising ABORT `Candidate write blocked`. Replace the unconditional predicate by `scfe_close(T,A,images) IS NOT 1`. No other substitution.|
|1|v9_seal BEFORE INSERT on operations|Abort with `SCFE incomplete` when `scfe_seal(NEW.seq,NEW.event,NEW.operation,NEW.body) IS NOT 1`. Still require candidate_operations_append and the original stream immutability guards.|

T and A in calls are literal strings. Abort means SQLite RAISE(ABORT, message) and mandatory outer rollback. Proposed totals are **54 tables, 278 triggers, one view** in A (189 + 81 + 7 + 1 triggers, replacements count once). B retains one table and three guards. All 35 remaining unconditional business freezes stay unconditional, including entry_lines UPDATE. No disabled guards during accounting writes.

**Connection interface.** Register functions only on a private reserved writer for a single fixed command. Bind their closure to connection identity, active transaction, live authorization, verified scope, current policy and immutable ordered effect plan. No caller SQL, callback, arbitrary kind, function registration, dynamic patch, REPLACE, UPSERT, OR IGNORE or DDL. Use FK and recursive triggers ON, trusted schema inventory and audit.authorize. Deny direct sqlite_sequence writes, extensions, ATTACH, writable schema and trigger/pragma changes. Engines may expose an undefined NEW.rowid for an auto-assigned INSERT. Never authorize on that value. Use explicit new rowids for new evidence, require next max+1. For inherited generated IDs retain the SCFD insert convention and compare actual IDs and high-water marks to the predictions before sealing.

* scfe_fact verifies exactly one anticipated tuple for the operation, domains, ownership, cross-row uniqueness, prior chain, eligibility and permissions above. Permit only [matrix](PERIOD_ENFORCEMENT_MATRIX.csv) effects. Resolve deferred references to planned rows, then require actual parents and full partition, complete controls and conservation at seal. No new writes after sealing.
* scfe_row validates all known before/after fields against the plan and rejects any change outside it. Bind generated times to the transaction statement's SQLite time and verify stored images. For entries check both date contexts, owner, journal, status and number. For lines check corresponding parent snapshots, ordinal, amounts, meaning and party. For cascades require the exact pre-captured parent, matching deletion operation and ledger of expected line IDs. Reject orphan adoption. audit_meta permits only id=1, unchanged activated_at, NULL→op, op→op trigger writing 0→1→0 pairs, op→NULL at rest. audit_log permits only original trigger images for that token, ordered scope and NULL actor. Retain candidate_link, journal_link and deferred FK. Never open audit_meta for metadata-only work.
* scfe_close accepts only the consumed close proposal's predicted new open year, exact fiscal_closings tuple after reconciliation and final source 0→1 with all other fields unchanged, in that order. Require original closing_allowed for the exact tuple and phase1d guards. The original journal_gate and journal_link implementations on this connection must admit only the predicted private AN and actual audit scope at each step.
* scfe_seal compares the single staged canonical header with recomputed table differences, all expected triggers and links, proof objects and counts, no unresolved temporary state and the permitted final values. Validate FKs including the deferred operation links **after** header insertion. Require exactly one header and compare both chains before commit. Any skipped, duplicate, reordered or extra event, link, row or counter delta rolls back even if SQLite reported statement success. Outside the trusted writer, a client with arbitrary file, DDL or process control remains a security boundary requiring independent evidence and OS protection.
