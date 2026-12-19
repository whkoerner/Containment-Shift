param([string]$Only = '')
# Runs the REAL Windows reliability suite (tests\reliability_windows.py). Watchdog 75 min. Result: reports\reliability-windows.json/.log
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
# clean up a previous (possibly hung) run: ONLY processes of this suite / its test workspaces / the private Ollama on 11435
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*reliability_windows.py*' -or $_.CommandLine -like '*production-test*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
$lp = Get-NetTCPConnection -LocalPort 11435 -State Listen -ErrorAction SilentlyContinue | Select -First 1
if ($lp) { $pr = Get-Process -Id $lp.OwningProcess -ErrorAction SilentlyContinue; if ($pr -and $pr.ProcessName -like 'ollama*') { Stop-Process -Id $pr.Id -Force } }
Start-Sleep 3
$py = (Get-Command python).Source
$args2 = @('-u', "`"$(Join-Path $root 'tests\reliability_windows.py')`"")
if ($Only) { $args2 += @('--only', $Only) }
if ($args.Count -gt 0) { $args2 += $args }
$p = Start-Process -FilePath $py -ArgumentList $args2 -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $root 'reports\reliability-stdout.txt') -RedirectStandardError (Join-Path $root 'reports\reliability-stderr.txt')
if (-not $p.WaitForExit(4500000)) { Stop-Process -Id $p.Id -Force; "WATCHDOG killed suite" | Out-File (Join-Path $root 'reports\reliability-watchdog.txt') }
