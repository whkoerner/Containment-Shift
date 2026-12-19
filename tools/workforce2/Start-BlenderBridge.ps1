# Starts the isolated, headless, localhost-only Blender MCP bridge for SUPERVISED Claude sessions. (-Stop to stop it.)
# Unattended Ollama production never uses this bridge; it uses the restricted background pipeline.
param([switch]$Stop)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pf = Join-Path $root 'reports\blender-bridge.pid'
if ($Stop) { if (Test-Path $pf) { $id=[int](Get-Content $pf); $p=Get-Process -Id $id -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -eq 'blender') { Stop-Process -Id $id -Force; "stopped $id" }; Remove-Item $pf }; exit }
$env:BLENDER_USER_RESOURCES = Join-Path $root 'blender-profile'
$p = Start-Process 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -ArgumentList @('--background','--online-mode','--command','blender_mcp','--host','127.0.0.1','--port','9876') -PassThru -WindowStyle Hidden
$p.Id | Set-Content $pf; "Blender bridge pid $($p.Id) on 127.0.0.1:9876"
