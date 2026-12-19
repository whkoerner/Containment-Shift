# Starts the local developer in the background (hidden). Install root = folder containing app\ and devstudio\. Logs: reports\devstudio-run.log
# Stop: "48 - Stop local developer.cmd" (finishes the current step, then writes the morning report to reports\devstudio-morning.md)
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$py = (Get-Command python).Source; $log = Join-Path $root 'reports\devstudio-run.log'
$running = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -like '*devstudio\devloop.py*' }
if ($running) { "$(Get-Date -Format s) already running (pid $($running.ProcessId))" | Tee-Object -Append $log; exit 0 }
$p = Start-Process $py -ArgumentList @("`"$root\devstudio\devloop.py`"") -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput $log -RedirectStandardError "$log.err" -PassThru
"$(Get-Date -Format s) started local developer pid $($p.Id)" | Tee-Object -FilePath (Join-Path $root 'reports\devstudio-start.txt') -Append
