$env:PYTHONPATH="src"
$sw=[Diagnostics.Stopwatch]::StartNew()
$p=Start-Process -FilePath "$PWD\.venv312\Scripts\python.exe" -ArgumentList "-m","pytest","tests","-q" -RedirectStandardOutput "$PWD\results\m2\pytest_output.txt" -RedirectStandardError "$PWD\results\m2\pytest_stderr.txt" -NoNewWindow -PassThru
$h=$p.Handle; $p.WaitForExit(); $sw.Stop()
Set-Content results/m2/pytest_exit_code.txt $p.ExitCode
Set-Content results/m2/pytest_elapsed.txt ("{0:N0}s" -f $sw.Elapsed.TotalSeconds)
