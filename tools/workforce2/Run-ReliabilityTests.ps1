# Runs the REAL Windows reliability suite (tests\reliability_windows.py). Watchdog 75 min. Result: reports\reliability-windows.json/.log
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = (Get-Command python).Source
$args2 = @('-u', "`"$(Join-Path $root 'tests\reliability_windows.py')`"")
if ($args.Count -gt 0) { $args2 += $args }
$p = Start-Process -FilePath $py -ArgumentList $args2 -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $root 'reports\reliability-stdout.txt') -RedirectStandardError (Join-Path $root 'reports\reliability-stderr.txt')
if (-not $p.WaitForExit(4500000)) { Stop-Process -Id $p.Id -Force; "WATCHDOG killed suite" | Out-File (Join-Path $root 'reports\reliability-watchdog.txt') }
