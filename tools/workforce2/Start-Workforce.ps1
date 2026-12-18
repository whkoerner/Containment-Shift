# Starts the autonomous worker as a detached background process (localhost only, bounded by config max_hours).
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$cfg  = Join-Path $root 'config.json'
$ws   = (Get-Content $cfg -Raw | ConvertFrom-Json).workspace
New-Item -ItemType Directory -Force -Path (Join-Path $ws 'control'),(Join-Path $ws 'logs') | Out-Null
Remove-Item (Join-Path $ws 'control\STOP'),(Join-Path $ws 'control\PAUSE') -ErrorAction SilentlyContinue
$pidf = Join-Path $ws 'control\worker.pid'
if (Test-Path $pidf) { $old = Get-Process -Id ([int](Get-Content $pidf)) -ErrorAction SilentlyContinue; if ($old) { Write-Host "Worker already running (PID $($old.Id))"; exit } }
$py = (Get-Command python -ErrorAction Stop).Source
$p = Start-Process -FilePath $py -ArgumentList @('-u',"`"$(Join-Path $root 'app\worker.py')`"",'--config',"`"$cfg`"") -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $ws 'logs\worker.stdout.log') -RedirectStandardError (Join-Path $ws 'logs\worker.stderr.log')
Write-Host "Worker started, PID $($p.Id). Log: $ws\logs\worker.log"
