# Start-ComfyUI.ps1 - start the workforce-owned ComfyUI server, localhost only, API nodes disabled.
param([int]$Port = 8188, [string[]]$Extra = @())
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$c = Join-Path $root 'comfyui'
$pr = Join-Path $c 'portable\ComfyUI_windows_portable'
$py = Join-Path $pr 'python_embeded\python.exe'
$pidf = Join-Path $c 'comfyui.pid'
$logd = Join-Path $c 'logs'; New-Item -ItemType Directory -Force -Path $logd | Out-Null
$io = Join-Path $c 'io'; New-Item -ItemType Directory -Force -Path (Join-Path $io 'input'), (Join-Path $io 'output'), (Join-Path $io 'temp') | Out-Null
if (-not (Test-Path $py)) { Write-Host "ComfyUI is not installed ($py)"; exit 2 }
if (Test-Path $pidf) {
    $old = [int](Get-Content $pidf -ErrorAction SilentlyContinue | Select-Object -First 1)
    $p = Get-Process -Id $old -ErrorAction SilentlyContinue
    if ($p -and $p.Path -eq $py) { Write-Host "already running pid $old"; exit 0 }
}
$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($busy) { Write-Host "port $Port already in use by pid $($busy[0].OwningProcess); not starting"; exit 3 }
$env:HF_HUB_OFFLINE = '1'; $env:TRANSFORMERS_OFFLINE = '1'; $env:PYTHONIOENCODING = 'utf-8'
$ca = @('-s', 'ComfyUI\main.py', '--windows-standalone-build', '--listen', '127.0.0.1', '--port', "$Port",
          '--disable-api-nodes', '--disable-auto-launch',
          '--input-directory', (Join-Path $io 'input'), '--output-directory', (Join-Path $io 'output'), '--temp-directory', (Join-Path $io 'temp')) + $Extra
$pi = Start-Process -FilePath $py -ArgumentList $ca -WorkingDirectory $pr -WindowStyle Hidden -PassThru `
      -RedirectStandardOutput (Join-Path $logd 'comfyui.out.log') -RedirectStandardError (Join-Path $logd 'comfyui.err.log')
Set-Content -Path $pidf -Value $pi.Id
Write-Host "started ComfyUI pid $($pi.Id) on 127.0.0.1:$Port"
