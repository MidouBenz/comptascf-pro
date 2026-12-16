# Windows verification | pending owner evidence

This branch is at the specification checkpoint. The following PowerShell procedure verifies the **existing baseline only**. Use Git and Python 3.12 x64, an isolated local account and a private temporary directory. No normal working directory, existing books, shared drive, reusable credentials or production custody. The test and demo modules create disposable data. Do not start main.py or a migration utility.

```powershell
$ErrorActionPreference = 'Stop'
function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE)" }
}
$root = Join-Path $env:TEMP ("SCF-review-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
Set-Location $root
$sha = 'da574ee9dff6aa231faf2d7c95b715a02bdc3b65'
Invoke-Checked git @('clone','--no-checkout','https://github.com/MidouBenz/comptascf-pro.git','review')
Invoke-Checked git @('-C','review','fetch','--no-tags','origin',$sha)
Invoke-Checked git @('-C','review','worktree','add','--detach','../isolated',$sha)
Set-Location (Join-Path $root 'isolated')
if ((git rev-parse HEAD) -ne $sha) { throw 'Wrong revision' }
Invoke-Checked py @('-3.12','-m','venv','.venv')
$python = (Resolve-Path '.venv\Scripts\python.exe').Path
Invoke-Checked $python @('-VV')
Invoke-Checked $python @('-m','pip','install','-r','requirements.txt')
$env:QT_QPA_PLATFORM = 'offscreen'
Invoke-Checked $python @('-m','pytest','-q','-rxXs')
Invoke-Checked $python @('-m','compileall','-q','app','tests','main.py')
Invoke-Checked $python @('-m','tests.chart_baseline_probes')
Invoke-Checked $python @('-m','tests.chart_posting_demo')
Invoke-Checked $python @('-m','tests.posting_evidence_demo')
Invoke-Checked $python @('-m','pytest','-q','-rxXs','tests/test_phase2b3_event_journal.py','-k','financial_history or interrupted_conversion or signed_checkpoint_and_backup')
```

Compare to the [Linux baseline](VALIDATION_REPORT.md). Report actual counts, versions, timing and any discrepancy. No owner acceptance inferred. The pinned SHA above is the predecessor. A final implementation SHA, dedicated 2B.5 tests, conversion demo and restricted SCFE launcher do not exist at this gate. Replace this procedure with exact reviewed commands pinned to that later commit before seeking implementation acceptance.

## Manual evidence to request after approval and implementation

1. Capture the detached SHA, test summary and financial reconciliation before and after conversion. Expect all nine deltas zero, 13/38/232 original rows and the original trigger hash.
2. Capture Arabic RTL and French/English company/year and period screens, partial boundaries and legacy status. An administrator alone sees no accounting data. A revoked session clears the projection.
3. Show a permitted draft and an independent validation. Self-approval, expired requests, locked date moves and mixed imports leave no number or balance change. Capture each refusal and masked evidence reference.
4. Show the OD monthly drill-through, 40/160 sides, empty month, separate drafts and AN, 411 D80 with three unresolved contributors and the predecessor edition. No final issuance.
5. Capture zero-draft reminders in all three languages, cancellation, failed backup hold and absence of a successor. Only after recovery approval demonstrate two controlled rollovers and a blocked duplicate.
6. Capture lost acknowledgment and offline reconciliation with unchanged entry count, stale witness quarantine and denial of file access under a separate OS identity. Exclude credentials, signing material, personal details, live paths and raw custody contents.
