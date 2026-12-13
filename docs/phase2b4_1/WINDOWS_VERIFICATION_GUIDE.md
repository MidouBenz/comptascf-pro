# Independent Windows verification

The owner reported 729 passes and one strict XFAIL for a722976. The corrective build needs its own Windows verification. Use a private PowerShell console with Git, Python 3.12 x64, a trusted dependency source and a clean clone of MidouBenz/comptascf-pro. Start at the root of that clone. Keep the original worktree untouched. Never point a command at an owner's database or start main.py. Use one console for the blocks below. Paste the full implementation SHA from the review report when prompted. The branch must still point at that exact commit. A changed head requires a new review.

## Pin and isolate

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
function Invoke-ReviewCommand {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed with exit code $LASTEXITCODE" }
}
$base = '1f688f377ad8c99aebaa5d4247e9b2df172e0adf'
$reviewed = 'a722976c9d0ee7405e1bfbeb7c9668b90a5324ed'
$head = Read-Host 'Paste the full 40-character Phase 2B.4.1 SHA from the implementation report'
if ($head -cnotmatch '^[a-f0-9]{40}$' -or $head -eq $base -or $head -eq $reviewed) { throw 'Invalid pin' }
$branch = 'phase2b4-chart-posting-controls'
$root = (Resolve-Path (Invoke-ReviewCommand git @('rev-parse','--show-toplevel'))).Path
if ($PWD.Path -ne $root) { throw 'Start at the repository root' }
$remote = Invoke-ReviewCommand git @('remote','get-url','origin')
if ($remote -notmatch '^(https://github\.com/|git@github\.com:)MidouBenz/comptascf-pro(\.git)?$') { throw 'Wrong origin' }
if (Invoke-ReviewCommand git @('status','--porcelain')) { throw 'Use a clean clone' }
Invoke-ReviewCommand git @('fetch','--no-tags','origin',"refs/heads/${branch}:refs/remotes/origin/$branch",'refs/tags/phase2b3-complete:refs/tags/phase2b3-complete')
if ((Invoke-ReviewCommand git @('rev-parse','phase2b3-complete^{commit}')) -ne $base) { throw 'Wrong tag' }
if ((Invoke-ReviewCommand git @('rev-parse',"refs/remotes/origin/$branch")) -ne $head) { throw 'Wrong branch tip' }
if ((Invoke-ReviewCommand git @('rev-parse',"$reviewed^")) -ne $base) { throw 'Wrong reviewed baseline' }
if ((Invoke-ReviewCommand git @('rev-parse',"$head^")) -ne $reviewed) { throw 'Unexpected parent' }
$tree = Join-Path $env:TEMP ("scf241-" + [guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $tree) { throw 'Path already exists' }
Invoke-ReviewCommand git @('worktree','add','--detach',$tree,$head)
Set-Location -LiteralPath $tree
function Assert-ReviewTree {
    if ($PWD.Path -ne $tree -or !(Test-Path -LiteralPath '.\tests\posting_evidence_demo.py')) { throw 'Wrong directory' }
    if ((Invoke-ReviewCommand git @('rev-parse','HEAD')) -ne $head) { throw 'Wrong commit' }
    if (Invoke-ReviewCommand git @('status','--porcelain','--untracked-files=no')) { throw 'Tracked file changed' }
}
Assert-ReviewTree
$env:PYTHONPATH = $null
$env:PYTHONHOME = $null
$env:PYTHONUTF8 = '1'
Invoke-ReviewCommand py @('-3.12','-m','venv','.venv')
$python = Join-Path $tree '.venv\Scripts\python.exe'
function Invoke-ReviewPython {
    param([string[]]$Parameters)
    Assert-ReviewTree
    Invoke-ReviewCommand $python $Parameters
}
Invoke-ReviewPython @('-m','pip','install','-r','requirements.txt')
Invoke-ReviewPython @('-m','pip','check')
```

## Regressions, financial checks and demonstration

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$chart = 'tests/test_phase2b4_chart_posting.py'
$patch = 'tests/test_phase2b4_1_evidence.py'
$journal = 'tests/test_phase2b3_event_journal.py'
Invoke-ReviewPython @('-m','pytest','-q','-rxXs')
Invoke-ReviewPython @('-m','compileall','-q','app','tests','main.py')
Invoke-ReviewPython @('-m','pytest','-q','-rxXs',$chart)
Invoke-ReviewPython @('-m','pytest','-q','-rxXs',$patch)
Invoke-ReviewPython @('-m','pytest','-q','-rxXs',$journal)
Invoke-ReviewPython @('-m','pytest','-q',$patch,'tests/test_phase1b3_reversals.py','-k','history or historical_null_reference_inverse or full_inverse_and_dated_reports')
Invoke-ReviewPython @('-m','pytest','-q',$chart,'-k','inactive_history_and_closing or report_sources or result_vintages')
Invoke-ReviewPython @('-m','pytest','-q',$chart,$journal,'-k','financial_history or scfc_preservation_manifest or interrupted_conversion or signed_checkpoint_and_backup or acknowledgment_restart')
Invoke-ReviewPython @('-m','pytest','-q',"${chart}::test_reference_inventory",'tests/test_phase2b1_company_isolation.py::test_demo_and_guards',"${chart}::test_release_inventory")
Invoke-ReviewPython @('-m','tests.chart_baseline_probes')
Invoke-ReviewPython @('-m','tests.chart_posting_demo')
Invoke-ReviewPython @('-m','tests.posting_evidence_demo')
Assert-ReviewTree
```

Compare with [the Linux report](VALIDATION_REPORT.md). Confirm all S25 refusals, retained inactive 512 at 1,973,510.00 DZD and zero financial differences. The evidence demo must reject the mixed workbook and validate only the repaired draft. Stop on additional skips, failures, a changed XFAIL, fingerprint mismatch or any nonzero financial difference. Check the results for both conversion fixtures. Preserve sanitized output only.

## Native Qt

```powershell
$env:QT_QPA_PLATFORM = 'windows'
Invoke-ReviewPython @('-m','pytest','-q',$chart,'tests/test_phase1b1_posting.py','-k','qt_review or journal_read_only_then_duplicate_and_validate')
Invoke-ReviewPython @('-m','tests.chart_posting_demo','--gui')
```

Use an interactive console without redirection, transcripts or screen sharing. The second command prints a temporary password only in GUI mode. Sign in as Lead with that run's password. Use the visible Qt password field. No hidden console input is requested. Switch the language before sign-in and repeat with fresh runs for French, English and Arabic. Verify RTL in Arabic. Open the chart, change permitted scope, inspect parent, kind, activity, party, usage and eligibility. Confirm that no edit is available. Inspect the restricted journal and confirm that voucher contents are absent. Close the dialog and log out. Verify that the ordinary accounting window never opens. The temporary accounts, keys and books are discarded on normal exit. Do not save the password. Record OS, Python and Qt versions, SHA, locale, results and deviations separately. Native session lock, suspension and distinct-user ACL verification still require independent testing.

To finish, return to the original clone and remove only this generated worktree.

```powershell
Assert-ReviewTree
Set-Location -LiteralPath $root
Invoke-ReviewCommand git @('worktree','remove',$tree)
```
