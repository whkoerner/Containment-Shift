# Starts the autonomous worker as a detached background process. Uses a PRIVATE localhost-only Ollama (127.0.0.1:11435, cloud off)
# so your normal Ollama is never touched. Bounded by config max_hours. Safe to run twice (refuses a 2nd worker).
param([string]$Config, [switch]$OllamaOnly)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Config) { $Config = Join-Path $root 'config.json' }
$cfg = Get-Content $Config -Raw | ConvertFrom-Json
$ws = $cfg.workspace; $ctl = Join-Path $ws 'control'
New-Item -ItemType Directory -Force -Path $ctl,(Join-Path $ws 'logs') | Out-Null
Remove-Item (Join-Path $ctl 'STOP'),(Join-Path $ctl 'PAUSE') -ErrorAction SilentlyContinue
$pidf = Join-Path $ctl 'worker.pid'
if (Test-Path $pidf) { $old = Get-Process -Id ([int](Get-Content $pidf)) -ErrorAction SilentlyContinue; if ($old -and $old.ProcessName -like 'python*') { Write-Host "Worker already running (PID $($old.Id))"; exit } }
# private Ollama
$uri = [Uri]$cfg.ollama_url; $hostport = '{0}:{1}' -f $uri.Host, $uri.Port
$up = $false; try { Invoke-RestMethod -TimeoutSec 2 "$($cfg.ollama_url)/api/version" | Out-Null; $up = $true } catch {}
if (-not $up) {
  $env:OLLAMA_HOST = $hostport; $env:OLLAMA_NO_CLOUD = '1'; $env:OLLAMA_MAX_LOADED_MODELS = '1'; $env:OLLAMA_NUM_PARALLEL = '1'
  $po = Start-Process -FilePath (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe') -ArgumentList 'serve' -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $ws 'logs\ollama.out.log') -RedirectStandardError (Join-Path $ws 'logs\ollama.err.log')
  $po.Id | Out-File (Join-Path $ctl 'ollama.pid') -Encoding ascii
  for ($i=0; $i -lt 40; $i++) { Start-Sleep -Milliseconds 750; try { Invoke-RestMethod -TimeoutSec 2 "$($cfg.ollama_url)/api/version" | Out-Null; $up = $true; break } catch {} }
  if (-not $up) { Write-Host 'Private Ollama failed to start'; exit 2 }
}
if ($OllamaOnly) { Write-Host "Private Ollama ready at $($cfg.ollama_url)"; exit 0 }
$py = (Get-Command python -ErrorAction Stop).Source
$p = Start-Process -FilePath $py -ArgumentList @('-u',"`"$(Join-Path $root 'app\worker.py')`"",'--config',"`"$Config`"") -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $ws 'logs\worker.stdout.log') -RedirectStandardError (Join-Path $ws 'logs\worker.stderr.log')
Write-Host "Worker started, PID $($p.Id). Log: $ws\logs\worker.log"
