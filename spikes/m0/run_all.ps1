# Re-runs every M0 gate from a clean state and logs command, exit code and time to results/m0/run_log.txt.
# Usage (repo root):  pwsh spikes/m0/run_all.ps1   (needs .venv312 with relate-db==1.5.0, see requirements.txt)
$root = Resolve-Path "$PSScriptRoot\..\.."
$py = Join-Path $root ".venv312\Scripts\python.exe"
$log = Join-Path $root "results\m0\run_log.txt"
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
Remove-Item (Join-Path $root "results\m0\stores") -Recurse -Force -ErrorAction SilentlyContinue
"M0 run started $(Get-Date -Format o)" | Set-Content $log
Set-Location "$root\spikes\m0"
$fail = 0
foreach ($s in "g1_install.py", "g2_persist.py", "g3_g4_graph.py", "g5_history.py", "g6_detector.py", "g7_oracle.py") {
    $t = Get-Date
    "`n=== $py $s ===" | Add-Content $log
    $out = & $py $s 2>&1 | Out-String
    $code = $LASTEXITCODE
    $out | Add-Content $log
    "exit_code=$code elapsed_s=$([math]::Round(((Get-Date) - $t).TotalSeconds, 1))" | Add-Content $log
    Write-Host "$s exit=$code"
    if ($code -ne 0) { $fail++ }
}
"M0 run finished $(Get-Date -Format o) failures=$fail" | Add-Content $log
exit $fail
