# Restricts the USER'S Ollama (port 11434) to localhost. Backs up first. Never touches model weights.
# Aborts if a model is currently loaded (something may be using it). Changes: user env OLLAMA_HOST=127.0.0.1:11434, then restarts only Ollama.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rep = Join-Path $root 'reports'; New-Item -ItemType Directory -Force $rep | Out-Null
$log = Join-Path $rep 'ollama-lockdown.txt'
function L($m){ $t="$(Get-Date -Format 'HH:mm:ss') $m"; Add-Content $log $t; Write-Host $t }
Add-Content $log "----"; Add-Content $log "Ollama localhost lockdown $(Get-Date)"
$bk = Join-Path $root ("backups\ollama-lockdown-" + (Get-Date -Format 'yyyyMMdd-HHmm')); New-Item -ItemType Directory -Force $bk | Out-Null
# backup: user env vars, ollama config files (not models), firewall rules
Get-ChildItem Env: | Where-Object { $_.Name -like 'OLLAMA*' } | Out-File (Join-Path $bk 'process-env.txt')
foreach($n in 'OLLAMA_HOST','OLLAMA_MODELS','OLLAMA_NO_CLOUD','OLLAMA_ORIGINS'){ "$n=" + [Environment]::GetEnvironmentVariable($n,'User') | Add-Content (Join-Path $bk 'user-env.txt') }
Copy-Item "$env:LOCALAPPDATA\Ollama\config.json" $bk -ErrorAction SilentlyContinue
Copy-Item "$env:USERPROFILE\.ollama\config.json" $bk -ErrorAction SilentlyContinue
Get-NetFirewallRule -DisplayName '*ollama*' -ErrorAction SilentlyContinue | Out-File (Join-Path $bk 'firewall-rules.txt')
L "backup written to $bk"
$exe = (Get-Command ollama -ErrorAction SilentlyContinue).Source
if (-not $exe) { $exe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" }
$ps = & $exe ps 2>&1 | Out-String
L "ollama ps:`n$ps"
if (($ps -split "`n").Count -gt 3 -and $ps -match 'UNTIL|MINUTES|FOREVER|SECONDS|HOURS') { L "ABORT: a model is loaded; not restarting a possibly-busy Ollama."; exit 2 }
L "listeners before:"; Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { L ("  " + $_.LocalAddress + ":" + $_.LocalPort + " pid " + $_.OwningProcess) }
[Environment]::SetEnvironmentVariable('OLLAMA_HOST','127.0.0.1:11434','User')
$env:OLLAMA_HOST='127.0.0.1:11434'   # also in this process so the restarted app inherits it now
L "set user env OLLAMA_HOST=127.0.0.1:11434"
# stop only Ollama processes on 11434 owner + tray app (NOT the private worker instance on 11435, identified by pid file)
$priv = $null; $pf = Join-Path $root 'production\control\ollama.pid'; if (Test-Path $pf) { $priv = [int](Get-Content $pf) }
$own = Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue | Select -ExpandProperty OwningProcess -Unique
Get-Process -Name 'ollama app' -ErrorAction SilentlyContinue | Stop-Process -Force
foreach($p in $own){ if ($p -ne $priv) { $pr = Get-Process -Id $p -ErrorAction SilentlyContinue; if ($pr -and $pr.ProcessName -like 'ollama*') { Stop-Process -Id $p -Force; L "stopped listener pid $p" } } }
Start-Sleep 3
$app = "$env:LOCALAPPDATA\Programs\Ollama\ollama app.exe"
if (Test-Path $app) { Start-Process $app; L "restarted Ollama tray app (picks up OLLAMA_HOST from user env)" }
else { $env:OLLAMA_HOST='127.0.0.1:11434'; Start-Process $exe -ArgumentList 'serve' -WindowStyle Hidden; L "started ollama serve with OLLAMA_HOST" }
Start-Sleep 12
L "listeners after:"; Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { L ("  " + $_.LocalAddress + ":" + $_.LocalPort + " pid " + $_.OwningProcess) }
try { $v = (Invoke-RestMethod http://127.0.0.1:11434/api/tags).models.Count; L "models still visible via localhost: $v" } catch { L "localhost API check FAILED: $_" }
L "ROLLBACK: [Environment]::SetEnvironmentVariable('OLLAMA_HOST',`$null,'User') then restart Ollama"
