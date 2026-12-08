# Clean_Install_Check rerun (M6 task 12.3, after the install instructions changed). Run from anywhere: powershell -File run.ps1
# One blocking Start-Process per command; exit code, elapsed time and output saved per step.
$ErrorActionPreference = 'Continue'
$Out  = $PSScriptRoot
$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$Tmp  = Join-Path $env:TEMP ('m6ci_' + [guid]::NewGuid().ToString('N').Substring(0, 8))
$Clone = Join-Path $Tmp 'clone'
$Venv  = Join-Path $Tmp 'venv'
$Store = Join-Path $Tmp 'store'
$Py    = Join-Path $Venv 'Scripts\python.exe'
$Exe   = Join-Path $Venv 'Scripts\opsmem.exe'
$HostName = (hostname)
New-Item -ItemType Directory -Force -Path $Tmp | Out-Null
$env:PYTHONPATH = $null          # opsmem must come from the clone's editable install
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
$env:PYTHONUTF8 = $null
$Summary = New-Object System.Collections.Generic.List[string]

function Run-Step([string]$Name, [string]$File, [string[]]$StepArgs, [string]$Cwd, [int]$TimeoutSec = 900) {
    $o = Join-Path $Out "$Name.stdout.txt"; $e = Join-Path $Out "$Name.stderr.txt"
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $File -ArgumentList $StepArgs -WorkingDirectory $Cwd -NoNewWindow -PassThru `
         -RedirectStandardOutput $o -RedirectStandardError $e
    $null = $p.Handle   # cache the handle so ExitCode is readable after exit
    if (-not $p.WaitForExit($TimeoutSec * 1000)) { $p.Kill(); $code = -999 } else { $p.WaitForExit(); $code = $p.ExitCode }
    $sw.Stop()
    $meta = @("name: $Name", "command: $File $($StepArgs -join ' ')", "cwd: $Cwd", "exit_code: $code", ("elapsed_s: {0:N2}" -f $sw.Elapsed.TotalSeconds))
    Set-Content -Path (Join-Path $Out "$Name.meta.txt") -Value $meta -Encoding utf8
    $Summary.Add("$Name exit=$code elapsed_s=$('{0:N2}' -f $sw.Elapsed.TotalSeconds)")
    return $code
}

function Native-List([string]$Name) {
    $sp = Join-Path $Venv 'Lib\site-packages'
    $lines = Get-ChildItem -Path $sp -Recurse -Include *.pyd, *.dll -ErrorAction SilentlyContinue | ForEach-Object {
        $rel = $_.FullName.Substring($sp.Length + 1)
        $pkg = $rel.Split('\')[0]
        "{0}`t{1}`t{2}" -f $pkg, $rel, $_.Length
    }
    if (-not $lines) { $lines = @('(none)') }
    Set-Content -Path (Join-Path $Out "$Name.txt") -Value (@("package`tfile`tbytes") + $lines) -Encoding utf8
}

try {
    # 1. clone (local path, no network) and fixtures/m1 check
    $c = Run-Step 'step01_clone' 'git' @('clone', '--branch', 'feature/m6-release', $Repo, $Clone) $Tmp
    Set-Content (Join-Path $Out 'step01_clone_head.txt') ((git -C $Clone rev-parse HEAD) + "`nfixtures/m1 present in clone: $(Test-Path (Join-Path $Clone 'fixtures\m1'))") -Encoding utf8

    # 2. venv, versions
    Run-Step 'step02_venv' 'py' @('-3.12', '-m', 'venv', $Venv) $Tmp | Out-Null
    Run-Step 'step02_python_version' $Py @('--version') $Tmp | Out-Null
    Run-Step 'step02_pip_version' $Py @('-m', 'pip', '--version') $Tmp | Out-Null

    # Phase 1
    Run-Step 'p1_pip_install' $Py @('-m', 'pip', 'install', '-e', $Clone) $Clone | Out-Null
    Run-Step 'p1_pip_freeze' $Py @('-m', 'pip', 'freeze') $Clone | Out-Null
    Copy-Item (Join-Path $Out 'p1_pip_freeze.stdout.txt') (Join-Path $Out 'pip_freeze_phase1.txt') -Force
    Native-List 'native_extensions_phase1'
    Copy-Item (Join-Path $Out 'check_imports.py') (Join-Path $Tmp 'check_imports.py') -Force
    Run-Step 'p1_imports' $Py @((Join-Path $Tmp 'check_imports.py')) $Tmp | Out-Null

    Run-Step 'p1_demo_clone' $Py @('-m', 'opsmem', 'demo') $Clone | Out-Null
    Run-Step 'p1_demo_other' $Py @('-m', 'opsmem', 'demo') $Tmp | Out-Null
    $h1 = (Get-FileHash (Join-Path $Out 'p1_demo_clone.stdout.txt') -Algorithm SHA256).Hash.ToLower()
    $h2 = (Get-FileHash (Join-Path $Out 'p1_demo_other.stdout.txt') -Algorithm SHA256).Hash.ToLower()
    Run-Step 'p1_demo_json' $Py @('-m', 'opsmem', 'demo', '--json') $Clone | Out-Null
    $hj = (Get-FileHash (Join-Path $Out 'p1_demo_json.stdout.txt') -Algorithm SHA256).Hash.ToLower()
    Run-Step 'p1_demo_json_other' $Py @('-m', 'opsmem', 'demo', '--json') $Tmp | Out-Null
    $hj2 = (Get-FileHash (Join-Path $Out 'p1_demo_json_other.stdout.txt') -Algorithm SHA256).Hash.ToLower()
    $expected = 'dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852'
    Set-Content (Join-Path $Out 'demo_hashes.txt') @(
        "demo text sha256 clone : $h1", "demo text sha256 other : $h2", "byte-identical text: $($h1 -eq $h2)",
        "demo --json sha256 clone: $hj", "demo --json sha256 other: $hj2", "expected json sha256: $expected",
        "json matches expected: $($hj -eq $expected)", "json identical across dirs: $($hj -eq $hj2)") -Encoding utf8

    Run-Step 'p1_console_help' $Exe @('--help') $Tmp | Out-Null
    Run-Step 'p1_console_demo' $Exe @('demo', '--scenario', 'familiar_success') $Tmp | Out-Null
    Run-Step 'p1_console_demo_default' $Exe @('demo') $Clone | Out-Null
    Run-Step 'p1_usage_error' $Py @('-m', 'opsmem', 'demo', '--nope') $Clone | Out-Null
    Run-Step 'p1_evaluate_clone' $Py @('-m', 'opsmem', 'evaluate') $Clone | Out-Null
    Run-Step 'p1_evaluate_other' $Py @('-m', 'opsmem', 'evaluate') $Tmp | Out-Null
    Run-Step 'p1_seed' $Py @('-m', 'opsmem', 'seed', '--out', $Store) $Clone | Out-Null
    Run-Step 'p1_inspect' $Py @('-m', 'opsmem', 'inspect', '--store', $Store, '--procedure-version', 't4101-procedure_1-v1') $Clone | Out-Null
    Run-Step 'p1_check_rev1' $Py @('-m', 'opsmem', 'check', '--store', $Store, '--state', 'fixtures/m4/demo/states/unfamiliar_harm.json', '--procedure-version', 't4101-procedure_1-v1', '--contract-revision', '1') $Clone | Out-Null
    Run-Step 'p1_check_rev2' $Py @('-m', 'opsmem', 'check', '--store', $Store, '--state', 'fixtures/m4/demo/states/unfamiliar_harm.json', '--procedure-version', 't4101-procedure_1-v1', '--contract-revision', '2') $Clone | Out-Null

    # Phase 2
    Run-Step 'p2_pip_install' $Py @('-m', 'pip', 'install', '-e', "$Clone[dev]") $Clone | Out-Null
    Run-Step 'p2_pip_freeze' $Py @('-m', 'pip', 'freeze') $Clone | Out-Null
    Copy-Item (Join-Path $Out 'p2_pip_freeze.stdout.txt') (Join-Path $Out 'pip_freeze_phase2.txt') -Force
    Native-List 'native_extensions_phase2'
    Run-Step 'p2_imports' $Py @((Join-Path $Tmp 'check_imports.py')) $Tmp | Out-Null
    # The clean-clone subset command exactly as documented in docs/INSTALL.md step 7 (a).
    Run-Step 'p2_pytest' $Py @('-m', 'pytest',
        'tests/unit/test_m5_demo_bundle_props.py', 'tests/integration/test_m5_demo_bundle.py',
        'tests/integration/test_m5_cli_demo.py', 'tests/unit/test_m6_claim_scan.py',
        'tests/unit/test_m6_command_scan.py', 'tests/unit/test_m6_packaging.py',
        '-rs', '-q') $Clone 1500 | Out-Null
    # Evidence for the "fail without fixtures/m1" claim: the eight M4 files that read it without a skip guard.
    Run-Step 'p2_pytest_m4_unguarded' $Py @('-m', 'pytest', '-q', '--continue-on-collection-errors', '-p', 'no:cacheprovider',
        'tests/integration/test_m4_contract_store.py', 'tests/integration/test_m4_contract_fixtures.py',
        'tests/integration/test_m4_contracts_relate.py', 'tests/integration/test_m4_gateway_relate.py',
        'tests/integration/test_m4_demo_scenarios.py', 'tests/evaluation/test_m4_base_parity.py',
        'tests/evaluation/test_m4_authoring_isolation.py', 'tests/evaluation/test_m4_replay_synthetic.py') $Clone 1500 | Out-Null
}
finally {
    Set-Content (Join-Path $Out 'steps_summary.txt') $Summary -Encoding utf8
    # Redact host name and temporary paths, then delete clone, venv and store.
    $targets = @($Tmp, $env:TEMP, (Get-Item $env:TEMP).FullName, $env:USERPROFILE)
    try { $targets += (New-Object -ComObject Scripting.FileSystemObject).GetFolder($Tmp).ShortPath } catch {}
    Get-ChildItem $Out -File | Where-Object { $_.Extension -in '.txt' } | ForEach-Object {
        $t = [IO.File]::ReadAllText($_.FullName)
        foreach ($v in @($Repo, $Repo.Replace('\','/'), $Repo.Replace('\','\\'))) { $t = [Text.RegularExpressions.Regex]::Replace($t, [Regex]::Escape($v), '<repo>', 'IgnoreCase') }
        foreach ($x in ($targets | Where-Object { $_ } | Sort-Object Length -Descending -Unique)) {
            foreach ($v in @($x, $x.Replace('\', '/'), $x.Replace('\', '\\'))) { $t = [Text.RegularExpressions.Regex]::Replace($t, [Regex]::Escape($v), '<redacted>', 'IgnoreCase') }
        }
        $t = [Text.RegularExpressions.Regex]::Replace($t, [Regex]::Escape($HostName), '<redacted>', 'IgnoreCase')
        [IO.File]::WriteAllText($_.FullName, $t, (New-Object Text.UTF8Encoding($false)))
    }
    Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
    Set-Content (Join-Path $Out 'cleanup.txt') "temp dir removed: $(-not (Test-Path $Tmp))" -Encoding utf8
}
